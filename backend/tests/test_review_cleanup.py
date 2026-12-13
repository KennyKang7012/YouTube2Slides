"""R10／R11：ffprobe fps 解析與快取翻譯 metadata。"""
import json

import pytest

import app as app_module
import services.frame_extractor as frame_extractor_module
from models.schemas import JobStatus, ProcessVideoRequest


def _probe(r_frame_rate):
    return {
        "streams": [
            {
                "codec_type": "video",
                "width": 1920,
                "height": 1080,
                "codec_name": "h264",
                "r_frame_rate": r_frame_rate,
            }
        ],
        "format": {"duration": "10.0", "bit_rate": "1000"},
    }


def test_get_video_info_parses_fractional_fps(monkeypatch):
    extractor = frame_extractor_module.FrameExtractor()
    monkeypatch.setattr(
        frame_extractor_module.ffmpeg,
        "probe",
        lambda path: _probe("30000/1001"),
    )

    info = extractor.get_video_info("video.mp4")

    assert info["fps"] == pytest.approx(30000 / 1001)


def test_get_video_info_bad_fps_does_not_raise(monkeypatch):
    extractor = frame_extractor_module.FrameExtractor()
    monkeypatch.setattr(
        frame_extractor_module.ffmpeg,
        "probe",
        lambda path: _probe("not-a-fraction"),
    )

    info = extractor.get_video_info("video.mp4")

    assert info["fps"] == 0.0


def test_cached_translation_info_reads_provider(tmp_path, monkeypatch):
    meta = tmp_path / "meta.json"
    meta.write_text(json.dumps({"provider": "openai"}), encoding="utf-8")
    monkeypatch.setattr(
        app_module, "translation_meta_path", lambda video_id, target: meta
    )

    assert app_module.cached_translation_info("vid", "zh-TW") == {
        "provider": "openai",
        "status": "complete",
    }


def test_cached_translation_info_falls_back_when_meta_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(
        app_module,
        "translation_meta_path",
        lambda video_id, target: tmp_path / "missing.json",
    )

    assert app_module.cached_translation_info("vid", "zh-TW") == {
        "provider": "cached",
        "status": "complete",
    }


def test_reprocess_with_cached_translation_keeps_metadata(tmp_path, monkeypatch):
    frame_path = tmp_path / "frame.jpg"
    frame_path.write_bytes(b"x")
    srt_path = tmp_path / "source.srt"
    srt_path.write_text(
        "1\n00:00:00,000 --> 00:00:02,000\nhello\n", encoding="utf-8"
    )
    meta_path = tmp_path / "meta.json"
    meta_path.write_text(json.dumps({"provider": "openai"}), encoding="utf-8")

    cached = {
        "video_id": "vid",
        "result": {
            "video_id": "vid",
            "title": "t",
            "frames": [
                {
                    "index": 1,
                    "timestamp": 1.0,
                    "path": str(frame_path),
                    "filename": "frame.jpg",
                    "subtitle": "hello",
                }
            ],
            "subtitles": {"zh-TW": str(srt_path)},
        },
    }
    request = ProcessVideoRequest(
        url="https://youtu.be/AAAAAAAAAAA", translate_to="zh-TW"
    )
    job_id = "cleanup-job"
    app_module.jobs[job_id] = {
        "job_id": job_id,
        "status": JobStatus.PENDING,
        "progress": 0,
        "message": "",
        "result": None,
        "error": None,
        "history": [],
        "current_step": None,
    }
    monkeypatch.setattr(
        app_module, "translation_meta_path", lambda video_id, target: meta_path
    )
    monkeypatch.setattr(
        app_module, "load_cached_translation", lambda *args, **kwargs: ["你好"]
    )
    monkeypatch.setattr(app_module, "save_result_to_file", lambda *args, **kwargs: None)

    try:
        ok = app_module.reprocess_translation_and_outline(
            job_id, request, cached, {"title": "t"}, {}, 0.0
        )
        result = app_module.jobs[job_id]["result"]
        assert ok is True
        assert result["translation"] == {
            "provider": "openai",
            "status": "complete",
        }
        assert result["frames"][0]["subtitle_translated"] == "你好"
    finally:
        app_module.jobs.pop(job_id, None)
