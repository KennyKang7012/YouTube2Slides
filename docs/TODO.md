# 待辦追蹤（TODO）

最後更新：2026-12-13
維護方式：完成一項就把狀態改為 ✅，並補上 commit／PR；**不要刪除已完成項目**，保留追蹤歷史。

狀態：✅ 已完成 ／ 🔄 進行中 ／ ⏸ 需決策 ／ ⬜ 待辦

## 總覽

| 狀態 | # | 項目 | 優先 |
|:--:|:--:|---|---|
| ✅ | 1 | 舊結果沒有 `translation` 欄位仍被當完整快取命中 | P1 |
| ✅ | 3 | `translate_subtitle_segments()` 仍吞錯（死路徑） | P1 |
| ✅ | 13 | 測試覆蓋缺口（快取判斷） | P3 |
| ✅ | 2 | Whisper 語言名稱正規化（僅 L1，OpenCC 另列 #14/#15） | P1 |
| ⏸ | 14 | 翻譯輸出套 OpenCC（L2） | P2 |
| ✅ | 15 | 原始字幕套 OpenCC 另存（L3） | P2 |
| ✅ | 16 | 代碼形式的 Whisper 字幕不自動沿用 | P2 |
| ✅ | 17 | Whisper 輸出與 YouTube 字幕同名覆寫（`.en.srt`） | P1 |
| ✅ | 4 | `compress_frame` 固定 1280 寬上限 | P2 |
| ✅ | 5 | 切換歷史結果時 `currentSlide` 不重置 | P2 |
| ✅ | 6 | 「重置設定」漏清 Whisper 三欄 | P2 |
| ✅ | 7 | Ollama 模型清單硬寫 `localhost:8000` | P2 |
| ✅ | 8 | Ollama 選模型的競態（送出舊 provider 的模型名） | P2 |
| ✅ | 9 | `/api/ai-providers` 把佔位字串視為已設定 | P3 |
| ✅ | 10 | Production build 尚未乾淨重跑 | P3 |
| ✅ | 18 | 清理 eslint 未使用變數，讓 `CI=true` build 也能通過 | P3 |
| ✅ | 11 | README 未記載 `/api/translate` 的 400 行為 | P3 |
| ✅ | 12 | 重試參數不可配置 | P3 |
| ✅ | 19 | 字幕 XSS：`dangerouslySetInnerHTML`（R1） | P0 |
| ✅ | 20 | yt-dlp URL 白名單／SSRF（R2） | P0 |
| ✅ | 21 | `/storage` 暴露完整影片與結果（R3） | P1 |
| ✅ | 22 | CORS wildcard ＋ credentials（R9） | P2 |
| ✅ | 23 | 字幕解析共享狀態（R4） | P1 |
| ✅ | 24 | 同影片並行覆寫（R6） | P1 |
| ✅ | 25 | 刪除與處理競態（R8） | P2 |
| ✅ | 26 | ffmpeg 失敗造成字幕／畫面錯位（R5） | P1 |
| ✅ | 27 | full-cache 不檢查影格存在（R7） | P2 |
| ✅ | 28 | ffprobe 字串 `eval()`（R10） | P2 |
| ✅ | 29 | 快取翻譯 metadata 遺失（R11） | P3 |
| ✅ | 30 | `TRANSLATION_SIGNATURE_KEYS` 死碼（R12） | P3 |
| ✅ | 31 | Whisper glossary prompt（`WHISPER_GLOSSARY`） | P2 |
| ✅ | 32 | Whisper glossary 後處理替換表（`WHISPER_GLOSSARY_REPLACEMENTS`） | P2 |
| ✅ | 33 | Per-video 替換表（`storage/glossary/{video_id}.json`） | P2 |
| ✅ | 34 | Whisper manual revision 保護與覆寫前備份 | P1 |
| ✅ | 35 | 背景處理鎖改為 per-video（不同影片可並行） | P2 |
| ✅ | 36 | Ollama 思考模型大綱被 `num_predict` 截斷 | P1 |

---

## 已完成基線（對照用，不需重做）

| 項目 | 出處 |
|---|---|
| 翻譯批次失敗標記 `partial`、429 不重試、partial 不進快取 | PR #7（`e564915`） |
| AI 與 Google 兩條翻譯路徑統一 `TranslationOutcome` | PR #7 |
| 分層快取（signature／partial 重跑／force 重翻／frames 分資料夾） | PR #2 |
| 完整重跑清除同畫質殘留 frame | PR #3 |
| 單筆刪除同步清除本地歷史 | PR #4 |
| 1080p 下載降質、Whisper 422、導覽按鈕跳動 | PR #1 |
| Ollama 雲端模型政策、OpenAI Responses API | PR #1 |
| 文件狀態與 HEAD 時點敘述修正 | PR #5、#6 |

---

## P1

### 1. 修正前的舊結果仍被當完整快取命中 — ✅ 完成（`26dcc34`）

- **位置**：`backend/app.py`（`should_serve_full_cache`、`is_legacy_translation_result`、`TRANSLATION_META_VERSION`）
- **問題**：PR #7 之前產生的結果沒有 `translation` 欄位，翻譯可能是靜默回填的原文，但簽名相同時仍直接回「已載入完整快取結果」。
- **做法**：
  - `TRANSLATION_META_VERSION` 由 1 升到 2 → 舊翻譯 metadata 全部失效，升級後第一次請求會真的重翻。
  - 新增 `is_legacy_translation_result()`：有翻譯內容但沒有 `translation` 欄位 → 視為舊結果。
  - 完整快取判斷集中到 `should_serve_full_cache()`（簽名、partial、舊結果、`force_retranslate` 一處判定），舊結果改走 partial 重跑翻譯。
- **驗證**：`backend/tests/test_cache_decisions.py`（12 項）。實檔核對：未翻譯的 jNQ 結果 `is_legacy=False`，仍正常命中快取。
- **限制**：舊翻譯 metadata 失效是一次性成本——升級後第一次翻譯會重跑，舊的 `*.translated.srt` 會被覆寫。

### 2. Whisper 語言名稱正規化（僅 L1） — ✅ 完成（`fix/whisper-language-normalization`）

**決定**：只做 L1（正規化 + Google 來源映射），OpenCC 拆成 #14／#15 另行決定；舊檔沿用；正規化目標為 `zh`。

- **問題（已實測）**：
  - `audio_transcription.py:209` 回傳 `transcription['language']` 原名（Groq 實測回 `Chinese`），被當成檔名、`subtitles` key、`source_lang` 與翻譯快取鍵。
  - `deep_translator` 拒絕 `Chinese` 與裸 `zh`（實測 `LanguageNotSupportedException`），所以 Whisper 中文影片在 Google 退路**必定失敗**；`english`／`japanese` 反而可用。
  - 快取鍵隨大小寫／名稱分裂；`ai_translator` 的語言名稱表沒有 `zh`。
