"""Whisper 轉錄 sidecar 標記的測試。

目的：讓新命名 `{video}.zh.srt` 也能安全沿用，同時避免把 YouTube 下載的
`.zh-Hant.srt` 誤判成 Whisper 產物（檔案本身沒有來源資訊，只能靠標記）。
"""
import json

import app as app_module
from services.audio_transcription import AudioTranscriptionService


VIDEO = "vid00000000"


def write(path, content="x"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def write_srt(directory, language, text="hello"):
    return write(
        directory / f"{VIDEO}.{language}.srt",
        f"1\n00:00:00,000 --> 00:00:01,000\n{text}\n\n",
    )


def write_marker(directory, language, provider="groq"):
    return write(
        directory / f"{VIDEO}.{language}.whisper.json",
        json.dumps({"provider": provider, "language": language}, ensure_ascii=False),
    )


def find(directory, provider="groq"):
    return app_module.find_reusable_whisper_transcript(VIDEO, provider)


class TestMarkerLookup:
    def test_marker_transcript_is_reused(self, tmp_path, monkeypatch):
        monkeypatch.setattr(app_module, "SUBTITLE_DIR", tmp_path)
        write_srt(tmp_path, "zh")
        write_marker(tmp_path, "zh", provider="groq")

        found = find(tmp_path, provider="groq")

        assert found is not None
        language, path = found
        assert language == "zh"
        assert path.name == f"{VIDEO}.zh.srt"

    def test_provider_mismatch_is_not_reused(self, tmp_path, monkeypatch):
        """使用者明確換 provider 時要重新轉錄，不能默默沿用舊的。"""
        monkeypatch.setattr(app_module, "SUBTITLE_DIR", tmp_path)
        write_srt(tmp_path, "zh")
        write_marker(tmp_path, "zh", provider="groq")

        assert find(tmp_path, provider="openai") is None

    def test_code_form_without_marker_is_ignored(self, tmp_path, monkeypatch):
        monkeypatch.setattr(app_module, "SUBTITLE_DIR", tmp_path)
        write_srt(tmp_path, "zh-Hant")  # 可能來自 YouTube 字幕

        assert find(tmp_path) is None

    def test_marker_without_srt_is_ignored(self, tmp_path, monkeypatch):
        monkeypatch.setattr(app_module, "SUBTITLE_DIR", tmp_path)
        write_marker(tmp_path, "zh")

        assert find(tmp_path) is None

    def test_legacy_name_form_still_reused_as_fallback(self, tmp_path, monkeypatch):
        monkeypatch.setattr(app_module, "SUBTITLE_DIR", tmp_path)
        write_srt(tmp_path, "Chinese")

        language, path = find(tmp_path, provider="openai")

        assert language == "zh"
        assert path.name == f"{VIDEO}.Chinese.srt"

    def test_marker_wins_over_legacy_name(self, tmp_path, monkeypatch):
        monkeypatch.setattr(app_module, "SUBTITLE_DIR", tmp_path)
        write_srt(tmp_path, "zh")
        write_marker(tmp_path, "zh")
        write_srt(tmp_path, "Chinese")

        language, path = find(tmp_path)

        assert language == "zh"
        assert path.name == f"{VIDEO}.zh.srt"


class TestMarkerWriting:
    def test_transcribe_video_writes_marker(self, tmp_path, monkeypatch):
        service = AudioTranscriptionService()
        monkeypatch.setattr(service, "subtitle_dir", tmp_path)
        monkeypatch.setattr(service, "extract_audio_from_video", lambda *a, **k: "dummy.mp3")
        monkeypatch.setattr(
            service,
            "transcribe_audio",
            lambda *a, **k: {"language": "Chinese", "duration": 1.0, "segments": []},
        )

        def fake_save(transcription, video_id, language):
            return str(write_srt(tmp_path, language))

        monkeypatch.setattr(service, "save_transcription_as_srt", fake_save)

        result = service.transcribe_video("video.mp4", VIDEO, provider="groq")

        marker_path = tmp_path / f"{VIDEO}.zh.whisper.json"
        assert marker_path.exists()
        marker = json.loads(marker_path.read_text(encoding="utf-8"))
        assert marker["provider"] == "groq"
        assert marker["language"] == "zh"
        assert result["language"] == "zh"

        # 有標記後，下一次相同 provider 的請求應可沿用
        monkeypatch.setattr(app_module, "SUBTITLE_DIR", tmp_path)
        assert find(tmp_path, provider="groq") is not None
