"""TranslationOutcome / 重試策略的單元測試（離線，不需金鑰）。"""
import pytest

from services.translation_outcome import (
    MAX_ATTEMPTS,
    RETRY_BACKOFF_SECONDS,
    BatchFailure,
    TranslationOutcome,
    is_permanent_error,
    run_with_retries,
)


def test_outcome_without_failures_is_complete():
    outcome = TranslationOutcome(texts=["a", "b"])
    assert outcome.is_partial is False
    assert outcome.untranslated_indices == []
    assert outcome.untranslated_count == 0


def test_outcome_exposes_failed_ranges():
    outcome = TranslationOutcome(
        texts=["a", "b", "c", "d", "e"],
        failures=[BatchFailure(batch_index=2, start=2, end=4, attempts=3, error="boom")],
    )
    assert outcome.is_partial is True
    assert outcome.untranslated_indices == [2, 3]
    assert outcome.untranslated_count == 2


def test_run_with_retries_returns_first_success_without_sleeping():
    sleeps = []
    calls = []

    def call():
        calls.append(1)
        return "ok"

    value, attempts, error = run_with_retries(call, sleep=sleeps.append)
    assert (value, attempts, error) == ("ok", 1, None)
    assert sleeps == []
    assert len(calls) == 1


def test_run_with_retries_retries_transient_errors_with_backoff():
    sleeps = []
    calls = {"n": 0}

    def call():
        calls["n"] += 1
        if calls["n"] < 3:
            raise ConnectionError("connection reset by peer")
        return "ok"

    value, attempts, error = run_with_retries(call, sleep=sleeps.append)
    assert (value, attempts, error) == ("ok", 3, None)
    assert sleeps == list(RETRY_BACKOFF_SECONDS)


def test_run_with_retries_exhausts_and_returns_last_error():
    sleeps = []

    def call():
        raise ConnectionError("still failing")

    value, attempts, error = run_with_retries(call, sleep=sleeps.append)
    assert value is None
    assert attempts == MAX_ATTEMPTS
    assert isinstance(error, ConnectionError)
    assert str(error) == "still failing"
    assert len(sleeps) == MAX_ATTEMPTS - 1


def test_quota_error_is_not_retried():
    """429／額度用盡重試無效，必須立即放棄並把錯誤往上報。"""
    sleeps = []
    calls = {"n": 0}

    def call():
        calls["n"] += 1
        raise RuntimeError("429 Too Many Requests")

    value, attempts, error = run_with_retries(call, sleep=sleeps.append)
    assert value is None
    assert attempts == 1
    assert calls["n"] == 1
    assert sleeps == []
    assert is_permanent_error(error) is True