- **實作**：
  - 新增 `backend/services/language_codes.py`：`normalize_language()`（名稱→ISO 639-1，未知保留原字串，空值 `auto`）、`to_google_source()`（`zh`→`zh-CN`）、`is_language_code_like()`。
  - `audio_transcription.transcribe_video()` 在存檔前正規化，檔名變 `{video}.zh.srt`。
  - `translator.translate_text()` 送 Google 前套 `to_google_source()`；`/api/translate` 也受益。
  - `ai_translator` 的 `lang_names` 補 `zh: Chinese`。
  - 舊檔沿用：`app.find_legacy_whisper_transcript()` 只認語言**名稱**形式的檔名（`.Chinese.srt`／`.english.srt`），命中就跳過 Whisper 呼叫（省費用與時間）。
- **驗證**：`uv run pytest -q` → **72 passed**（新增 15 項）。真實 E2E：放一份 `jNQXAC9IVRw.Chinese.srt` → job 顯示「沿用既有 Whisper 字幕 (zh／…Chinese.srt)，略過重新轉錄」、`subtitles` key 為 `zh`；關閉 AI 翻譯走 Google 時，錯誤從 `LanguageNotSupportedException` 變成 `429 TooManyRequests`（代表語言驗證已通過，只剩當下 IP 被限流）。
- **殘留限制／風險**：
  - 只沿用「名稱形式」的舊檔；`.zh.srt` 這類代碼形式無法與 YouTube 字幕區分，不會自動沿用（見 #16，代價是重轉一次）。
  - `source_lang` 從 `Chinese` 變 `zh` → Whisper 影片的翻譯 metadata 不匹配，第一次會重翻（一次性）。
  - `zh → zh-CN` 是 Google 端唯一接受的簡體代碼；若實際來源其實是繁體，Google 可能先做繁→簡再翻回繁體，造成用詞走樣（尚未觀測到，列為風險）。
  - 未處理：Whisper 本身的簡體輸出（#14／#15）、轉錄錯字與時間軸。

### 3. 移除會吞錯的舊翻譯路徑 — ✅ 完成（`26dcc34`）

- **位置**：`backend/services/translator.py`
- **問題**：`translate_subtitle_segments()` 自己 `except` 後回原文；`translate_srt_file()` 只使用它。兩者都沒有 API 呼叫端，是死路徑，但留著會讓下一個人以為有第二條可用路徑。
- **做法**：兩者直接刪除（已 grep 確認 `backend/`、`frontend/` 無其他引用）。Google 相關邏輯只剩 `translate_text()`（失敗拋錯）與 `batch_translate()`（回傳 `TranslationOutcome`）。
- **驗證**：`grep -rn "translate_subtitle_segments\|translate_srt_file"` 無結果；`pytest` 39 passed。
- **限制**：若未來要提供「整檔 SRT 翻譯」功能，需以 `TranslationOutcome` 重寫，不要復活舊方法。

---

## P2

### 4. `compress_frame` 依畫質輸出寬度 — ✅ 完成（`fix/frame-width-by-quality`）

- **做法**：`frame_extractor.py` 新增 `FRAME_WIDTH_BY_QUALITY`（360→640、480→854、720→1280、1080→1920）與 `resolve_frame_width()`；`app.py` 依 `request.quality` 傳入 `max_width`。JPEG 品質維持 q85；**不放大**（來源較窄時保留原寬）。
- **量測方法**：`mNNs0mKMlF4.webm`（1920×1080、959.6s），在 5%–95% 之間等距抽 20 個時間點 → ffmpeg 抽原生 PNG → Pillow LANCZOS 縮放 → `JPEG(quality=q, optimize=True)`。

| 設定 | 平均/張 | 最小 | 最大 | 503 張總計 | 相對倍數 |
|---|---:|---:|---:|---:|---:|
| 1280 @ q85（修正前） | 123.5 KB | 59.5 KB | 216.7 KB | 1.21 GB | ×1.00 |
| **1920 @ q85（採用）** | 225.3 KB | 114.3 KB | 394.1 KB | 2.21 GB | **×1.82** |
| 1920 @ q80（替代方案） | 195.7 KB | 98.4 KB | 341.9 KB | 1.92 GB | ×1.59 |

- **對照現況**：`storage/` 總計 521 MB（frames 165 MB、videos 355 MB）。503 張的 1080p 影片若全部輸出 1920 寬，約 2.2 GB。
- **真實驗證**：jNQ（`jNQXAC9IVRw`）以 1080p 處理，實際下載為 **1440×1080**（該片源的 1080p 格式寬度只有 1440），輸出 `1440×1080`、平均 121.3 KB → 證明不會放大。
- **過程中抓到的 bug**：`app.py` 以實例呼叫 `frame_extractor.resolve_frame_width()`，函式其實在模組層 → `AttributeError`、job failed。改為 `from ... import resolve_frame_width` 後通過；單元測試只驗函式本身，沒有覆蓋 wiring，這是測試缺口。
- **品質可調**：`FRAME_JPEG_QUALITY`（1–100，預設 85）由 `resolve_frame_quality()` 讀取，非法值回 85；`app.frame_compression_settings(quality)` 同時回傳寬度與品質（這個 seam 有測試，避免再次出現 wiring 錯接）。實測 jNQ 1080p：q85 平均 121.3 KB／張、q80 平均 113.9 KB／張（此片細節少，約 −6%；mNNs 上約 −13%）。
- **風險**：
  - storage ×1.82（1080p）。在意空間可設 `FRAME_JPEG_QUALITY=80`（×1.59）或維持 720p。
  - 修正前的 1080p 結果沿用的是舊 1280 寬影格，需 `force_retranslate` 或清除快取才會重生。
  - 不是所有「1080p」來源都是 1920 寬（例如 jNQ 只有 1440）；寬度上限是上限，不是保證。

### 5. 切換歷史結果時 `currentSlide` 不重置 — ✅ 完成（`d4a2470`）

- **做法**：新增 `frontend/src/utils/slideKey.js`，`App.js` 以 `key={slideViewerKey(result)}` 讓 SlideViewer 在切換結果時重新掛載（key 由 video_id＋cache signature 組成，舊結果沒有 signature 時用 processing_time／frames 區分）。
- **驗證（playwright）**：開 503 張結果停在 `11/503` → 切到 jNQ → 顯示 `1/6`，主圖載入成功（`naturalWidth > 0`）。

### 6. 「重置設定」漏清 Whisper 三欄 — ✅ 完成（`d4a2470`）

