# 2026-11-29 開發與驗收紀錄

本文件記錄本次變更的範圍、驗收證據、已知問題與重現方式，供日後追蹤與交接。
變更摘要見根目錄 [CHANGELOG.md](../CHANGELOG.md)。

## 1. 範圍

1. 修復 1080p 下載降質、Whisper `whisper_provider: null` 造成 422、投影片導覽按鈕跳動。
2. 升級 yt-dlp、改善下載 client 選擇與非 `.mp4` 容器處理。
3. 新增 Ollama 雲端模型政策（`OLLAMA_CLOUD_ONLY`、`OLLAMA_DEFAULT_MODEL`）。
4. OpenAI 改用 **Responses API**，支援 `gpt-6-sol`、`reasoning_effort`、自由輸入模型與環境預設。
5. 多語翻譯、Whisper、UI 金鑰/`.env` 優先順序、快取行為的實測。
6. 文件盤點與更新，新增 `CHANGELOG.md` 與本紀錄；README 補上 uv 手動啟動與驗證步驟。

## 2. 分支與 commit

| Commit | 分支 | 說明 |
|---|---|---|
| `d88f2b6` | `fix/youtube-quality-and-nav` | 1080p 下載降質、Whisper 422、導覽跳動、yt-dlp 升級、1080 截圖 map |
| `729a925` | `fix/youtube-quality-and-nav` | Ollama 雲端模型設定與過濾、`.gitignore` |
| `b38ee39` | `feat/openai-responses-gpt6` | OpenAI Responses API、`gpt-6-sol`、思考強度、UI 自由輸入與環境預設 |
| `13c1b8d` | `feat/openai-responses-gpt6` | 提高 `openai` 最低版本至 2.37.0 |
| `9534e0d` | `feat/openai-responses-gpt6` | 新增 CHANGELOG 與本紀錄 |
| `2f4829c` | `feat/layered-cache` | 分層快取、partial reprocess、force 重翻、frames 分資料夾 |
| `a246ac0` | `fix/frame-stale-cleanup` | 完整重跑時清除同畫質殘留 frame |
| `970f483` | `fix/history-delete-consistency` | 單筆刪除同步清除同影片本地歷史 |

本節狀態截至 `c8e8c3e`（2026-11-29 補齊 PR #3/#4 的文件 commit；前一個程式碼 merge 為 `791a657`，PR #4）。PR #1–#4 已合併。後續合併會推進 `main`，實際 HEAD 請以 `git log --oneline -1` 為準。

分支現況（2026-11-29 以 `git ls-remote --heads origin` 核對）：

- 本地與 `origin` 都存在且同步：`feat/openai-responses-gpt6`、`feat/layered-cache`、`fix/frame-stale-cleanup`、`fix/history-delete-consistency`。
- `fix/youtube-quality-and-nav` **只存在本地**，`origin` 上沒有這個分支。它的兩個 commit `d88f2b6`、`729a925` 是 PR #1（head 為 `feat/openai-responses-gpt6`）的祖先，已進入 `main`，內容沒有遺失；保留或刪除這個本地分支都不影響 `main`。

`feat/openai-responses-gpt6` 包含前兩個 commit 作為祖先；`feat/layered-cache` 從合併後的 `main` 切出。
本紀錄與 `CHANGELOG.md` 的文件修正見 `git log`。

## 3. 測試環境

| 項目 | 版本／設定 |
|---|---|
| OS | Windows 11 Pro 10.0.26300 |
| Python | 3.11.12（uv 管理；建議 3.11.x，3.12+ 未驗證） |
| uv | 0.6.16 |
| Node / npm | 24.22.1 / 12.2.1 |
| ffmpeg | 8.1.1-full_build（建議近期 full build；需含 libmp3lame） |
| yt-dlp | 2026.11.23 |
| openai SDK | 2.37.0 |
| Playwright CLI | 0.1.22（Chrome headed） |
| Herdr | 0.9.5（後端 `wF:p2`、前端 `wF:p3`） |
| 服務 | 後端 8000、前端 3000 |

`.env` 金鑰狀態（只記存在與否，不記值）：

- `OPENAI_API_KEY`：真值（已驗證；不在文件記錄內容）
- `GEMINI_API_KEY`：真值，輕量呼叫成功
- `GROQ_API_KEY`：真值，Whisper 成功
- `ANTHROPIC_API_KEY`：仍是 `.env.example` 佔位字串

> `.env` 已被 `.gitignore` 忽略，未進入任何 commit。

## 4. 變更內容

### 4.1 yt-dlp 與下載

- `backend/pyproject.toml`、`uv.lock`：`yt-dlp==2026.11.23`。
- `backend/services/youtube.py`：
  - client 順序改為預設 client → Android → TV → Web。
  - 403、`Requested format is not available`、`page needs to be reloaded` 才換 client。
  - 輸出模板改 `{video_id}.%(ext)s`，下載後用 `pathlib.Path.glob` 找實際檔案。
- `backend/app.py`：刪除影片時支援 `.mp4/.webm/.mkv`。

### 4.2 1080p 與截圖

- `backend/services/frame_extractor.py`：`resolution_map` 補 `"1080": 1080`。
- 實測下載：來源 1920×1080，下載結果 `1920×1080 .webm`、42,576,500 bytes。
- 實測 frame：`1920×1080`。
- ~~**仍未解**：`compress_frame(max_width=1280)` 會在壓縮階段把實際 App frame 縮到 1280 寬（16:9 為 1280×720）。~~ 已於 2026-11-30 修正，見 [4.18](#418-影格寬度依畫質輸出fixframe-width-by-quality2026-11-30)。

### 4.3 Whisper 422

- `backend/models/schemas.py`：`whisper_provider` 改 `Optional[WhisperProvider]`。
- 前端未勾 AI 字幕時送 `null`，不再 422。
- 實測：原始 UI payload 送出回 200，命中快取並回 111 張。

### 4.4 導覽按鈕

- `frontend/src/components/SlideViewer.js/.css`：按鈕移入圖片 wrapper，以 `position:absolute; top:50%` 綁定圖片中心。
- 修正前 y：461 → 447 → 419（隨字幕高度跳）。
- 修正後桌面：按鈕中心固定；量測 delta 0–1px；手機 390px delta 0；`hscroll=0`。

### 4.5 Ollama

- `backend/services/ollama_config.py`：
  - `OLLAMA_CLOUD_ONLY`：只允許 tag 含 `cloud` 的模型（`:cloud`、`:31b-cloud`）。
  - embedding 模型一律排除。
  - `OLLAMA_DEFAULT_MODEL`：request 未指定時使用。
  - 無模型、非雲端模型、embedding 模型都有明確錯誤。
- `ai_outline.py`、`ai_translator.py`：移除 `llama3.2` 硬編碼，改用 `resolve_model()`。
- `VideoInput.js`：選 Ollama 時等 `/api/ollama/models` 回傳後選第一個實際模型；若已儲存模型不在清單中會自動替換。
- 實測 `/api/ollama/models`：5 個雲端模型，`qwen3-embedding` 不出現。

### 4.6 啟動腳本（Windows / macOS）

- `setup_and_start.bat`：
  - Python 版本提示改為 3.11+。
  - ffmpeg 由「選用」改為必要，缺少時直接提示安裝。
  - 不論 `.venv` 是否存在，**每次啟動都執行 `uv sync`**。
- `start.sh`：
  - 啟動前 `cd` 到腳本所在目錄。
  - 補 ffmpeg 必要檢查、uv 官方安裝指令。
  - 每次啟動執行 `uv sync`；`npm install` 失敗會中止。
- `setup_and_start.py`：
  - 啟動時 `chdir` 到專案根目錄。
  - Python 版本提示改為 3.11+；若腳本本身低於 3.11 會提示後端仍由 uv 使用 3.11。
  - 執行時印出實際 Python 版本，並提醒**建議 3.11.x**（實測 3.11.12；3.12+ 未驗證）。
  - 既有 `.venv` 會執行 `uv sync --no-install-project` 更新依賴。
- `start.sh` 與 `.bat` 啟動時也會顯示建議 Python 3.11.x。
- 三個腳本都會顯示／提醒 ffmpeg 實測版本 `8.1.1-full_build`，並要求 full build 與 `libmp3lame`。
- README/CLAUDE 補上 Windows／macOS 一鍵腳本入口與手動 uv 指令。

### 4.7 分層快取與 frames 分資料夾

- 結果 JSON 加入 `signature`（base + translation/outline）與 `cache.mode`。
- 完整 signature 相同才直接回結果；base 相同時 partial reprocess：重用影片/字幕/截圖，只重跑翻譯/大綱。
- 翻譯快取新增 `.translated.meta.json`（source/target/provider/model/effort）；換模型不再誤用舊翻譯。
- 新增 `force_retranslate`，UI 有「強制重新翻譯」選項；partial 時跳過翻譯快取。
- frames 改為 `storage/frames/{video_id}/{quality}/frame_*.jpg`；ZIP 可帶 `?quality=`；舊扁平格式仍可下載/清理。
- UI 顯示快取模式與參數；SlideViewer 提供「清除此影片快取」。
- 舊版結果無 signature、舊翻譯無 metadata 時，第一次會完整重跑/重翻。

### 4.8 OpenAI Responses API

- `backend/services/openai_config.py`：
  - 預設模型 `gpt-6-sol`，可用 `OPENAI_DEFAULT_MODEL` 覆寫。
  - `reasoning_effort`：`none / low / medium / high / xhigh / max`，預設 `medium`，可用 `OPENAI_REASONING_EFFORT` 覆寫。
- `ai_translator.py`、`ai_outline.py`：
  - 改用 `client.responses.create()`、`instructions`、`input`、`reasoning={"effort": ...}`、`max_output_tokens`。
  - 使用 `response.output_text`；不再送 temperature。
  - 只有 `gpt-6*` 模型送 reasoning；舊模型不送。
- `schemas.py`／`app.py`：新增 `reasoning_effort` 並傳入兩個服務。
- `VideoInput.js`：
  - OpenAI 模型改為 text + datalist，可自由輸入。
  - 思考強度 select 含「預設（medium）」。
  - 模型/思考強度留空時送 `null`，後端套用環境預設。
- `.env.example`／`.env`：新增 `OPENAI_DEFAULT_MODEL=gpt-6-sol`、`OPENAI_REASONING_EFFORT=medium`。

### 4.9 檔案結構

```
storage/                          # gitignored，由後端管理
├── videos/
│   └── {video_id}.{mp4|webm|mkv}
├── subtitles/
│   ├── {video_id}.{lang}.srt
│   ├── {video_id}.{lang}.optimized.srt
│   ├── {video_id}.{lang}.translated.srt
│   └── {video_id}.{lang}.translated.meta.json
├── frames/
│   └── {video_id}/
│       └── {quality}/
│           └── frame_0001_{timestamp}s.jpg
├── results/
│   └── {video_id}_{quality}.json  # signature + cache + result
└── audio/
    └── {video_id}.mp3
```

- 新結果使用 `{video_id}/{quality}/` frame 結構；舊版扁平 frame 仍可讀取、下載與清除。
- 舊版結果可能沒有 `signature`，舊翻譯可能沒有 `.meta.json`；第一次請求會完整重跑/重翻。
- `DELETE /api/video/{video_id}` 會清結果、影片、字幕、翻譯 metadata、frame 資料夾。

### 4.10 Web UI 歷史記錄與資料夾

- 側邊欄 ☰ 開啟；📁+ 新增資料夾；✏️ 重新命名；🗑️ 刪除資料夾。
- 刪除資料夾只把項目移到「未分類」，不刪影片/檔案。
- 拖到資料夾標題可移動項目；拖到「未分類」可移出；同分類內拖曳可排序。
- 資料夾與排序只存在 localStorage（`historyFolders`、`folderId`），不進後端。
- 單筆 🗑️ 與 Viewer「清除此影片快取」都會呼叫 `DELETE /api/video/{video_id}`，刪除該影片所有畫質/檔案。
- 單筆 🗑️ 與 Viewer 的「清除此影片快取」都會移除同 `video_id` 的所有本地歷史，避免後端已刪檔但 UI 留下失效項目。
- 「清除全部」逐筆呼叫 DELETE，清空本地 `videoHistory` 與 `lastHistorySync`，但**保留資料夾定義**。
- 若後端刪除失敗，會 alert 顯示失敗數量；本地歷史仍會清空。

### 4.11 翻譯失敗處理（`fix/translate-batch-errors`）

修正前：`translate_batch()` 每批 `except` 後把原文塞回結果；四個 provider 又在數量不符時整批換回原文；`app.py` 無條件寫入成功翻譯 metadata。結果是「翻譯完成」但內容是原文，且錯誤被快取固化。

修正後：

- 新增 `backend/services/translation_outcome.py`：`TranslationOutcome`（`texts` 長度必定等於輸入）、`BatchFailure`（失敗索引範圍、嘗試次數、錯誤訊息）、`run_with_retries()`。
- `translate_batch()` 與 `translator.batch_translate()` 都改回傳 `TranslationOutcome`。
- 重試策略：暫時性錯誤重試 3 次（退避 1s、2s）；`429`／`quota`／`rate limit`／`401`／`403`／金鑰未設定等判為永久性錯誤，**不重試**且中止剩餘批次（`aborted=True`），避免對額度已耗盡的服務連續請求。
- provider 回傳數量不符 → 視為批次失敗（重試）；刪除 `_translate_with_openai/claude/gemini/ollama` 內四份重複的靜默回填。
- `app.py`：`translate_subtitle_texts()` 回傳 `(texts, provider, translation_info)`；`partial` 時
  - 結果 JSON 寫入 `translation`（`status`、`untranslated_count`、`untranslated_indices`、`failed_batches`、`aborted`、`error`）；`failed_batches` 只計算真的發出請求的批次，永久性錯誤後補記的「跳過」範圍不列入
  - 刪除 `*.translated.meta.json`，下次請求會重新翻譯
  - job 歷程顯示「字幕翻譯部分失敗：N 段保留原文」
  - 完整結果快取不再把 `translation.status == "partial"` 當命中
- `SlideViewer` 在標題下方顯示「⚠️ 翻譯未完成：N 段保留原文」；額度/金鑰錯誤另註「已停止重試」。
- 前置設定錯誤（例如 Ollama 模型未指定）仍直接拋出，由 `app.py` 降級 Google，不受重試影響。

### 4.12 舊翻譯結果遷移與死路徑清理（`fix/legacy-translation-cache`，2026-11-30）

PR #7 之後仍有一個漏洞：修正前產生的結果沒有 `translation` 欄位，翻譯可能是靜默回填的原文，但簽名相同時仍直接回完整快取，永遠不會重試。

- `TRANSLATION_META_VERSION` 由 1 升到 2 → 舊翻譯 metadata 一律失效（一次性重翻）。
- `is_legacy_translation_result()`：有翻譯內容（`translated_subtitle` 或 frame 的 `subtitle_translated`）但沒有 `translation` 欄位 → 視為舊結果。
- `should_serve_full_cache()`：完整快取命中的唯一判斷點（簽名相符、非 partial、非舊結果、非強制重翻）。
- 移除 `translate_subtitle_segments()`、`translate_srt_file()`（`translator.py`）：會吞錯且無呼叫端。Google 只剩 `translate_text()`（失敗拋錯）與 `batch_translate()`（回 `TranslationOutcome`）。
- 新增 `backend/tests/test_cache_decisions.py`（12 項）：舊結果判定、命中矩陣、metadata 版本失效。

### 4.13 Whisper 語言正規化（L1，`fix/whisper-language-normalization`）

**決定**：只做 L1（正規化＋Google 來源映射）、舊檔沿用、正規化目標 `zh`；OpenCC 拆到 `docs/TODO.md` #14／#15 另行決定。

- 新增 `backend/services/language_codes.py`：
  - `normalize_language()`：語言名稱→ISO 639-1（`Chinese`／`chinese`／`zh-TW`／`zh-Hant` → `zh`），未知值保留原字串，空值 → `auto`。
  - `to_google_source()`：`zh` → `zh-CN`（deep_translator 只接受 `zh-CN`／`zh-TW`，裸 `zh` 會拋 `LanguageNotSupportedException`）。
  - `is_language_code_like()`：區分檔名中的語言是「名稱」還是「代碼」。
- `audio_transcription.transcribe_video()` 存檔前正規化 → 檔名 `{video}.zh.srt`。
- `translator.translate_text()` 送 Google 前套映射；`/api/translate` 一併受益。
- `ai_translator` 的語言名稱表補 `zh`。
- `app.find_legacy_whisper_transcript()`：命中語言名稱形式的舊檔（`.Chinese.srt`、`.english.srt`）就跳過 Whisper 呼叫，省費用與時間；代碼形式（`.zh-Hant.srt`）不沿用，避免把 YouTube 字幕誤當 Whisper 產物。

**新增 15 項測試**（`test_language_codes.py`、`test_whisper_transcript_reuse.py`），全套 72 passed。

**已知風險**（詳見 `docs/TODO.md`）：
- `source_lang` 變動使 Whisper 影片的翻譯 metadata 失效，第一次會重翻（一次性）。
- `zh → zh-CN` 是 Google 唯一接受的簡體代碼；若來源其實是繁體，Google 可能先繁→簡再翻回，造成用詞走樣（未觀測到，列為風險）。
- 代碼形式 Whisper 字幕不自動沿用（#16）；OpenCC 的不可逆與用詞改寫風險保留在 #14／#15。

### 4.14 Whisper 轉錄 sidecar 標記（`fix/whisper-transcript-reuse-marker`）

- `transcribe_video()` 寫 `{video}.{lang}.whisper.json`（provider、language、raw_language、created_at）。
- `find_reusable_whisper_transcript()`：有標記且 provider 相符才沿用；沒有標記退回舊命名偵測；provider 不同則重轉。
- `DELETE /api/video/{id}` 一併清除 `*.whisper.json`。
- 新增 7 項測試，全套 79 passed。

**實測發現的新風險**：Whisper 對英文影片輸出 `en`，與 YouTube 的 `.en.srt` 同路徑，會直接覆寫（詳見 `docs/TODO.md` #17，尚未修正）。

### 4.15 Whisper 字幕改用 `.whisper.srt` 後綴（A-lite，`fix/whisper-srt-suffix`）

**問題**：Whisper 對英文影片輸出 `en`，寫入 `{video}.en.srt`，與 YouTube 下載的 `.en.srt` 同路徑，會直接覆寫（#17）。

**決定**：A-lite —— 新產出用 `{video}.{lang}.whisper.srt`；舊檔不移除、不搬移，沿用邏輯繼續支援。未採 B（`subtitles/whisper/` 目錄分離），因為它會讓既有 5 筆結果的 `subtitles` 路徑全部失效：下載字幕 404，`reprocess_translation_and_outline()` 的 `Path.exists()` 檢查失敗，舊結果 partial 重跑會退化成完整重跑（重新下載影片）。

**實作**

- `audio_transcription.save_transcription_as_srt()` 改存 `{video}.{lang}.whisper.srt`。
- `find_reusable_whisper_transcript()` 依序嘗試 `.whisper.srt` → 舊 `.srt`（PR #9／#10），provider 仍由 sidecar 驗證。
- 刪除流程不變（`{video}*.srt` 已涵蓋新後綴）。
- 新增 7 項測試，全套 86 passed。

**兩項副作用**

1. 同語言會存在兩份字幕（YouTube `.srt` 與 Whisper `.whisper.srt`）；磁碟增量 KB 級，刪除影片時一併清理，但手動整理需知道兩種命名。
2. 翻譯檔仍不分來源：`{video}.{target}.translated.srt` 只有一份，換來源重翻會互相覆寫（既有設計，A/B 都未處理）。

### 4.16 前端三項修正（`fix/frontend-slide-reset-and-ollama-url`）

- **#5 切換結果不重置頁碼**：新增 `frontend/src/utils/slideKey.js`，`App.js` 以 `key={slideViewerKey(result)}` 讓 SlideViewer 重新掛載；key 由 `video_id` ＋ cache signature 組成，舊結果沒有 signature 時用 `processing_time`／`total_frames`。
- **#6 重置設定漏清 Whisper**：`getDefaultSettings()` 補 `useAiTranscription`／`whisperProvider`／`whisperApiKey`，`handleClearSettings()` 一併重置。
- **#7 Ollama URL 硬寫**：`api.js` 匯出 `API_BASE_URL` 與 `getOllamaModelsUrl()`，`VideoInput` 改用它。
- 新增 9 項前端 jest 測試；`package.json` 加 `jest.transformIgnorePatterns` 讓 axios 1.x 的 ESM 可被 Babel 轉譯。

### 4.17 前端元件測試（RTL，`test/frontend-component-tests`）

- 新增 devDependencies：`@testing-library/react`、`@testing-library/jest-dom`、`@testing-library/user-event`、`@testing-library/dom`。
- `frontend/src/setupTests.js`：載入 jest-dom matchers，並補 `Element.prototype.scrollTo` stub（jsdom 未實作，SlideViewer 縮圖置中會用到）。
- 新增 5 項元件測試：
  - `VideoInput`：重置設定清掉 Whisper 勾選／provider／金鑰；取消確認時不重置；選 Ollama 時以 `getOllamaModelsUrl()` 取得清單。
  - `SlideViewer`：重新掛載後頁碼回到第 1 張；同一份結果重新渲染不重置。
- 全套前端測試 14 項、後端 86 項。

### 4.18 影格寬度依畫質輸出（`fix/frame-width-by-quality`，2026-11-30）

- `frame_extractor.py` 新增 `FRAME_WIDTH_BY_QUALITY`（360→640、480→854、720→1280、1080→1920）與 `resolve_frame_width()`；`app.py` 依 `request.quality` 傳入 `max_width`。JPEG 品質維持 q85，來源較窄時不放大。
- **量測**（`mNNs0mKMlF4.webm`，1920×1080、959.6s，20 個等距取樣，5%–95%）：

| 設定 | 平均/張 | 最小 | 最大 | 503 張總計 | 相對倍數 |
|---|---:|---:|---:|---:|---:|
| 1280 @ q85（修正前） | 123.5 KB | 59.5 KB | 216.7 KB | 1.21 GB | ×1.00 |
| 1920 @ q85（採用） | 225.3 KB | 114.3 KB | 394.1 KB | 2.21 GB | ×1.82 |
| 1920 @ q80（替代） | 195.7 KB | 98.4 KB | 341.9 KB | 1.92 GB | ×1.59 |

  方法：ffmpeg 抽原生 PNG → Pillow LANCZOS 縮放 → `JPEG(quality=q, optimize=True)`。現況 `storage/` 為 521 MB（frames 165 MB、videos 355 MB）。
- **真實驗證**：jNQ 以 1080p 處理，實際下載 1440×1080（片源限制），輸出 1440×1080、平均 121.3 KB，證明不放大。
- **驗收抓到 wiring bug**：`app.py` 原本以實例呼叫 `frame_extractor.resolve_frame_width()`，造成 `AttributeError`、job failed；改為直接 import 後通過。單元測試未覆蓋 wiring，屬於測試缺口（後續以 `frame_compression_settings()` seam 補上）。
- **品質可調（後續）**：`FRAME_JPEG_QUALITY`（1–100，預設 85）由 `resolve_frame_quality()` 讀取，非法值回 85。實測 jNQ 1080p：q85 平均 121.3 KB／張、q80 平均 113.9 KB／張（低細節影片約 −6%；mNNs 約 −13%）。

### 4.19 Production build 驗證（`chore/production-build-verification`，2026-11-30）

- 流程：停掉 3000 dev server → `npm run build`（未設 `CI=true`）→ `python -m http.server 3001` 提供產物 → playwright 驗證 → 關閉 3001 → 用 herdr 在 `wF:p3` 重開 `npm start`。
- 結果：建置 **20 秒**、產物 **938 KB**（`main.217fa057.js` 71.39 KB gzip、`main.801d9b31.css` 4.56 KB gzip）。先前「超過 7 分鐘未完成」未再現，且未改任何程式碼。
- 產物驗證：`title`、`#root`、標題文字正常；在另一個 origin（3001）下仍從後端同步到 5 筆歷史，代表預設 `REACT_APP_API_URL` 與 CORS 在 production build 正常。
- 警告：`ProcessingStatus.js` 有 3 個 eslint unused-var 警告（`useMemo`、`formatTimestamp`、`currentStepLabel`），不影響產物；但 `CI=true npm run build` 會因此失敗，另立 `docs/TODO.md` #18。
- 限制：API 位址在建置時烘進 bundle，換後端需重新 build。

### 4.20 清除 eslint 警告（`chore/clear-lint-warnings`，2026-11-30）

- `ProcessingStatus.js` 移除未使用的 `useMemo`、`formatTimestamp()`、`PROCESSING_STEPS`、`getCurrentStepInfo()`、`currentStepLabel`；未使用 eslint-disable，UI 行為不變。
- 新增 `ProcessingStatus.test.js` 3 項（完成、失敗、無 jobId）。
- **驗證**：`CI=true npm run build` 成功（6 秒，警告視為錯誤的環境下可建置）；前端測試 17 passed；dev server 熱重載正常。

### 4.21 `/api/translate` 錯誤行為文件化（`docs/translate-endpoint-errors`，2026-11-30）

- README 補：成功回應範例、錯誤行為表（429 額度、語言不支援 → 400 且 `detail` 帶原始錯誤）、語言參數規則（`source_lang` 可填名稱，中文 `zh`→`zh-CN`；`target_lang` 需支援代碼）、此端點不經 AI provider／不重試／共用 Google 額度。
- 實跑驗證：`en → zh-TW` 被 Google 限流 → 400；`en → xx-nope` → 400（`No support for the provided language`）；`source_lang: "Chinese"` 的錯誤為 429 而非語言錯誤，證明映射生效。成功案例因當下 IP 額度無法驗證，已在文件註明。

### 4.22 翻譯重試參數可配置（`feat/translation-retry-config`，2026-11-30）

- `translation_outcome.py` 新增 `resolve_max_attempts()`（`TRANSLATION_MAX_ATTEMPTS`，1–10，預設 3）與 `resolve_retry_backoff()`（`TRANSLATION_RETRY_BACKOFF`，逗號分隔秒數，每個 0–60，預設 `1,2`）。
- `run_with_retries()` 未指定參數時讀環境變數，AI 與 Google 兩條翻譯路徑共用；永久性錯誤（429／401／403）仍不重試。
- 新增 27 項測試（合法／非法／邊界、實際重試次數與 sleep 序列），後端全套 **138 passed**。
- 限制：暫時性錯誤難以穩定重現，驗證以單元測試為主；`.env` 於啟動時載入，改值需重啟後端。

### 4.23 Ollama 模型競態（`fix/ollama-model-race`，2026-11-30）

- `handleSubmit()` 在送出前擋下：清單載入中、沒有可用模型、`aiModel` 不在清單內，各給明確提示；避免送出 `ai_model:null` 或前一個 provider 的模型名。
- **驗證**：
  - 元件測試 3 項（載入中擋下、載入後送出第一個模型、無模型擋下）；前端測試 **20 passed**。
  - playwright 實測：把 `/api/ollama/models` 延遲 3 秒，填 URL、選 Ollama、立刻送出 → 提示「Ollama 模型清單載入中，請稍候再送出」，`/api/video/process` 請求數 **0**；3 秒後模型欄顯示 `deepseek-v4.1-flash:cloud`（5 個選項）。
- 限制：只在 UI 層擋；直接呼叫 API 仍可送 `ai_model:null`，後端回退 `OLLAMA_DEFAULT_MODEL`。

### 4.24 Provider 佔位字串偵測（`fix/provider-placeholder-detection`，2026-11-30）

- 新增 `backend/services/ai_keys.py`：`is_placeholder_key()`／`is_configured_key()`；`get_available_providers()` 改用它，空值與 `your_*_key_here`、`_here`、`example`、`placeholder`、`changeme`、`replace_me`、`xxx`、`<...>` 都視為未設定。
- 刻意**不強制前綴檢查**：自架 OpenAI 相容 gateway 的自訂 key（`local-...`）會被誤判，寧可漏報也不要錯報。
- **驗證**：22 項單元測試；實跑 `/api/ai-providers` 從 `["openai","claude","gemini","ollama"]` 變成 `["openai","gemini","ollama"]`（`.env` 的 `ANTHROPIC_API_KEY` 為佔位字串）。
- 限制：只影響 provider 顯示；實際呼叫仍用 `.env` 的 key，佔位值會以 `partial` 收場。

## 5. 驗收證據

| 驗收項目 | 結果 |
|---|---|
| 後端 `py_compile` / import | PASS |
| 前端 dev compile | PASS |
| `bash -n start.sh` | PASS |
| `python -m py_compile setup_and_start.py` | PASS |
| `setup_and_start.bat` | 靜態檢視；未實際啟動，避免與現有服務衝突 |
| OpenAI Responses 實呼（`.env` key） | `gpt-6-sol` + medium 回 `OK` |
| OpenAI 完整 UI 流程 | 503 張、506.6 秒、大綱 1684 字 |
| OpenAI 繁體檢查 | 503 段；只屬於簡體的字元殘留 **0** |
| 空白模型/思考強度 payload | `ai_model:null`、`reasoning_effort:null` |
| 空白預設後端實測 | `Hello world` → `世界，你好`（gpt-6-sol / medium） |
| 自訂模型 + 強度 payload | `gpt-6.2-astra` / `high` |
| UI 金鑰空白 → `.env` | 請求 `api_key:""`、`whisper_api_key:""`，Whisper/翻譯成功 |
| Groq Whisper | 成功，產生 `*.Chinese.srt` |
| Gemini key | 輕量呼叫成功（未跑完整影片） |
| OpenRouter key | 401（OpenAI endpoint）／402（OpenRouter 無額度），不可用 |
| UI 導覽 | 桌面/手機固定，無水平滾動 |
| 1080 下載/截圖 | 下載 1920×1080；FrameExtractor 1920×1080 |
| 刪除 `.webm` | PASS |
| 分層快取：全新處理 | `fresh`；frames 寫入 `{video_id}/{quality}/`，6 張 |
| 分層快取：換語言 | `partial`；frame mtime 不變，產生 ja SRT/meta |
| 分層快取：換模型 | `partial`；translation meta 的 model 變更，重新翻譯 |
| 分層快取：改截圖位置 | `fresh`；base signature 不同，重新下載/截圖 |
| 強制重新翻譯 | `partial`；翻譯 meta mtime 變更，frame 不變 |
| 完整快取命中 | `cache`；訊息「已載入完整快取結果」 |
| ZIP：單一畫質 | `?quality=720` → 6 個 `frame_*.jpg` |
| ZIP：全畫質 | 包含 `720/frame_*.jpg` 相對路徑 |
| ZIP：舊扁平 frames | `mNNs0mKMlF4` → 503 張，舊路徑可下載 |
| UI 快取資訊 | `partial（重用影片/截圖）｜720p｜翻譯 ja｜ollama / deepseek...` |
| UI 強制重翻 payload | `force_retranslate:true` |
| UI 清除快取 | 移除 nested frames、results、字幕、meta，回首頁 |
| 舊扁平 cleanup | 測試用舊檔與 nested 檔皆刪除 |
| 完整重跑 stale frame | 先放置 `frame_9999_stale.jpg`，重跑後 stale 檔不存在、只剩當次 frame |
| AI 字幕核取方塊 | 480p + Groq：`English.srt` 4 段、4 張；不勾時 `en.srt` 6 段、6 張 |
| 單筆刪除本地歷史 | 兩筆同 `__testdel__` 測試記錄，刪一筆後兩筆皆移除；正式 jNQ 6 張保留 |
| 翻譯失敗可重現（修正前） | 打樁 provider 拋 `429`：`translate_batch` 回原文、無例外、log 仍印 `Translation complete: 3/3` |
| 翻譯數量不符可重現（修正前） | 打樁只回 1/3 筆：結果被補成 3 筆原文，僅有 `[WARNING]` |
| `uv run pytest -q` | 26 passed（`backend/tests/`，離線；provider 打樁） |
| 批次失敗語意 | 暫時性錯誤重試 3 次；`429` 只嘗試 1 次、`aborted=True`、剩餘批次不再呼叫 |
| 部分失敗標記 | 失敗批次保留原文、`untranslated_indices` 正確、成功批次不受影響 |
| `partial` 不進快取 | `is_partial_translation()` 為真時跳過完整快取命中；翻譯 metadata 被刪除 |
| `POST /api/translate` | Google 失敗時改回 400（不再回傳原文）；前端無呼叫端 |
| 真實 E2E：無效 OpenAI key | `jNQXAC9IVRw`（480p）job 完成；`translation.status=partial`、`untranslated_count=6`、`failed_batches=1`、`aborted=true`；job 歷程出現「AI 翻譯有 6 段失敗，保留原文」 |
| 真實 E2E：partial 不被當快取 | 同參數第二次請求 `cache.mode` 仍為 `partial`，server log 出現 `skipping full cache hit so translation can be retried` |
| 真實 E2E：不寫成功 metadata | `storage/subtitles/` 只有 `jNQXAC9IVRw.zh-TW.translated.srt`，沒有 `.translated.meta.json` |
| 真實 E2E：UI 警告 | `SlideViewer` 顯示「⚠️ 翻譯未完成：6 段保留原文（openai）｜額度或金鑰問題，已停止重試｜未寫入翻譯快取，下次會重試」 |
| 前端熱重載 | dev server 未重啟（pid 22424，16:45 啟動）；bundle 已包含 `translation-warning` 與新 JSX |
| 舊結果不再命中完整快取 | `should_serve_full_cache()` 對「無 `translation` 欄位但有翻譯內容」回 False；對未翻譯的 jNQ 實檔回 True（正常命中） |
| 舊翻譯 metadata 失效 | 版本 1 的 `*.translated.meta.json` 會被 `load_cached_translation()` 拒絕；版本 2 正常載入 |
| 死路徑移除 | `grep translate_subtitle_segments\|translate_srt_file` 無結果；`py_compile` 通過 |
| 快取測試 | `uv run pytest -q` → **39 passed**（原 27 + 新增 12） |
| 語言正規化 | `normalize_language` 12 組輸入、`to_google_source` 映射、映射後代碼可通過 `GoogleTranslator` 驗證 |
| 舊檔沿用（真實 E2E） | 放入 `jNQXAC9IVRw.Chinese.srt` → job 顯示「沿用既有 Whisper 字幕 (zh／jNQXAC9IVRw.Chinese.srt)，略過重新轉錄」；`subtitles` key 為 `zh` |
| Google 來源映射（真實 E2E） | 同一支影片關閉 AI 翻譯走 Google：錯誤由 `LanguageNotSupportedException` 變成 `429 TooManyRequests`，證明語言驗證已通過、只剩當下 IP 限流 |
| 429 處理 | Google 429 只嘗試 1 段即中止、標記 `partial`、未寫 metadata |
| 全套測試 | `uv run pytest -q` → **72 passed** |
| sidecar 寫入（真實 UI 執行） | 480p + Groq Whisper：後端 log `[Whisper] Language normalized: 'English' -> 'en'`，產生 `jNQXAC9IVRw.en.srt` 與 `jNQXAC9IVRw.en.whisper.json`（provider=groq） |
| 沿用既有轉錄（真實 UI 執行） | 720p + 無效 Groq 金鑰：job 完成，訊息 `沿用既有 Whisper 字幕 (en／jNQXAC9IVRw.en.srt)，略過重新轉錄`；金鑰無效仍成功，證明未呼叫 Whisper API |
| 圖片載入 | SlideViewer 7 個 img（主圖＋6 縮圖）全部 `naturalWidth > 0`，0 broken |
| 全套測試 | `uv run pytest -q` → **79 passed** |
| `.whisper.srt` 命名（真實 UI） | 1080p + Groq Whisper：產生 `jNQXAC9IVRw.en.whisper.srt` 與 `.whisper.json`，job 訊息 `Whisper 字幕產生完成 (en)` |
| YouTube 字幕未被覆寫 | 同一支影片的 `jNQXAC9IVRw.en.srt` md5 前後皆為 `cecd400d…` |
| 沿用優先序（真實 UI） | 720p + 無效 Groq 金鑰：`沿用既有 Whisper 字幕 (en／jNQXAC9IVRw.en.whisper.srt)`，job 完成（未呼叫 API） |
| 全套測試 | `uv run pytest -q` → **86 passed** |
| 前端 jest | `CI=true npx react-scripts test --watchAll=false` → 5 suites / **14 passed** |
| 切換結果重置頁碼（真實 UI） | mNNs 503 張停在第 11 張 → 切到 jNQ → 顯示 `1/6`，主圖 `naturalWidth > 0` |
| 重置設定清 Whisper（真實 UI） | 勾選＋Groq＋金鑰 → 重置並確認 → 勾選為 false、`.ai-config-section` 消失；再展開為 `openai`／空金鑰 |
| Ollama URL（真實 UI） | 選 Ollama 時請求 `http://localhost:8000/api/ollama/models`、200、5 個模型 |
| 影格寬度映射 | 單元測試：360/480/720/1080 → 640/854/1280/1920；未知值回 1280；不放大 |
| 1080p 實際輸出 | jNQ 1080p 下載為 1440×1080（片源寬度限制），輸出 1440×1080、平均 121.3 KB |
| 量測（20 取樣） | 1280 q85 = 123.5 KB/張（1.21 GB/503 張）；1920 q85 = 225.3 KB（2.21 GB，×1.82）；1920 q80 = 195.7 KB（1.92 GB，×1.59） |
| Production build | `npm run build` → 20 秒、938 KB；3 個 eslint 警告（不影響產物） |
| Production 產物 smoke test | `http.server:3001` → title／`#root`／標題正常；新 origin 下同步到 5 筆歷史（API 與 CORS 正常） |
| `FRAME_JPEG_QUALITY=80` 實測 | 獨立 8002 實例：jNQ 1080p 平均 113.9 KB/張（q85 為 121.3 KB，−6%） |
| CI build（警告視為錯誤） | `CI=true npm run build` 成功（6 秒，無警告） |
| 前端測試 | 17 passed（新增 ProcessingStatus 3 項） |
| `/api/translate` 錯誤行為 | 實跑 3 種輸入：429 → 400、語言不支援 → 400、`Chinese` 來源錯誤為 429（映射生效） |
| 重試參數 | 27 項測試：合法／非法值、`0`／`11`／`61` 邊界、`run_with_retries` 實際次數與 sleep 序列；後端 138 passed |
| Ollama 競態（元件） | 3 項測試：載入中擋下、載入後送出第一個模型、無模型擋下；前端 20 passed |
| Ollama 競態（真實 UI） | 延遲模型清單 3 秒 → 提前送出顯示提示、`/api/video/process` 請求數 0；載入後模型欄為 `deepseek-v4.1-flash:cloud`（5 個選項） |
| 佔位 key 偵測 | 22 項測試；`/api/ai-providers` 由 `[openai, claude, gemini, ollama]` 變為 `[openai, gemini, ollama]` |

## 6. 測試影片與結果

| 影片 | 長度 | 設定 | 結果 |
|---|---|---|---|
| `jNQXAC9IVRw`（Me at the zoo） | 19s | 720p / zh-TW、ja / Ollama deepseek、glm | 6 張；分層快取 full/partial/force、模型切換、ZIP、UI 清除測試 |
| `8xd_zdGJXyQ`（Claude Ship） | 662s | 1080p / zh-TW / Ollama deepseek | 111 張、163.7 秒；舊版快取切換失敗，修正後改以 jNQ 驗證 partial |
| `lnEpmSAwnkI`（Herdr 多 Agent） | 920s | 1080p / zh-TW / Ollama deepseek | 527 張、475.7 秒、大綱 860 字 |
| `3ZVWhFI5bpw`（AI 終端 herdr） | 684s | 1080p / zh-TW / Groq Whisper + deepseek | 294 張、353.3 秒；部分簡體殘留 |
| `mNNs0mKMlF4`（Claude 記憶系統） | 960s | 1080p / zh-TW / Groq Whisper + OpenAI gpt-6-sol medium | 503 張、506.6 秒、大綱 1684 字；0 個簡體殘留 |

實際 App frame 多為 1280×720（`compress_frame` 上限；此限制已於 4.18 修正，之後 1080p 會輸出原生寬度）；下載與 FrameExtractor 本身可到 1920×1080。

## 7. 已知問題與待辦

| 問題 | 影響 | 建議 |
|---|---|---|
| 舊結果無 signature／舊翻譯無 metadata | 升級後第一次需完整重跑／重翻 | 已提供相容 fallback；可接受一次性成本 |
| 舊翻譯 metadata 一次性失效 | 升級後第一次請求會重翻，舊 `*.translated.srt` 被覆寫 | 已於 `fix/legacy-translation-cache` 處理；屬刻意成本 |
| `partial` 會覆寫既有翻譯快取 | 先前成功的 `*.translated.srt` 被部分結果取代、metadata 刪除 | 刻意行為；需重跑翻譯才能恢復 |
| ~~`compress_frame(max_width=1280)`~~ | 1080 截圖仍是 1280 寬 | ✅ 已修正（4.18）：依畫質傳入寬度 |
| Whisper 語言名稱（Chinese） | 部分模型只轉部分繁體 | 正規化語言代碼、OpenCC 確定性轉換 |
| `/api/ai-providers` 佔位字串誤判 | 顯示已設定但實際無效 | 驗證金鑰格式或排除範例值 |
| 重置設定未清 Whisper 狀態 | 舊金鑰/勾選可能被重新儲存 | 補齊 reset 欄位 |
| `SlideViewer` currentSlide 未重置 | 切換歷史結果停在舊頁 | 監聽 result 變更重置 |
| Ollama 模型清單 URL 硬寫 | 遠端後端失效 | 使用 `REACT_APP_API_URL` |
| Ollama 自動選模型可能送 null | UI 顯示與實際環境預設可能不同 | submit 時用 `aiModel || ollamaModels[0]?.name` |
| production build 曾卡住 | 尚未乾淨 build | 停 dev server 後重跑 `npm run build` |

## 8. 重現方式

### 啟動

一鍵腳本：

- Windows：雙擊 `setup_and_start.bat`
- macOS / Linux：`./start.sh` 或 `python3 setup_and_start.py`

手動：

```bash
cd backend && uv sync && uv run python app.py
cd frontend && npm install && npm start
```

### OpenAI UI 設定

1. 輸入 YouTube URL。
2. 畫質選 `1080p`。
3. 翻譯語言選 `繁體中文`。
4. 勾選「使用 AI 生成字幕」（若影片無字幕），選 Groq 或 OpenAI。
5. 勾選「AI 翻譯 & 生成 AI 影片大綱」。
6. AI 提供商選 OpenAI；模型留空使用 `OPENAI_DEFAULT_MODEL`，或輸入 `gpt-6-sol`。
7. 思考強度選 `medium` 或留空使用 `OPENAI_REASONING_EFFORT`。
8. API 金鑰留空使用 `.env`；填入則優先使用 UI 值。
9. 開始處理。

### API 快速檢查

```bash
# 影片資訊
curl -X POST http://localhost:8000/api/video/info \
  -H "Content-Type: application/json" \
  -d '{"url":"https://youtu.be/mNNs0mKMlF4"}'

# 確認 Ollama 可用模型（需 OLLAMA_CLOUD_ONLY=true）
curl http://localhost:8000/api/ollama/models

# 確認 OpenAI key / Responses API（請先 source .env）
cd backend && uv run python -c "
import os
from dotenv import load_dotenv; load_dotenv('.env')
from openai import OpenAI
c=OpenAI(api_key=os.getenv('OPENAI_API_KEY'))
r=c.responses.create(model='gpt-6-sol', input='Reply OK only.', reasoning={'effort':'medium'}, max_output_tokens=50)
print(r.output_text)
"
```

## 9. 操作注意

- **UI 金鑰優先於 `.env`**：`api_key or env_key`；UI 欄位空白才回退 `.env`。
- 修改 `.env` 後需**重啟後端**，服務在 `__init__` 讀取金鑰。
- Ollama `:cloud` 模型仍經由本機 daemon（預設 `http://localhost:11434`）；需先 `ollama signin`。
- 換語言/模型/大綱會走 partial，重用影片與 `frames/{video_id}/{quality}/`；改畫質或截圖位置才會完整重跑。
- 表單「強制重新翻譯」會跳過翻譯快取；適合換模型或提示詞。
- `SlideViewer` 顯示快取模式與參數；「清除此影片快取」會刪除該影片所有畫質結果、影片、字幕與 frame 資料夾。
- 後端 job 狀態只存在記憶體；重啟後要用歷史結果查詢。
- `storage/` 為 gitignored；測試產物不會進 commit。

## 10. 後續建議順序

1. 調整 `compress_frame` 寬度，讓 1080p 真正輸出 1920 寬。
2. Whisper 語言正規化 + OpenCC（中文→繁體）。
3. 修正 provider 佔位誤判、重置設定、`currentSlide`、Ollama URL。
4. 停 dev server 後重跑乾淨 production build。
5. 補 UI 端到端驗證：用無效金鑰觸發 `partial`，確認警告與「下次重試」行為。
