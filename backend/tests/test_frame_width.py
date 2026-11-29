"""影格壓縮寬度依畫質調整的測試（#4）。

原本 `compress_frame()` 固定 max_width=1280，導致選 1080p 的使用者仍拿到
1280×720 的投影片。寬度改成依畫質決定後，1080p 真的輸出 1920 寬。
"""
import pytest
from PIL import Image

from services.frame_extractor import (
    DEFAULT_FRAME_WIDTH,
    FRAME_WIDTH_BY_QUALITY,
    resolve_frame_width,
)


@pytest.mark.parametrize(
    "quality, expected",
    [("360", 640), ("480", 854), ("720", 1280), ("1080", 1920)],
)
def test_resolve_frame_width_by_quality(quality, expected):
    assert resolve_frame_width(quality) == expected
    assert FRAME_WIDTH_BY_QUALITY[quality] == expected


@pytest.mark.parametrize("quality", [None, "", "1440", "unknown"])
def test_unknown_quality_falls_back_to_default(quality):
    assert resolve_frame_width(quality) == DEFAULT_FRAME_WIDTH


def _make_frame(tmp_path, width=1920, height=1080):
    path = tmp_path / "frame.png"
    Image.new("RGB", (width, height), (90, 120, 160)).save(path)
    return path


def test_compress_frame_keeps_1920_width_when_allowed(tmp_path):
    from services.frame_extractor import FrameExtractor

    path = _make_frame(tmp_path)
    FrameExtractor().compress_frame(str(path), max_width=resolve_frame_width("1080"))

    with Image.open(path) as img:
        assert img.width == 1920
        assert img.height == 1080


def test_compress_frame_downsizes_480p(tmp_path):
    from services.frame_extractor import FrameExtractor

    path = _make_frame(tmp_path)
    FrameExtractor().compress_frame(str(path), max_width=resolve_frame_width("480"))

    with Image.open(path) as img:
        assert img.width == 854
        assert img.height == 480


def test_compress_frame_does_not_upscale_small_source(tmp_path):
    """來源比目標窄時不得放大（避免無意義的檔案膨脹）。"""
    from services.frame_extractor import FrameExtractor

    path = _make_frame(tmp_path, width=640, height=360)
    FrameExtractor().compress_frame(str(path), max_width=resolve_frame_width("1080"))

    with Image.open(path) as img:
        assert img.width == 640
        assert img.height == 360
