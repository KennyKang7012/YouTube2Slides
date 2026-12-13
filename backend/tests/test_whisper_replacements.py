"""WHISPER_GLOSSARY_REPLACEMENTS 後處理替換表測試。"""
import types

from services.audio_transcription import (
    AudioTranscriptionService,
    apply_glossary_replacements,
    apply_replacements_to_transcription,
    resolve_whisper_replacements,
)


def test_replacements_empty_by_default(monkeypatch):
    monkeypatch.delenv("WHISPER_GLOSSARY_REPLACEMENTS", raising=False)
    assert resolve_whisper_replacements() == {}


def test_replacements_parse_pairs(monkeypatch):
    monkeypatch.setenv(
        "WHISPER_GLOSSARY_REPLACEMENTS",
        "Cloud=Claude, Glock Bots=Grok Bot\nCodes=Codex",
    )
    assert resolve_whisper_replacements() == {
        "Cloud": "Claude",
        "Glock Bots": "Grok Bot",
        "Codes": "Codex",
    }


def test_replacements_skip_invalid_pairs(monkeypatch):
    monkeypatch.setenv(
        "WHISPER_GLOSSARY_REPLACEMENTS", "missing=,=empty,noequals"
    )
    assert resolve_whisper_replacements() == {}


def test_apply_uses_longest_match_first():
    replacements = {"Glock": "Grok", "Glock Bots": "Grok Bot"}
    text, hits = apply_glossary_replacements(
        "Glock Bots and Glock", replacements
    )
    assert text == "Grok Bot and Grok"
    assert hits == 2


def test_apply_to_dict_segments():
    transcription = {
        "text": "Cloud Codes",
        "segments": [{"start": 0.0, "end": 1.0, "text": "Cloud Codes"}],
    }
    out = apply_replacements_to_transcription(
        transcription, {"Cloud": "Claude", "Codes": "Codex"}
    )
    assert out["text"] == "Claude Codex"
    assert out["segments"][0]["text"] == "Claude Codex"


def test_apply_to_object_segments():
    segment = types.SimpleNamespace(start=0.0, end=1.0, text="Cloud")
    transcription = {"text": "Cloud", "segments": [segment]}
    out = apply_replacements_to_transcription(
        transcription, {"Cloud": "Claude"}
    )
    assert out["text"] == "Claude"
    assert out["segments"] == [{"start": 0.0, "end": 1.0, "text": "Claude"}]


def test_transcribe_audio_applies_replacements(monkeypatch):
    service = AudioTranscriptionService()
    monkeypatch.setenv(
        "WHISPER_GLOSSARY_REPLACEMENTS", "Cloud=Claude,Codes=Codex"
    )
    monkeypatch.setattr(
        service,
        "_transcribe_with_groq",
        lambda *args, **kwargs: {
            "text": "Cloud Codes",
            "language": "English",
            "duration": 1.0,
            "segments": [{"start": 0.0, "end": 1.0, "text": "Cloud Codes"}],
        },
    )

    result = service.transcribe_audio("x.mp3", provider="groq")

    assert result["text"] == "Claude Codex"
    assert result["segments"][0]["text"] == "Claude Codex"


def test_transcribe_audio_without_replacements(monkeypatch):
    service = AudioTranscriptionService()
    monkeypatch.delenv("WHISPER_GLOSSARY_REPLACEMENTS", raising=False)
    monkeypatch.setattr(
        service,
        "_transcribe_with_groq",
        lambda *args, **kwargs: {
            "text": "Cloud",
            "language": "English",
            "duration": 1.0,
            "segments": [{"start": 0.0, "end": 1.0, "text": "Cloud"}],
        },
    )

    result = service.transcribe_audio("x.mp3", provider="groq")

    assert result["text"] == "Cloud"