- **做法**：`getDefaultSettings()` 補 `useAiTranscription`／`whisperProvider`／`whisperApiKey`；`handleClearSettings()` 一併重置這三欄。
- **驗證（playwright）**：勾選 AI 字幕、Groq、填入金鑰 → 按重置並確認 dialog → 勾選變 false、`.ai-config-section` 消失；再次勾選時 provider 回到 `openai`、金鑰為空。

### 7. Ollama 模型清單硬寫 `http://localhost:8000` — ✅ 完成（`d4a2470`）

- **做法**：`api.js` 匯出 `API_BASE_URL` 與 `getOllamaModelsUrl()`；`VideoInput` 改用它，跟隨 `REACT_APP_API_URL`。
- **驗證**：jest 測試涵蓋預設值與環境變數覆寫；playwright 實測選 Ollama 時請求為 `http://localhost:8000/api/ollama/models`、200、5 個模型。

### 8. Ollama 選模型的競態 — ✅ 完成（`fix/ollama-model-race`）

- **做法**：`handleSubmit()` 在送出前擋下三種狀態——清單載入中、沒有可用模型、`aiModel` 不在清單內，各給明確提示；`handleProviderChange('ollama')` 本來就會先清空 `aiModel`，這次補上送出端的防線，不再送 `ai_model:null` 或前一個 provider 的模型名。
- **驗證**：
  - 元件測試 3 項：載入中擋下、載入後送出第一個模型、無模型擋下。
  - playwright 實測（把 `/api/ollama/models` 延遲 3 秒）：填 URL、選 Ollama、立刻按送出 → 提示「Ollama 模型清單載入中，請稍候再送出」，`/api/video/process` **請求數 0**；3 秒後清單載入，模型欄顯示 `deepseek-v4.1-flash:cloud`、共 5 個選項。
  - 前端測試 20 passed。
- **限制**：只在 UI 層擋；直接呼叫 API 仍可送 `ai_model:null`，後端會回退 `OLLAMA_DEFAULT_MODEL`（既有行為）。

---

## P3

### 9. `/api/ai-providers` 把佔位字串視為已設定 — ✅ 完成（`fix/provider-placeholder-detection`）

- **做法**：新增 `backend/services/ai_keys.py`（`is_placeholder_key()`／`is_configured_key()`），`get_available_providers()` 改用它。佔位判斷包含空值、`your_*_key_here`、`_here`、`example`、`placeholder`、`changeme`、`replace_me`、`xxx`、`<...>`。
- **刻意不強制前綴檢查**：自架的 OpenAI 相容 gateway 常用 `local-...` 自訂 key，硬性要求 `sk-`／`AIza`／`gsk_` 會把可用設定誤判成未設定。原方案 A 提到的前綴檢查因此只作為「未來擴充」保留，不影響結果。
- **驗證**：
  - 22 項單元測試（佔位清單、真實 key 形狀、自訂 gateway key、provider 清單組合）。
  - 實跑 `/api/ai-providers`：修正前 `["openai","claude","gemini","ollama"]` → 修正後 `["openai","gemini","ollama"]`（`.env` 的 `ANTHROPIC_API_KEY` 是佔位字串）。
- **限制**：只影響「provider 是否顯示為可用」。實際翻譯／大綱仍會使用 `.env` 裡的 key；若它是佔位字串，呼叫會失敗並標成 `partial`（PR #7 的行為），不會靜默成功。

### 10. Production build 尚未乾淨重跑 — ✅ 完成（`chore/production-build-verification`）

- **做法**：停掉 3000 的 dev server → `npm run build`（未設 `CI=true`，避免警告被視為錯誤）→ 以 `python -m http.server 3001` 提供產物 → playwright 開啟驗證 → 關閉 3001 → 用 herdr 在 `wF:p3` 重開 `npm start`。
- **結果**：
  - 建置時間 **20 秒**（先前紀錄「超過 7 分鐘未完成」未再現；未改任何程式碼）。
  - 產物 **938 KB**：`main.217fa057.js` 71.39 KB（gzip）、`main.801d9b31.css` 4.56 KB（gzip）。
  - 產物可用：`title`、`#root`、標題文字正常；在 **另一個 origin（3001）** 下仍從後端同步到 5 筆歷史，代表 `REACT_APP_API_URL` 預設值與 CORS 在 production build 正常。
  - 3 個 eslint 警告（`ProcessingStatus.js`：`useMemo`、`formatTimestamp`、`currentStepLabel` 未使用），不影響產物。
- **衍生待辦 #18**：`CI=true npm run build` 會把警告視為錯誤而失敗；要讓 CI 可用需先清掉這三個未使用變數。
- **限制**：production build 的 API 位址在建置時烘進 bundle，換後端要重新 build（`REACT_APP_API_URL`）。

### 11. README 未記載 `/api/translate` 的 400 行為 — ✅ 完成（`docs/translate-endpoint-errors`）

- **做法**：README 補成功回應範例、錯誤行為表（429 額度、語言不支援）、語言參數規則（`source_lang` 可填名稱，中文映射 `zh`→`zh-CN`；`target_lang` 必須是支援代碼），並註明此端點不經 AI provider、不做重試、與批次翻譯共用 Google 額度。
- **驗證（實跑 `POST /api/translate`）**：
  - `en → zh-TW`：目前 IP 被 Google 限流 → **400**，`detail` 為 429 訊息（成功案例因額度無法驗證，已註明）。
  - `en → xx-nope`：**400**，`detail` 為 `No support for the provided language`。
  - `source_lang: "Chinese"`：錯誤為 429 而非 `LanguageNotSupportedException` → 證明 `zh → zh-CN` 映射生效。

### 12. 重試參數可配置 — ✅ 完成（`feat/translation-retry-config`）

- **做法**：`translation_outcome.py` 新增 `resolve_max_attempts()`（`TRANSLATION_MAX_ATTEMPTS`，1–10，預設 3）與 `resolve_retry_backoff()`（`TRANSLATION_RETRY_BACKOFF`，逗號分隔秒數，每個 0–60，預設 `1,2`）；`run_with_retries()` 未指定時自動讀環境變數，AI 與 Google 兩條路徑共用。
- **驗證**：新增 27 項測試——合法／非法值、範圍邊界（`0`、`11`、`61`）、`run_with_retries` 實際使用環境變數（次數與 sleep 序列）。全套後端 **138 passed**。
- **設計取捨**：
  - 永久性錯誤（429／401／403）本來就不重試，環境變數只影響暫時性錯誤。
  - 上限（10 次、單次 60 秒）是刻意的護欄，避免誤設讓 job 卡住或對外部服務猛打。
  - 非法值一律回退預設並印警告，不讓設定變成新的靜默錯誤來源。
- **限制**：真實的暫時性錯誤難以穩定製造，因此驗證以單元測試為主；設定於呼叫時讀取，改 `.env` 仍需重啟後端（`load_dotenv` 在啟動時執行）。

