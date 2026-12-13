"""
Whisper audio transcription service
Supports OpenAI (whisper-1) and Groq (whisper-large-v3-turbo)
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional, Tuple
from openai import OpenAI
from groq import Groq

from services.chinese_conversion import convert_srt_file, is_chinese_language
from services.language_codes import normalize_language

# OpenAI whisper-1 caps the prompt at 224 tokens; this conservative character
# budget keeps typical glossaries under the limit without token estimation.
MAX_GLOSSARY_CHARS = 240


def _normalize_prompt_text(text: str) -> str:
    return re.sub(r"[^0-9a-z一-鿿]+", "", (text or "").lower())


def _echoes_prompt(text: str, prompt: Optional[str]) -> bool:
    """Detect Whisper echoing the prompt on silent/music-only audio.

    Whisper treats the prompt as preceding transcript text. On segments with
    music or silence it may output the prompt itself (e.g. "Proper nouns...")
    instead of the audio, so the caller retries once without the prompt.
    """
    if not prompt:
        return False
    normalized_text = _normalize_prompt_text(text)
    normalized_prompt = _normalize_prompt_text(prompt)
    if not normalized_text or not normalized_prompt:
        return False
    return normalized_text.startswith(
        normalized_prompt[:16]
    ) or normalized_text.startswith("propernouns")


def resolve_whisper_replacements() -> Dict[str, str]:
    """Parse WHISPER_GLOSSARY_REPLACEMENTS as exact wrong=right pairs.

    Entries may be separated by commas, semicolons, pipes or newlines. Empty
    sides and identical pairs are skipped; matching is case-sensitive.
    """
    raw = os.getenv("WHISPER_GLOSSARY_REPLACEMENTS", "").strip()
    if not raw:
        return {}

    replacements = {}
    for item in re.split(r"[,;|\n]+", raw):
        if "=" not in item:
            continue
        wrong, right = item.split("=", 1)
        wrong = wrong.strip()
        right = right.strip()
        if wrong and right and wrong != right:
            replacements[wrong] = right
    return replacements


def apply_glossary_replacements(
    text: str, replacements: Dict[str, str]
) -> Tuple[str, int]:
    """Apply exact replacements, longest match first. Returns (text, hits)."""
    hits = 0
    for wrong in sorted(replacements, key=len, reverse=True):
        count = text.count(wrong)
        if count:
            text = text.replace(wrong, replacements[wrong])
            hits += count
    return text, hits


def apply_replacements_to_transcription(
    transcription: Dict, replacements: Dict[str, str]
) -> Dict:
    """Apply glossary replacements to the full text and every segment."""
    if not replacements:
        return transcription

    hits = 0
    text, count = apply_glossary_replacements(
        transcription.get("text", ""), replacements
    )
    transcription["text"] = text
    hits += count

    segments = []
    for segment in transcription.get("segments") or []:
        if isinstance(segment, dict):
            seg_text, count = apply_glossary_replacements(
                segment.get("text", ""), replacements
            )
            hits += count
            segments.append({**segment, "text": seg_text})
        else:
            seg_text, count = apply_glossary_replacements(
                getattr(segment, "text", ""), replacements
            )
            hits += count
            segments.append(
                {
                    "start": getattr(segment, "start", 0.0),
                    "end": getattr(segment, "end", 0.0),
                    "text": seg_text,
                }
            )
    transcription["segments"] = segments
    if hits:
        print(f"[Whisper] Glossary replacements applied: {hits}")
    return transcription


def resolve_whisper_prompt() -> Optional[str]:
    """Build an optional Whisper prompt from WHISPER_GLOSSARY.

    Terms may be separated by commas, semicolons, pipes or newlines. Duplicates
    are removed and the prompt is capped at MAX_GLOSSARY_CHARS. Returns None
    when the variable is unset or empty, so no prompt is sent by default.
    """
    raw = os.getenv("WHISPER_GLOSSARY", "").strip()
    if not raw:
        return None

    terms = []
    seen = set()
    for term in re.split(r"[,;|\n]+", raw):
        term = term.strip()
        key = term.lower()
        if term and key not in seen:
            seen.add(key)
            terms.append(term)

    selected = []
    for term in terms:
        candidate = "Proper nouns: " + ", ".join(selected + [term]) + "."
        if len(candidate) > MAX_GLOSSARY_CHARS:
            break
        selected.append(term)

    if len(selected) < len(terms):
        print(
            f"[Whisper] Glossary prompt truncated: "
            f"kept {len(selected)}/{len(terms)} terms"
        )
    if not selected:
        return None
    return "Proper nouns: " + ", ".join(selected) + "."


class AudioTranscriptionService:
    """Service for transcribing audio using Whisper API"""

    def __init__(self):
        self.openai_api_key = os.getenv("OPENAI_API_KEY")
        self.groq_api_key = os.getenv("GROQ_API_KEY")
        self.audio_dir = Path("../storage/audio")
        self.audio_dir.mkdir(parents=True, exist_ok=True)
        self.subtitle_dir = Path("../storage/subtitles")
        self.subtitle_dir.mkdir(parents=True, exist_ok=True)
        self.glossary_dir = Path("../storage/glossary")
        self.glossary_dir.mkdir(parents=True, exist_ok=True)
        self.backup_dir = Path("../storage/backups")
        self.backup_dir.mkdir(parents=True, exist_ok=True)

    def extract_audio_from_video(self, video_path: str, video_id: str) -> str:
        """
        Extract audio from video file using ffmpeg

        Args:
            video_path: Path to video file
            video_id: Video ID for naming

        Returns:
            Path to extracted audio file
        """
        audio_path = self.audio_dir / f"{video_id}.mp3"

        # -ar 16000: 16kHz sample rate (optimal for Whisper)
        cmd = [
            'ffmpeg',
            '-i', video_path,
            '-vn',
            '-acodec', 'libmp3lame',
            '-ar', '16000',
            '-ac', '1',
            '-b:a', '64k',
            '-y',
            str(audio_path)
        ]

        try:
            subprocess.run(cmd, check=True, capture_output=True)
            return str(audio_path)
        except subprocess.CalledProcessError as e:
            raise Exception(f"Failed to extract audio: {e.stderr.decode()}")
        except FileNotFoundError:
            raise Exception("ffmpeg not found. Please install ffmpeg to use audio transcription.")

    def transcribe_audio(
        self,
        audio_path: str,
        api_key: Optional[str] = None,
        language: Optional[str] = None,
        provider: str = "openai",
        prompt: Optional[str] = None,
        replacements: Optional[Dict[str, str]] = None,
    ) -> Dict:
        """
        Transcribe audio using Whisper API

        Args:
            audio_path: Path to audio file
            api_key: API key (falls back to OPENAI_API_KEY / GROQ_API_KEY env var)
            language: Language code (e.g., 'en', 'zh', 'ja'). Auto-detect if None.
            provider: "openai" or "groq"
            prompt: Optional glossary prompt to bias proper-noun spelling;
                echoed prompts are retried once without the prompt
            replacements: Explicit post-processing map; None uses
                WHISPER_GLOSSARY_REPLACEMENTS

        Returns:
            Dict with transcription text and segments
        """
        def call(prompt_arg: Optional[str]) -> Dict:
            if provider == "groq":
                return self._transcribe_with_groq(
                    audio_path, api_key, language, prompt=prompt_arg
                )
            return self._transcribe_with_openai(
                audio_path, api_key, language, prompt=prompt_arg
            )

        try:
            result = call(prompt)
            # Silent/music-only audio can make Whisper echo the prompt; retry
            # once without it so glossary text never becomes a subtitle.
            if prompt and _echoes_prompt(result.get("text", ""), prompt):
                print(
                    "[Whisper] Prompt echo detected; "
                    "retrying without glossary prompt"
                )
                result = call(None)
            used_replacements = (
                replacements
                if replacements is not None
                else resolve_whisper_replacements()
            )
            if used_replacements:
                result = apply_replacements_to_transcription(
                    result, used_replacements
                )
            return result
        except Exception as e:
            raise Exception(f"Whisper transcription failed: {str(e)}")

    def _transcribe_with_openai(
        self,
        audio_path: str,
        api_key: Optional[str],
        language: Optional[str],
        prompt: Optional[str] = None,
    ) -> Dict:
        used_api_key = api_key or self.openai_api_key
        if not used_api_key:
            raise Exception("OpenAI API key is required. Provide it in the UI or set OPENAI_API_KEY in backend/.env")

        client = OpenAI(api_key=used_api_key)
        with open(audio_path, 'rb') as audio_file:
            kwargs = {
                "model": "whisper-1",
                "file": audio_file,
                "response_format": "verbose_json",
                "timestamp_granularities": ["segment"],
                "language": language,
            }
            if prompt:
                kwargs["prompt"] = prompt
            transcription = client.audio.transcriptions.create(**kwargs)

        return {
            'text': transcription.text,
            'language': transcription.language,
            'duration': transcription.duration,
            'segments': transcription.segments
        }

    def _transcribe_with_groq(
        self,
        audio_path: str,
        api_key: Optional[str],
        language: Optional[str],
        prompt: Optional[str] = None,
    ) -> Dict:
        used_api_key = api_key or self.groq_api_key
        if not used_api_key:
            raise Exception("Groq API key is required. Provide it in the UI or set GROQ_API_KEY in backend/.env")

        client = Groq(api_key=used_api_key)
        with open(audio_path, 'rb') as audio_file:
            kwargs = {
                "model": "whisper-large-v3-turbo",
                "file": audio_file,
                "response_format": "verbose_json",
                "language": language,
            }
            if prompt:
                kwargs["prompt"] = prompt
            transcription = client.audio.transcriptions.create(**kwargs)

        return {
            'text': transcription.text,
            'language': transcription.language,
            'duration': transcription.duration,
            'segments': transcription.segments
        }

    def load_video_replacements(self, video_id: str) -> Dict[str, str]:
        """Load per-video replacements from storage/glossary/{video_id}.json.

        The file is a JSON object of exact wrong=right pairs. Invalid entries
        are ignored; a missing or malformed file yields an empty map.
        """
        path = self.glossary_dir / f"{video_id}.json"
        if not path.exists():
            return {}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"[Whisper] Failed to read per-video glossary {path}: {e}")
            return {}
        if not isinstance(data, dict):
            print(f"[Whisper] Per-video glossary must be an object: {path}")
            return {}

        replacements = {}
        for wrong, right in data.items():
            if isinstance(wrong, str) and isinstance(right, str):
                wrong = wrong.strip()
                right = right.strip()
                if wrong and right and wrong != right:
                    replacements[wrong] = right
        if replacements:
            print(
                f"[Whisper] Loaded {len(replacements)} per-video "
                f"replacements for {video_id}"
            )
        return replacements

    def save_transcription_as_srt(
        self,
        transcription: Dict,
        video_id: str,
        language: str = 'ai'
    ) -> str:
        """
        Convert Whisper transcription to SRT subtitle format

        Args:
            transcription: Whisper transcription result
            video_id: Video ID
            language: Language code for filename

        Returns:
            Path to SRT file
        """
        # `.whisper.srt` 後綴用來與 YouTube 下載的 `{video}.{lang}.srt` 區分，
        # 兩者同語言時才不會互相覆寫（見 docs/TODO.md #17）。
        srt_path = self.subtitle_dir / f"{video_id}.{language}.whisper.srt"
        if srt_path.exists():
            backup = self.backup_dir / (
                f"{srt_path.name}.bak-"
                f"{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}"
            )
            try:
                shutil.copy2(srt_path, backup)
                print(f"[Whisper] Backed up existing transcript to {backup}")
            except Exception as e:
                print(f"[Whisper] Failed to back up {srt_path}: {e}")

        segments = transcription['segments']

        with open(srt_path, 'w', encoding='utf-8') as f:
            for i, segment in enumerate(segments, 1):
                # Groq returns dicts; OpenAI returns objects with attributes
                if isinstance(segment, dict):
                    start_time = self._format_timestamp_srt(segment['start'])
                    end_time = self._format_timestamp_srt(segment['end'])
                    text = segment['text'].strip()
                else:
                    start_time = self._format_timestamp_srt(segment.start)
                    end_time = self._format_timestamp_srt(segment.end)
                    text = segment.text.strip()

                f.write(f"{i}\n")
                f.write(f"{start_time} --> {end_time}\n")
                f.write(f"{text}\n\n")

        return str(srt_path)

    def ensure_traditional_transcript(
        self,
        video_id: str,
        language: str,
        srt_path: str,
    ) -> str:
        """Return a `.tw.srt` s2tw copy for Chinese; otherwise the raw path.

        The raw `.whisper.srt` stays the source of truth: manual revisions and
        the sha256 marker are based on it, and the derived file is regenerated
        from the current raw content every time so edits propagate.
        """
        if not is_chinese_language(language):
            return srt_path
        source = Path(srt_path)
        if not source.exists():
            return srt_path
        target = self.subtitle_dir / f"{video_id}.{language}.tw.srt"
        try:
            changed = convert_srt_file(source, target)
        except Exception as e:
            print(f"[Whisper] Failed to write traditional transcript {target}: {e}")
            return srt_path
        print(
            f"[Whisper] Traditional subtitle written: {target.name} "
            f"({changed} segments converted)"
        )
        return str(target)

    def _format_timestamp_srt(self, seconds: float) -> str:
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds % 1) * 1000)
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"

    def transcribe_video(
        self,
        video_path: str,
        video_id: str,
        api_key: Optional[str] = None,
        language: Optional[str] = None,
        provider: str = "openai"
    ) -> Dict:
        """
        Complete workflow: Extract audio, transcribe, and save as SRT

        Args:
            video_path: Path to video file
            video_id: Video ID
            api_key: API key (falls back to env var)
            language: Target language (None for auto-detect)
            provider: "openai" or "groq"

        Returns:
            Dict with subtitle path and transcription info
        """
        audio_path = self.extract_audio_from_video(video_path, video_id)

        prompt = resolve_whisper_prompt()
        if prompt:
            print(f"[Whisper] Using glossary prompt ({len(prompt)} chars)")
        replacements = {
            **resolve_whisper_replacements(),
            **self.load_video_replacements(video_id),
        }
        transcription = self.transcribe_audio(
            audio_path,
            api_key,
            language,
            provider,
            prompt=prompt,
            replacements=replacements,
        )

        # Whisper 回的是語言名稱（Chinese／English）；統一轉成 ISO 639-1，
        # 檔名、subtitles key、翻譯來源與快取鍵才不會各自分裂。
        raw_lang = transcription['language']
        detected_lang = normalize_language(raw_lang)
        if detected_lang != raw_lang:
            print(f"[Whisper] Language normalized: {raw_lang!r} -> {detected_lang!r}")
        raw_srt_path = self.save_transcription_as_srt(
            transcription, video_id, detected_lang
        )
        srt_path = self.ensure_traditional_transcript(
            video_id, detected_lang, raw_srt_path
        )
        # Marker hashes the raw transcript; the .tw.srt file is derived.
        self._write_whisper_marker(
            video_id, detected_lang, provider, raw_lang, srt_path=raw_srt_path
        )

        try:
            os.remove(audio_path)
        except:
            pass

        return {
            'subtitle_path': srt_path,
            'raw_subtitle_path': raw_srt_path,
            'language': detected_lang,
            'duration': transcription['duration'],
            'segments_count': len(transcription['segments'])
        }

    def _write_whisper_marker(
        self,
        video_id: str,
        language: str,
        provider: str,
        raw_language: Optional[str] = None,
        srt_path: Optional[str] = None,
    ) -> None:
        """寫 sidecar 標記，證明 `{video}.{lang}.srt` 來自 Whisper 而非 YouTube。

        沒有這個標記時，代碼形式的檔名（`.zh.srt`、`.zh-Hant.srt`）無法區分
        來源，只能每次重新轉錄；有標記才能安全沿用。
        """
        marker_path = self.subtitle_dir / f"{video_id}.{language}.whisper.json"
        marker_data = {
            "provider": provider,
            "language": language,
            "raw_language": raw_language,
            "created_at": datetime.utcnow().isoformat() + "Z",
        }
        if srt_path:
            try:
                marker_data["sha256"] = hashlib.sha256(
                    Path(srt_path).read_bytes()
                ).hexdigest()
            except Exception as e:
                print(f"[Whisper] Failed to hash transcript {srt_path}: {e}")
        try:
            marker_path.write_text(
                json.dumps(
                    marker_data,
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
        except Exception as e:
            print(f"[Whisper] Failed to write transcript marker: {e}")

    def cleanup_audio(self, video_id: str):
        """Clean up audio files"""
        audio_file = self.audio_dir / f"{video_id}.mp3"
        if audio_file.exists():
            audio_file.unlink()
