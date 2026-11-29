"""語言代碼正規化與 Google 來源代碼映射的單元測試（離線）。

背景：Whisper 回傳的是語言名稱（實測 Groq 回 `Chinese`），舊流程直接拿它當
`source_lang`、檔名與翻譯快取鍵。deep_translator 不接受 `Chinese` 與 `zh`，
所以 AI 翻譯失敗時的 Google 退路對中文必定失敗。
"""
import pytest
from deep_translator import GoogleTranslator

from services.ai_translator import AITranslationService
from services.language_codes import normalize_language, to_google_source


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Chinese", "zh"),
        ("chinese", "zh"),
        (" CHINESE ", "zh"),
        ("zh", "zh"),
        ("zh-CN", "zh"),
        ("zh-TW", "zh"),
        ("zh-Hant", "zh"),
        ("Chinese (Simplified)", "zh"),
        ("English", "en"),
        ("english", "en"),
        ("japanese", "ja"),
        ("Korean", "ko"),
    ],
)
def test_normalize_known_languages(raw, expected):
    assert normalize_language(raw) == expected


@pytest.mark.parametrize("raw", [None, "", "   "])
def test_normalize_empty_falls_back_to_auto(raw):
    assert normalize_language(raw) == "auto"


def test_normalize_unknown_language_is_preserved():
    """未知語言保留原字串，避免檔名或 prompt 掉字。"""
    assert normalize_language("Klingon") == "Klingon"


def test_google_source_maps_chinese_to_supported_code():
    # deep_translator 只接受 'chinese (simplified)' / 'zh-CN' / 'zh-TW'
    assert to_google_source("Chinese") == "zh-CN"
    assert to_google_source("zh") == "zh-CN"
    assert to_google_source("zh-TW") == "zh-CN"


@pytest.mark.parametrize("raw, expected", [("English", "en"), ("japanese", "ja")])
def test_google_source_keeps_other_codes(raw, expected):
    assert to_google_source(raw) == expected


@pytest.mark.parametrize("raw", ["Chinese", "chinese", "zh", "zh-TW", "English", "Japanese"])
def test_mapped_source_is_accepted_by_google_translator(raw):
    """回歸測試：映射後的來源代碼必須能通過 deep_translator 的驗證。"""
    GoogleTranslator(source=to_google_source(raw), target="zh-TW")


def test_translation_prompt_uses_language_name_for_zh():
    prompt = AITranslationService()._get_translation_prompt("zh", "zh-TW", ["a"])
    assert "from Chinese to Traditional Chinese" in prompt


def test_transcribe_video_normalizes_language_before_saving(monkeypatch):
    """Whisper 回 `Chinese` 時，檔名與回傳值都要是 `zh`。"""
    from services.audio_transcription import AudioTranscriptionService

    service = AudioTranscriptionService()
    monkeypatch.setattr(service, "extract_audio_from_video", lambda *a, **k: "dummy.mp3")
    monkeypatch.setattr(
        service,
        "transcribe_audio",
        lambda *a, **k: {"language": "Chinese", "duration": 1.0, "segments": []},
    )

    captured = {}

    def fake_save(transcription, video_id, language):
        captured["language"] = language
        return "out.srt"

    monkeypatch.setattr(service, "save_transcription_as_srt", fake_save)

    result = service.transcribe_video("video.mp4", "vid00000000", provider="groq")

    assert captured["language"] == "zh"
    assert result["language"] == "zh"
    assert result["subtitle_path"] == "out.srt"
