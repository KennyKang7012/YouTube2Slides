"""app.py 翻譯結果標記與快取失效的測試（打樁 AI/Google 服務）。"""
import pytest

import app as app_module
from models.schemas import JobStatus, ProcessVideoRequest
from services.translation_outcome import BatchFailure, TranslationOutcome


@pytest.fixture
def request_():
    return ProcessVideoRequest(
        url="https://youtu.be/AAAAAAAAAAA",
        translate_to="zh-TW",
        generate_outline=True,
        ai_provider="openai",
    )


@pytest.fixture
def job_id():
    app_module.jobs["test-job"] = {
        "status": JobStatus.PROCESSING,
        "progress": 0,
        "history": [],
    }
    return "test-job"


def messages(job_id):
    return [event.get("message") or "" for event in app_module.jobs[job_id]["history"]]


def test_ai_complete_returns_complete_info(monkeypatch, request_, job_id):
    monkeypatch.setattr(
        app_module.ai_translator,
        "translate_batch",
        lambda *args, **kwargs: TranslationOutcome(texts=["T:a", "T:b"]),
    )

    texts, provider, info = app_module.translate_subtitle_texts(
        ["a", "b"], "en", request_, job_id
    )

    assert texts == ["T:a", "T:b"]
    assert provider == "openai"
    assert info["status"] == "complete"
    assert info["provider"] == "openai"


def test_ai_partial_marks_untranslated_and_warns(monkeypatch, request_, job_id):
    outcome = TranslationOutcome(
        texts=["T:a", "b"],
        failures=[BatchFailure(batch_index=2, start=1, end=2, attempts=3, error="boom")],
    )
    monkeypatch.setattr(
        app_module.ai_translator, "translate_batch", lambda *args, **kwargs: outcome
    )

    texts, provider, info = app_module.translate_subtitle_texts(
        ["a", "b"], "en", request_, job_id
    )

    assert texts == ["T:a", "b"]
    assert provider == "openai"
    assert info["status"] == "partial"
    assert info["untranslated_count"] == 1
    assert info["untranslated_indices"] == [1]
    assert info["failed_batches"] == 1
    assert any("保留原文" in message for message in messages(job_id))


def test_partial_info_counts_only_attempted_batches(monkeypatch, request_, job_id):
    """永久性錯誤後補記的「跳過」範圍不應算成失敗批次。"""
    outcome = TranslationOutcome(
        texts=["a", "b", "c"],
        failures=[
            BatchFailure(batch_index=1, start=0, end=1, attempts=1, error="401"),
            BatchFailure(batch_index=2, start=1, end=3, attempts=0, error="skipped"),
        ],
        aborted=True,
    )
    monkeypatch.setattr(
        app_module.ai_translator, "translate_batch", lambda *args, **kwargs: outcome
    )

    _, _, info = app_module.translate_subtitle_texts(["a", "b", "c"], "en", request_, job_id)

    assert info["failed_batches"] == 1
    assert info["untranslated_count"] == 3
    assert info["aborted"] is True


def test_ai_exception_falls_back_to_google_even_if_google_partially_fails(
    monkeypatch, request_, job_id
):
    def ai_boom(*args, **kwargs):
        raise ValueError("OPENAI_API_KEY not configured")

    google_outcome = TranslationOutcome(
        texts=["g", "b"],
        failures=[BatchFailure(batch_index=2, start=1, end=2, attempts=3, error="429")],
    )
    monkeypatch.setattr(app_module.ai_translator, "translate_batch", ai_boom)
    monkeypatch.setattr(
        app_module.translator, "batch_translate", lambda *args, **kwargs: google_outcome
    )

    texts, provider, info = app_module.translate_subtitle_texts(
        ["a", "b"], "en", request_, job_id
    )

    assert texts == ["g", "b"]
    assert provider == "google"
    assert info["status"] == "partial"
    assert info["provider"] == "google"
    assert info["untranslated_indices"] == [1]


def test_google_complete_returns_complete_info(monkeypatch, request_, job_id):
    monkeypatch.setattr(app_module.ai_translator, "translate_batch", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("down")))
    monkeypatch.setattr(
        app_module.translator,
        "batch_translate",
        lambda *args, **kwargs: TranslationOutcome(texts=["g1", "g2"]),
    )

    texts, provider, info = app_module.translate_subtitle_texts(
        ["a", "b"], "en", request_, job_id
    )

    assert texts == ["g1", "g2"]
    assert provider == "google"
    assert info == {"provider": "google", "status": "complete"}


def test_invalidate_translation_meta_removes_file(tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, "SUBTITLE_DIR", tmp_path)
    meta = tmp_path / "vid.zh-TW.translated.meta.json"
    meta.write_text("{}", encoding="utf-8")

    app_module.invalidate_translation_meta("vid", "zh-TW")
    assert not meta.exists()

    # 不存在時不得丟錯
    app_module.invalidate_translation_meta("vid", "zh-TW")


def test_partial_result_is_not_a_full_cache_hit():
    assert app_module.is_partial_translation({"translation": {"status": "partial"}}) is True
    assert app_module.is_partial_translation({"translation": {"status": "complete"}}) is False
    assert app_module.is_partial_translation({}) is False
    assert app_module.is_partial_translation(None) is False
