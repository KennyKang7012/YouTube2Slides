"""Whisper 字幕改用 `.whisper.srt` 後綴（A-lite）的測試。

背景：正規化後 Whisper 輸出是 `{video}.en.srt`，與 YouTube 下載的
`{video}.en.srt` 同路徑，會互相覆寫（docs/TODO.md #17）。
A-lite 只讓「新產出」使用 `.whisper.srt`，舊檔不移除、仍可沿用。
"""
import json

import app as app_module
from services.audio_transcription import AudioTranscriptionService


VIDEO = "vid00000000"


def write(path, content="x"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def srt_text(text="hello"):
    return f"1\n00:00:00,000 --> 00:00:01,000\n{text}\n\n"


def marker(directory, language, provider="groq"):
    return write(
        directory / f"{VIDEO}.{language}.whisper.json",
        json.dumps({"provider": provider, "language": language}),
    )


def find(directory, provider="groq"):
    return app_module.find_reusable_whisper_transcript(VIDEO, provider)


class TestNaming:
    def test_save_uses_whisper_suffix(self, tmp_path):
        service = AudioTranscriptionService()
        service.subtitle_dir = tmp_path
        transcription = {
            "segments": [{"start": 0.0, "end": 1.0, "text": "hello"}],
            "language": "en",
        }

        path = service.save_transcription_as_srt(transcription, VIDEO, "en")

        assert path.endswith(f"{VIDEO}.en.whisper.srt")
        assert (tmp_path / f"{VIDEO}.en.whisper.srt").exists()

    def test_transcribe_video_writes_suffix_and_marker(self, tmp_path, monkeypatch):
        service = AudioTranscriptionService()
        monkeypatch.setattr(service, "subtitle_dir", tmp_path)
        monkeypatch.setattr(service, "extract_audio_from_video", lambda *a, **k: "dummy.mp3")
        monkeypatch.setattr(
            service,
            "transcribe_audio",
            lambda *a, **k: {"language": "English", "duration": 1.0, "segments": []},
        )
        monkeypatch.setattr(
            service,
            "save_transcription_as_srt",
            lambda t, vid, lang: str(write(tmp_path / f"{vid}.{lang}.whisper.srt", srt_text())),
        )

        result = service.transcribe_video("video.mp4", VIDEO, provider="groq")

        assert result["subtitle_path"].endswith(f"{VIDEO}.en.whisper.srt")
        assert (tmp_path / f"{VIDEO}.en.whisper.json").exists()

    def test_youtube_subtitle_is_not_overwritten(self, tmp_path, monkeypatch):
        """YouTube 的 `.en.srt` 與 Whisper 的 `.en.whisper.srt` 必須並存。"""
        youtube_srt = write(tmp_path / f"{VIDEO}.en.srt", srt_text("youtube subtitle"))

        service = AudioTranscriptionService()
        monkeypatch.setattr(service, "subtitle_dir", tmp_path)
        monkeypatch.setattr(service, "extract_audio_from_video", lambda *a, **k: "dummy.mp3")
        monkeypatch.setattr(
            service,
            "transcribe_audio",
            lambda *a, **k: {
                "language": "English",
                "duration": 1.0,
                "segments": [{"start": 0.0, "end": 1.0, "text": "whisper text"}],
            },
        )

        service.transcribe_video("video.mp4", VIDEO, provider="groq")

        assert youtube_srt.read_text(encoding="utf-8") == srt_text("youtube subtitle")
        assert (tmp_path / f"{VIDEO}.en.whisper.srt").exists()


class TestReusePrecedence:
    def test_prefers_whisper_srt_over_plain_srt(self, tmp_path, monkeypatch):
        monkeypatch.setattr(app_module, "SUBTITLE_DIR", tmp_path)
        write(tmp_path / f"{VIDEO}.en.whisper.srt", srt_text("whisper"))
        write(tmp_path / f"{VIDEO}.en.srt", srt_text("youtube"))
        marker(tmp_path, "en")

        language, path = find(tmp_path)

        assert language == "en"
        assert path.name == f"{VIDEO}.en.whisper.srt"

    def test_falls_back_to_plain_srt_with_marker(self, tmp_path, monkeypatch):
        """PR #9／#10 產生的 `{video}.{lang}.srt` 仍要能沿用（不移除舊檔）。"""
        monkeypatch.setattr(app_module, "SUBTITLE_DIR", tmp_path)
        write(tmp_path / f"{VIDEO}.zh.srt", srt_text("舊檔"))
        marker(tmp_path, "zh")

        language, path = find(tmp_path)

        assert language == "zh"
        assert path.name == f"{VIDEO}.zh.srt"

    def test_provider_mismatch_still_rejected(self, tmp_path, monkeypatch):
        monkeypatch.setattr(app_module, "SUBTITLE_DIR", tmp_path)
        write(tmp_path / f"{VIDEO}.en.whisper.srt", srt_text())
        marker(tmp_path, "en", provider="groq")

        assert find(tmp_path, provider="openai") is None

    def test_without_marker_youtube_file_is_ignored(self, tmp_path, monkeypatch):
        monkeypatch.setattr(app_module, "SUBTITLE_DIR", tmp_path)
        write(tmp_path / f"{VIDEO}.en.srt", srt_text("youtube"))

        assert find(tmp_path) is None
