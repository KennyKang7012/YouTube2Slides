# 待辦追蹤（TODO）

最後更新：2026-11-30
維護方式：完成一項就把狀態改為 ✅，並補上 commit／PR；**不要刪除已完成項目**，保留追蹤歷史。

狀態：✅ 已完成 ／ 🔄 進行中 ／ ⏸ 需決策 ／ ⬜ 待辦

## 總覽

| 狀態 | # | 項目 | 優先 |
|:--:|:--:|---|---|
| ✅ | 1 | 舊結果沒有 `translation` 欄位仍被當完整快取命中 | P1 |
| ✅ | 3 | `translate_subtitle_segments()` 仍吞錯（死路徑） | P1 |
| ✅ | 13 | 測試覆蓋缺口（快取判斷） | P3 |
| ⏸ | 2 | Whisper 語言名稱正規化＋簡繁轉換 | P1 |
| ⬜ | 4 | `compress_frame` 固定 1280 寬上限 | P2 |
| ⬜ | 5 | 切換歷史結果時 `currentSlide` 不重置 | P2 |
| ⬜ | 6 | 「重置設定」漏清 Whisper 三欄 | P2 |
| ⬜ | 7 | Ollama 模型清單硬寫 `localhost:8000` | P2 |
| ⬜ | 8 | Ollama 選模型的競態（送出舊 provider 的模型名） | P2 |
| ⬜ | 9 | `/api/ai-providers` 把佔位字串視為已設定 | P3 |
| ⬜ | 10 | Production build 尚未乾淨重跑 | P3 |
| ⬜ | 11 | README 未記載 `/api/translate` 的 400 行為 | P3 |
| ⬜ | 12 | 重試參數不可配置 | P3 |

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

### 2. Whisper 語言名稱＋簡繁轉換 — ⏸ 需決策

- **位置**：`backend/app.py:821`（`primary_lang = transcription_result['language']`）；`backend/services/audio_transcription.py`
- **問題**：語言名稱（`Chinese`／`English`）直接當 `source_lang`；字幕檔名變成 `{video}.Chinese.srt`；部分模型只轉出部分繁體（實測 Ollama 有殘留，OpenAI 為 0）。
- **待決策**：OpenCC 要不要套在「使用者原始字幕」上？`s2t`（僅字形）與 `s2twp`（台灣用詞）結果不同。目前 `pyproject.toml` 沒有 OpenCC 依賴。
- **建議**：語言名稱 → 代碼映射表；OpenCC 只套在翻譯輸出，不覆寫原始字幕。
- **驗證**：Groq Whisper 跑中文影片 → 檔名 `.zh`；比對 SRT「只屬於簡體」字元數為 0。

### 3. 移除會吞錯的舊翻譯路徑 — ✅ 完成（`26dcc34`）

- **位置**：`backend/services/translator.py`
- **問題**：`translate_subtitle_segments()` 自己 `except` 後回原文；`translate_srt_file()` 只使用它。兩者都沒有 API 呼叫端，是死路徑，但留著會讓下一個人以為有第二條可用路徑。
- **做法**：兩者直接刪除（已 grep 確認 `backend/`、`frontend/` 無其他引用）。Google 相關邏輯只剩 `translate_text()`（失敗拋錯）與 `batch_translate()`（回傳 `TranslationOutcome`）。
- **驗證**：`grep -rn "translate_subtitle_segments\|translate_srt_file"` 無結果；`pytest` 39 passed。
- **限制**：若未來要提供「整檔 SRT 翻譯」功能，需以 `TranslationOutcome` 重寫，不要復活舊方法。

---

## P2

### 4. `compress_frame` 固定 1280 寬上限 — ⬜

- **位置**：`backend/services/frame_extractor.py:181`（`max_width: int = 1280`）；`backend/app.py:980` 呼叫時未傳寬度。
- **問題**：選 1080p 時，下載與 FrameExtractor 都是 1920×1080，但 App 內實際 frame 是 1280×720。
- **做法**：依 quality 傳入目標寬（1080→1920、720→1280、480→854、360→640）。
- **風險**：storage 佔用與載入時間上升（503 張 1920 寬約 2.25 倍像素）；需決定是否只在 1080p 放寬。
- **驗證**：處理後讀 `frame_*.jpg` 尺寸；比對 ZIP 內容。

