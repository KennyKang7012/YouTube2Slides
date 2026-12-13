"""Whisper glossary prompt（WHISPER_GLOSSARY）的測試。"""
import types

import pytest

import services.audio_transcription as audio_module
from services.audio_transcription import (
    AudioTranscriptionService,
    resolve_whisper_prompt,
)


def _fake_client(captured):
    class FakeTranscriptions:
        def create(self, **kwargs):
            captured.update(kwargs)
            return types.SimpleNamespace(
                text="ok", language="English", duration=1.0, segments=[]
            )

    class FakeAudio:
        transcriptions = FakeTranscriptions()

    class FakeClient:
        def __init__(self, api_key=None):
            self.audio = FakeAudio()

    return FakeClient


def test_glossary_empty_by_default(monkeypatch):
    monkeypatch.delenv("WHISPER_GLOSSARY", raising=False)
    assert resolve_whisper_prompt() is None


def test_glossary_parses_dedupes_and_formats(monkeypatch):
    monkeypatch.setenv(
        "WHISPER_GLOSSARY", "Herdr, herdr-core\nClaude Code; herdr-core"
    )
    assert (
        resolve_whisper_prompt()
        == "Proper nouns: Herdr, herdr-core, Claude Code."
    )


def test_glossary_caps_without_cutting_terms(monkeypatch):
    monkeypatch.setenv("WHISPER_GLOSSARY", f"{'A' * 200},{'B' * 200}")
    assert resolve_whisper_prompt() == f"Proper nouns: {'A' * 200}."


def test_openai_passes_prompt(monkeypatch, tmp_path):
    audio = tmp_path / "audio.mp3"
    audio.write_bytes(b"x")
    captured = {}
    monkeypatch.setattr(audio_module, "OpenAI", _fake_client(captured))
    service = AudioTranscriptionService()

    service._transcribe_with_openai(
        str(audio), "key", "en", prompt="Proper nouns: Herdr."
    )

    assert captured["prompt"] == "Proper nouns: Herdr."


def test_openai_omits_prompt_when_none(monkeypatch, tmp_path):
    audio = tmp_path / "audio.mp3"
    audio.write_bytes(b"x")
    captured = {}
    monkeypatch.setattr(audio_module, "OpenAI", _fake_client(captured))
    service = AudioTranscriptionService()

    service._transcribe_with_openai(str(audio), "key", "en")

    assert "prompt" not in captured


def test_groq_passes_prompt(monkeypatch, tmp_path):
    audio = tmp_path / "audio.mp3"
    audio.write_bytes(b"x")
    captured = {}
    monkeypatch.setattr(audio_module, "Groq", _fake_client(captured))
    service = AudioTranscriptionService()

    service._transcribe_with_groq(
        str(audio), "key", "zh", prompt="Proper nouns: Herdr, hc."
    )

    assert captured["prompt"] == "Proper nouns: Herdr, hc."
    assert captured["model"] == "whisper-large-v3-turbo"


def test_prompt_echo_retries_without_prompt(monkeypatch):
    service = AudioTranscriptionService()
    calls = []

    def fake(audio_path, api_key, language, prompt=None):
        calls.append(prompt)
        return {
            "text": "Proper nouns, and the" if prompt else "大家好",
            "language": "Chinese",
            "duration": 1.0,
            "segments": [],
        }

    monkeypatch.setattr(service, "_transcribe_with_groq", fake)

    result = service.transcribe_audio(
        "x.mp3", provider="groq", prompt="Proper nouns: Herdr."
    )

    assert calls == ["Proper nouns: Herdr.", None]
    assert result["text"] == "大家好"


def test_no_retry_when_prompt_is_not_echoed(monkeypatch):
    service = AudioTranscriptionService()
    calls = []

    def fake(audio_path, api_key, language, prompt=None):
        calls.append(prompt)
        return {
            "text": "大家好，這裡是 Herdr",
            "language": "Chinese",
            "duration": 1.0,
            "segments": [],
        }

    monkeypatch.setattr(service, "_transcribe_with_groq", fake)

    result = service.transcribe_audio(
        "x.mp3", provider="groq", prompt="Proper nouns: Herdr."
    )

    assert calls == ["Proper nouns: Herdr."]
    assert result["text"] == "大家好，這裡是 Herdr"


def test_transcribe_video_resolves_glossary(monkeypatch):
    service = AudioTranscriptionService()
    monkeypatch.setattr(
        service, "extract_audio_from_video", lambda *args, **kwargs: "dummy.mp3"
    )
    captured = {}

    def fake_transcribe(
        audio_path,
        api_key=None,
        language=None,
        provider="openai",
        prompt=None,
        replacements=None,
    ):
        captured["prompt"] = prompt
        return {"language": "English", "duration": 1.0, "segments": []}

    monkeypatch.setattr(service, "transcribe_audio", fake_transcribe)
    monkeypatch.setattr(
        service, "save_transcription_as_srt", lambda *args, **kwargs: "x.srt"
    )
    monkeypatch.setattr(service, "_write_whisper_marker", lambda *args, **kwargs: None)
    monkeypatch.setenv("WHISPER_GLOSSARY", "Herdr, herdr-core")

    service.transcribe_video("video.mp4", "vid", provider="groq")

    assert captured["prompt"] == "Proper nouns: Herdr, herdr-core."
