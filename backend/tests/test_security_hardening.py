"""R3／R9 資安收斂測試：storage 掛載範圍與 CORS 白名單。"""
from pathlib import Path

from fastapi.testclient import TestClient

from app import app

client = TestClient(app)


def test_allowed_origin_is_echoed_without_credentials():
    response = client.get(
        "/api/languages",
        headers={"Origin": "http://localhost:3000"},
    )
    assert response.status_code == 200
    assert (
        response.headers.get("access-control-allow-origin")
        == "http://localhost:3000"
    )
    assert "access-control-allow-credentials" not in response.headers


def test_disallowed_origin_gets_no_cors_header():
    response = client.get(
        "/api/languages",
        headers={"Origin": "https://evil.example"},
    )
    assert "access-control-allow-origin" not in response.headers


def test_disallowed_preflight_is_rejected():
    response = client.options(
        "/api/languages",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 400


def test_storage_serves_frames_and_subtitles_only():
    storage = Path("../storage")
    frames_dir = storage / "frames" / "_security_test"
    subtitles_dir = storage / "subtitles"
    videos_dir = storage / "videos"
    results_dir = storage / "results"
    for directory in (frames_dir, subtitles_dir, videos_dir, results_dir):
        directory.mkdir(parents=True, exist_ok=True)

    frame = frames_dir / "frame.jpg"
    subtitle = subtitles_dir / "_security_test.srt"
    video = videos_dir / "_security_test.mp4"
    result = results_dir / "_security_test.json"
    frame.write_bytes(b"frame")
    subtitle.write_text("subtitle", encoding="utf-8")
    video.write_bytes(b"video")
    result.write_text("{}", encoding="utf-8")

    try:
        assert client.get("/storage/frames/_security_test/frame.jpg").status_code == 200
        assert client.get("/storage/subtitles/_security_test.srt").status_code == 200
        assert client.get("/storage/videos/_security_test.mp4").status_code == 404
        assert client.get("/storage/results/_security_test.json").status_code == 404
    finally:
        for path in (frame, subtitle, video, result):
            path.unlink(missing_ok=True)
        frames_dir.rmdir()
