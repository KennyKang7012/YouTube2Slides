"""快取命中判斷的單元測試（純函式，不需網路）。

鎖定兩件事：
1. PR #7 之前的舊結果（沒有 translation 欄位）不得當成完整快取命中。
2. 舊版翻譯 metadata 必須失效，讓升級後第一次請求真的重翻。
"""
import json

import pytest

import app as app_module
from models.schemas import ProcessVideoRequest


def make_request(**overrides):
    payload = {
        "url": "https://youtu.be/AAAAAAAAAAA",
        "quality": "480",
        "translate_to": "zh-TW",
        "generate_outline": True,
        "ai_provider": "openai",
        "ai_model": "gpt-6-sol",
    }
    payload.update(overrides)
    return ProcessVideoRequest(**payload)


def make_cached(request, result, signature=None):
    return {
        "signature": signature if signature is not None else app_module.build_request_signature(request),
        "result": result,
    }


def new_result(status="complete"):
    return {
        "video_id": "AAAAAAAAAAA",
        "total_frames": 2,
        "translated_subtitle": "..\\storage\\subtitles\\AAAAAAAAAAA.zh-TW.translated.srt",
        "translation": {"provider": "openai", "status": status},
        "frames": [
            {"index": 1, "subtitle": "a", "subtitle_translated": "A"},
            {"index": 2, "subtitle": "b", "subtitle_translated": "B"},
        ],
    }


def legacy_result():
    """PR #7 之前寫出的結果：有翻譯內容，但沒有 translation 欄位。"""
    return {
        "video_id": "AAAAAAAAAAA",
        "total_frames": 2,
        "translated_subtitle": "..\\storage\\subtitles\\AAAAAAAAAAA.zh-TW.translated.srt",
        "frames": [
            {"index": 1, "subtitle": "a", "subtitle_translated": "a"},
            {"index": 2, "subtitle": "b", "subtitle_translated": "b"},
        ],
    }


class TestLegacyDetection:
    def test_result_without_translation_key_but_translated_frames(self):
        assert app_module.is_legacy_translation_result(legacy_result()) is True

    def test_result_without_translation_key_and_without_translation(self):
        result = {
            "video_id": "AAAAAAAAAAA",
            "translated_subtitle": None,
            "frames": [{"index": 1, "subtitle": "a"}],
        }
        assert app_module.is_legacy_translation_result(result) is False

    def test_result_with_translation_key_is_not_legacy(self):
        assert app_module.is_legacy_translation_result(new_result()) is False
        assert app_module.is_legacy_translation_result({"translation": None}) is False

    def test_non_dict_is_not_legacy(self):
        assert app_module.is_legacy_translation_result(None) is False
        assert app_module.is_legacy_translation_result("x") is False


class TestFullCacheDecision:
    def test_matching_complete_result_is_served_from_cache(self):
        request = make_request()
        cached = make_cached(request, new_result())
        signature = app_module.build_request_signature(request)
        assert app_module.should_serve_full_cache(cached, request, signature) is True

    def test_partial_result_is_not_served_from_cache(self):
        request = make_request()
        cached = make_cached(request, new_result(status="partial"))
        signature = app_module.build_request_signature(request)
        assert app_module.should_serve_full_cache(cached, request, signature) is False

    def test_legacy_result_is_not_served_from_cache(self):
        request = make_request()
        cached = make_cached(request, legacy_result())
        signature = app_module.build_request_signature(request)
        assert app_module.should_serve_full_cache(cached, request, signature) is False

    def test_force_retranslate_bypasses_cache(self):
        request = make_request(force_retranslate=True)
        cached = make_cached(request, new_result())
        signature = app_module.build_request_signature(request)
        assert app_module.should_serve_full_cache(cached, request, signature) is False

    def test_signature_mismatch_is_not_served_from_cache(self):
        request = make_request()
        other = make_request(translate_to="ja")
        cached = make_cached(other, new_result())
        signature = app_module.build_request_signature(request)
        assert app_module.should_serve_full_cache(cached, request, signature) is False

    def test_empty_cached_is_not_served(self):
        request = make_request()
        signature = app_module.build_request_signature(request)
        assert app_module.should_serve_full_cache(None, request, signature) is False
        assert app_module.should_serve_full_cache({}, request, signature) is False


class TestTranslationMetaVersion:
    def test_previous_meta_version_is_rejected(self, tmp_path, monkeypatch):
        """升級前的翻譯 metadata 必須失效，否則舊的靜默失敗翻譯會被沿用。"""
        monkeypatch.setattr(app_module, "SUBTITLE_DIR", tmp_path)
        request = make_request()
        srt = tmp_path / "AAAAAAAAAAA.zh-TW.translated.srt"
        srt.write_text(
            "1\n00:00:00,000 --> 00:00:01,000\n你好\n\n", encoding="utf-8"
        )
        meta_path = tmp_path / "AAAAAAAAAAA.zh-TW.translated.meta.json"
        stale = app_module.translation_signature(request, "en")
        # 升級前寫出的 metadata 一律是 version 1；本專案現在的版本必須高於它，
        # 否則 PR #7 之前那些「靜默失敗但寫入成功 fingerprint」的翻譯會被沿用。
        stale["version"] = 1
        meta_path.write_text(json.dumps(stale, ensure_ascii=False), encoding="utf-8")

        assert (
            app_module.load_cached_translation("AAAAAAAAAAA", request, "en", 1) is None
        )

    def test_current_meta_version_is_accepted(self, tmp_path, monkeypatch):
        monkeypatch.setattr(app_module, "SUBTITLE_DIR", tmp_path)
        request = make_request()
        srt = tmp_path / "AAAAAAAAAAA.zh-TW.translated.srt"
        srt.write_text(
            "1\n00:00:00,000 --> 00:00:01,000\n你好\n\n", encoding="utf-8"
        )
        meta_path = tmp_path / "AAAAAAAAAAA.zh-TW.translated.meta.json"
        meta_path.write_text(
            json.dumps(
                app_module.translation_signature(request, "en"), ensure_ascii=False
            ),
            encoding="utf-8",
        )

        assert app_module.load_cached_translation(
            "AAAAAAAAAAA", request, "en", 1
        ) == ["你好"]
