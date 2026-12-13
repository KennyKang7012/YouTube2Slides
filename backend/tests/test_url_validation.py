"""URL 白名單測試（R2 SSRF）。

只有 http(s) 的 YouTube 網域可以進入 yt-dlp；其餘 scheme／host 一律拒絕。
"""
import pytest
from pydantic import ValidationError

from models.schemas import (
    ProcessVideoRequest,
    VideoInfoRequest,
    validate_youtube_url,
)

VALID_URLS = [
    "https://www.youtube.com/watch?v=msYtbYxUxFY",
    "https://youtube.com/watch?v=msYtbYxUxFY",
    "https://m.youtube.com/watch?v=msYtbYxUxFY",
    "https://music.youtube.com/watch?v=msYtbYxUxFY",
    "https://youtube.com/shorts/abc123",
    "https://youtu.be/msYtbYxUxFY",
    "http://youtube.com/watch?v=msYtbYxUxFY",
]

INVALID_URLS = [
    "file:///etc/passwd",
    "http://127.0.0.1:8000/health",
    "http://169.254.169.254/latest/meta-data/",
    "https://evil.com/watch?v=msYtbYxUxFY",
    "https://youtube.com.evil.com/watch?v=msYtbYxUxFY",
    "https://evil.com/youtube.com/watch?v=msYtbYxUxFY",
    "https://youtube.com@evil.com/watch?v=msYtbYxUxFY",
    "ftp://youtube.com/watch?v=msYtbYxUxFY",
    "javascript:alert(1)",
    "",
    "   ",
]


@pytest.mark.parametrize("url", VALID_URLS)
def test_valid_youtube_urls_accepted(url):
    assert validate_youtube_url(url) == url
    assert VideoInfoRequest(url=url).url == url
    assert ProcessVideoRequest(url=url).url == url


@pytest.mark.parametrize("url", INVALID_URLS)
def test_non_youtube_urls_rejected(url):
    with pytest.raises(ValueError):
        validate_youtube_url(url)
    with pytest.raises(ValidationError):
        VideoInfoRequest(url=url)
    with pytest.raises(ValidationError):
        ProcessVideoRequest(url=url)
