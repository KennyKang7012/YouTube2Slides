"""翻譯結果型別與重試／額度用盡策略（AI 與 Google 共用）。

設計原則：批次失敗不得靜默回原文後假裝成功。
- 暫時性錯誤（連線中斷等）重試 `MAX_ATTEMPTS` 次。
- 永久性錯誤（額度用盡 429、金鑰無效 401/403、未設定金鑰）不重試，
  並讓呼叫端中止後續批次，避免對已耗盡的額度連續猛打。
"""
import os
import time
from dataclasses import dataclass, field
from typing import Callable, List, Optional, Tuple

MAX_ATTEMPTS = 3
RETRY_BACKOFF_SECONDS = (1, 2)

# 可調上限：避免誤設造成 job 長時間卡住或對外部服務猛打。
MAX_ATTEMPTS_LIMIT = 10
MAX_BACKOFF_SECONDS = 60.0

# 永久性錯誤的特徵字串（比對例外訊息，全部轉小寫後比對）。
# 429 在 Google 與多數供應商都代表額度用盡，重試無效。
PERMANENT_ERROR_MARKERS = (
    "quota",
    "429",
    "too many requests",
    "rate limit",
    "invalid api key",
    "incorrect api key",
    "api key not configured",
    "unauthorized",
    "401",
    "403",
)


@dataclass
class BatchFailure:
    """一段連續索引的翻譯失敗：原文被保留。"""

    batch_index: int
    start: int
    end: int  # exclusive
    attempts: int
    error: str


@dataclass
class TranslationOutcome:
    """翻譯結果：`texts` 長度必定等於輸入長度，失敗段落保留原文。"""

    texts: List[str]
    failures: List[BatchFailure] = field(default_factory=list)
    aborted: bool = False  # 因永久性錯誤提前中止剩餘批次

    @property
    def is_partial(self) -> bool:
        return bool(self.failures)

    @property
    def untranslated_indices(self) -> List[int]:
        return [i for failure in self.failures for i in range(failure.start, failure.end)]

    @property
    def untranslated_count(self) -> int:
        return sum(failure.end - failure.start for failure in self.failures)


def resolve_max_attempts() -> int:
    """讀 `TRANSLATION_MAX_ATTEMPTS`（1–10）；未設定或非法值回預設 3。"""
    raw = (os.getenv("TRANSLATION_MAX_ATTEMPTS") or "").strip()
    if not raw:
        return MAX_ATTEMPTS
    try:
        value = int(raw)
    except ValueError:
        print(
            f"[Translation] Invalid TRANSLATION_MAX_ATTEMPTS={raw!r}; "
            f"using {MAX_ATTEMPTS}"
        )
        return MAX_ATTEMPTS
    if not 1 <= value <= MAX_ATTEMPTS_LIMIT:
        print(
            f"[Translation] TRANSLATION_MAX_ATTEMPTS out of range ({value}); "
            f"using {MAX_ATTEMPTS}"
        )
        return MAX_ATTEMPTS
    return value


def resolve_retry_backoff() -> Tuple[float, ...]:
    """讀 `TRANSLATION_RETRY_BACKOFF`（逗號分隔秒數，0–60）；非法值回 (1, 2)。"""
    raw = (os.getenv("TRANSLATION_RETRY_BACKOFF") or "").strip()
    if not raw:
        return RETRY_BACKOFF_SECONDS
    try:
        values = tuple(float(part.strip()) for part in raw.split(","))
    except ValueError:
        print(
            f"[Translation] Invalid TRANSLATION_RETRY_BACKOFF={raw!r}; "
            f"using {RETRY_BACKOFF_SECONDS}"
        )
        return RETRY_BACKOFF_SECONDS
    if not values or any(value < 0 or value > MAX_BACKOFF_SECONDS for value in values):
        print(
            f"[Translation] TRANSLATION_RETRY_BACKOFF out of range ({raw!r}); "
            f"using {RETRY_BACKOFF_SECONDS}"
        )
        return RETRY_BACKOFF_SECONDS
    return values


def error_text(error: BaseException) -> str:
    return f"{type(error).__name__}: {error}"


def is_permanent_error(error: BaseException) -> bool:
    """額度用盡、金鑰無效等重試也不會好的錯誤。"""
    message = str(error).lower()
    return any(marker in message for marker in PERMANENT_ERROR_MARKERS)


def run_with_retries(
    call: Callable[[], object],
    *,
    attempts: Optional[int] = None,
    backoff: Optional[Tuple[float, ...]] = None,
    sleep: Callable[[float], None] = time.sleep,
    should_retry: Callable[[BaseException], bool] = lambda error: not is_permanent_error(error),
) -> Tuple[Optional[object], int, Optional[BaseException]]:
    """呼叫 `call()` 直到成功或額度用盡。

    `attempts`／`backoff` 未指定時讀環境變數（`TRANSLATION_MAX_ATTEMPTS`、
    `TRANSLATION_RETRY_BACKOFF`），預設 3 次、退避 1s／2s。

    Returns:
        (value, attempts_used, last_error)；成功時 error 為 None。
    """
    if attempts is None:
        attempts = resolve_max_attempts()
    if backoff is None:
        backoff = resolve_retry_backoff()

    last_error: Optional[BaseException] = None
    used = 0
    for attempt in range(1, attempts + 1):
        used = attempt
        try:
            return call(), used, None
        except Exception as error:  # noqa: BLE001 - 由呼叫端決定如何呈現
            last_error = error
            if not should_retry(error):
                break
            if attempt < attempts:
                delay = backoff[min(attempt - 1, len(backoff) - 1)]
                sleep(delay)
    return None, used, last_error