### 13. 測試覆蓋缺口 — ✅ 部分完成（`26dcc34`）

- **已完成**：
  - 後端 86 項離線測試：快取判斷、翻譯失敗語意、語言正規化、Whisper 沿用與命名。
  - 前端 17 項 Jest 測試：純函式（`slideViewerKey`、預設設定、Ollama URL）＋元件互動（RTL：重置設定清 Whisper、取消確認不重置、選 Ollama 呼叫正確 URL、重整後頁碼重置、同結果重新渲染不重置、ProcessingStatus 完成／失敗／無 jobId）。
- **仍缺**：yt-dlp 下載、ffmpeg 截圖、Whisper 實際呼叫、快取分層的端到端流程；目前靠實跑與 playwright 驗證。
- **建議**：外部程序用 `@pytest.mark.integration` 隔離，預設不跑；前端維持「元件互動用 RTL、跨頁流程用 playwright」的分工。

### 14. 翻譯輸出套 OpenCC（L2） — ⏸ 需決策

- **2026-12-13 GLM 完整 job**：`5xuQ1HxImuY` partial reprocess（重用 89 幀與 `.zh.tw.srt`）：總計 1m37s、翻譯 89/89（80.6s）、`complete`、0 失敗、0 真正簡體；大綱 1,885 字、12.5s 完整。與 deepseek 32/89 段相同；差異主要為標點（11 段半形逗號）與台灣用語。
- **2026-12-13 GLM 翻譯對照**：`glm-5.2:cloud` 對同一份 89 段來源：79.2s、89/89、0 失敗、全繁體（s2t 2 字皆誤判）。與 deepseek 27/89 相同；差異主要為標點（13 段半形逗號 vs 3）與台灣用語（`影片` 27／`視頻` 0、`專案` 4／`項目` 1；deepseek 為 12／15、0／5）。#24／#25／#27 較直譯；#28 GLM 正確（省時間）、deepseek 錯（花時間）。未測 GLM 大綱與完整 job。
- **2026-12-13 Ollama 完整影片 E2E**：`5xuQ1HxImuY`（488s，無 YouTube 字幕）走 Groq Whisper 89 段 → L3 繁化 83/89 → Ollama 翻譯 89/89（2m05s、`complete`、0 失敗）→ 89 幀 → 大綱 833 字；總計 3m16s。譯文 `s2t` 僅 2 字變動（`裡面`、`只是`，皆 OpenCC 誤判），**0 個真正簡體殘留**。殘留問題是 ASR 專有名詞（`Gimini`／`ChapT`／`ChetPT`／`ClaudeCode`／`CloudOps`）與 `#74` 重複幻覺，屬 Whisper／glossary 範疇。結果：`storage/results/5xuQ1HxImuY_360.json`。
- **2026-12-13 Ollama smoke**：`deepseek-v4.1-flash:cloud` 以 10 段英文字幕翻 `zh-TW`：2 批、7.5s、10/10 成功、0 failures，OpenCC `s2t` 可轉換字元 **0**（全繁體）；大綱（前 15 段字幕）10.6s、1,374 字、1,863 tokens。`/api/ai-providers` 回 `openai/gemini/ollama`，`/api/ollama/models` 回 5 個 cloud 模型。樣本小，不能證明長篇或技術文本不會殘留簡體，但這條路徑可用。
- **2026-12-13 評估完成**：不建議在 L2 直接套 `s2t`／`s2twp`。7 份譯文（含 4 份舊結果）實測，`s2t` 誤改 `核准→覈准`、`系統→係統`、`明了→明瞭`、`和面板→和麪板`；`s2twp` 另有 `通過→透過`、`文件→檔案`、`參數→引數` 等語意改寫。目前 3 份 OpenAI 譯文套 `s2tw` 為 0 個真正簡體修正、6 個錯誤；真正殘留都在舊結果。完整數據、樣本與建議見 [docs/opencc_evaluation.md](opencc_evaluation.md)。若仍要做，方向是 provider 層偵測＋重試，而不是事後改寫。
- **目標**：保證譯文是繁體，不依賴模型聽不聽 prompt（Ollama 實測有部分簡體殘留）。
- **做法**：`translate_subtitle_texts()` 成功後，若目標語言是中文，對輸出套 OpenCC `s2twp`（或 `s2tw`）再寫檔。
- **風險**：
  - **有損轉換**：繁簡不是一對一（`发`→發/髮、`干`→干/乾/幹），OpenCC 靠詞頻猜測，會出錯且**無法還原**。
  - **詞彙改寫**：`s2twp` 會替換用語（軟件→軟體、鼠標→滑鼠），可能改到品牌譯名或使用者刻意的用詞。
  - **重複套用**：已是繁體的輸入多為 no-op，但 `s2tw` 仍可能改少數字（著/着）。
  - **快取互動**：轉換後的內容會進快取；日後改參數需 bump `TRANSLATION_META_VERSION`，否則舊轉換結果被沿用。
  - **依賴**：`opencc-python-reimplemented`（純 Python、無編譯風險但較慢）或 `opencc`（C++、快但 Windows wheel 需驗證）。
- **驗證**：用曾經殘留簡體的 Ollama 輸出重跑，統計「只屬於簡體」字元應為 0；抽 20 段人工比對用詞是否被不當替換。

### 15. 原始字幕套 OpenCC 另存（L3） — ✅ 完成（`feat/whisper-traditional-l3`）

- **2026-12-13 決策**：採用 `s2tw`＋逐段 gate（傳統字比例 <10%）。翻譯輸出（L2）仍不套，見 #14。
- **做法**：
  - 新增 `backend/services/chinese_conversion.py`：`convert_text()`（逐段 gate）、`convert_srt_file()`（保留時間軸、回傳變更段數）、`is_chinese_language()`。
  - `audio_transcription.ensure_traditional_transcript()` 對 `zh` 產生 `{video}.{lang}.tw.srt`；原始 `.whisper.srt` 保留，sidecar `sha256` 仍以原始檔計算。
  - `transcribe_video()` 回傳 `.tw.srt` 作為 `subtitle_path`；重用既有 Whisper 字幕時也重新產生 `.tw.srt`，人工修改 `.whisper.srt` 會反映。
  - 翻譯 metadata 新增 `source_variant: "tw"`；舊 metadata 無此 key 時 raw／YouTube 來源仍命中，`.tw.srt` 來源重翻一次。
  - 新增依賴 `opencc-python-reimplemented==0.1.7`（純 Python）。