### 5. 切換歷史結果時 `currentSlide` 不重置 — ⬜

- **位置**：`frontend/src/components/SlideViewer.js:10`
- **問題**：先看 503 張、再切到 6 張的結果時，`frames[currentSlide]` 可能是 `undefined`。
- **做法**：`useEffect(() => setCurrentSlide(0), [result?.video_id, result?.cache?.signature?.quality])`，或在 `App.js` 給 `SlideViewer` 加 `key`。
- **驗證**：playwright：開 503 張結果 → 停在後段 → 切 6 張結果 → 應顯示第 1 張。

### 6. 「重置設定」漏清 Whisper 三欄 — ⬜

- **位置**：`frontend/src/components/VideoInput.js:177`（`handleClearSettings`）
- **問題**：只重設 quality／translate／provider／model／key 等，`useAiTranscription`、`whisperProvider`、`whisperApiKey` 仍保留。
- **做法**：補三個 `setState`。
- **驗證**：填 Whisper 金鑰 → 重置 → 檢查表單與送出 payload。

### 7. Ollama 模型清單硬寫 `http://localhost:8000` — ⬜

- **位置**：`frontend/src/components/VideoInput.js:55`
- **問題**：後端不在同主機／埠時清單載入失敗。
- **做法**：改用 `API_BASE_URL`（`api.js` 已支援 `REACT_APP_API_URL`）。
- **驗證**：設 `REACT_APP_API_URL` 後重啟前端，選 Ollama 能載入清單。

### 8. Ollama 選模型的競態 — ⬜

- **位置**：`frontend/src/components/VideoInput.js:66`（清單載入後才 `setAiModel`）、`:111`（`ai_model: aiModel || null`）
- **問題**：從 OpenAI 切到 Ollama 後立刻提交，會把上一個 provider 的模型名送給 Ollama → model not found（現在會被標成 `partial`，不再靜默，但仍白跑一輪）。
- **做法**：切換 provider 時清空 `aiModel`；submit 時若 `aiProvider === 'ollama'` 且模型不在清單內就擋下並提示。
- **驗證**：playwright 重現操作。

---

## P3

### 9. `/api/ai-providers` 把佔位字串視為已設定 — ⬜

- **位置**：`backend/services/ai_outline.py:317`（`get_available_providers` 只判斷非空）
- **問題**：`.env.example` 的 `your-api-key-here` 會讓 UI 顯示可用，實際呼叫失敗。
- **做法**：排除常見佔位字串、檢查前綴（`sk-`、`AIza`）。
- **驗證**：設一組佔位值 → 呼叫端點。

### 10. Production build 尚未乾淨重跑 — ⬜

- **位置**：`frontend`
- **問題**：先前 `npm run build` 曾超過 7 分鐘未完成；dev compile 正常。**未曾成功驗證**。
- **做法**：停掉 3000 的 dev server 後 `npm run build`，量測時間與錯誤。
- **驗證**：build 成功、產物可開啟。

### 11. README 未記載 `/api/translate` 的 400 行為 — ⬜

- **位置**：`README.md:250`
- **問題**：PR #7 之後 Google 失敗會回 400，不再回傳原文；API 使用者會誤解。
- **做法**：補錯誤行為說明與回應範例。

### 12. 重試參數不可配置 — ⬜

- **位置**：`backend/services/translation_outcome.py:16`（`MAX_ATTEMPTS = 3`、`RETRY_BACKOFF_SECONDS = (1, 2)`）
- **問題**：不同 provider 的額度視窗差異大，只能改程式碼。
- **做法**：改讀環境變數（例如 `TRANSLATION_MAX_ATTEMPTS`、`TRANSLATION_RETRY_BACKOFF`），預設維持現值；非法值回退預設並記錄。
- **驗證**：單元測試覆蓋合法／非法值。

### 13. 測試覆蓋缺口 — ✅ 部分完成（`26dcc34`）

- **已完成**：`backend/tests/test_cache_decisions.py`（12 項）鎖定完整快取命中判斷與翻譯 metadata 版本失效；全套 39 項離線測試。
- **仍缺**：前端 0 測試；yt-dlp 下載、ffmpeg 截圖、Whisper、快取分層只有手動驗證。
- **建議**：純函式優先（signature 組合、history 合併）；外部程序用 `@pytest.mark.integration` 隔離，預設不跑。
