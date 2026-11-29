"""重試次數與退避可由環境變數調整（#12）。

暫停與否取決於外部服務的行為：短暫斷線重試有效，但退避時間太長會讓
job 卡住。提供 `TRANSLATION_MAX_ATTEMPTS` 與 `TRANSLATION_RETRY_BACKOFF`
讓部署端調整，預設維持 3 次、1s／2s。
"""
import pytest

from services.translation_outcome import (
    MAX_ATTEMPTS,
    RETRY_BACKOFF_SECONDS,
    resolve_max_attempts,
    resolve_retry_backoff,
    run_with_retries,
)


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    monkeypatch.delenv("TRANSLATION_MAX_ATTEMPTS", raising=False)
    monkeypatch.delenv("TRANSLATION_RETRY_BACKOFF", raising=False)


class TestMaxAttempts:
    def test_default_when_unset(self):
        assert resolve_max_attempts() == MAX_ATTEMPTS == 3

    @pytest.mark.parametrize("value, expected", [("1", 1), ("2", 2), ("5", 5), ("10", 10)])
    def test_valid_values(self, monkeypatch, value, expected):
        monkeypatch.setenv("TRANSLATION_MAX_ATTEMPTS", value)
        assert resolve_max_attempts() == expected

    @pytest.mark.parametrize("value", ["", "  ", "0", "-1", "11", "abc", "2.5"])
    def test_invalid_values_fall_back(self, monkeypatch, value):
        monkeypatch.setenv("TRANSLATION_MAX_ATTEMPTS", value)
        assert resolve_max_attempts() == MAX_ATTEMPTS


class TestRetryBackoff:
    def test_default_when_unset(self):
        assert resolve_retry_backoff() == RETRY_BACKOFF_SECONDS == (1, 2)

    @pytest.mark.parametrize(
        "value, expected",
        [("0", (0.0,)), ("0.5,0.5", (0.5, 0.5)), ("1, 2 ,3", (1.0, 2.0, 3.0)), ("60", (60.0,))],
    )
    def test_valid_values(self, monkeypatch, value, expected):
        monkeypatch.setenv("TRANSLATION_RETRY_BACKOFF", value)
        assert resolve_retry_backoff() == expected

    @pytest.mark.parametrize("value", ["", "  ", "abc", "1,x", "-1", "1,,2", "61", "1,61"])
    def test_invalid_values_fall_back(self, monkeypatch, value):
        monkeypatch.setenv("TRANSLATION_RETRY_BACKOFF", value)
        assert resolve_retry_backoff() == RETRY_BACKOFF_SECONDS


class TestRunWithRetriesUsesEnv:
    def test_attempts_follow_env(self, monkeypatch):
        monkeypatch.setenv("TRANSLATION_MAX_ATTEMPTS", "2")
        sleeps = []
        calls = {"n": 0}

        def call():
            calls["n"] += 1
            raise ConnectionError("reset")

        value, attempts, error = run_with_retries(call, sleep=sleeps.append)

        assert value is None
        assert attempts == 2
        assert calls["n"] == 2
        assert len(sleeps) == 1

    def test_backoff_follows_env(self, monkeypatch):
        monkeypatch.setenv("TRANSLATION_RETRY_BACKOFF", "0,0")
        sleeps = []
        calls = {"n": 0}

        def call():
            calls["n"] += 1
            if calls["n"] < 3:
                raise ConnectionError("reset")
            return "ok"

        value, attempts, _ = run_with_retries(call, sleep=sleeps.append)

        assert value == "ok"
        assert attempts == 3
        assert sleeps == [0.0, 0.0]
