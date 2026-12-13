"""Per-video glossary replacements（storage/glossary/{video_id}.json）。"""
import json

from services.audio_transcription import AudioTranscriptionService


def _service(tmp_path):
    service = AudioTranscriptionService()
    service.glossary_dir = tmp_path
    return service


def test_loads_valid_per_video_replacements(tmp_path):
    (tmp_path / "vid.json").write_text(
        json.dumps({"Cloud": "Claude", "Codes": "Codex", "Bad": ""}),
        encoding="utf-8",
    )
    service = _service(tmp_path)

    assert service.load_video_replacements("vid") == {
        "Cloud": "Claude",
        "Codes": "Codex",
    }


def test_missing_file_returns_empty(tmp_path):
    assert _service(tmp_path).load_video_replacements("missing") == {}


def test_invalid_json_returns_empty(tmp_path):
    (tmp_path / "vid.json").write_text("{not json", encoding="utf-8")
    assert _service(tmp_path).load_video_replacements("vid") == {}


def test_transcribe_video_merges_global_and_per_video(tmp_path, monkeypatch):
    (tmp_path / "vid.json").write_text(
        json.dumps({"Cloud": "ClaudeVideo"}), encoding="utf-8"
    )
    service = _service(tmp_path)
    monkeypatch.setenv(
        "WHISPER_GLOSSARY_REPLACEMENTS", "Cloud=ClaudeGlobal,Codes=Codex"
    )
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
        captured["replacements"] = replacements
        return {"language": "English", "duration": 1.0, "segments": []}

    monkeypatch.setattr(service, "transcribe_audio", fake_transcribe)
    monkeypatch.setattr(
        service, "save_transcription_as_srt", lambda *args, **kwargs: "x.srt"
    )
    monkeypatch.setattr(service, "_write_whisper_marker", lambda *args, **kwargs: None)

    service.transcribe_video("video.mp4", "vid", provider="groq")

    assert captured["replacements"] == {
        "Cloud": "ClaudeVideo",
        "Codes": "Codex",
    }


def test_explicit_replacements_disable_env(monkeypatch):
    service = AudioTranscriptionService()
    monkeypatch.setenv("WHISPER_GLOSSARY_REPLACEMENTS", "Cloud=Claude")
    monkeypatch.setattr(
        service,
        "_transcribe_with_groq",
        lambda *args, **kwargs: {
            "text": "Cloud",
            "language": "English",
            "duration": 1.0,
            "segments": [],
        },
    )

    result = service.transcribe_audio("x.mp3", provider="groq", replacements={})

    assert result["text"] == "Cloud"