- **驗證**：
  - `tests/test_whisper_traditional.py` 9 項：gate、SRT 時間軸與原檔不動、非中文不轉、`transcribe_video` 回傳 `.tw.srt`、人工修改後重生、翻譯 cache variant 新舊相容。
  - 後端 **234 passed**。
  - 真實 Groq 20 秒片段（`WjUafw0p528` 60–80s）：7/7 段簡體→繁體，`.whisper.srt`／`.tw.srt` 並存，回傳 `.tw.srt`。
  - 真實檔重跑：`WjU` 203 段改 156 段；`IAv0`（人工繁體化）364 段只改 2 段（`够→夠`、`贴→貼`），已繁體段未被誤改；二次轉換 0 段（idempotent）。
- **限制**：
  - gate 會跳過混合段，少量簡體字可能殘留。
  - OpenCC 切詞錯誤無法完全避免；`IAv0` 的「筆價格」是轉錄錯誤，OpenCC 不會修。
  - 既有結果不會自動重生 `.tw.srt`；需重新轉錄。
  - `.tw.srt` 是衍生檔，人工修改會在下次沿用時被覆蓋。
- **評估資料**：簡體來源套 `s2tw` 可修正 1,134–1,635 字（275–467 段），混合來源（`WjU` Whisper）修正 791 字／160 段；逐段 gate 可避開多數混合段。詳見 [docs/opencc_evaluation.md](opencc_evaluation.md)。
- **目標**：連原文都顯示繁體，而不是只有譯文。
- **做法**：Whisper 產出後另存 `{video}.{lang}.tw.srt` 並保留原檔，結果 JSON 明確記錄使用哪一份。
- **風險**：
  - **不可逆**：猜錯的字無法還原，因此原檔必須保留，storage 佔用增加。
  - **語言閘門**：只能對 `zh` 套；對 `ja`／`ko` 套會破壞漢字寫法。
  - **繁簡不可判定**：Whisper 只回 `zh`，沒有 `zh-TW`/`zh-CN`；本來就是繁體的影片也會被轉一次（多數 no-op，但 `s2twp` 仍可能改用詞）。
  - **一致性**：`subtitles` key、翻譯來源、快取 signature 都要同步，否則同一支影片會出現兩份語言標記。
  - **UI**：要決定 frame 顯示原文、繁化版，或兩者並列。

### 16. 代碼形式的 Whisper 字幕不自動沿用 — ✅ 完成（`34da752`）

- **做法**：
  - `audio_transcription.transcribe_video()` 寫 sidecar `{video}.{lang}.whisper.json`（`provider`、`language`、`raw_language`、`created_at`）。
  - `find_reusable_whisper_transcript(video_id, provider)`：優先採用有標記且 provider 相符的檔案；沒有標記才退回舊命名（語言名稱）偵測。
  - provider 不同時**不沿用**，避免使用者換 provider 卻拿到舊轉錄（會印 log 說明）。
  - `DELETE /api/video/{id}` 一併清除 `*.whisper.json`。
- **驗證（playwright-cli 實測，兩次都走 UI）**：
  1. 第一次：畫面填 URL、480p、勾 AI 字幕、Groq、金鑰留空（用 `.env`）→ 真的呼叫 Whisper；後端 log 出現 `[Whisper] Language normalized: 'English' -> 'en'`，產生 `jNQXAC9IVRw.en.srt` 與 `jNQXAC9IVRw.en.whisper.json`。
  2. 第二次：畫質改 720p、**刻意填入無效 Groq 金鑰** → job 完成，訊息為 `45|ai_transcription|沿用既有 Whisper 字幕 (en／jNQXAC9IVRw.en.srt)，略過重新轉錄`。若真的呼叫 API 會因金鑰無效失敗，因此這同時證明「Whisper API 未被呼叫」。
- **殘留風險**：
  - provider 相符才沿用；同一 provider 但想換模型（例如 Groq 換模型）不會重轉。
  - 舊命名 fallback 沒有 provider 資訊，沿用時無法驗證來源 provider。
  - 沒有 sidecar 但確實是 Whisper 產生的舊 `.zh.srt` 仍會被忽略（一次性重轉）。
  - 相關的新風險見 #17。

### 17. Whisper 輸出與 YouTube 字幕同名覆寫 — ✅ 完成（A-lite，`fix/whisper-srt-suffix`）

- **發現時機**：#16 實測時，英文影片的 Whisper 輸出被正規化成 `en`，寫入 `{video}.en.srt`，與 YouTube 下載的 `.en.srt` **同一個路徑**，直接覆寫。
- **決定**：採 **A-lite** —— 只讓「新產出」的 Whisper 字幕使用 `{video}.{lang}.whisper.srt`；舊檔（`{lang}.srt`、`{語言名稱}.srt`）**不移除、不搬移**，沿用邏輯繼續支援。

**方案比較（保留供未來參考）**

| 方案 | 優點 | 副作用 |
|---|---|---|
| **A-lite（採用）** | 路徑不變、既有 5 筆結果全部不受影響、前端 0 改動、刪除 glob 已涵蓋 | 同一語言會有兩份字幕檔；檔名解析多一段 |
| B 目錄分離（`subtitles/whisper/`） | 來源分層最乾淨，可移除 sidecar | 舊結果路徑全失效（下載字幕 404、partial 重跑退化成完整重跑）、刪除需遞迴、翻譯檔位置要重定、遷移成本高 |

**實作**

- `save_transcription_as_srt()` 改存 `{video}.{lang}.whisper.srt`。
- `find_reusable_whisper_transcript()`：先找 `.whisper.srt`，找不到才退回同日錄的 `.srt`（PR #9／#10 舊檔）；provider 仍由 sidecar 驗證。
- 刪除流程不需改（`{video}*.srt` 已涵蓋 `.whisper.srt`），sidecar 已在清理清單。
- 新增 7 項測試（`test_whisper_srt_suffix.py`），全套 **86 passed**。

**兩項副作用（長期追蹤）**

1. **同一語言會存在兩份字幕**：`{video}.en.srt`（YouTube）與 `{video}.en.whisper.srt`（Whisper）。磁碟增量為 KB 級；`DELETE /api/video/{id}` 的 glob 會一併清理；手動整理時要記得兩種命名都存在。
2. **翻譯檔仍不分來源**：`{video}.{target}.translated.srt` 只有一份，YouTube 版與 Whisper 版翻同一目標語言會互相覆寫；翻譯 metadata 因 `source_lang` 不同會觸發重翻。若要同時保留兩份翻譯，需另開項目（把來源納入檔名或目錄）。

**驗證（playwright-cli，UI 實測）**

1. 1080p + Groq Whisper（金鑰留空用 `.env`）→ 產生 `.en.whisper.srt` + `.en.whisper.json`；既有 `.en.srt` 的 md5 前後皆為 `cecd400d…`，**未被覆寫**。
2. 720p + 無效 Groq 金鑰 → 訊息 `沿用既有 Whisper 字幕 (en／jNQXAC9IVRw.en.whisper.srt)`，job 完成；證明未呼叫 Whisper API，且優先採用 `.whisper.srt`。

