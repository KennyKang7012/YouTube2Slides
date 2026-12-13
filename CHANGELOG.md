# Changelog

本專案採用 [Keep a Changelog](https://keepachangelog.com/zh-TW/1.1.0/) 的精神，日期格式為 `YYYY-MM-DD`。  
完整驗收與重現紀錄見 [docs/2026-11-29-change-record.md](docs/2026-11-29-change-record.md)。

## [2026-12-14]

### Added

- 新增專案層級技能包 `.claude/skills/herdr-env-detect/`：跨平台 Bash／PowerShell 偵測 Herdr App + herdr-core、僅 herdr-core、Herdr TUI 與一般終端，輸出可用 CLI 與 `--verify` 版本／server 檢查；含自我測試與 10 項 pytest。
- `CLAUDE.md` 與 `README.md` 文件索引加入技能包。

### Fixed

- `herdr-env-detect`：Bash／PowerShell 偵測新增 WSL 判斷與警告（Windows 的 `HC_*`／`HERDR_*` 不會繼承），文件改為 Windows 優先使用 PowerShell 版或 Git Bash；新增 `wsl_detected` 欄位，Bash／PowerShell 自我測試各 6 項、pytest 新增 2 項（總 247）。
- 對齊 `docs/herdr_tui_vs_herdr_core.md` 與技能包：補上 WSL 使用限制、三態與技能包四種判定的術語說明，以及技能包快速偵測連結。

## [2026-12-13]

### Added

- `WHISPER_GLOSSARY`：逗號／換行分隔的專有名詞會作為 OpenAI／Groq Whisper 的 `prompt`，降低產品名與人名拼錯；去重、上限 240 字元，未設定時不傳。若偵測到 prompt 被回顯（靜音／音樂段落），會自動重試一次不帶 prompt。新增 9 項測試。
- `WHISPER_GLOSSARY_REPLACEMENTS`：`wrong=right` 精確替換表，長字優先、區分大小寫，套用到全文與 segments；用於 prompt 無法穩定修正的產品名。新增 8 項測試。
- Per-video 替換表：`storage/glossary/{video_id}.json`，與全域替換表合併、同名 key 以 per-video 為準；適合 `Cloud`／`Codes` 這類上下文相關詞。新增 5 項測試。
- Whisper manual revision 保護：sidecar 記錄 `sha256`／`manual_revision`，人工修正即使 provider 變更也沿用；覆寫前備份到 `storage/backups/`。新增 5 項測試。
- Whisper 中文繁化（L3）：`zh` 轉錄後以 OpenCC `s2tw` 產生 `{video}.{lang}.tw.srt`，原始 `.whisper.srt` 保留並作為 frames／翻譯來源；逐段 gate（`t2s` 傳統字比例 <10%）避免 `核准→覈准`、`和面板→麵板`、`了→瞭` 等誤改。新增依賴 `opencc-python-reimplemented==0.1.7`、`backend/services/chinese_conversion.py` 與 9 項測試。

### Fixed

- Ollama 思考模型大綱截斷：`_generate_with_ollama` 的 `num_predict` 由 2000 提高到 8000。`glm-5.2:cloud` 的 thinking tokens 原本在 2000 內用完，可見回覆在 465 字被切斷；修正後 8.6s、1,421 字、三章完整。新增 `tests/test_ai_outline_ollama.py` 1 項。
- 字幕以 `dangerouslySetInnerHTML` 渲染（R1 XSS）：`SlideViewer.js` 改為純文字節點，避免 YouTube／Whisper／AI 字幕中的 HTML 被執行；`.subtitle-box p` 加 `white-space: pre-wrap` 保留換行。新增 jest 回歸測試（`<img onerror>`、`<script>`）。
- `POST /api/video/info`、`POST /api/video/process` 的 `url` 未驗證（R2 SSRF）：新增 YouTube host 白名單（`backend/models/schemas.py`），只接受 http(s) 的 `youtube.com`／子網域與 `youtu.be`，拒絕 `file://`、內網與其他網域；新增 18 項 pytest。
- ffmpeg 局部失敗時字幕與畫面錯位（R5）：`extract_frames_with_subtitles()` 與翻譯指派改用 `frame["index"]` 對齊原始時間點，不再按清單位置配對。
- 完整快取命中未檢查影格檔存在（R7）：新增 `cached_frames_exist()`；影格缺失時不直接回快取，改走重跑。
- ffprobe `r_frame_rate` 使用 `eval()`（R10）：改用 `Fraction` 解析，非法值回 `0.0`，不再有程式碼執行風險。
- 快取翻譯命中時 `translation` 為 `null`（R11）：新增 `cached_translation_info()`，從 meta 補回 `provider` 與 `status: complete`。

### Security

- `/storage` 不再掛載整個目錄（R3）：只公開 `frames/` 與 `subtitles/`；`videos/`、`results/`、`audio/` 的靜態 URL 回 404。前端影格 URL 不變。
- CORS 收斂（R9）：移除 `allow_origins=["*"]` 與 `allow_credentials=True`，改為 `ALLOWED_ORIGINS` 白名單（預設 `http://localhost:3000`、`http://127.0.0.1:3000`）並關閉 credentials。

### Changed

- 字幕解析改為無狀態（R4）：`SubtitleProcessor` 不再保存 `self.segments`，`get_keyframe_timestamps()`／`get_subtitle_at_time()`／`merge_segments()`／`get_statistics()` 都改為顯式傳入 `segments`，避免並行 job 互相污染。
- 背景處理序列化（R6）：`process_video_task` 以 `processing_lock` 一次只跑一個 job，避免同影片或不同影片同時寫入 frames／results。代價是第二個 job 會排隊等待。
- 背景處理鎖改為 per-video（R6 後續）：`processing_lock` 換成 `get_video_processing_lock(video_id)`，同一影片（含不同畫質、不同 URL 形式）仍序列化，不同影片可並行；metadata 在取鎖前抓取（唯讀）。鎖物件隨處理過的影片保留至程序結束（每個僅數十 bytes）。
- 翻譯 metadata 新增 `source_variant`：Whisper `.tw.srt` 來源記為 `"tw"`，避免沿用簡體來源的舊翻譯；舊 metadata 沒有此欄位時 raw／YouTube 來源仍命中。
- Ollama 預設模型改為 `glm-5.2:cloud`（`.env`／`.env.example`／README／CLAUDE.md）：2026-12-13 實測 `5xuQ1HxImuY` 89 段 zh→zh-TW，80.6s、89/89、0 失敗、全繁體，台灣用語較一致（`視頻`→`影片`、`項目`→`專案`），大綱 1,885 字完整；代價是約 11 段保留半形逗號、句子較直譯。備選 `deepseek-v4.1-flash:cloud`（較順稿、標點較好）。UI 會送自己的模型選擇，只有 API 未指定 `ai_model` 時受影響；`.env` 需重啟後端才生效。
- 刪除保護（R8）：`DELETE /api/video/{video_id}` 在該影片有進行中 job 時回 `409`；並以 URL 解析出的影片 ID 提前註冊，縮小刪除與處理的競態窗口。
- 移除死碼 `TRANSLATION_SIGNATURE_KEYS`（R12）。

### Docs

- `docs/Review.md` 加入 README「文件」與 CLAUDE.md「文件索引」。
- `HANDOFF.md` 更新修正後 E2E 結果、修復狀態與待確認事項。
- 新增 `docs/herdr_tui_vs_herdr_core.md`：記錄 Herdr TUI（`HERDR_ENV`）與 Herdr App + herdr-core（`HC_TERMINAL_ID`）的差異、判斷方式與本專案規則；並補上一般終端／Herdr TUI／herdr-core 的三態偵測（Bash／PowerShell，`HC_TERMINAL_ID` > `HERDR_ENV` > 一般終端）。README／CLAUDE.md 文件索引同步。純文件變更，未改程式碼。
- `CLAUDE.md` 與 `docs/herdr_tui_vs_herdr_core.md` 補上 Coding Agent 啟動時的條件式確認規則：先讀專案規範與文件，再依 Herdr App／Herdr TUI／一般終端三態偵測套用對應 CLI 與啟動方式。
- 修正 `docs/herdr_tui_vs_herdr_core.md` 四處與三態規則不一致的敘述：Herdr TUI 的使用情形、`hc ls` 不能判斷程序身分、CLI 不可一律用 `hc`、`hc` 找不到時的原因與處理。
- 對齊 `docs/herdr_tui_vs_herdr_core.md` 的範圍描述與無法判定時的處理，與 `CLAUDE.md` 一致（涵蓋三態、回報並詢問）。
- 修正三態偵測順序：Herdr TUI 從 herdr-core terminal 啟動時，TUI pane 會繼承 `HC_*`；改以 `TERM_PROGRAM`（`herdr`／`ghostty`）區分，避免 TUI pane 被誤判為 herdr-core。`CLAUDE.md` 與 `docs/herdr_tui_vs_herdr_core.md` 同步。
- 修正 `CLAUDE.md` 的三態摘要表：改為依優先序四列，涵蓋 Herdr TUI 從 herdr-core 啟動並繼承 `HC_*` 的情況，與 `docs/herdr_tui_vs_herdr_core.md` 一致。

### Tests

- 後端 **235 passed**（新增 `tests/test_url_validation.py` 18 項、`tests/test_security_hardening.py` 4 項、`tests/test_processing_concurrency.py` 4 項、`tests/test_per_video_processing_lock.py` 4 項、`tests/test_frame_integrity.py` 3 項、`tests/test_review_cleanup.py` 5 項、`tests/test_whisper_glossary.py` 9 項、`tests/test_whisper_replacements.py` 8 項、`tests/test_whisper_per_video_glossary.py` 5 項、`tests/test_whisper_manual_revision.py` 5 項、`tests/test_whisper_traditional.py` 9 項、`tests/test_ai_outline_ollama.py` 1 項）。
- Whisper L3 runtime：20 秒 Groq 片段 7/7 段繁化；`WjU` 203 段改 156 段；`IAv0` 364 段改 2 段；二次轉換 0 段。
- Ollama smoke（`deepseek-v4.1-flash:cloud`）：翻譯 10 段 en→zh-TW 7.5s、10/10、0 失敗、全繁體（OpenCC `s2t` 0 變動）；大綱（前 15 段）10.6s、1,374 字。`/api/ai-providers`／`/api/ollama/models` 正常。
- GLM 完整 job（`5xuQ1HxImuY`，partial cache）：重用 89 幀與 `.zh.tw.srt`，重跑翻譯＋大綱：總計 1m37s、翻譯 89/89（80.6s）、`complete`、0 失敗、0 真正簡體；大綱 1,885 字、12.5s 完整。與 deepseek 32/89 段相同，差異主要為標點（11 段半形逗號）與台灣用語。
- GLM 翻譯對照（`glm-5.2:cloud`，同一 89 段來源）：79.2s、89/89、0 失敗、全繁體；台灣用語較一致（`視頻`→`影片` 全改、`專案` 4），但 13 段保留半形逗號、部分句子較直譯。未測 GLM 大綱。
- Ollama 完整影片 E2E（`5xuQ1HxImuY`，488s）：Groq Whisper 89 段 → L3 繁化 83 段 → Ollama 翻譯 89/89、`complete`、0 失敗（2m05s）→ 89 幀 → 大綱 833 字；總計 3m16s。譯文全繁體（`s2t` 2 字皆誤判）；ASR 專有名詞與 `#74` 幻覺仍需 glossary／人工修正。
- per-video 鎖 runtime 驗證：`WjUafw0p528` 與 `IAv0Yi5aDGA` 同時送出，兩個 job 的 `prepare`／`metadata` 在 1.5 ms 內先後開始且 metadata 時段重疊（舊全域鎖下第二個 job 會排到第一個完成後）；兩者都 `completed`、命中完整快取（203／364 幀）。同影片兩個請求也都 `completed`，203 幀。
- 前端 **21 passed**（新增 XSS 回歸測試 1 項）。
- **E2E（修正後）**：
  - `jNQXAC9IVRw` 360p：6 張影格、6/6 字幕對齊、同參數命中完整快取。
  - `IAv0Yi5aDGA` 1080p＋Groq Whisper：364 張 1920×1080、翻譯 `complete`（`zh` → `zh-TW`）、大綱 1,747 字、364/364 對齊。

## [2026-11-30]

### Added

- `docs/TODO.md`：待辦追蹤清單（13 項，含狀態標示、位置、驗證方式）。
- `backend/tests/test_cache_decisions.py`：12 項快取判斷測試（完整命中、`partial`、舊結果、`force_retranslate`、metadata 版本）。
- `backend/services/language_codes.py`：`normalize_language()`、`to_google_source()`、`is_language_code_like()`。
- `backend/tests/test_language_codes.py`、`test_whisper_transcript_reuse.py`：15 項語言正規化與舊檔沿用測試。
- Whisper 轉錄 sidecar `{video}.{lang}.whisper.json`：代碼形式檔名（`.zh.srt`）也能安全沿用；`backend/tests/test_whisper_marker.py` 7 項測試。
- Whisper 字幕改用 `{video}.{lang}.whisper.srt` 後綴（A-lite），與 YouTube 字幕並存；`backend/tests/test_whisper_srt_suffix.py` 7 項測試。
- 前端 jest 測試 9 項：`slideViewerKey()`、`getDefaultSettings()` 的 Whisper 欄位、Ollama 模型清單 URL。
- `FRAME_JPEG_QUALITY`（1–100，預設 85）：影格 JPEG 品質可調；1080p 想省空間可設 80（503 張約 2.21 GB → 1.92 GB）。
- 前端元件測試（RTL，5 項）：重置設定清 Whisper、取消確認不重置、選 Ollama 呼叫正確 URL、重新掛載頁碼重置、同結果重新渲染不重置。
- devDependencies：`@testing-library/react`、`jest-dom`、`user-event`、`dom`；`src/setupTests.js` 補 jest-dom 與 `Element.scrollTo` stub。
- `api.js` 匯出 `API_BASE_URL` 與 `getOllamaModelsUrl()`。

### Changed

- Production build 已驗證：`npm run build` 20 秒、938 KB，產物可正常載入並呼叫 API（新 origin 下同步到 5 筆歷史）；`CI=true npm run build` 亦可通過。
- `TRANSLATION_MAX_ATTEMPTS`（1–10，預設 3）與 `TRANSLATION_RETRY_BACKOFF`（逗號分隔秒數，0–60，預設 `1,2`）：翻譯暫時性錯誤的重試策略可調；非法值回退預設，永久性錯誤仍不重試。
- `TRANSLATION_META_VERSION` 由 1 升到 2：版本 1 的翻譯 metadata 一律失效，升級後第一次請求會重翻一次。
- 完整快取命中判斷集中到 `should_serve_full_cache()`；沒有 `translation` 欄位的舊結果不再被當完整快取命中，改走 partial 重跑翻譯。
- README 補上 `/api/translate` 的成功／錯誤行為（400 與 `detail`）、語言代碼規則與共用 Google 額度的說明。
- 清除 `ProcessingStatus.js` 的 eslint 未使用變數（`useMemo`、`formatTimestamp`、`PROCESSING_STEPS`、`currentStepLabel`）；`CI=true npm run build` 現在可通過。新增 `ProcessingStatus.test.js` 3 項，前端測試 17 passed。
- CLAUDE.md 新增「開發流程（每次修改都適用）」：先開分支、先寫測試、改完必跑 `uv run pytest -q`、文件與 TODO 同步。

### Fixed

- 影格寬度改依畫質輸出（360→640、480→854、720→1280、1080→1920），1080p 不再被壓到 1280 寬；來源較窄時不放大。1080p 的 storage 約為 1.82 倍（503 張實測 1.21 GB → 2.21 GB，量測見 `docs/TODO.md` #4）。
- 切換歷史結果時 `currentSlide` 停在上一支影片的位置：`SlideViewer` 改用 `slideViewerKey()` 重新掛載。
- 「重置設定」未清 `useAiTranscription`／`whisperProvider`／`whisperApiKey`。
- `VideoInput.js` 取得 Ollama 模型清單硬寫 `http://localhost:8000`，改為跟隨 `REACT_APP_API_URL`。
- Whisper 輸出與 YouTube 字幕同名（`.en.srt`）互相覆寫：新產出改存 `.whisper.srt`；舊檔保留供沿用（`docs/TODO.md` #17）。
- Whisper 語言名稱（`Chinese`）被當成 `source_lang` 與檔名：正規化為 ISO 639-1（`zh`），字幕檔改為 `{video}.zh.srt`。
- `deep_translator` 不接受 `Chinese`／裸 `zh`，導致 Whisper 中文影片的 Google 退路必定失敗：`translate_text()` 現在把 `zh` 映射為 `zh-CN`。
- 舊命名（`.Chinese.srt` 等語言名稱形式）的 Whisper 字幕會被沿用，不再因改名重複轉錄。
- 選 Ollama 時若模型清單載入中、沒有可用模型、或模型不在清單內，送出會被擋下並提示，不再送 `ai_model:null` 或前一個 provider 的模型名。
- `/api/ai-providers` 不再把 `.env` 的佔位字串（`your_*_key_here`、`changeme` 等）算成已設定；不強制檢查 key 前綴，避免自架 gateway 的自訂 key 被誤判。

### Removed

- `TranslationService.translate_subtitle_segments()`、`translate_srt_file()`：會吞錯且無 API 呼叫端的死路徑。

### Commits

| Commit | 分支 | 內容 |
|---|---|---|
| `26dcc34` | `fix/legacy-translation-cache` | 舊翻譯結果不再當完整快取、metadata 版本升級、移除死路徑、新增 12 項測試 |
| `e0c0061` | `fix/whisper-language-normalization` | Whisper 語言正規化、Google `zh-CN` 映射、舊命名字幕沿用、新增 15 項測試 |
| `34da752` | `fix/whisper-transcript-reuse-marker` | Whisper sidecar 標記、代碼形式檔名可沿用、刪除同步清理、新增 7 項測試 |
| `6729b16` | `fix/whisper-srt-suffix` | Whisper 字幕改 `.whisper.srt`（A-lite）、避免覆寫 YouTube 字幕、新增 7 項測試 |
| `d4a2470` | `fix/frontend-slide-reset-and-ollama-url` | 切換結果重置頁碼、重置設定清 Whisper、Ollama URL 跟隨設定、新增 9 項前端測試 |
| `89e0a2f` | `test/frontend-component-tests` | 加入 RTL 元件測試 5 項（重置設定、取消確認、Ollama URL、頁碼重置） |
| `907c1c5` | `fix/frame-width-by-quality` | 影格寬度依畫質輸出、1080p 真正 1920 寬、附 storage 量測 |
| `b5c1012` | `feat/frame-quality-env` | `FRAME_JPEG_QUALITY` 環境變數、`frame_compression_settings()` seam、新增 14 項測試 |
| `4c68df8` | `chore/production-build-verification` | Production build 驗證（20 秒、938 KB）、產物 smoke test、新增 #18 lint 待辦 |
| `e68a1bc` | `chore/clear-lint-warnings` | 清除 ProcessingStatus 未使用變數、CI build 可通過、新增 3 項測試 |
| `692e72b` | `docs/translate-endpoint-errors` | README 補 `/api/translate` 400 行為與語言規則 |
| `3365a68` | `feat/translation-retry-config` | 重試次數／退避可配置、新增 27 項測試 |
| `999b0d6` | `fix/ollama-model-race` | Ollama 清單未載入完成時擋下送出、新增 3 項元件測試 |
| `e4cdce0` | `fix/provider-placeholder-detection` | 排除 `.env` 佔位字串、不強制 key 前綴、新增 22 項測試 |

## [2026-11-29]

### Added

- OpenAI **Responses API** 支援：`client.responses.create()`、`response.output_text`。
- OpenAI 預設模型 `gpt-6-sol` 與 `reasoning_effort`：`none / low / medium / high / xhigh / max`（預設 `medium`）。
- OpenAI 模型可在 UI 自由輸入；留空時使用 `OPENAI_DEFAULT_MODEL`。
- `OPENAI_DEFAULT_MODEL`、`OPENAI_REASONING_EFFORT` 環境設定，以及 `.env.example` 範例。
- Ollama 雲端模型政策：`OLLAMA_CLOUD_ONLY`、`OLLAMA_DEFAULT_MODEL`、`OLLAMA_BASE_URL`。
- `backend/services/openai_config.py`、`backend/services/ollama_config.py`。
- `CHANGELOG.md`、`docs/2026-11-29-change-record.md`。
- README 補上 uv 手動啟動、驗證與 `.python-version` / `uv.lock` 說明。
- README/CLAUDE 補 Web UI 歷史記錄、資料夾拖放/排序與「清除全部」操作。
- 分層快取：結果 `signature`、base/translation 分組、partial reprocess。
- 翻譯快取 `.translated.meta.json`（語言/provider/model/effort）。
- `force_retranslate`、UI 快取資訊、清除此影片快取。
- frames 改為 `storage/frames/{video_id}/{quality}/`。
- `.gitignore` 忽略 `.playwright-cli/`、`playwright-report/`、`test-results/`。
- `backend/services/translation_outcome.py`：`TranslationOutcome`／`BatchFailure` 與重試、額度用盡策略。
- 結果 JSON 新增 `translation` 欄位：`provider`、`status`（`complete`／`partial`）、未翻譯段數與索引、`aborted`。
- `backend/tests/`：26 項離線 pytest（打樁 provider，不需金鑰、不連網）。

### Changed

- `yt-dlp` 由 `2025.10.14` 升級到 `2026.11.23`。
- YouTube 下載 client 改為**預設 client 優先**；Android / TV / Web 只在失敗時 fallback，避免 Android 只回 360p。
- 下載容器不再假設 `.mp4`；支援 `.mp4 / .webm / .mkv`，刪除流程同步支援。
- 1080p 截圖解析度 map 補上 `1080`；但最終仍受 `compress_frame(max_width=1280)` 限制。
- 投影片導覽按鈕改為綁定圖片中心，不再隨字幕高度跳動。
- Ollama 模型清單會排除 embedding 模型；`gemma4:31b-cloud` 等 tag 含 `cloud` 的模型視為雲端模型。
- 啟動腳本統一每次執行 `uv sync`：`setup_and_start.bat`、`start.sh`、`setup_and_start.py`。
- `start.sh` 補上 ffmpeg 檢查、uv 官方安裝指令、`npm install` 失敗處理；Windows `.bat` 將 ffmpeg 列為必要。
- 文件與啟動腳本明確標示**建議 Python 3.11.x**（`backend/.python-version` 為 3.11；實測 3.11.12；3.12+ 未驗證）。
- 文件與啟動腳本標示 **ffmpeg 實測 8.1.1-full_build**，建議近期 full build 且需含 `libmp3lame`。
- 結果 JSON 加入 `signature` 與 `cache` metadata；同畫質但翻譯/模型/大綱參數不同時只重跑翻譯/大綱。
- frames 路徑由扁平改為 `{video_id}/{quality}/`，ZIP 下載可帶 `?quality=`。
- 文件同步：storage 結構、yt-dlp client 順序、OpenAI Responses API、Ollama 設定、啟動腳本、快取、已知限制。

### Fixed

- `whisper_provider: null` 造成 Web UI 預設送出時回 **422 Unprocessable Entity**。
- 選擇 1080p 卻被 Android client 下載成 640×360。
- `resolution_map` 缺少 `1080`，導致 1080p 截圖被降成 720 高。
- 導覽按鈕在字幕長度變化時上下跳動（實測 y 461→447→419）。
- Ollama 誤把 `gemma4:31b-cloud` 判為非雲端模型。
- 移除 Ollama `llama3.2` 硬編碼；模型或思考強度留空時回退到 `.env` 預設，不再直接報錯。
- 結果快取不再只以 `video_id + quality` 判斷；切換翻譯語言/模型/大綱會 partial 重跑，不再回舊結果。
- 同影片不同畫質的 frame 不再互相覆寫。
- 完整重跑時先清空該 `{video_id}/{quality}/` 的舊 frame，避免字幕段數變少後殘留舊圖片。
- 單筆歷史刪除後同步移除同 `video_id` 的所有本地歷史，避免 UI 留下已刪檔案的失效項目。
- AI 翻譯批次例外或回傳數量不符時，不再靜默回填原文並寫入成功 metadata；改為標記 `partial`、刪除翻譯 fingerprint。
- Google 翻譯 429（額度用盡）不再靜默回原文；會中止剩餘段落並標記 `partial`。
- 429／金鑰 401/403 等永久性錯誤不再重試，避免對已耗盡的額度連續請求。

### Known Issues

- 舊版結果沒有 `signature`、舊翻譯沒有 metadata：升級後第一次請求會完整重跑／重新翻譯一次。
- `translate_subtitle_segments()`（僅 `translate_srt_file()` 使用，目前無 API 呼叫端）仍會吞掉錯誤回原文。
- `POST /api/translate` 現在會在 Google 失敗時回 400，不再回傳原文；目前前端沒有呼叫端。
- 修復前產生的舊結果沒有 `translation` 欄位，仍會被當成完整快取命中，需 `force_retranslate` 或清除快取才會重新翻譯。
- `partial` 的結果仍會覆寫既有 `*.translated.srt` 並刪除其 metadata，先前的成功翻譯快取因此失效（這是刻意行為：避免錯誤內容被重用）。
- 截圖仍受 `compress_frame(max_width=1280)` 限制；1080p 來源實際 frame 仍可能是 1280 寬。
- Whisper 回傳語言名稱（如 `Chinese`）直接作為 `source_lang`；部分模型可能只轉部分繁體（OpenAI `gpt-6-sol` 測試為 0 個簡體殘留，Ollama `deepseek` 有部分殘留）。
- `/api/ai-providers` 會把 `.env` 的佔位字串視為已設定。
- 「重置設定」未清 `useAiTranscription` / `whisperProvider` / `whisperApiKey`。
- 切換歷史結果時 `SlideViewer` 的 `currentSlide` 不會重置。
- `VideoInput.js` 取得 Ollama 模型清單仍硬寫 `http://localhost:8000`。
- UI 自動選取 Ollama 第一個模型時，請求可能送 `ai_model:null`；後端會回退 `OLLAMA_DEFAULT_MODEL`，若兩者不同會造成顯示與實際模型不一致。
- 本次 `npm run build` 曾超過 7 分鐘未完成（dev server 編譯與 UI 操作正常），尚未重跑乾淨 production build。

### Commits

| Commit | 分支 | 內容 |
|---|---|---|
| `d88f2b6` | `fix/youtube-quality-and-nav` | 1080p 下載降質、Whisper 422、導覽跳動、yt-dlp 升級、1080 截圖 map |
| `729a925` | `fix/youtube-quality-and-nav` | Ollama 雲端模型設定與過濾、`.gitignore` |
| `b38ee39` | `feat/openai-responses-gpt6` | OpenAI Responses API、`gpt-6-sol`、思考強度、UI 自由輸入與環境預設 |
| `13c1b8d` | `feat/openai-responses-gpt6` | 提高 `openai` 最低版本至 2.37.0 |
| `9534e0d` | `feat/openai-responses-gpt6` | 新增 CHANGELOG 與 2026-11-29 驗收紀錄 |
| `2f4829c` | `feat/layered-cache` | 分層快取、partial reprocess、force 重翻、frames 分資料夾 |
| `a246ac0` | `fix/frame-stale-cleanup` | 完整重跑時清除同畫質殘留 frame |
| `fe5585a` | `main` (PR #3) | 合併 stale frame 修正 |
| `970f483` | `fix/history-delete-consistency` | 單筆刪除同步清除同影片本地歷史 |
| `791a657` | `main` (PR #4) | 合併歷史刪除一致性修正 |
| `5e6b4eb` | `fix/translate-batch-errors` | 翻譯批次失敗標記 `partial`、額度用盡不重試、新增 pytest |
