"""API key 形狀檢查。

`.env.example` 的佔位字串（例如 `your_openai_api_key_here`）在舊流程會被當成
「已設定」，`/api/ai-providers` 於是回報該 provider 可用，實際呼叫才失敗
（見 `docs/TODO.md` #9）。

取捨：**只排除明顯的佔位字串，不強制檢查 provider 前綴**。自架的 OpenAI 相容
gateway 常用 `local-...` 之類的自訂 key，若硬性要求 `sk-`／`AIza`／`gsk_`
會把可用的設定誤判成未設定，那比漏報更糟。
"""

# 比對前會轉小寫；命中任一即視為佔位字串。
PLACEHOLDER_MARKERS = (
    "your_",
    "your-",
    "_here",
    "-here",
    "example",
    "placeholder",
    "changeme",
    "replace_me",
    "replace-me",
    "xxx",
    "<",
    ">",
)


def is_placeholder_key(value) -> bool:
    """空值或明顯的範例／佔位字串。"""
    raw = (value or "").strip()
    if not raw:
        return True
    lowered = raw.lower()
    return any(marker in lowered for marker in PLACEHOLDER_MARKERS)


def is_configured_key(value, provider: str = None) -> bool:
    """判斷 key 是否值得視為「已設定」。

    `provider` 目前只用於未來擴充（例如要加入 provider 專屬規則），
    不影響判斷結果。
    """
    raw = (value or "").strip()
    if not raw:
        return False
    return not is_placeholder_key(raw)
