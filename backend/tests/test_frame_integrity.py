"""R5／R7：影格索引對齊與快取影格存在性。"""
import app as app_module
from services.frame_extractor import FrameExtractor


def _frame(index):
    return {
        "index": index,
        "timestamp": float(index),
        "path": f"frame_{index}.jpg",
        "filename": f"frame_{index}.jpg",
        "size_bytes": 1,
    }


def test_subtitles_follow_frame_index_when_a_frame_fails(monkeypatch):
    extractor = FrameExtractor()
    frames = [_frame(1), _frame(3)]  # timestamp 2 failed and was skipped
    monkeypatch.setattr(extractor, "extract_frames_batch", lambda **kwargs: frames)

    result = extractor.extract_frames_with_subtitles(
        video_path="video.mp4",
        timestamps=[1.0, 2.0, 3.0],
        subtitles=["a", "b", "c"],
        video_id="vid",
    )

    assert [frame["subtitle"] for frame in result] == ["a", "c"]


def test_translated_subtitles_follow_frame_index():
    frames = [_frame(1), _frame(3)]

    app_module.apply_translated_subtitles(frames, ["甲", "乙", "丙"])

    assert [frame["subtitle_translated"] for frame in frames] == ["甲", "丙"]


def test_cached_frames_exist_requires_every_file(tmp_path):
    first = tmp_path / "first.jpg"
    second = tmp_path / "second.jpg"
    first.write_bytes(b"x")
    second.write_bytes(b"x")
    cached = {
        "result": {
            "frames": [
                {"index": 1, "path": str(first)},
                {"index": 2, "path": str(second)},
            ]
        }
    }
    assert app_module.cached_frames_exist(cached) is True

    second.unlink()
    assert app_module.cached_frames_exist(cached) is False
    assert app_module.cached_frames_exist({"result": {"frames": []}}) is False
