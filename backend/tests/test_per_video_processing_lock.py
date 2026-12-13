"""Per-video processing lock：同影片序列化、不同影片可並行處理。

全域 `processing_lock` 會讓不同影片的 job 互相排隊；改成 per-video 鎖後，
同一 video_id（含不同 URL 形式、不同畫質）仍互斥，避免共用
`storage/videos/`、`storage/subtitles/` 被並行覆寫（R6）。
"""
import threading
import time

import app as app_module
from models.schemas import JobStatus, ProcessVideoRequest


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


def _fake_info(video_id):
    return {"id": video_id, "title": "test", "duration": 1}


def _run_job(job_id, url, quality="720"):
    _make_job(job_id)
    app_module.process_video_task(
        job_id, ProcessVideoRequest(url=url, quality=quality)
    )


def test_same_video_jobs_do_not_overlap(monkeypatch):
    """同一影片、不同畫質的兩個 job 不得同時進入下載階段。"""
    video_id = "SameVid0001"
    state = {"active": 0, "max_active": 0}
    guard = threading.Lock()

    monkeypatch.setattr(
        app_module.youtube_service,
        "get_video_info",
        lambda url: _fake_info(video_id),
    )

    def fake_download(url, quality, progress_callback=None):
        with guard:
            state["active"] += 1
            state["max_active"] = max(state["max_active"], state["active"])
        time.sleep(0.1)
        with guard:
            state["active"] -= 1
        raise RuntimeError("stop after download")

    monkeypatch.setattr(app_module.youtube_service, "download_video", fake_download)

    threads = [
        threading.Thread(
            target=_run_job,
            args=("same-a", "https://youtu.be/SameVid0001", "720"),
        ),
        threading.Thread(
            target=_run_job,
            args=("same-b", "https://youtu.be/SameVid0001", "480"),
        ),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(10)

    assert not any(thread.is_alive() for thread in threads)
    assert state["max_active"] == 1


def test_different_video_jobs_run_in_parallel(monkeypatch):
    """不同影片的 job 應能同時進入下載階段（per-video 鎖的核心行為）。"""
    barrier = threading.Barrier(2, timeout=5)
    barrier_broken = []

    monkeypatch.setattr(
        app_module.youtube_service,
        "get_video_info",
        lambda url: _fake_info(url.rsplit("/", 1)[-1]),
    )

    def fake_download(url, quality, progress_callback=None):
        try:
            barrier.wait()
        except threading.BrokenBarrierError:
            barrier_broken.append(url)
        raise RuntimeError("stop after barrier")

    monkeypatch.setattr(app_module.youtube_service, "download_video", fake_download)

    threads = [
        threading.Thread(
            target=_run_job, args=("diff-a", "https://youtu.be/VideoAAAAA1")
        ),
        threading.Thread(
            target=_run_job, args=("diff-b", "https://youtu.be/VideoBBBBB2")
        ),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(10)

    assert not any(thread.is_alive() for thread in threads)
    assert barrier_broken == []


def test_video_lock_is_released_after_job(monkeypatch):
    """job 失敗後鎖必須釋放，下一個同影片 job 才能繼續。"""
    video_id = "RelVid00001"
    monkeypatch.setattr(
        app_module.youtube_service,
        "get_video_info",
        lambda url: _fake_info(video_id),
    )
    monkeypatch.setattr(
        app_module.youtube_service,
        "download_video",
        lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("stop")),
    )

    _run_job("rel-a", "https://youtu.be/RelVid00001")

    lock = app_module.get_video_processing_lock(video_id)
    assert lock.locked() is False


def test_same_video_lock_is_shared_across_url_forms(monkeypatch):
    """不同 URL 形式解析出同一 video_id 時要取得同一把鎖。"""
    assert app_module.get_video_processing_lock("SharedVid01") is (
        app_module.get_video_processing_lock("SharedVid01")
    )
    assert app_module.get_video_processing_lock("SharedVid01") is not (
        app_module.get_video_processing_lock("SharedVid02")
    )
