"""Manual revision 保護與覆寫前備份。"""
import hashlib
import json

import app as app_module
from services.audio_transcription import AudioTranscriptionService

VIDEO = "vid"
LANG = "en"


def _write_srt(directory, text="hello"):
    path = directory / f"{VIDEO}.{LANG}.whisper.srt"
    path.write_text(
        f"1\n00:00:00,000 --> 00:00:01,000\n{text}\n", encoding="utf-8"
    )
    return path


def _write_marker(directory, **data):
    marker = directory / f"{VIDEO}.{LANG}.whisper.json"
    marker.write_text(json.dumps(data), encoding="utf-8")
    return marker


def _sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def test_manual_revision_reused_despite_provider_mismatch(tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, "SUBTITLE_DIR", tmp_path)
    _write_srt(tmp_path)
    _write_marker(tmp_path, provider="openai", manual_revision=True)

    result = app_module.find_reusable_whisper_transcript(VIDEO, "groq")

    assert result is not None
    assert result[0] == LANG
    assert result[1].name == f"{VIDEO}.{LANG}.whisper.srt"


def test_provider_mismatch_without_manual_revision_is_not_reused(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(app_module, "SUBTITLE_DIR", tmp_path)
    _write_srt(tmp_path)
    _write_marker(tmp_path, provider="openai")

    assert app_module.find_reusable_whisper_transcript(VIDEO, "groq") is None


def test_edited_srt_is_treated_as_manual_revision(tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, "SUBTITLE_DIR", tmp_path)
    _write_srt(tmp_path, text="edited")
    _write_marker(tmp_path, provider="openai", sha256=_sha("original"))

    result = app_module.find_reusable_whisper_transcript(VIDEO, "groq")

    assert result is not None
    assert result[0] == LANG


def test_matching_hash_provider_mismatch_is_not_reused(tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, "SUBTITLE_DIR", tmp_path)
    path = _write_srt(tmp_path, text="original")
    _write_marker(
        tmp_path,
        provider="openai",
        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
    )

    assert app_module.find_reusable_whisper_transcript(VIDEO, "groq") is None


def test_save_backs_up_existing_transcript(tmp_path):
    service = AudioTranscriptionService()
    service.subtitle_dir = tmp_path
    service.backup_dir = tmp_path / "backups"
    service.backup_dir.mkdir()
    target = _write_srt(tmp_path, text="old")

    service.save_transcription_as_srt(
        {"segments": [{"start": 0.0, "end": 1.0, "text": "new"}]},
        VIDEO,
        LANG,
    )

    backups = list(service.backup_dir.glob(f"{target.name}.bak-*"))
    assert len(backups) == 1
    assert "old" in backups[0].read_text(encoding="utf-8")
    assert "new" in target.read_text(encoding="utf-8")
