"""
FastAPI main application
YouTube to Readable Slides Converter
"""
from dotenv import load_dotenv
load_dotenv()  # Must be called before any os.getenv() in service __init__

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
import uvicorn
import hashlib
import os
import threading
import time
import uuid
import zipfile
import io
import json
import re
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional

from models.schemas import (
    VideoInfoRequest,
    VideoInfoResponse,
    ProcessVideoRequest,
    ProcessVideoResponse,
    TranslateRequest,
    TranslateResponse,
    JobStatusResponse,
    JobStatus,
    Frame
)
from services.youtube import YouTubeService
from services.subtitle import SubtitleProcessor
from services.frame_extractor import (
    FrameExtractor,
    resolve_frame_quality,
    resolve_frame_width,
)
from services.translator import TranslationService
from services.language_codes import is_language_code_like, normalize_language
from services.ai_outline import AIOutlineService
from services.ai_translator import AITranslationService
from services.audio_transcription import AudioTranscriptionService
from services.subtitle_optimizer import SubtitleOptimizer

# Initialize FastAPI app
app = FastAPI(
    title="YouTube 影片懶人觀看術",
    description="將 YouTube 影片轉換為靜態可讀投影片與字幕",
    version="1.0.0"
)

# CORS middleware: explicit origins only. Set ALLOWED_ORIGINS (comma-separated)
# when the frontend is served from a different origin, e.g. a production build.
DEFAULT_ALLOWED_ORIGINS = ("http://localhost:3000", "http://127.0.0.1:3000")


def resolve_allowed_origins() -> List[str]:
    configured = os.getenv("ALLOWED_ORIGINS", "")
    origins = [origin.strip() for origin in configured.split(",") if origin.strip()]
    return origins or list(DEFAULT_ALLOWED_ORIGINS)


