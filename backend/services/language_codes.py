"""語言識別碼正規化。

Whisper 回傳的是語言「名稱」（實測 Groq 回 `Chinese`、OpenAI 文件為英文名），
舊流程直接把它當 `source_lang`、檔名與翻譯快取鍵。這會造成：

- 檔名變成 `{video}.Chinese.srt`，與 `.zh.srt` 並存；
- `deep_translator` 不接受 `Chinese` 或 `zh`，AI 翻譯失敗時 Google 退路必壞；
- 快取鍵隨大小寫／名稱不同而分裂。

這個模組是唯一的正規化入口：對外一律用 ISO 639-1（`zh`、`en`、`ja`…），
需要餵給 Google 時再經 `to_google_source()` 映射。未知語言保留原字串，
避免檔名或 prompt 掉字。
"""

# 語言名稱／變體 → ISO 639-1。
LANGUAGE_ALIASES = {
    "chinese": "zh",
    "mandarin": "zh",
    "chinese (simplified)": "zh",
    "chinese (traditional)": "zh",
    "zh": "zh",
    "zh-cn": "zh",
    "zh-tw": "zh",
    "zh-hans": "zh",
    "zh-hant": "zh",
    "english": "en",
    "japanese": "ja",
    "korean": "ko",
    "spanish": "es",
    "french": "fr",
    "german": "de",
    "russian": "ru",
    "portuguese": "pt",
    "italian": "it",
    "arabic": "ar",
    "hindi": "hi",
    "thai": "th",
    "vietnamese": "vi",
    "indonesian": "id",
    "turkish": "tr",
    "dutch": "nl",
    "polish": "pl",
    "ukrainian": "uk",
}

# deep_translator 對中文只接受 zh-CN / zh-TW / 'chinese (simplified)' 等，
# 裸 'zh' 會丟 LanguageNotSupportedException。
GOOGLE_SOURCE_OVERRIDES = {
    "zh": "zh-CN",
}


def normalize_language(value) -> str:
    """回傳 ISO 639-1 代碼；未知語言保留原字串；空值回 `auto`。"""
    raw = (value or "").strip()
    if not raw:
        return "auto"
    key = raw.lower()
    if key in LANGUAGE_ALIASES:
        return LANGUAGE_ALIASES[key]
    if key.isalpha() and 2 <= len(key) <= 3:
        return key
    return raw


def to_google_source(value) -> str:
    """轉成 deep_translator 可接受的來源語言代碼。"""
    code = normalize_language(value)
    return GOOGLE_SOURCE_OVERRIDES.get(code, code)


def is_language_code_like(value) -> bool:
    """判斷檔名中的語言片段是否像代碼（`en`、`zh-Hant`）而非名稱（`Chinese`）。

    只有名稱形式能確定來自 Whisper；代碼形式可能是 YouTube 下載的字幕，
    不能拿來當 Whisper 轉錄結果沿用。
    """
    raw = (value or "").strip()
    if not raw:
        return False
    if "-" in raw or "_" in raw:
        return True
    return raw.isalpha() and len(raw) <= 3
