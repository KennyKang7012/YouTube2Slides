"""translate_batch 失敗語意的單元測試（打樁 provider，不發網路請求）。

目的：鎖定「批次失敗不得靜默回原文」的契約。
"""
import pytest

from services.ai_outline import AIProvider
from services.ai_translator import AITranslationService
from services.translation_outcome import MAX_ATTEMPTS, TranslationOutcome


@pytest.fixture
def sleep_calls():
    return []


@pytest.fixture
def service(sleep_calls):
    return AITranslationService(sleep=sleep_calls.append)


def stub_openai(monkeypatch, service, handler):
    monkeypatch.setattr(service, "_translate_with_openai", handler)


def test_success_returns_outcome_without_retries(monkeypatch, service, sleep_calls):
    calls = []

    def handler(texts, *args, **kwargs):
        calls.append(list(texts))
        return [f"T:{t}" for t in texts]

    stub_openai(monkeypatch, service, handler)

    outcome = service.translate_batch(
        ["a", "b"], "en", "zh-TW", AIProvider.OPENAI, api_key="k"
    )

    assert isinstance(outcome, TranslationOutcome)
    assert outcome.texts == ["T:a", "T:b"]
    assert outcome.is_partial is False
    assert len(calls) == 1
    assert sleep_calls == []


def test_empty_input_returns_empty_outcome(service):
    outcome = service.translate_batch([], "en", "zh-TW", AIProvider.OPENAI, api_key="k")
    assert outcome.texts == []
    assert outcome.is_partial is False


def test_retries_then_succeeds(monkeypatch, service, sleep_calls):
    calls = {"n": 0}

    def handler(texts, *args, **kwargs):
        calls["n"] += 1
        if calls["n"] < 3:
            raise ConnectionError("connection reset by peer")
        return [f"T:{t}" for t in texts]

    stub_openai(monkeypatch, service, handler)

    outcome = service.translate_batch(
        ["a"], "en", "zh-TW", AIProvider.OPENAI, api_key="k"
    )

    assert calls["n"] == 3
    assert outcome.texts == ["T:a"]
    assert outcome.is_partial is False
    assert sleep_calls == [1, 2]


def test_all_attempts_fail_keeps_original_and_reports_range(
    monkeypatch, service, sleep_calls
):
    def handler(texts, *args, **kwargs):
        raise ConnectionError("connection reset by peer")

    stub_openai(monkeypatch, service, handler)

    texts = ["line0", "line1", "line2"]
    outcome = service.translate_batch(
        texts, "en", "zh-TW", AIProvider.OPENAI, api_key="bad"
    )

    assert outcome.texts == texts
    assert outcome.is_partial is True
    assert outcome.untranslated_indices == [0, 1, 2]
    assert outcome.failures[0].attempts == MAX_ATTEMPTS
    assert "connection reset by peer" in outcome.failures[0].error
    assert len(sleep_calls) == MAX_ATTEMPTS - 1


def test_quota_error_stops_remaining_batches(monkeypatch, service, sleep_calls):
    """額度用盡時不得把剩下的批次一批批打光，必須一次中止。"""
    calls = []

    def handler(texts, *args, **kwargs):
        calls.append(texts[0][:1])
        raise RuntimeError("429 Too Many Requests")

    stub_openai(monkeypatch, service, handler)

    texts = ["A" * 600, "B" * 600, "C" * 600]
    outcome = service.translate_batch(
        texts, "en", "zh-TW", AIProvider.OPENAI, api_key="k"
    )

    assert calls == ["A"]  # 只有第一批實際發出請求
    assert sleep_calls == []  # 額度錯誤不重試
    assert outcome.aborted is True
    assert outcome.texts == texts
    assert outcome.untranslated_indices == [0, 1, 2]
    assert outcome.failures[0].attempts == 1
    assert "skipped after permanent error" in outcome.failures[1].error


def test_count_mismatch_is_treated_as_failure(monkeypatch, service):
    calls = {"n": 0}

    def handler(texts, *args, **kwargs):
        calls["n"] += 1
        return ["only one translation"]

    stub_openai(monkeypatch, service, handler)

    outcome = service.translate_batch(
        ["a", "b"], "en", "zh-TW", AIProvider.OPENAI, api_key="k"
    )

    assert calls["n"] == MAX_ATTEMPTS
    assert outcome.texts == ["a", "b"]
    assert outcome.is_partial is True
    assert outcome.untranslated_indices == [0, 1]


def test_count_mismatch_is_retried_and_can_recover(monkeypatch, service):
    responses = iter([["only one"], ["T:a", "T:b"]])

    def handler(texts, *args, **kwargs):
        return next(responses)

    stub_openai(monkeypatch, service, handler)

    outcome = service.translate_batch(
        ["a", "b"], "en", "zh-TW", AIProvider.OPENAI, api_key="k"
    )

    assert outcome.texts == ["T:a", "T:b"]
    assert outcome.is_partial is False


def test_only_failed_batch_is_marked_untranslated(monkeypatch, service):
    """長文本會切成多批；只有第二批失敗時，第一批翻譯必須保留。"""

    def handler(texts, *args, **kwargs):
        if texts[0].startswith("B"):
            raise RuntimeError("batch B down")
        return [f"T:{t}" for t in texts]

    stub_openai(monkeypatch, service, handler)

    texts = ["A" * 600, "B" * 600, "C" * 600]
    outcome = service.translate_batch(
        texts, "en", "zh-TW", AIProvider.OPENAI, api_key="k"
    )

    assert len(outcome.failures) == 1
    assert outcome.untranslated_indices == [1]
    assert outcome.texts[0] == f"T:{texts[0]}"
    assert outcome.texts[1] == texts[1]
    assert outcome.texts[2] == f"T:{texts[2]}"


def test_config_error_raises_before_any_batch(monkeypatch, service):
    """前置設定錯誤（Ollama 模型未指定）必須直接拋出，不進重試。"""
    monkeypatch.delenv("OLLAMA_DEFAULT_MODEL", raising=False)
    monkeypatch.delenv("OLLAMA_CLOUD_ONLY", raising=False)
    called = []
    monkeypatch.setattr(
        service, "_translate_with_ollama", lambda *a, **k: called.append(1) or []
    )

    with pytest.raises(ValueError):
        service.translate_batch(["a"], "en", "zh-TW", AIProvider.OLLAMA, model=None)

    assert called == []