app.add_middleware(
    CORSMiddleware,
    allow_origins=resolve_allowed_origins(),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files: only frames and subtitles are public. Videos, results and audio
# stay off the static mount (R3).
for _public_dir in ("frames", "subtitles"):
    Path("../storage", _public_dir).mkdir(parents=True, exist_ok=True)
app.mount("/storage/frames", StaticFiles(directory="../storage/frames"), name="frames")
app.mount("/storage/subtitles", StaticFiles(directory="../storage/subtitles"), name="subtitles")

# Initialize services
youtube_service = YouTubeService()
subtitle_processor = SubtitleProcessor()
frame_extractor = FrameExtractor()
translator = TranslationService()
ai_outline_service = AIOutlineService()
ai_translator = AITranslationService()
audio_transcription_service = AudioTranscriptionService()
subtitle_optimizer = SubtitleOptimizer()

# In-memory job storage (in production, use Redis or database)
jobs: Dict[str, Dict] = {}

# Background jobs write to output paths keyed by video_id (download, subtitles,
# whisper sidecar) and by video_id+quality (frames, results). Jobs for the same
# video must not overlap (R6); different videos can run in parallel.
video_processing_locks: Dict[str, threading.Lock] = {}
_video_processing_locks_guard = threading.Lock()


def get_video_processing_lock(video_id: str) -> threading.Lock:
    """Return the process-wide lock for one video_id, creating it on first use.

    Locks are kept for the lifetime of the process (one small object per
    processed video) so a held lock can never be replaced by a fresh one.
    """
    with _video_processing_locks_guard:
        lock = video_processing_locks.get(video_id)
        if lock is None:
            lock = threading.Lock()
            video_processing_locks[video_id] = lock
        return lock


# video_id -> {job_id} for jobs still running; DELETE checks this (R8).
active_video_jobs: Dict[str, set] = {}
_active_video_jobs_guard = threading.Lock()


def register_active_job(video_id: Optional[str], job_id: str) -> None:
    if not video_id:
        return
    with _active_video_jobs_guard:
        active_video_jobs.setdefault(video_id, set()).add(job_id)


def unregister_active_job(video_id: Optional[str], job_id: str) -> None:
    if not video_id:
        return
    with _active_video_jobs_guard:
        job_ids = active_video_jobs.get(video_id)
        if not job_ids:
            return
        job_ids.discard(job_id)
        if not job_ids:
            active_video_jobs.pop(video_id, None)


def is_video_processing(video_id: str) -> bool:
    with _active_video_jobs_guard:
        return bool(active_video_jobs.get(video_id))


def extract_youtube_video_id(url: str) -> Optional[str]:
    """Best-effort ID extraction so DELETE sees a job before metadata loads."""
    match = re.search(
        r"(?:v=|/shorts/|/embed/|/live/|youtu\.be/)([A-Za-z0-9_-]{11})",
        url or "",
    )
    return match.group(1) if match else None


HISTORY_MAX_ENTRIES = 200  # Increased to keep more history events
RESULTS_DIR = Path("../storage/results")
RESULTS_DIR.mkdir(parents=True, exist_ok=True)
SUBTITLE_DIR = Path("../storage/subtitles")
SUBTITLE_DIR.mkdir(parents=True, exist_ok=True)

CACHE_VERSION = 2
# 2: 翻譯失敗會被標記為 partial 且不寫 metadata。版本 1 的 metadata 可能來自
# 「靜默回原文但寫入成功 fingerprint」的舊版流程，升級後一律視為失效重翻一次。
TRANSLATION_META_VERSION = 2

BASE_SIGNATURE_KEYS = (
    "version",
    "quality",
    "screenshot_position",
    "screenshot_offset",
    "subtitle_languages",
    "use_ai_transcription",
    "whisper_provider",
)
def build_request_signature(request: ProcessVideoRequest) -> dict:
    """Identify the result-affecting request parameters (no API keys)."""
    ai_enabled = bool(request.generate_outline and request.ai_provider)
    use_whisper = bool(request.use_ai_transcription)
    return {
        "version": CACHE_VERSION,
        "quality": request.quality.value,
        "translate_to": request.translate_to or None,
        "generate_outline": bool(request.generate_outline),
        "ai_provider": request.ai_provider.value if ai_enabled else None,
        "ai_model": (request.ai_model or None) if ai_enabled else None,
        "reasoning_effort": (
            request.reasoning_effort.value if request.reasoning_effort else None
        ) if ai_enabled else None,
        "screenshot_position": request.screenshot_position.value,
        "screenshot_offset": request.screenshot_offset,
        "subtitle_languages": None if use_whisper else request.subtitle_languages,
        "use_ai_transcription": use_whisper,
        "whisper_provider": (
            (request.whisper_provider.value if request.whisper_provider else "openai")
            if use_whisper else None
        ),
    }


def _signature_matches(cached: dict, current: dict, keys) -> bool:
    cached = cached or {}
    return all(cached.get(key) == current.get(key) for key in keys)


def full_signature_matches(cached: dict, current: dict) -> bool:
    return _signature_matches(cached, current, current.keys())


def base_signature_matches(cached: dict, current: dict) -> bool:
    return _signature_matches(cached, current, BASE_SIGNATURE_KEYS)


def subtitle_source_variant(source_path: str) -> Optional[str]:
    """Distinguish an OpenCC-traditionalized Whisper source from the raw one."""
    return "tw" if Path(source_path).name.endswith(".tw.srt") else None


def translation_signature(
    request: ProcessVideoRequest,
    source_lang: str,
    provider_override=None,
    source_variant: Optional[str] = None,
) -> dict:
    """Translation cache fingerprint; provider_override records a Google fallback."""
    ai_enabled = bool(request.generate_outline and request.ai_provider)
    if provider_override:
        provider = provider_override
        if provider == "google":
            model = None
            effort = None
        else:
            model = request.ai_model or None
            effort = request.reasoning_effort.value if request.reasoning_effort else None
    elif ai_enabled:
        provider = request.ai_provider.value
        model = request.ai_model or None
        effort = request.reasoning_effort.value if request.reasoning_effort else None
    else:
        provider = "google"
        model = None
        effort = None
    signature = {
        "version": TRANSLATION_META_VERSION,
        "source_lang": source_lang,
        "target_lang": request.translate_to or None,
        "provider": provider,
        "model": model,
        "reasoning_effort": effort,
    }
    # Only present for L3 traditionalized Whisper sources; old metadata without
    # the key still matches raw/YouTube sources (see load_cached_translation).
    if source_variant:
        signature["source_variant"] = source_variant
    return signature


def translation_meta_path(video_id: str, target_lang: str) -> Path:
    return SUBTITLE_DIR / f"{video_id}.{target_lang}.translated.meta.json"


def write_translation_meta(
    video_id: str,
    request: ProcessVideoRequest,
    source_lang: str,
    provider_used: str,
    source_variant: Optional[str] = None,
):
    if not request.translate_to:
        return
    meta_path = translation_meta_path(video_id, request.translate_to)
    try:
        meta_path.write_text(
            json.dumps(
                translation_signature(
                    request, source_lang, provider_used, source_variant
                ),
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
    except Exception as e:
        print(f"[Cache] Failed to write translation metadata: {e}")


def load_cached_translation(
    video_id: str,
    request: ProcessVideoRequest,
    source_lang: str,
    expected_count: int,
    force: bool = False,
    source_variant: Optional[str] = None,
):
    """Return cached translated texts only when the translation fingerprint matches."""
    if force or not request.translate_to:
        return None
    srt_path = SUBTITLE_DIR / f"{video_id}.{request.translate_to}.translated.srt"
    meta_path = translation_meta_path(video_id, request.translate_to)
    if not srt_path.exists() or not meta_path.exists():
        return None
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        expected = translation_signature(
            request, source_lang, source_variant=source_variant
        )
        # Key-wise comparison keeps old metadata (no source_variant) valid for
        # raw/YouTube sources while a .tw.srt source misses once and re-translates.
        if meta.get("source_variant") != source_variant:
            return None
        if any(meta.get(key) != value for key, value in expected.items()):
            return None
        cached_segs = subtitle_processor.parse_srt(str(srt_path))
        cached_texts = [seg.text for seg in cached_segs]
        if len(cached_texts) != expected_count:
            print(
                f"[Cache] Translation cache length mismatch "
                f"({len(cached_texts)} vs {expected_count}), will re-translate"
            )
            return None
        return cached_texts
    except Exception as e:
        print(f"[Cache] Failed to load cached translation: {e}, will re-translate")
        return None


def cached_translation_info(video_id: str, target_lang: str) -> dict:
    """Metadata for a translation loaded from cache (R11)."""
    try:
        meta = json.loads(
            translation_meta_path(video_id, target_lang).read_text(encoding="utf-8")
        )
    except Exception as e:
        print(f"[Cache] Failed to read translation metadata: {e}")
        return {"provider": "cached", "status": "complete"}
    return {"provider": meta.get("provider", "cached"), "status": "complete"}


def invalidate_translation_meta(video_id: str, target_lang: str) -> None:
    """翻譯失敗（部分或全部）時刪除 fingerprint，避免錯誤結果被當成快取重用。"""
    if not target_lang:
        return
    meta_path = translation_meta_path(video_id, target_lang)
    try:
        meta_path.unlink(missing_ok=True)
    except Exception as e:
        print(f"[Cache] Failed to remove translation metadata: {e}")


def is_partial_translation(result) -> bool:
    """部分翻譯的結果不得當成完整快取命中，否則失敗內容會被永久固化。"""
    if not isinstance(result, dict):
        return False
    translation = result.get("translation") or {}
    return translation.get("status") == "partial"


def is_legacy_translation_result(result) -> bool:
    """判斷 PR #7 之前產生的結果：有翻譯內容，卻沒有 `translation` 欄位。

    舊版翻譯失敗時會靜默回填原文並照樣寫入結果與 fingerprint，無法從檔案
    判斷品質好壞。這類結果不再當成完整快取命中，讓下一次請求重跑翻譯。
    """
    if not isinstance(result, dict) or "translation" in result:
        return False
    if result.get("translated_subtitle"):
        return True
    return any(
        frame.get("subtitle_translated") for frame in (result.get("frames") or [])
    )


def find_legacy_whisper_transcript(video_id: str):
    """找舊命名（語言名稱）的 Whisper 字幕，避免改名後重新轉錄。

    Returns:
        `(normalized_language, Path)` 或 `None`。

    只接受語言「名稱」形式（例如 `.Chinese.srt`）。代碼形式（`.en.srt`、
    `.zh-Hant.srt`）無法分辨是 YouTube 字幕還是 Whisper 產物，不自動沿用。
    """
    candidates = []
    for path in SUBTITLE_DIR.glob(f"{video_id}.*.srt"):
        parts = path.name.split(".")
        if len(parts) != 3:
            continue
        raw_lang = parts[1]
        if not raw_lang or is_language_code_like(raw_lang):
            continue
        normalized = normalize_language(raw_lang)
        if normalized == "auto":
            continue
        candidates.append((normalized, path))

    if not candidates:
        return None
    return sorted(candidates, key=lambda item: item[1].name)[0]


def frame_compression_settings(quality: str):
    """回傳 (max_width, jpeg_quality)：寬度依畫質，品質依環境變數。"""
    return resolve_frame_width(quality), resolve_frame_quality()


def find_reusable_whisper_transcript(video_id: str, provider: str):
    """沿用既有的 Whisper 字幕。

    優先採用有 `.whisper.json` sidecar 標記、且 provider 相符的檔案；沒有標記
    才退回舊命名（語言名稱）偵測。代碼形式又沒有標記的檔案可能來自 YouTube，
    不沿用。

    Returns:
        `(normalized_language, Path)` 或 `None`。
    """
    for marker in sorted(SUBTITLE_DIR.glob(f"{video_id}.*.whisper.json")):
        parts = marker.name.split(".")
        if len(parts) != 4:
            continue
        language = normalize_language(parts[1])
        if language == "auto":
            continue
        # 新命名為 `{video}.{lang}.whisper.srt`；PR #9／#10 產生的舊檔是
        # `{video}.{lang}.srt`，保留相容（A-lite：舊檔不移除、不搬移）。
        srt_path = next(
            (
                candidate
                for candidate in (
                    SUBTITLE_DIR / f"{video_id}.{parts[1]}.whisper.srt",
                    SUBTITLE_DIR / f"{video_id}.{parts[1]}.srt",
                )
                if candidate.exists()
            ),
            None,
        )
        if srt_path is None:
            continue
        try:
            marker_data = json.loads(marker.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"[Whisper] Failed to read transcript marker {marker.name}: {e}")
            continue

        manual_revision = bool(marker_data.get("manual_revision"))
        expected_sha = marker_data.get("sha256")
        if not manual_revision and expected_sha:
            try:
                actual_sha = hashlib.sha256(srt_path.read_bytes()).hexdigest()
            except Exception:
                actual_sha = None
            if actual_sha and actual_sha != expected_sha:
                manual_revision = True
                print(
                    f"[Whisper] Manual edit detected for {srt_path.name}; "
                    "protecting transcript"
                )

        if marker_data.get("provider") != provider:
            if manual_revision:
                print(
                    f"[Whisper] Manual revision {srt_path.name}; "
                    "reusing despite provider change"
                )
                return language, srt_path
            print(
                f"[Whisper] Transcript marker provider {marker_data.get('provider')!r} "
                f"!= requested {provider!r}; re-transcribing"
            )
            continue
        return language, srt_path

    return find_legacy_whisper_transcript(video_id)


def should_serve_full_cache(cached, request: ProcessVideoRequest, signature: dict) -> bool:
    """完整快取命中的唯一判斷點（簽名、partial、舊結果、強制重翻）。"""
    if not cached or request.force_retranslate:
        return False
    if not full_signature_matches(cached.get("signature") or {}, signature):
        return False
    result = cached.get("result") or {}
    if is_partial_translation(result):
        return False
    if is_legacy_translation_result(result):
        return False
    return True


def cached_frames_exist(cached: dict) -> bool:
    """A full-cache hit is only valid while every frame file still exists (R7)."""
    frames = (cached.get("result") or {}).get("frames") or []
    if not frames:
        return False
    return all(Path(frame.get("path") or "").exists() for frame in frames)


def apply_translated_subtitles(frames: List[dict], translated_texts) -> None:
    """Attach translations by the frame's original timestamp index (R5)."""
    for frame in frames:
        index = frame.get("index")
        if (
            translated_texts is not None
            and isinstance(index, int)
            and 1 <= index <= len(translated_texts)
        ):
            frame["subtitle_translated"] = translated_texts[index - 1]
        else:
            frame.pop("subtitle_translated", None)


def translation_info_from_outcome(outcome, provider: str) -> dict:
    """把 TranslationOutcome 轉成寫進結果 JSON 的 `translation` 欄位。"""
    if not outcome.is_partial:
        return {"provider": provider, "status": "complete"}
    return {
        "provider": provider,
        "status": "partial",
        "untranslated_count": outcome.untranslated_count,
        "untranslated_indices": outcome.untranslated_indices,
        # 只計算真的發出請求的批次；永久性錯誤後補記的「跳過」範圍不算。
        "failed_batches": sum(1 for failure in outcome.failures if failure.attempts > 0),
        "aborted": outcome.aborted,
        "error": outcome.failures[0].error if outcome.failures else None,
    }


def write_translated_srt(path: str, segments, texts) -> None:
    with open(path, "w", encoding="utf-8") as f:
        for i, (seg, text) in enumerate(zip(segments, texts)):
            f.write(f"{i + 1}\n")
            f.write(
                f"{subtitle_processor._format_timestamp(seg.start_time)} --> "
                f"{subtitle_processor._format_timestamp(seg.end_time)}\n"
            )
            f.write(f"{text}\n\n")


def translate_subtitle_texts(
    texts: List[str],
    source_lang: str,
    request: ProcessVideoRequest,
    job_id: str,
    progress_start: int = 68,
    progress_span: int = 4,
):
    """Translate texts and return (texts, effective_provider, translation_info)."""

    def translation_progress(percent):
        log_job_progress(
            job_id,
            step="translate",
            progress=progress_start + int(percent * progress_span / 100),
            message=f"翻譯字幕中... {int(percent)}%",
        )

    if request.generate_outline and request.ai_provider:
        try:
            log_job_progress(
                job_id,
                step="translate",
                progress=progress_start + 1,
                message=f"使用 {request.ai_provider.value} 翻譯字幕...",
            )
            outcome = ai_translator.translate_batch(
                texts,
                source_lang=source_lang,
                target_lang=request.translate_to,
                provider=request.ai_provider,
                model=request.ai_model,
                api_key=request.api_key,
                reasoning_effort=request.reasoning_effort.value if request.reasoning_effort else None,
            )
            if outcome.is_partial:
                log_job_progress(
                    job_id,
                    step="translate",
                    progress=progress_start + progress_span,
                    message=(
                        f"AI 翻譯有 {outcome.untranslated_count} 段失敗，保留原文"
                        "（未寫入翻譯快取，下次會重試）"
                    ),
                )
            return (
                outcome.texts,
                request.ai_provider.value,
                translation_info_from_outcome(outcome, request.ai_provider.value),
            )
        except Exception as e:
            print(f"AI translation failed, falling back to Google Translate: {str(e)}")
            log_job_progress(
                job_id,
                step="translate",
                progress=progress_start + 1,
                message=f"AI 翻譯失敗（{e}），改用 Google 翻譯...",
            )

    outcome = translator.batch_translate(
        texts,
        source_lang=source_lang,
        target_lang=request.translate_to,
        progress_callback=translation_progress,
    )
    if outcome.is_partial:
        log_job_progress(
            job_id,
            step="translate",
            progress=progress_start + progress_span,
            message=(
                f"Google 翻譯有 {outcome.untranslated_count} 段失敗，保留原文"
                "（未寫入翻譯快取，下次會重試）"
            ),
        )
    return outcome.texts, "google", translation_info_from_outcome(outcome, "google")


def reprocess_translation_and_outline(
    job_id: str,
    request: ProcessVideoRequest,
    cached: dict,
    video_info: dict,
    signature: dict,
    start_time: float,
) -> bool:
    """Reuse cached video/subtitles/frames and rerun translation/outline only."""
    cached_result = cached.get("result") or {}
    frames = cached_result.get("frames") or []
    subtitles = cached_result.get("subtitles") or {}
    if not frames or not subtitles:
        return False
    if not all(Path(frame.get("path", "")).exists() for frame in frames):
        return False

    source_lang, source_path = next(iter(subtitles.items()))
    if not Path(source_path).exists():
        return False
    source_variant = subtitle_source_variant(source_path)

    video_id = cached.get("video_id") or cached_result.get("video_id")
    if not video_id:
        return False
    title = cached_result.get("title") or video_info.get("title", "")
    segments = subtitle_processor.parse_srt(source_path)
    original_texts = [frame.get("subtitle", "") for frame in frames]
    if len(segments) != len(original_texts):
        print(
            f"[Cache] Cannot partial-reprocess: segments={len(segments)} "
            f"frames={len(original_texts)}"
        )
        return False

    log_job_progress(
        job_id,
        step="translate",
        progress=70,
        message="快取參數不同：重用影片與截圖，重新處理翻譯/大綱...",
    )
    if request.force_retranslate:
        log_job_progress(
            job_id,
            step="translate",
            progress=70,
            message="強制重新翻譯：忽略翻譯快取...",
        )

    translated_texts = None
    translated_path = None
    translation_info = None
    if request.translate_to:
        translated_path = str(
            SUBTITLE_DIR / f"{video_id}.{request.translate_to}.translated.srt"
        )
        cached_translation = load_cached_translation(
            video_id,
            request,
            source_lang,
            len(original_texts),
            force=request.force_retranslate,
            source_variant=source_variant,
        )
        if cached_translation is not None:
            translated_texts = cached_translation
            translation_info = cached_translation_info(
                video_id, request.translate_to
            )
            log_job_progress(
                job_id,
                step="translate",
                progress=72,
                message="已載入快取翻譯，略過重新翻譯",
            )
        else:
            translated_texts, provider_used, translation_info = translate_subtitle_texts(
                original_texts,
                source_lang,
                request,
                job_id,
                progress_start=70,
                progress_span=10,
            )
            write_translated_srt(translated_path, segments, translated_texts)
            if translation_info["status"] == "partial":
                invalidate_translation_meta(video_id, request.translate_to)
            else:
                write_translation_meta(
                    video_id, request, source_lang, provider_used, source_variant
                )
            log_job_progress(
                job_id,
                step="translate",
                progress=82,
                message=(
                    f"字幕翻譯部分失敗：{translation_info['untranslated_count']} 段保留原文"
                    if translation_info["status"] == "partial"
                    else "字幕翻譯完成"
                ),
            )
    else:
        log_job_progress(
            job_id,
            step="translate",
            progress=72,
            message="未啟用字幕翻譯，略過此步驟",
        )

    ai_outline = None
    ai_provider_used = None
    if request.generate_outline and request.ai_provider:
        log_job_progress(
            job_id,
            step="ai_outline",
            progress=92,
            message=f"使用 {request.ai_provider.value} 產生大綱...",
        )
        try:
            outline_result = ai_outline_service.generate_outline(
                video_title=title,
                video_description=video_info.get("description", ""),
                subtitles=[seg.text for seg in segments],
                provider=request.ai_provider.value,
                model=request.ai_model,
                api_key=request.api_key,
                reasoning_effort=request.reasoning_effort.value if request.reasoning_effort else None,
            )
            ai_outline = outline_result.get("outline")
            ai_provider_used = outline_result.get("provider")
            log_job_progress(
                job_id,
                step="ai_outline",
                progress=95,
                message="AI 大綱產生完成",
            )
        except Exception as e:
            print(f"AI outline generation failed: {str(e)}")
            log_job_progress(
                job_id,
                step="ai_outline",
                progress=95,
                message="AI 大綱產生失敗，略過",
            )
    else:
        log_job_progress(
            job_id,
            step="ai_outline",
            progress=92,
            message="未啟用 AI 大綱，略過此步驟",
        )

    apply_translated_subtitles(frames, translated_texts)

    cached_result["frames"] = frames
    cached_result["total_frames"] = len(frames)
    cached_result["ai_outline"] = ai_outline
    cached_result["ai_provider"] = ai_provider_used
    cached_result["translated_subtitle"] = translated_path
    cached_result["translation"] = translation_info
    cached_result["processing_time"] = time.time() - start_time
    cache_info = {
        "mode": "partial",
        "signature": signature,
        "note": "reused video/subtitles/frames; reran translation/outline",
    }
    cached_result["cache"] = cache_info
    jobs[job_id]["result"] = cached_result
    save_result_to_file(
        job_id,
        video_id,
        cached_result,
        quality=request.quality.value,
        signature=signature,
        cache_info=cache_info,
    )
    log_job_progress(
        job_id,
        step="finalize",
        progress=98,
        message="整理處理結果...",
    )
    log_job_progress(
        job_id,
        step="complete",
        status=JobStatus.COMPLETED,
        progress=100,
        message="已更新翻譯/大綱（重用影片與截圖）",
    )
    return True


def save_result_to_file(
    job_id: str,
    video_id: str,
    result_data: dict,
    quality: str = "720",
    signature: dict = None,
    cache_info: dict = None,
):
    """Save processing result to a JSON file for persistence"""
    try:
        result_file = RESULTS_DIR / f"{video_id}_{quality}.json"
        result_with_metadata = {
            "job_id": job_id,
            "video_id": video_id,
            "quality": quality,
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "signature": signature or {},
            "cache": cache_info or {},
            "result": result_data,
        }
        with open(result_file, 'w', encoding='utf-8') as f:
            json.dump(result_with_metadata, f, ensure_ascii=False, indent=2)
        print(f"Result saved to {result_file}")
    except Exception as e:
        print(f"Failed to save result to file: {e}")


def load_all_results() -> List[dict]:
    """Load all saved results from files"""
    results = []
    try:
        for result_file in RESULTS_DIR.glob("*.json"):
            try:
                with open(result_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    results.append(data)
            except Exception as e:
                print(f"Failed to load {result_file}: {e}")
        # Sort by timestamp, newest first
        results.sort(key=lambda x: x.get('timestamp', ''), reverse=True)
    except Exception as e:
        print(f"Failed to load results: {e}")
    return results


def log_job_progress(job_id: str, *, step: str, status: JobStatus = None, progress: int = None, message: str = None):
    """Record progress updates for background jobs and keep a short history."""
    job = jobs[job_id]
    if status is not None:
        job["status"] = status
    if progress is not None:
        job["progress"] = int(progress)
    if message is not None:
        job["message"] = message
    job["current_step"] = step

    event = {
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "status": job.get("status"),
        "step": step,
        "message": job.get("message"),
        "progress": job.get("progress", 0),
    }

    history = job.setdefault("history", [])
    history.append(event)
    if len(history) > HISTORY_MAX_ENTRIES:
        del history[:-HISTORY_MAX_ENTRIES]


@app.get("/")
async def root():
    """API root endpoint"""
    return {
        "message": "YouTube 影片懶人觀看術 API",
        "version": "1.0.0",
        "endpoints": {
            "video_info": "/api/video/info",
            "process_video": "/api/video/process",
            "job_status": "/api/jobs/{job_id}",
            "translate": "/api/translate"
        }
    }


@app.post("/api/video/info", response_model=VideoInfoResponse)
async def get_video_info(request: VideoInfoRequest):
    """
    Get YouTube video information without downloading
    """
    try:
        info = youtube_service.get_video_info(request.url)
        return VideoInfoResponse(**info)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/video/process")
async def process_video(request: ProcessVideoRequest, background_tasks: BackgroundTasks):
    """
    Process YouTube video and extract frames with subtitles
    This creates a background job and returns job_id
    """
    job_id = str(uuid.uuid4())

    # Create job entry
    jobs[job_id] = {
        "job_id": job_id,
        "status": JobStatus.PENDING,
        "progress": 0,
        "message": "工作已建立",
        "result": None,
        "error": None,
        "history": [],
        "current_step": None
    }

    register_active_job(extract_youtube_video_id(request.url), job_id)

    log_job_progress(
        job_id,
        step="queued",
        status=JobStatus.PENDING,
        progress=0,
        message="工作已加入佇列，準備開始處理..."
    )

    # Add background task
    background_tasks.add_task(process_video_task, job_id, request)

    return {
        "job_id": job_id,
        "status": "pending",
        "message": "Video processing started"
    }


def process_video_task(job_id: str, request: ProcessVideoRequest):
    """
    Background task to process video
    Note: This is a sync function because all the processing is synchronous
    """
    video_id = None
    video_lock = None
    early_video_id = extract_youtube_video_id(request.url)
    try:
        log_job_progress(
            job_id,
            step="prepare",
            status=JobStatus.PROCESSING,
            progress=5,
            message="開始處理任務..."
        )

        start_time = time.time()

        log_job_progress(
            job_id,
            step="metadata",
            progress=10,
            message="擷取影片資訊..."
        )
        video_info = youtube_service.get_video_info(request.url)
        video_id = video_info['id']
        register_active_job(video_id, job_id)
        # Metadata is read-only, so it is fetched before locking. The lock key
        # is the canonical video ID: two URL forms of one video still serialize.
        lock = get_video_processing_lock(video_id)
        lock.acquire()
        video_lock = lock
        title = video_info['title']
        log_job_progress(
            job_id,
            step="metadata",
            progress=12,
            message="影片資訊擷取完成"
        )

        # Layered cache: full hit, or reuse video/subtitles/frames and rerun translation/outline.
        quality = request.quality.value
        signature = build_request_signature(request)
        result_file = RESULTS_DIR / f"{video_id}_{quality}.json"
        cached = None
        if result_file.exists():
            try:
                with open(result_file, 'r', encoding='utf-8') as f:
                    cached = json.load(f)
            except Exception as e:
                print(f"[Cache] Failed to load cached result for {video_id}, proceeding with full processing: {e}")

        if cached:
            cached_sig = cached.get("signature") or {}
            cached_result_for_check = cached.get("result") or {}
            if is_partial_translation(cached_result_for_check):
                print(
                    f"[Cache] Previous result for {video_id} has untranslated segments; "
                    "skipping full cache hit so translation can be retried"
                )
            elif is_legacy_translation_result(cached_result_for_check):
                print(
                    f"[Cache] Previous result for {video_id} predates translation status "
                    "tracking; skipping full cache hit so translation can be verified"
                )
            full_cache_hit = should_serve_full_cache(cached, request, signature)
            if full_cache_hit and not cached_frames_exist(cached):
                print(
                    f"[Cache] Cached frames for {video_id} are missing; "
                    "falling back to reprocessing"
                )
                full_cache_hit = False
            if full_cache_hit:
                cached_result = cached.get("result") or {}
                cached_result["cache"] = {
                    "mode": "cache",
                    "signature": cached_sig,
                    "cached_at": cached.get("timestamp"),
                }
                jobs[job_id]["result"] = cached_result
                log_job_progress(
                    job_id,
                    step="complete",
                    status=JobStatus.COMPLETED,
                    progress=100,
                    message="已載入完整快取結果，略過重新處理"
                )
                return

            if base_signature_matches(cached_sig, signature):
                log_job_progress(
                    job_id,
                    step="translate",
                    progress=65,
                    message="快取基礎相同：重用影片/字幕/截圖，準備重跑翻譯或大綱...",
                )
                if reprocess_translation_and_outline(
                    job_id, request, cached, video_info, signature, start_time
                ):
                    return
                print("[Cache] Partial reprocess not possible; falling back to full processing")
            else:
                print("[Cache] Base signature differs; running full processing")

        log_job_progress(
            job_id,
            step="download_video",
            progress=20,
            message="下載影片中..."
        )

        # Download with progress callback
        def video_download_progress(percent):
            # Map download progress (0-100%) to job progress (20-35%)
            job_progress = 20 + int(percent * 0.15)
            log_job_progress(
                job_id,
                step="download_video",
                progress=job_progress,
                message=f"下載影片中... {int(percent)}%"
            )

        video_data = youtube_service.download_video(
            request.url,
            request.quality.value,
            progress_callback=video_download_progress
        )
        video_path = video_data['video_path']
        log_job_progress(
            job_id,
            step="download_video",
            progress=35,
            message="影片下載完成"
        )
        subtitle_auto_flags = {}
        primary_subtitle_is_auto = False

        log_job_progress(
            job_id,
            step="fetch_subtitles",
            progress=38,
            message="取得字幕中..."
        )
        if request.use_ai_transcription:
            provider = request.whisper_provider.value if request.whisper_provider else "openai"
            try:
                reusable_transcript = find_reusable_whisper_transcript(video_id, provider)
                if reusable_transcript is not None:
                    primary_lang, transcript_path = reusable_transcript
                    subtitle_path = audio_transcription_service.ensure_traditional_transcript(
                        video_id, primary_lang, str(transcript_path)
                    )
                    transcript_path = Path(subtitle_path)
                    subtitles = {primary_lang: subtitle_path}
                    log_job_progress(
                        job_id,
                        step="ai_transcription",
                        progress=45,
                        message=(
                            f"沿用既有 Whisper 字幕 ({primary_lang}／"
                            f"{transcript_path.name})，略過重新轉錄"
                        )
                    )
                else:
                    log_job_progress(
                        job_id,
                        step="ai_transcription",
                        progress=40,
                        message=f"使用 Whisper ({provider}) 產生字幕..."
                    )
                    transcription_result = audio_transcription_service.transcribe_video(
                        video_path=video_path,
                        video_id=video_id,
                        api_key=request.whisper_api_key,
                        language=None,  # Auto-detect
                        provider=provider
                    )

                    subtitle_path = transcription_result['subtitle_path']
                    primary_lang = transcription_result['language']
                    subtitles = {primary_lang: subtitle_path}

                    log_job_progress(
                        job_id,
                        step="ai_transcription",
                        progress=45,
                        message=f"Whisper 字幕產生完成 ({primary_lang})"
                    )
            except Exception as e:
                log_job_progress(
                    job_id,
                    step="ai_transcription",
                    progress=38,
                    message=f"Whisper 失敗 ({str(e)}), 改用 YouTube 字幕..."
                )

                subtitle_data = youtube_service.download_subtitles(
                    request.url,
                    request.subtitle_languages,
                    video_info=video_info
                )
                subtitles = subtitle_data['subtitles']
                subtitle_auto_flags = subtitle_data.get('is_auto_generated', {})

                if not subtitles:
                    raise Exception(f"AI transcription failed and no YouTube subtitles available: {str(e)}")

                primary_lang = list(subtitles.keys())[0]
                subtitle_path = subtitles[primary_lang]
                primary_subtitle_is_auto = subtitle_auto_flags.get(primary_lang, False)

                log_job_progress(
                    job_id,
                    step="fetch_subtitles",
                    progress=47,
                    message="已改用 YouTube 字幕"
                )
        else:
            log_job_progress(
                job_id,
                step="fetch_subtitles",
                progress=40,
                message="下載 YouTube 字幕中..."
            )
            subtitle_data = youtube_service.download_subtitles(
                request.url,
                request.subtitle_languages,
                video_info=video_info
            )
            subtitles = subtitle_data['subtitles']
            subtitle_auto_flags = subtitle_data.get('is_auto_generated', {})

            if not subtitles:
                raise Exception("No subtitles available for this video. Try enabling 'AI字幕生成' option.")

            primary_lang = list(subtitles.keys())[0]
            subtitle_path = subtitles[primary_lang]
            primary_subtitle_is_auto = subtitle_auto_flags.get(primary_lang, False)

            log_job_progress(
                job_id,
                step="fetch_subtitles",
                progress=47,
                message="字幕下載完成"
            )
        log_job_progress(
            job_id,
            step="subtitle_selection",
            progress=50,
            message=f"使用 {primary_lang} 字幕"
        )
        if primary_subtitle_is_auto:
            log_job_progress(
                job_id,
                step="subtitle_optimize",
                progress=52,
                message="優化自動字幕..."
            )
            try:
                # Pass language code to optimizer for language-specific handling
                optimized_path = subtitle_optimizer.optimize_srt_file(subtitle_path, language=primary_lang)
                stats = subtitle_optimizer.get_optimization_stats(subtitle_path)

                if stats['reduction_percentage'] > 30:
                    subtitle_path = optimized_path
                    # Update the subtitles dictionary with optimized path
                    subtitles[primary_lang] = optimized_path
                    log_job_progress(
                        job_id,
                        step="subtitle_optimize",
                        progress=55,
                        message=f"字幕優化完成，段落減少 {stats['reduction_percentage']:.1f}%"
                    )
                else:
                    log_job_progress(
                        job_id,
                        step="subtitle_optimize",
                        progress=53,
                        message="字幕優化變化不大，保留原始字幕"
                    )
            except Exception as e:
                print(f"Subtitle optimization failed: {str(e)}")
                log_job_progress(
                    job_id,
                    step="subtitle_optimize",
                    progress=52,
                    message="字幕優化失敗，改用原始字幕"
                )
        else:
            log_job_progress(
                job_id,
                step="subtitle_optimize",
                progress=50,
                message="偵測為手動字幕，略過優化"
            )

        log_job_progress(
            job_id,
            step="subtitle_parse",
            progress=58,
            message="解析字幕片段..."
        )
        segments = subtitle_processor.parse_srt(subtitle_path)
        log_job_progress(
            job_id,
            step="subtitle_parse",
            progress=62,
            message=f"字幕解析完成，共 {len(segments)} 段"
        )

        keyframe_timestamps = subtitle_processor.get_keyframe_timestamps(
            segments,
            offset=request.screenshot_offset,
            position=request.screenshot_position.value
        )
        log_job_progress(
            job_id,
            step="keyframe_selection",
            progress=65,
            message=f"產生 {len(keyframe_timestamps)} 個截圖時間點"
        )

        original_subtitle_texts = [
            subtitle_processor.get_subtitle_at_time(segments, ts)
            for ts in keyframe_timestamps
        ]

        translated_subtitle_texts = None
        translated_subtitle_path = None
        translation_info = None
        if request.translate_to:
            translated_subtitle_path = str(
                SUBTITLE_DIR / f"{video_id}.{request.translate_to}.translated.srt"
            )
            cached_translation = load_cached_translation(
                video_id,
                request,
                primary_lang,
                len(original_subtitle_texts),
                force=request.force_retranslate,
                source_variant=subtitle_source_variant(subtitle_path),
            )
            if cached_translation is not None:
                translated_subtitle_texts = cached_translation
                log_job_progress(
                    job_id,
                    step="translate",
                    progress=72,
                    message="已載入快取翻譯，略過重新翻譯"
                )
            else:
                log_job_progress(
                    job_id,
                    step="translate",
                    progress=68,
                    message=f"翻譯字幕成 {request.translate_to}..."
                )
                translated_subtitle_texts, provider_used, translation_info = translate_subtitle_texts(
                    original_subtitle_texts,
                    primary_lang,
                    request,
                    job_id,
                    progress_start=68,
                    progress_span=4,
                )
                write_translated_srt(
                    translated_subtitle_path, segments, translated_subtitle_texts
                )
                if translation_info["status"] == "partial":
                    invalidate_translation_meta(video_id, request.translate_to)
                else:
                    write_translation_meta(
                        video_id,
                        request,
                        primary_lang,
                        provider_used,
                        subtitle_source_variant(subtitle_path),
                    )
                log_job_progress(
                    job_id,
                    step="translate",
                    progress=72,
                    message=(
                        f"字幕翻譯部分失敗：{translation_info['untranslated_count']} 段保留原文"
                        if translation_info["status"] == "partial"
                        else "字幕翻譯完成"
                    )
                )
        else:
            log_job_progress(
                job_id,
                step="translate",
                progress=72,
                message="未啟用字幕翻譯，略過此步驟"
            )

        log_job_progress(
            job_id,
            step="frame_capture",
            progress=75,
            message="擷取影格中..."
        )

        # Frame extraction with progress callback
        def frame_extraction_progress(percent):
            # Map extraction progress (0-100%) to job progress (75-85%)
            job_progress = 75 + int(percent * 0.10)
            log_job_progress(
                job_id,
                step="frame_capture",
                progress=job_progress,
                message=f"擷取影格中... {int(percent)}%"
            )
        frames_data = frame_extractor.extract_frames_with_subtitles(
            video_path=video_path,
            timestamps=keyframe_timestamps,
            subtitles=original_subtitle_texts,
            video_id=video_id,
            quality=2,
            resolution=request.quality.value,
            progress_callback=frame_extraction_progress
        )
        log_job_progress(
            job_id,
            step="frame_capture",
            progress=85,
            message=f"影格擷取完成，共 {len(frames_data)} 張"
        )
        log_job_progress(
            job_id,
            step="frame_optimize",
            progress=86,
            message="壓縮影格與整理字幕..."
        )
        total_frames = len(frames_data)
        frame_width, frame_quality = frame_compression_settings(request.quality.value)
        for i, frame in enumerate(frames_data):
            frame_extractor.compress_frame(
                frame['path'], quality=frame_quality, max_width=frame_width
            )
            # Report progress every 5 frames or on last frame for more granular updates
            if (i + 1) % 5 == 0 or (i + 1) == total_frames:
                percent = ((i + 1) / total_frames) * 100
                job_progress = 86 + int(percent * 0.04)  # 86-90%
                log_job_progress(
                    job_id,
                    step="frame_optimize",
                    progress=job_progress,
                    message=f"壓縮影格... {i+1}/{total_frames}"
                )
        apply_translated_subtitles(frames_data, translated_subtitle_texts)
        log_job_progress(
            job_id,
            step="frame_optimize",
            progress=90,
            message="影格最佳化完成"
        )
        ai_outline = None
        ai_provider_used = None
        if request.generate_outline and request.ai_provider:
            log_job_progress(
                job_id,
                step="ai_outline",
                progress=92,
                message=f"使用 {request.ai_provider.value} 產生大綱..."
            )
            try:
                subtitle_texts = [seg.text for seg in segments]

                outline_result = ai_outline_service.generate_outline(
                    video_title=title,
                    video_description=video_info.get('description', ''),
                    subtitles=subtitle_texts,
                    provider=request.ai_provider.value,
                    model=request.ai_model,
                    api_key=request.api_key,
                    reasoning_effort=request.reasoning_effort.value if request.reasoning_effort else None
                )
                ai_outline = outline_result.get('outline')
                ai_provider_used = outline_result.get('provider')
                log_job_progress(
                    job_id,
                    step="ai_outline",
                    progress=95,
                    message="AI 大綱產生完成"
                )
            except Exception as e:
                print(f"AI outline generation failed: {str(e)}")
                log_job_progress(
                    job_id,
                    step="ai_outline",
                    progress=95,
                    message="AI 大綱產生失敗，略過"
                )
        else:
            log_job_progress(
                job_id,
                step="ai_outline",
                progress=92,
                message="未啟用 AI 大綱，略過此步驟"
            )
        processing_time = time.time() - start_time
        log_job_progress(
            job_id,
            step="finalize",
            progress=98,
            message="整理處理結果..."
        )
        cache_info = {
            "mode": "fresh",
            "signature": signature,
            "note": "full processing",
        }
        result = ProcessVideoResponse(
            video_id=video_id,
            title=title,
            total_frames=len(frames_data),
            frames=[Frame(**frame) for frame in frames_data],
            subtitles=subtitles,
            processing_time=processing_time,
            ai_outline=ai_outline,
            ai_provider=ai_provider_used,
            translated_subtitle=translated_subtitle_path,
            translation=translation_info,
            cache=cache_info,
        )

        result_dict = result.dict()
        jobs[job_id]["result"] = result_dict

        # Save result to file for persistence
        save_result_to_file(
            job_id,
            video_id,
            result_dict,
            quality=request.quality.value,
            signature=signature,
            cache_info=cache_info,
        )

        log_job_progress(
            job_id,
            step="complete",
            status=JobStatus.COMPLETED,
            progress=100,
            message="處理完成"
        )

    except Exception as e:
        print(f"[ERROR] Background task failed for job_id {job_id}: {str(e)}")
        import traceback
        traceback.print_exc()
        jobs[job_id]["error"] = str(e)
        log_job_progress(
            job_id,
            step="failed",
            status=JobStatus.FAILED,
            message=f"處理失敗: {str(e)}"
        )
    finally:
        unregister_active_job(video_id, job_id)
        unregister_active_job(early_video_id, job_id)
        if video_lock is not None:
            video_lock.release()



@app.get("/api/jobs/{job_id}", response_model=JobStatusResponse)
async def get_job_status(job_id: str):
    """
    Get status of a processing job
    """
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")

    return JobStatusResponse(**jobs[job_id])


@app.get("/api/videos/history")
async def get_video_history():
    """
    Get all processed video history from saved results
    """
    try:
        results = load_all_results()
        # Return in format compatible with frontend history
        history = []
        for item in results:
            result_data = item.get('result', {})
            history.append({
                "jobId": item.get('job_id'),
                "videoId": item.get('video_id'),
                "title": result_data.get('title', '未命名影片'),
                "totalFrames": result_data.get('total_frames', 0),
                "timestamp": item.get('timestamp'),
                "result": result_data
            })
        return {"history": history, "count": len(history)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load history: {str(e)}")


@app.post("/api/translate", response_model=TranslateResponse)
async def translate_text(request: TranslateRequest):
    """
    Translate text to target language
    """
    try:
        translated = translator.translate_text(
            request.text,
            request.source_lang,
            request.target_lang
        )

        return TranslateResponse(
            original_text=request.text,
            translated_text=translated,
            source_lang=request.source_lang,
            target_lang=request.target_lang
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/ollama/models")
async def get_ollama_models():
    """
    Get list of available Ollama models from local installation
    """
    try:
        models = ai_outline_service.get_ollama_models()
        return {"models": models}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/languages")
async def get_supported_languages():
    """
    Get list of supported languages
    """
    return translator.get_supported_languages()


@app.get("/api/ai-providers")
async def get_ai_providers():
    """
    Get list of available AI providers for outline generation
    """
    available_providers = ai_outline_service.get_available_providers()
    return {
        "providers": available_providers,
        "configured": len(available_providers) > 0
    }


@app.get("/api/video/{video_id}/download-frames")
async def download_all_frames(video_id: str, quality: str = None):
    """
    Download frames for a video as a ZIP file.

    New layout: storage/frames/{video_id}/{quality}/frame_*.jpg
    Optional quality limits the ZIP to one quality; otherwise all qualities
    are packed with their relative paths.
    """
    try:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", video_id or ""):
            raise HTTPException(status_code=400, detail="Invalid video_id")
        if quality and quality not in ("360", "480", "720", "1080"):
            raise HTTPException(status_code=400, detail="Invalid quality")

        frames_root = Path("../storage/frames")
        video_dir = frames_root / video_id
        frame_files = []
        zip_root = None

        # New nested layout
        if video_dir.exists() and video_dir.is_dir():
            base = video_dir / quality if quality else video_dir
            if base.exists() and base.is_dir():
                frame_files = sorted(
                    list(base.rglob("*.jpg")) + list(base.rglob("*.png"))
                )
                zip_root = base

        # Legacy flat layout fallback
        if not frame_files and frames_root.exists():
            if quality:
                frame_files = sorted(
                    list(frames_root.glob(f"{video_id}_{quality}_frame_*.jpg"))
                    + list(frames_root.glob(f"{video_id}_{quality}_frame_*.png"))
                )
            if not frame_files:
                frame_files = sorted(
                    list(frames_root.glob(f"{video_id}_frame_*.jpg"))
                    + list(frames_root.glob(f"{video_id}_frame_*.png"))
                )
            if not frame_files and not quality:
                frame_files = sorted(
                    list(frames_root.glob(f"{video_id}_*.jpg"))
                    + list(frames_root.glob(f"{video_id}_*.png"))
                )
            if frame_files:
                zip_root = frames_root

        if not frame_files:
            raise HTTPException(status_code=404, detail=f"No frames found for video {video_id}")

        # 建立記憶體中的 ZIP 檔案
        zip_buffer = io.BytesIO()

        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            for frame_file in frame_files:
                arcname = (
                    frame_file.relative_to(zip_root).as_posix()
                    if zip_root else frame_file.name
                )
                zip_file.write(frame_file, arcname)

        # 將指標移到開頭
        zip_buffer.seek(0)

        filename = f"{video_id}_{quality}_frames.zip" if quality else f"{video_id}_frames.zip"
        return StreamingResponse(
            zip_buffer,
            media_type="application/zip",
            headers={
                "Content-Disposition": f"attachment; filename={filename}"
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create ZIP: {str(e)}")


@app.delete("/api/video/{video_id}")
async def delete_video(video_id: str):
    """
    Delete video and all associated files (frames, subtitles, results)
    """
    if is_video_processing(video_id):
        raise HTTPException(status_code=409, detail="影片仍在處理中，請稍後再刪除")
    try:
        deleted_items = {
            "frames": 0,
            "video": False,
            "subtitles": 0,
            "results": False
        }

        # Delete frames
        deleted_items["frames"] = frame_extractor.cleanup_frames(video_id)

        # Delete video file(s) — yt-dlp may produce .mp4, .webm or .mkv
        for video_file in Path("../storage/videos").glob(f"{video_id}.*"):
            if video_file.suffix.lower() in ('.mp4', '.webm', '.mkv'):
                video_file.unlink()
                deleted_items["video"] = True

        # Delete subtitle files and translation metadata
        subtitles_dir = Path(f"../storage/subtitles")
        if subtitles_dir.exists():
            subtitle_files = list(subtitles_dir.glob(f"{video_id}*.srt"))
            subtitle_files += list(subtitles_dir.glob(f"{video_id}*.translated.meta.json"))
            subtitle_files += list(subtitles_dir.glob(f"{video_id}*.whisper.json"))
            for subtitle_file in subtitle_files:
                subtitle_file.unlink()
                deleted_items["subtitles"] += 1

        # Delete result JSON (all quality variants)
        result_files = list(RESULTS_DIR.glob(f"{video_id}_*.json")) + [RESULTS_DIR / f"{video_id}.json"]
        for result_path in result_files:
            if result_path.exists():
                result_path.unlink()
                deleted_items["results"] = True

        return {
            "message": "Video and associated files deleted successfully",
            "deleted": deleted_items
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy"}


if __name__ == "__main__":
    # Create storage directories
    Path("../storage/videos").mkdir(parents=True, exist_ok=True)
    Path("../storage/frames").mkdir(parents=True, exist_ok=True)
    Path("../storage/subtitles").mkdir(parents=True, exist_ok=True)
    Path("../storage/results").mkdir(parents=True, exist_ok=True)

    uvicorn.run(
        "app:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )
