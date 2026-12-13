"""L3：Whisper 中文輸出以 s2tw 繁化，保留原檔並逐段 gate。"""
import json

import app as app_module
from models.schemas import ProcessVideoRequest
from services.audio_transcription import AudioTranscriptionService
from services.chinese_conversion import (
    convert_srt_file,
    convert_text,
    is_chinese_language,
)


def _write_srt(path, entries):
    blocks = []
    for index, (start, end, text) in enumerate(entries, start=1):
        blocks.append(f"{index}\n{start} --> {end}\n{text}")
    path.write_text("\n\n".join(blocks) + "\n", encoding="utf-8")


def _service(tmp_path):
    service = AudioTranscriptionService()
    service.subtitle_dir = tmp_path
    service.audio_dir = tmp_path
    service.backup_dir = tmp_path
    service.glossary_dir = tmp_path
    return service


def test_is_chinese_language():
    assert is_chinese_language("zh")
    assert is_chinese_language("zh-TW")
    assert is_chinese_language("zh-Hant")
    assert not is_chinese_language("en")
    assert not is_chinese_language("ja")
    assert not is_chinese_language("")


def test_convert_text_only_touches_simplified_segments():
    assert convert_text("我们今天讨论AI助手的记忆") == "我們今天討論AI助手的記憶"
    # 已繁體且會被 s2tw 誤改（了→瞭）的段落應由 gate 跳過。
    assert convert_text("官方也寫明了") == "官方也寫明了"
    # 切詞誤改案例（和面板→和麵板）也應跳過。
    assert convert_text("側欄和面板") == "側欄和面板"
    assert convert_text("Herdr is a tool") == "Herdr is a tool"


def test_convert_srt_file_keeps_timings_and_raw_file(tmp_path):
    raw = tmp_path / "video.zh.whisper.srt"
    tw = tmp_path / "video.zh.tw.srt"
    _write_srt(
        raw,
        [
            ("00:00:00,000", "00:00:02,000", "我们今天讨论记忆"),
            ("00:00:02,000", "00:00:04,000", "官方也寫明了"),
        ],
    )
    before = raw.read_text(encoding="utf-8")

    changed = convert_srt_file(raw, tw)

    assert changed == 1
    assert raw.read_text(encoding="utf-8") == before
    converted = tw.read_text(encoding="utf-8")
    assert "00:00:00,000 --> 00:00:02,000" in converted
    assert "我們今天討論記憶" in converted
    assert "官方也寫明了" in converted


def test_ensure_traditional_transcript_for_chinese(tmp_path):
    service = _service(tmp_path)
    raw = tmp_path / "VidTW000001.zh.whisper.srt"
    _write_srt(raw, [("00:00:00,000", "00:00:01,000", "我们今天")])

    result = service.ensure_traditional_transcript(
        "VidTW000001", "zh", str(raw)
    )

    assert result == str(tmp_path / "VidTW000001.zh.tw.srt")
    assert "我們今天" in (tmp_path / "VidTW000001.zh.tw.srt").read_text(
        encoding="utf-8"
    )

    # 原檔被人工修改後，重新產生 .tw.srt 要跟著更新。
    _write_srt(raw, [("00:00:00,000", "00:00:01,000", "我们今天改过")])
    service.ensure_traditional_transcript("VidTW000001", "zh", str(raw))
    assert "我們今天改過" in (tmp_path / "VidTW000001.zh.tw.srt").read_text(
        encoding="utf-8"
    )


def test_ensure_traditional_transcript_skips_other_languages(tmp_path):
    service = _service(tmp_path)
    raw = tmp_path / "VidEN000001.en.whisper.srt"
    _write_srt(raw, [("00:00:00,000", "00:00:01,000", "hello")])

    assert service.ensure_traditional_transcript(
        "VidEN000001", "en", str(raw)
    ) == str(raw)
    assert not (tmp_path / "VidEN000001.en.tw.srt").exists()


def test_transcribe_video_returns_traditional_path(tmp_path, monkeypatch):
    service = _service(tmp_path)
    monkeypatch.setattr(
        service, "extract_audio_from_video", lambda *args, **kwargs: str(tmp_path / "a.mp3")
    )
    monkeypatch.setattr(
        service,
        "transcribe_audio",
        lambda *args, **kwargs: {
            "language": "Chinese",
            "duration": 1.0,
            "segments": [{"start": 0.0, "end": 1.0, "text": "我们今天"}],
        },
    )

    result = service.transcribe_video("video.mp4", "VidTW000002")

    assert result["language"] == "zh"
    assert result["subtitle_path"].endswith("VidTW000002.zh.tw.srt")
    assert (tmp_path / "VidTW000002.zh.whisper.srt").exists()
    assert (tmp_path / "VidTW000002.zh.tw.srt").exists()


def test_translation_signature_records_tw_source_variant(tmp_path, monkeypatch):
    request = ProcessVideoRequest(
        url="https://youtu.be/AAAAAAAAAAA",
        quality="360",
        translate_to="zh-TW",
    )
    plain = app_module.translation_signature(request, "zh")
    tw = app_module.translation_signature(request, "zh", source_variant="tw")
    assert "source_variant" not in plain
    assert tw["source_variant"] == "tw"


def test_cached_translation_misses_when_source_variant_differs(tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, "SUBTITLE_DIR", tmp_path)
    request = ProcessVideoRequest(
        url="https://youtu.be/AAAAAAAAAAA",
        quality="360",
        translate_to="zh-TW",
    )
    translated = tmp_path / "vid00000000.zh-TW.translated.srt"
    _write_srt(translated, [("00:00:00,000", "00:00:01,000", "譯文")])
    meta = app_module.translation_signature(request, "zh", source_variant="tw")
    (tmp_path / "vid00000000.zh-TW.translated.meta.json").write_text(
        json.dumps(meta, ensure_ascii=False), encoding="utf-8"
    )

    assert app_module.load_cached_translation(
        "vid00000000", request, "zh", 1
    ) is None
    assert app_module.load_cached_translation(
        "vid00000000", request, "zh", 1, source_variant="tw"
    ) == ["譯文"]


def test_old_translation_meta_without_source_variant_still_hits(tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, "SUBTITLE_DIR", tmp_path)
    request = ProcessVideoRequest(
        url="https://youtu.be/AAAAAAAAAAA",
        quality="360",
        translate_to="zh-TW",
    )
    translated = tmp_path / "vid00000001.zh-TW.translated.srt"
    _write_srt(translated, [("00:00:00,000", "00:00:01,000", "譯文")])
    old_meta = app_module.translation_signature(request, "zh")
    (tmp_path / "vid00000001.zh-TW.translated.meta.json").write_text(
        json.dumps(old_meta, ensure_ascii=False), encoding="utf-8"
    )

    assert app_module.load_cached_translation(
        "vid00000001", request, "zh", 1
    ) == ["譯文"]