**殘留風險**

- 舊 `.srt` 與 `.whisper.srt` 並存時，若使用者手動刪掉 sidecar，沿用會失效並重新轉錄。
- `find_legacy_whisper_transcript()` 的語言名稱形式（`.Chinese.srt`）仍無 provider 資訊，沿用時無法驗證來源。

### 18. 清理 eslint 未使用變數（讓 CI build 可用） — ✅ 完成（`chore/clear-lint-warnings`）

- **做法**：`ProcessingStatus.js` 移除未使用的 `useMemo` import、`formatTimestamp()`、`PROCESSING_STEPS`、`getCurrentStepInfo()` 與 `currentStepLabel`（純死程式碼，未用 eslint-disable 掩蓋，也沒有改動 UI）。
- **驗證**：
  - `CI=true npm run build` **成功**（6 秒；警告視為錯誤的環境下也能建置）。
  - 前端測試 **17 passed**：新增 `ProcessingStatus.test.js` 3 項（完成狀態、失敗狀態、無 jobId 不呼叫 API）。
  - dev server 熱重載後頁面正常，進度顯示與訊息不受影響。

### 19. 字幕 XSS：`dangerouslySetInnerHTML`（R1） — ✅ 完成（`fix/review-high-risk`）

- **位置**：`frontend/src/components/SlideViewer.js:308-319`
- **問題**：原文／翻譯字幕以 `dangerouslySetInnerHTML` 插入 DOM；字幕來源（YouTube 手動字幕、Whisper、AI 翻譯）皆不可信，可執行任意 HTML／事件屬性。
- **做法**：改為 React 文字節點 `{frame.subtitle}`／`{frame.subtitle_translated}`；`.subtitle-box p` 加 `white-space: pre-wrap` 保留換行。
- **驗證**：`SlideViewer.test.js` 新增 `<img onerror>`／`<script>` 回歸測試；前端 **21 passed**。
- **來源**：`docs/Review.md` R1（PR #22）。

### 20. yt-dlp URL 白名單／SSRF（R2） — ✅ 完成（`fix/review-high-risk`）

- **位置**：`backend/models/schemas.py`
- **問題**：`url` 是裸字串，直接餵給 `yt_dlp.extract_info()`；實測任意 http(s) 內網 URL 會被 generic extractor 抓取。
- **做法**：新增 `validate_youtube_url()`，只接受 http(s) 的 `youtube.com`／子網域與 `youtu.be`；套用到 `VideoInfoRequest` 與 `ProcessVideoRequest` 的 `field_validator`；移除未使用的 `HttpUrl` import。
- **驗證**：`tests/test_url_validation.py` 18 項（合法／非法 host、scheme、userinfo 繞過）；後端 **178 passed**。
- **限制**：合法 YouTube URL 仍會連外；白名單只擋非 YouTube 目標，不是完整網路隔離。
- **來源**：`docs/Review.md` R2（PR #22）。

### 21. `/storage` 暴露完整影片與結果（R3） — ✅ 完成（`fix/storage-cors-hardening-r3r9`）

- **位置**：`backend/app.py`（原本 `app.mount("/storage", StaticFiles(directory="../storage"))`）
- **問題**：整個 `storage/` 被掛成靜態目錄，未認證即可下載 `videos/`、`results/`、`audio/`。
- **做法**：只掛載 `frames/` 與 `subtitles/`；掛載前建立目錄，避免新環境 import 失敗。前端影格 URL 不變。
- **驗證**：`tests/test_security_hardening.py` 確認 frames／subtitles 回 200、videos／results 回 404；實跑後端 182 passed；瀏覽器主圖 `naturalWidth=1920`、288 張縮圖 0 破圖。
- **限制**：`frames/` 與 `subtitles/` 仍是公開的；若需要驗證，需另外加 auth。
- **來源**：`docs/Review.md` R3（PR #22）。

### 22. CORS wildcard ＋ credentials（R9） — ✅ 完成（`fix/storage-cors-hardening-r3r9`）

- **位置**：`backend/app.py`（CORS middleware）
- **問題**：`allow_origins=["*"]` 與 `allow_credentials=True` 並存，任意網站可跨域呼叫 API。
- **做法**：改為 `ALLOWED_ORIGINS` 白名單（預設 `http://localhost:3000`、`http://127.0.0.1:3000`），`allow_credentials=False`；新增 `.env.example` 說明。
- **驗證**：`tests/test_security_hardening.py` 3 項（允許 origin 回顯、未允許 origin 無 CORS header、未允許 preflight 400）；curl 實測同上。
- **限制**：前端改用其他 port（如 3001）時需設定 `ALLOWED_ORIGINS`，否則會出現 CORS 錯誤。
- **來源**：`docs/Review.md` R9（PR #22）。

### 23. 字幕解析共享狀態（R4） — ✅ 完成（`fix/processing-concurrency`）

- **位置**：`backend/services/subtitle.py`、`backend/app.py`
- **問題**：`SubtitleProcessor.segments` 是 module-level 單例的可變狀態；並行 job 會互相覆寫，產生錯位字幕與截圖。
- **做法**：移除 `self.segments`；`get_keyframe_timestamps()`、`get_subtitle_at_time()`、`merge_segments()`、`get_statistics()` 都改為顯式接收 `segments`；`app.py` 呼叫端同步傳入。
- **驗證**：`tests/test_processing_concurrency.py` 的交錯解析測試；後端 **186 passed**。
- **來源**：`docs/Review.md` R4（PR #22）。

### 24. 同影片並行覆寫（R6） — ✅ 完成（`fix/processing-concurrency`）

- **位置**：`backend/app.py`
- **問題**：同一影片／畫質的兩個 job 會同時清空並寫入同一個 frames 目錄與結果檔。
- **做法**：新增 `processing_lock`，`process_video_task` 進入時取得、`finally` 釋放；所有背景 job 序列化。代價是第二個 job 會排隊。
- **驗證**：`test_process_video_task_holds_processing_lock`；實跑連續兩個快取命中的 job 都 `completed`，證明鎖有釋放。
- **限制**：全域鎖不是 per-video；不同影片也不能並行。若未來要並行處理，需改成 per-video+quality 鎖。
- **後續**：已由 #35 改為 per-video 鎖；本節保留當時決策與驗證紀錄。
- **來源**：`docs/Review.md` R6（PR #22）。

### 25. 刪除與處理競態（R8） — ✅ 完成（`fix/processing-concurrency`）

