"""R4／R6／R8：字幕解析共享狀態、處理序列化與刪除競態。"""
import pytest
from fastapi.testclient import TestClient

import app as app_module
from models.schemas import JobStatus, ProcessVideoRequest
from services.subtitle import SubtitleProcessor


def _write_srt(path, entries):
    blocks = []
    for index, (start, end, text) in enumerate(entries, start=1):
        blocks.append(f"{index}\n{start} --> {end}\n{text}")
    path.write_text("\n\n".join(blocks) + "\n", encoding="utf-8")


def _make_job(job_id):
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


def test_subtitle_processor_is_stateless(tmp_path):
    first = tmp_path / "first.srt"
    second = tmp_path / "second.srt"
    _write_srt(first, [("00:00:00,000", "00:00:02,000", "first")])
    _write_srt(second, [("00:00:10,000", "00:00:12,000", "second")])

    parser = SubtitleProcessor()
    segments_first = parser.parse_srt(str(first))
    segments_second = parser.parse_srt(str(second))

    assert not hasattr(parser, "segments")
    assert parser.get_keyframe_timestamps(segments_first) == [1.0]
    assert parser.get_keyframe_timestamps(segments_second) == [11.0]
    assert parser.get_subtitle_at_time(segments_first, 1.0) == "first"
    assert parser.get_subtitle_at_time(segments_second, 11.0) == "second"


def test_process_video_task_holds_video_lock(monkeypatch):
    job_id = "lock-job"
    _make_job(job_id)
    video_id = "LockVid0001"
    observed = {}

    def fake_get_video_info(url):
        return {"id": video_id, "title": "lock test", "duration": 1}

    def fake_download(url, quality, progress_callback=None):
        observed["locked"] = app_module.get_video_processing_lock(video_id).locked()
        raise RuntimeError("stop after lock check")

    monkeypatch.setattr(
        app_module.youtube_service, "get_video_info", fake_get_video_info
    )
    monkeypatch.setattr(
        app_module.youtube_service, "download_video", fake_download
    )

    app_module.process_video_task(
        job_id,
        ProcessVideoRequest(url="https://youtu.be/AAAAAAAAAAA"),
    )

    assert observed["locked"] is True
    assert app_module.get_video_processing_lock(video_id).locked() is False


def test_delete_rejects_video_with_active_job():
    client = TestClient(app_module.app)
    app_module.register_active_job("activevid", "job-1")
    try:
        response = client.delete("/api/video/activevid")
    finally:
        app_module.unregister_active_job("activevid", "job-1")

    assert response.status_code == 409


def test_process_registers_active_job_from_url(monkeypatch):
    client = TestClient(app_module.app)
    monkeypatch.setattr(
        app_module, "process_video_task", lambda job_id, request: None
    )

    response = client.post(
        "/api/video/process",
        json={"url": "https://youtu.be/BBBBBBBBBBB", "quality": "720"},
    )

    try:
        assert response.status_code == 200
        assert app_module.is_video_processing("BBBBBBBBBBB")
    finally:
        job_id = response.json().get("job_id")
        if job_id:
            app_module.unregister_active_job("BBBBBBBBBBB", job_id)
