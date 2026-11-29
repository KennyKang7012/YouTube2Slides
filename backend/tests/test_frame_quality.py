"""影格 JPEG 品質可由環境變數調整的測試。

背景：1080p 輸出原生 1920 寬後，storage 約為原本的 1.82 倍；提供
`FRAME_JPEG_QUALITY` 讓使用者依硬碟空間取捨（q80 約 ×1.59）。
"""
import pytest

import app as app_module
from services.frame_extractor import (
    DEFAULT_FRAME_JPEG_QUALITY,
    resolve_frame_quality,
)


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    monkeypatch.delenv("FRAME_JPEG_QUALITY", raising=False)


def test_default_quality_when_env_absent():
    assert DEFAULT_FRAME_JPEG_QUALITY == 85
    assert resolve_frame_quality() == 85


@pytest.mark.parametrize(
    "value, expected",
    [("80", 80), (" 90 ", 90), ("1", 1), ("100", 100)],
)
def test_valid_env_value_is_used(monkeypatch, value, expected):
    monkeypatch.setenv("FRAME_JPEG_QUALITY", value)
    assert resolve_frame_quality() == expected


@pytest.mark.parametrize("value", ["", "   ", "0", "101", "-5", "abc", "8.5"])
def test_invalid_env_value_falls_back_to_default(monkeypatch, value):
    monkeypatch.setenv("FRAME_JPEG_QUALITY", value)
    assert resolve_frame_quality() == DEFAULT_FRAME_JPEG_QUALITY


def test_app_combines_width_and_quality(monkeypatch):
    """app 的壓縮設定必須同時套用畫質寬度與環境變數品質（避免 wiring 漏接）。"""
    monkeypatch.setenv("FRAME_JPEG_QUALITY", "80")

    assert app_module.frame_compression_settings("1080") == (1920, 80)
    assert app_module.frame_compression_settings("720") == (1280, 80)
    assert app_module.frame_compression_settings("unknown") == (1280, 80)


def test_app_default_quality_without_env():
    assert app_module.frame_compression_settings("1080") == (1920, 85)