- **位置**：`backend/app.py`
- **問題**：處理中呼叫 `DELETE /api/video/{id}`，背景 task 仍會把結果寫回，造成「已刪除又復活」。
- **做法**：新增 `active_video_jobs`（影片 ID → job 集合）；`process_video` 先用 URL 解析出的影片 ID 註冊，task 取得 metadata 後再註冊實際 ID；`DELETE` 遇到進行中 job 回 `409`。
- **驗證**：`test_delete_rejects_video_with_active_job`、`test_process_registers_active_job_from_url`；後端 **186 passed**。
- **限制**：仍有一個極小的時序窗口（檢查與刪除之間剛好有新 job 開始）；未用鎖把 DELETE 與處理完全互斥。
- **來源**：`docs/Review.md` R8（PR #22）。

### 26. ffmpeg 局部失敗造成字幕／畫面錯位（R5） — ✅ 完成（`fix/frame-integrity`）

- **位置**：`backend/services/frame_extractor.py`、`backend/app.py`
- **問題**：`extract_frames_batch()` 在 ffmpeg 失敗時 `continue`，回傳的 frames 少於 timestamps；後續用清單位置配字幕，造成位移。
- **做法**：`extract_frames_with_subtitles()` 改用 `frame["index"]` 對應原始 timestamp；新增 `apply_translated_subtitles()`，主流程與 partial reprocess 都用同一個 index 對齊。
- **驗證**：`tests/test_frame_integrity.py` 3 項（跳號影格、翻譯對齊、快取影格存在）；後端 **189 passed**。
- **限制**：ffmpeg 失敗的影格仍不會出現在結果中（沒有佔位圖）；`reprocess_translation_and_outline()` 因 frames 數與 segments 數不同，會退回完整重跑。
- **來源**：`docs/Review.md` R5（PR #22）。

### 27. full-cache 不檢查影格存在（R7） — ✅ 完成（`fix/frame-integrity`）

- **位置**：`backend/app.py`
- **問題**：`should_serve_full_cache()` 只看簽名與 partial／legacy 狀態，影格檔被刪仍回傳完整快取，前端顯示破圖。
- **做法**：新增 `cached_frames_exist()`；完整快取命中前檢查所有 `frame["path"]` 存在，缺失時印 log 並改走 reprocess／完整處理。
- **驗證**：`tests/test_frame_integrity.py` 的直接測試；實檔核對：現有結果回 `True`、把一個 path 改成不存在回 `False`；實跑同參數仍正常命中「已載入完整快取結果」。
- **限制**：只檢查路徑存在，不檢查檔案內容是否為有效 JPEG。
- **來源**：`docs/Review.md` R7（PR #22）。

### 28. ffprobe 字串 `eval()`（R10） — ✅ 完成（`chore/review-cleanup`）

- **位置**：`backend/services/frame_extractor.py`（`get_video_info`）
- **問題**：`fps = eval(video_info['r_frame_rate'])` 對 ffprobe 回傳字串求值；惡意或異常檔可能執行任意程式碼。
- **做法**：改用 `Fraction(r_frame_rate)`；非法值或除零回 `fps = 0.0`。此方法目前無主流程呼叫端，影響有限。
- **驗證**：`tests/test_review_cleanup.py` 兩項（`30000/1001` 正確解析、`not-a-fraction` 不拋錯回 0.0）；後端 **194 passed**。
- **來源**：`docs/Review.md` R10（PR #22）。

### 29. 快取翻譯命中時 metadata 遺失（R11） — ✅ 完成（`chore/review-cleanup`）

- **位置**：`backend/app.py`（`reprocess_translation_and_outline`）
- **問題**：partial reprocess 走 `load_cached_translation()` 時 `translation_info` 維持 `None`，結果 JSON 寫入 `translation: null`。
- **做法**：新增 `cached_translation_info()`，從 `.translated.meta.json` 讀 `provider`，回傳 `{provider, status: "complete"}`；meta 缺失時 fallback `provider: "cached"`。
- **驗證**：`tests/test_review_cleanup.py` 的 helper 與 reprocess 整合測試；後端 **194 passed**。
- **限制**：只補 `provider`／`status`，不重算 `model`／`reasoning_effort`。
- **來源**：`docs/Review.md` R11（PR #22）。

### 30. `TRANSLATION_SIGNATURE_KEYS` 死碼（R12） — ✅ 完成（`chore/review-cleanup`）

- **位置**：`backend/app.py`
- **問題**：常數定義後從未使用，容易誤導維護者對快取鍵的認知。
- **做法**：直接刪除；`grep` 確認無其他引用。
- **驗證**：`grep -rn "TRANSLATION_SIGNATURE_KEYS"` 無結果；後端 **194 passed**。
- **來源**：`docs/Review.md` R12（PR #22）。

### 31. Whisper glossary prompt（`WHISPER_GLOSSARY`） — ✅ 完成（`feat/whisper-glossary-prompt`）

- **位置**：`backend/services/audio_transcription.py`
- **需求**：Whisper 對產品名（Herdr、Claude Code、herdr-core）常拼錯；原本只能轉錄後人工修。
- **做法**：新增 `resolve_whisper_prompt()`，讀取 `WHISPER_GLOSSARY`（逗號／換行／分號／`|` 分隔），去重、截斷至 240 字元，組成 `Proper nouns: ...`；`transcribe_audio` 與兩個 provider 方法新增 `prompt`，未設定時不傳。若偵測到 prompt 被回顯（靜音／音樂段落），自動重試一次不帶 prompt。
- **驗證**：`tests/test_whisper_glossary.py` 9 項；後端 **203 passed**；Groq 實跑 20 秒有語音片段：無 prompt 得到 `Hurder Core`，帶 prompt 得到 `Herdr-core`／`Herdr`；靜音片段偵測到回顯並重試。
- **限制**：prompt 只降低拼錯機率，不保證；上限 240 字元；沒有 UI 欄位，需設定 `.env` 並重啟。
- **來源**：`IAv0Yi5aDGA` Whisper 校對發現的專有名詞問題。

### 32. Whisper glossary 後處理替換表（`WHISPER_GLOSSARY_REPLACEMENTS`） — ✅ 完成（`feat/whisper-glossary-replacements`）

- **位置**：`backend/services/audio_transcription.py`
- **需求**：prompt 對 `Cloud`／`Codes`／`Glock Bots` 仍不穩定，需要 deterministic 的拼法修正。
- **做法**：新增 `resolve_whisper_replacements()` 解析 `wrong=right`（逗號／換行／分號／`|` 分隔）；`apply_glossary_replacements()` 長字優先、區分大小寫；`apply_replacements_to_transcription()` 套用到全文與 segments（dict／object 皆支援）。
- **驗證**：`tests/test_whisper_replacements.py` 8 項；後端 **211 passed**；Groq 實測 30 秒片段，`Cloud/Codes/Glockbot/AntiGraphity` 全部修正為 `Claude/Codex/Grok Bot/Antigravity`。
- **限制**：精確字串替換，不做上下文判斷；generic 詞（`Cloud`、`Codes`）可能誤改，建議只用無歧義變體。
- **來源**：`WjUafw0p528` 的 glossary 測試與人工修正經驗。

