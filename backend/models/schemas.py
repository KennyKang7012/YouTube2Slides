"""
Pydantic models for API request/response validation
"""
from pydantic import BaseModel, Field, field_validator
from typing import List, Optional, Dict
from enum import Enum
from urllib.parse import urlparse

YOUTUBE_HOSTS = ("youtube.com", "youtu.be")


def validate_youtube_url(url: str) -> str:
    """Reject non-YouTube URLs before they reach yt-dlp (SSRF guard)."""
    if not isinstance(url, str):
        raise ValueError("URL 必須是字串")
    candidate = url.strip()
    if not candidate:
        raise ValueError("URL 不可為空")
    parsed = urlparse(candidate)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("只接受 http 或 https 的 YouTube 網址")
    host = (parsed.hostname or "").lower().rstrip(".")
    if host not in YOUTUBE_HOSTS and not host.endswith(".youtube.com"):
        raise ValueError("只接受 YouTube 網址（youtube.com 或 youtu.be）")
    return candidate


class VideoQuality(str, Enum):
    """Video quality options"""
    Q360 = "360"
    Q480 = "480"
    Q720 = "720"
    Q1080 = "1080"


class Language(str, Enum):
    """Supported languages"""
    ZH_TW = "zh-TW"
    ZH_CN = "zh-CN"
    EN = "en"
    JA = "ja"
    KO = "ko"
    ES = "es"
    FR = "fr"
    DE = "de"


class VideoInfoRequest(BaseModel):
    """Request model for getting video info"""
    url: str = Field(..., description="YouTube video URL")

    @field_validator("url")
    @classmethod
    def _validate_youtube_url(cls, value: str) -> str:
        return validate_youtube_url(value)


class VideoInfoResponse(BaseModel):
    """Response model for video information"""
    id: str
    title: str
    duration: float
    channel: str
    thumbnail: str
    description: Optional[str] = None
    available_subtitles: List[str] = []
    automatic_captions: List[str] = []


class AIProvider(str, Enum):
    """AI providers for outline generation"""
    OPENAI = "openai"
    CLAUDE = "claude"
    GEMINI = "gemini"
    OLLAMA = "ollama"


class WhisperProvider(str, Enum):
    """Whisper transcription providers"""
    OPENAI = "openai"
    GROQ = "groq"


class ReasoningEffort(str, Enum):
    """OpenAI Responses API reasoning effort for gpt-6-sol."""
    NONE = "none"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    XHIGH = "xhigh"
    MAX = "max"


class ScreenshotPosition(str, Enum):
    """Screenshot position within subtitle segment"""
    START = "start"
    MIDDLE = "middle"
    END = "end"


class ProcessVideoRequest(BaseModel):
    """Request model for processing video"""
    url: str = Field(..., description="YouTube video URL")
    quality: VideoQuality = Field(default=VideoQuality.Q720, description="Video quality")
    subtitle_languages: Optional[List[str]] = Field(default=None, description="Subtitle languages to download (auto-detect if None)")
    translate_to: Optional[str] = Field(default=None, description="Translate subtitles to this language")
    screenshot_position: ScreenshotPosition = Field(default=ScreenshotPosition.MIDDLE, description="Screenshot position in subtitle segment")
    screenshot_offset: float = Field(default=0.0, description="Screenshot time offset in seconds")
    generate_outline: bool = Field(default=False, description="Generate AI outline")
    ai_provider: Optional[AIProvider] = Field(default=None, description="AI provider for outline generation")
    ai_model: Optional[str] = Field(default=None, description="AI model to use")
    api_key: Optional[str] = Field(default=None, description="API key for AI provider")
    reasoning_effort: Optional[ReasoningEffort] = Field(
        default=None,
        description="OpenAI gpt-6-sol reasoning effort: none/low/medium/high/xhigh/max",
    )
    use_ai_transcription: bool = Field(default=False, description="Use Whisper for audio transcription")
    whisper_provider: Optional[WhisperProvider] = Field(default=WhisperProvider.OPENAI, description="Whisper provider")
    whisper_api_key: Optional[str] = Field(default=None, description="API key for Whisper provider")
    force_retranslate: bool = Field(default=False, description="Ignore result/translation caches and rerun translation/outline")

    @field_validator("url")
    @classmethod
    def _validate_youtube_url(cls, value: str) -> str:
        return validate_youtube_url(value)


class SubtitleSegment(BaseModel):
    """Subtitle segment model"""
    index: int
    start_time: float
    end_time: float
    text: str


class Frame(BaseModel):
    """Frame information model"""
    index: int
    timestamp: float
    path: str
    filename: str
    subtitle: Optional[str] = None
    subtitle_translated: Optional[str] = None
    size_bytes: int


class ProcessVideoResponse(BaseModel):
    """Response model for video processing"""
    video_id: str
    title: str
    total_frames: int
    frames: List[Frame]
    subtitles: Dict[str, str]
    processing_time: float
    ai_outline: Optional[str] = None
    translated_subtitle: Optional[str] = None
    ai_provider: Optional[str] = None
    translation: Optional[Dict] = None
    cache: Optional[Dict] = None


class TranslateRequest(BaseModel):
    """Request model for translation"""
    text: str
    source_lang: str = "auto"
    target_lang: str = "en"


class TranslateResponse(BaseModel):
    """Response model for translation"""
    original_text: str
    translated_text: str
    source_lang: str
    target_lang: str


class JobStatus(str, Enum):
    """Job processing status"""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class JobProgressEvent(BaseModel):
    """Timeline entry for background job progress."""
    timestamp: str
    status: JobStatus
    progress: int = Field(ge=0, le=100)
    step: Optional[str] = None
    message: Optional[str] = None


class JobStatusResponse(BaseModel):
    """Response model for job status"""
    job_id: str
    status: JobStatus
    progress: int = Field(default=0, ge=0, le=100)
    message: Optional[str] = None
    current_step: Optional[str] = None
    history: List[JobProgressEvent] = Field(default_factory=list)
    result: Optional[ProcessVideoResponse] = None
    error: Optional[str] = None

