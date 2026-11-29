"""Google 翻譯路徑的失敗語意測試（不發網路請求）。"""
import pytest

import services.translator as translator_module
from services.translator import TranslationService
from services.translation_outcome import MAX_ATTEMPTS, TranslationOutcome


@pytest.fixture
def sleep_calls():
    return []


@pytest.fixture
def service(sleep_calls):
    return TranslationService(sleep=sleep_calls.append)


def test_translate_text_raises_instead_of_returning_original(monkeypatch, service):
    """額度用盡（429）時必須讓呼叫端知道，不能再回原文假裝成功。"""

    class QuotaExceeded:
        def translate(self, text):
            raise RuntimeError("429 Too Many Requests")

    monkeypatch.setattr(translator_module, "GoogleTranslator", lambda **kwargs: QuotaExceeded())

    with pytest.raises(RuntimeError):
        service.translate_text("hello", "en", "zh-TW")


def test_batch_translate_keeps_original_and_marks_failure(monkeypatch, service, sleep_calls):
    def fake_translate(text, source_lang, target_lang):
        if text == "bad":
            raise ConnectionError("connection reset by peer")
        return f"T:{text}"

    monkeypatch.setattr(service, "translate_text", fake_translate)

    outcome = service.batch_translate(["ok", "bad", "ok2"], "en", "zh-TW", delay=0)

    assert isinstance(outcome, TranslationOutcome)
    assert outcome.texts == ["T:ok", "bad", "T:ok2"]
    assert outcome.untranslated_indices == [1]
    assert outcome.failures[0].attempts == MAX_ATTEMPTS
    assert len(sleep_calls) == MAX_ATTEMPTS - 1


def test_quota_error_stops_remaining_texts(monkeypatch, service, sleep_calls):
    """Google 額度用盡時必須立刻停止，不能對剩餘段落逐段猛打。"""
    calls = []

    def fake_translate(text, source_lang, target_lang):
        calls.append(text)
        raise RuntimeError("429 Too Many Requests")

    monkeypatch.setattr(service, "translate_text", fake_translate)

    outcome = service.batch_translate(["a", "b", "c"], "en", "zh-TW", delay=0)

    assert calls == ["a"]  # 只嘗試第一段
    assert sleep_calls == []  # 額度錯誤不重試
    assert outcome.aborted is True
    assert outcome.texts == ["a", "b", "c"]
    assert outcome.untranslated_indices == [0, 1, 2]
    assert outcome.untranslated_count == 3


def test_batch_translate_retries_then_succeeds(monkeypatch, service, sleep_calls):
    calls = {"n": 0}

    def fake_translate(text, source_lang, target_lang):
        if text == "flaky":
            calls["n"] += 1
            if calls["n"] < 2:
                raise ConnectionError("connection reset by peer")
            return "T:flaky"
        return f"T:{text}"

    monkeypatch.setattr(service, "translate_text", fake_translate)

    outcome = service.batch_translate(["flaky"], "en", "zh-TW", delay=0)

    assert calls["n"] == 2
    assert outcome.texts == ["T:flaky"]
    assert outcome.is_partial is False
    assert sleep_calls == [1]


def test_batch_translate_skips_blank_texts_and_reports_progress(monkeypatch, service):
    monkeypatch.setattr(service, "translate_text", lambda text, s, t: f"T:{text}")
    percents = []

    outcome = service.batch_translate(
        ["a", "   ", "b"], "en", "zh-TW", delay=0, progress_callback=percents.append
    )

    assert outcome.texts == ["T:a", "   ", "T:b"]
    assert outcome.is_partial is False
    assert percents == [pytest.approx(100 / 3), 100.0]