### 33. Per-video 替換表（`storage/glossary/{video_id}.json`） — ✅ 完成（`feat/per-video-glossary`）

- **位置**：`backend/services/audio_transcription.py`
- **需求**：`Cloud=Claude`、`Codes=Codex` 等只在特定影片成立的替換，不能放全域。
- **做法**：`load_video_replacements()` 讀取 `storage/glossary/{video_id}.json`（JSON object）；`transcribe_video()` 合併全域 `WHISPER_GLOSSARY_REPLACEMENTS` 與 per-video，同名 key 以 per-video 為準；缺檔／壞 JSON／空值忽略。
- **驗證**：`tests/test_whisper_per_video_glossary.py` 5 項；後端 **216 passed**；`WjUafw0p528.json` 4 組，與全域合併 9 組，30 秒實測 6 hits、壞詞歸零。
- **限制**：沒有 UI／API 欄位，需手動維護 JSON；檔案在 `storage/`（gitignored）。
- **來源**：`WjUafw0p528` 的 `Cloud`／`Codes` 上下文問題。

### 34. Whisper manual revision 保護與覆寫前備份 — ✅ 完成（`feat/whisper-manual-revision-protection`）

- **位置**：`backend/services/audio_transcription.py`、`backend/app.py`
- **問題**：人工修正 `.whisper.srt` 後，若 sidecar 遺失或 provider 變更，重新轉錄會覆寫；`save_transcription_as_srt` 也直接覆寫。
- **做法**：sidecar 記錄 `sha256`／`manual_revision`；`find_reusable_whisper_transcript()` 以 hash 判斷人工修訂，provider 不同仍沿用；寫入前備份到 `storage/backups/`。
- **驗證**：`tests/test_whisper_manual_revision.py` 5 項；後端 **221 passed**；`IAv0Yi5aDGA`／`WjUafw0p528` sidecar 已補 `manual_revision`＋`sha256`，以 `openai` 請求仍沿用 Groq 的人工修正檔。
- **限制**：沒有 UI；強制重轉需刪除 `.whisper.srt` 與 `.whisper.json`。
- **來源**：`IAv0Yi5aDGA`／`WjUafw0p528` 的人工修正經驗。

### 35. 背景處理鎖改為 per-video — ✅ 完成（`feat/per-video-processing-lock`）

- **位置**：`backend/app.py`（`get_video_processing_lock()`、`process_video_task`）
- **需求**：#24 的全域 `processing_lock` 讓不同影片的 job 也只能排隊；單人使用時不明顯，但同時送兩支影片時第二支要等第一支完整跑完（1080p 可達數分鐘）。
- **做法**：
  - `processing_lock` 換成 `video_processing_locks: Dict[str, Lock]`＋guard；`get_video_processing_lock(video_id)` 首次使用時建立。
  - `process_video_task` 先抓 metadata（唯讀、不寫共用路徑），以回傳的正規 `video_id` 取鎖，再進行快取判斷、下載、字幕、截圖、翻譯與寫結果。
  - 鎖在 `finally` 釋放；`video_lock` 只在成功 acquire 後才賦值，避免釋放未持有的鎖。
- **粒度決定**：用 per-video 而非 per-`video_id:quality`。`storage/videos/{video_id}.*`（下載檔）、`storage/subtitles/{video_id}.*`（字幕／Whisper sidecar）、`storage/audio/{video_id}.mp3` 都只以 video_id 區分，同影片不同畫質仍會互撞；per-video 才能全部保護，且不同影片仍可並行。
- **驗證**：
  - `tests/test_per_video_processing_lock.py` 4 項：同影片兩 job 不重疊、不同影片可同時進入下載（Barrier）、失敗後鎖釋放、同 video_id 共用同一把鎖。
  - 後端 **225 passed**。
  - runtime（port 8010）：`WjUafw0p528` 與 `IAv0Yi5aDGA` 同時送出，`prepare` 相隔 1.5 ms、metadata 時段重疊；兩者 completed、命中完整快取（203／364 幀）。同影片兩個 1080p 請求皆 completed、203 幀。
- **限制**：
  - 鎖物件不回收，處理過的影片各留一個 Lock（數十 bytes）；程序重啟即清空。
  - metadata（yt-dlp）在鎖外，同影片的並行請求會各自抓一次 metadata（讀取、無副作用，但多一次網路請求）。
  - 跨程序仍無鎖；多個 uvicorn worker／多台機器同時寫同一 storage 不受保護。
- **來源**：`HANDOFF.md` 建議下一步 #1；`docs/Review.md` R6 的後續。

### 36. Ollama 思考模型大綱被 `num_predict` 截斷 — ✅ 完成（`fix/ollama-outline-token-budget`）

- **位置**：`backend/services/ai_outline.py`（`_generate_with_ollama`）
- **問題**：大綱請求固定 `num_predict=2000`。`glm-5.2:cloud` 這類 thinking 模型的 reasoning tokens 也計入 `num_predict`；實測 `eval_count=2000` 時可見回覆只有 465 字，停在「透過多次調整顏」。
- **診斷**（同一 prompt、同一模型）：
  - `num_predict=8000`：10.1s、`eval_count=3187`、visible 1,634 字、thinking 3,060 字，三章完整。
  - `think=false`＋`num_predict=2000`：4.9s、`eval_count=1304`、visible 1,656 字，三章完整。
- **做法**：`num_predict` 由 2000 提高到 **8000**，保留模型思考；不強制 `think=false`，避免改變各模型的推理行為。`num_predict` 是上限，非目標，正常模型提早結束不會多花 token。
- **驗證**：
  - `tests/test_ai_outline_ollama.py` 1 項（payload `num_predict >= 8000`、provider 與 outline 回傳）；後端 **235 passed**。
  - 修正後以 `AIOutlineService.generate_outline` 實測 `glm-5.2:cloud`：8.6s、1,421 字、3 個章節、結尾完整。
- **殘留**：
  - GLM 大綱有 4 個 OpenCC `s2t` 可轉換字（`制→製` ×3、`了→瞭` ×1），屬用詞／變體，未做 OpenCC 後處理。
  - GLM 大綱比 deepseek（833 字）長，但沒有列出「200 多種動效、800 多項參考」等數字；細節密度不同，不是截斷。
- **限制**：8000 是經驗上限；若未來模型 thinking 更長仍可能截斷。
