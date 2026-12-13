# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

YouTube2Slides 是一個將 YouTube 影片轉換為靜態可讀投影片的 Web 應用程式。使用者可以輸入 YouTube URL，系統會：
1. 下載影片並提取字幕
2. 根據字幕時間軸自動截取關鍵幀
3. 使用 AI 翻譯字幕（可選）
4. 生成 AI 影片大綱（可選）
5. 在前端瀏覽器中展示投影片與字幕

## 開發流程（每次修改都適用）

1. **先開分支**：從最新 `main` 切新分支再改程式碼；不合併前不刪分支，合併後也保留。
2. **先寫測試**：行為有變更時，先寫出會失敗的測試，再改到通過；純文件變更不強制。
3. **改完必跑驗收**：`cd backend && uv run pytest -q` 必須全綠；只跑部分測試不算完成。
4. **需要測試就寫**：新增或修改的行為若沒有對應測試，要補；無法自動化的（yt-dlp 下載、ffmpeg 截圖、Whisper、UI 互動）要實際跑一次，並在 PR 寫明操作步驟與結果。
5. **文件同步**：`README.md`、`CLAUDE.md`、`CHANGELOG.md`、`docs/` 與 `docs/TODO.md` 的狀態要一起更新。
6. **回報**：寫清楚哪些已實測、哪些是推測、哪些是已知限制；不可只說「完成」。

## 執行環境偵測（Herdr App／Herdr TUI／一般終端，條件式）

**Coding Agent 啟動時：先讀本檔與 [docs/herdr_tui_vs_herdr_core.md](docs/herdr_tui_vs_herdr_core.md) 的相關章節，再執行三態偵測，依結果套用對應規則；不可憑假設跳過偵測。**

**先偵測，再套用。** 終端可能是普通終端、Herdr TUI（舊 `herdr`），或 Herdr App + herdr-core（`hc`）。以程序內環境變數判斷；`hc ls` 只代表 core 可達，不代表本程序在 core 的 terminal 內：

```bash
if [ "${TERM_PROGRAM:-}" = "herdr" ] && [ "${HERDR_ENV:-}" = "1" ]; then
  echo "herdr-tui: ${HERDR_PANE_ID:-unknown}"
elif [ -n "${HC_TERMINAL_ID:-}" ]; then
  echo "herdr-core: $HC_TERMINAL_ID"
  if [ "${HERDR_ENV:-}" = "1" ]; then
    echo "warning: HERDR_ENV=1 also set (inherited from TUI? cf. herdr-core#86)"
  fi
elif [ "${HERDR_ENV:-}" = "1" ]; then
  echo "herdr-tui: ${HERDR_PANE_ID:-unknown}"
else
  echo "plain terminal"
fi
```

PowerShell：

```powershell
if ($env:TERM_PROGRAM -eq 'herdr' -and $env:HERDR_ENV -eq '1') {
  "herdr-tui: $($env:HERDR_PANE_ID)"
} elseif ($env:HC_TERMINAL_ID) {
  "herdr-core: $($env:HC_TERMINAL_ID)"
  if ($env:HERDR_ENV -eq '1') { "warning: HERDR_ENV=1 also set (inherited from TUI? cf. herdr-core#86)" }
} elseif ($env:HERDR_ENV -eq '1') { "herdr-tui: $($env:HERDR_PANE_ID)" }
else { "plain terminal" }
```

- 優先順序：`TERM_PROGRAM=herdr` + `HERDR_ENV=1` → Herdr TUI；否則 `HC_TERMINAL_ID` → herdr-core；否則 `HERDR_ENV=1` → Herdr TUI；兩者皆無 → 一般終端。
- `HC_TERMINAL_ID` 與 `HERDR_ENV=1` 同時存在時，**不要只看 `HC_TERMINAL_ID`**：Herdr TUI 從 herdr-core terminal 啟動時，TUI pane 會繼承 `HC_*`（2026-12-13 實測）。以 `TERM_PROGRAM` 區分（`herdr`＝TUI pane、`ghostty`＝core terminal）；仍不確定時回報並詢問，不要猜。
- 判定後只套用對應環境的章節；不同環境的變數與 CLI 不可混用。

| 判定（依上方優先序） | 環境 | CLI | 啟動方式 |
|---|---|---|---|
| `TERM_PROGRAM=herdr` + `HERDR_ENV=1` | Herdr TUI（含從 herdr-core 啟動、繼承 `HC_*`） | `herdr` | 在 TUI pane 啟動（見下） |
| 否則 `HC_TERMINAL_ID` 非空 | Herdr App + herdr-core | `hc` | 在 Herdr pane 啟動（見下） |
| 否則 `HERDR_ENV=1` | Herdr TUI | `herdr` | 在 TUI pane 啟動（見下） |
| 兩者皆無 | 一般終端 | 無 | 照平常方式（見下） |

### herdr-core（Herdr App）

- 先確認環境：`hc ls --json`（終端清單）、`hc get <t>`（argv／cwd／前景程序）、`hc read <t> --lines N`（畫面）。
- 重啟服務：`hc interrupt <t>` → 等提示字元出現 → `hc send <t> "cd /d <專案>\backend && uv run python app.py"` → 輪詢 `http://127.0.0.1:8000/` 到 200。
- 目前慣例（pane ID 可能變，操作前先 `hc get` 確認）：後端 `t21`（`cd backend && uv run python app.py`，port 8000）；前端 `t22`（`cd frontend && npm start`，port 3000）。
- 不要用隱藏背景程序啟動前後端；使用者要求顯示在 Herdr pane。
- `~/.config/herdr-app/AGENTS.md` 由 Herdr 每次啟動覆寫，不要編輯；個人設定筆記放同目錄的 `AGENTS.local.md`。
- Herdr App 的 AI 說明入口是 `~/.config/herdr-app/AGENTS.md` 與 `AGENTS.local.md`；手冊用 `hc --skill`，視窗／layout 用 `herdr-app --skill`、`herdr-app commands`。

### Herdr TUI

- 用 `herdr` 的 pane 指令（語法以 `herdr --help` 為準）；**不要用 `hc`**，也不要套用 `t21`／`t22` 慣例。
- 服務啟動／重啟依 TUI 當下 pane 狀態操作；使用者要求顯示在 pane 時，不要用隱藏背景程序。
- **不要修改** `~/.claude/skills/herdr/SKILL.md` 與 `~/.claude/hooks/herdr-agent-state.ps1`；它們屬使用者的 Herdr TUI 環境。

### 一般終端

- 後端：`cd backend && uv run python app.py`；前端：`cd frontend && npm start`。
- 不要呼叫 `hc` 或 `herdr`；除非使用者明確要求，不要把服務藏到背景。

### 共通

- **Herdr TUI ≠ Herdr App + herdr-core**：`HERDR_ENV`／`HERDR_PANE_ID` 等是舊 `herdr` TUI 的變數；herdr-core 的 terminal 只有 `HC_TERMINAL_ID`、`HC_TERMINAL_SOCKET`、`HC_SCOPE`。判斷順序：先看 `TERM_PROGRAM=herdr` 加 `HERDR_ENV=1` 是否為 TUI pane，再看 `HC_TERMINAL_ID` 是否為 core terminal；不要單獨用一個變數下結論。差異與依據見 [docs/herdr_tui_vs_herdr_core.md](docs/herdr_tui_vs_herdr_core.md)。
- 不要修改使用者層級的 TUI 檔案（見上）。
- 快速偵測與驗收：`.claude/skills/herdr-env-detect/`（Bash `scripts/detect.sh`／PowerShell `scripts/detect.ps1`）；支援 Herdr App + herdr-core、僅 herdr-core、Herdr TUI、一般終端，`--verify` 可檢查版本與 server 狀態。Windows 用 PowerShell 版或 Git Bash（WSL 不繼承 Windows 環境變數）。

## Python 環境管理

本專案使用 **uv** 作為 Python 套件管理工具：

- **Python 版本**: `backend/.python-version`（3.11；建議 3.11.x，實測 3.11.12；3.12+ 未驗證）
- **依賴鎖定**: `backend/uv.lock`
- **安裝套件**: `uv add <package-name>`
- **執行 Python 程式**: `uv run python <script.py>`
- **同步依賴**: `cd backend && uv sync`

**IMPORTANT**: 所有 Python 命令都必須使用 `uv run` 前綴執行。

## 啟動服務

**後端** (FastAPI, port 8000):
```bash
cd backend
uv run python app.py
```

**前端** (React, port 3000):
```bash
cd frontend
npm install   # 首次執行
npm start
```

**API 文檔**: http://localhost:8000/docs

**一鍵腳本**:
- Windows：`setup_and_start.bat`
- macOS / Linux：`./start.sh` 或 `python3 setup_and_start.py`
- 兩者都會執行 `uv sync` 並啟動前後端；ffmpeg 為必要項目。

## 環境設定

**後端** (`backend/.env`，參考 `backend/.env.example`):
```
OPENAI_API_KEY=...       # AI 翻譯/大綱（OpenAI Responses API）、Whisper 語音辨識
OPENAI_DEFAULT_MODEL=... # 模型留空時的預設（gpt-6-sol）
OPENAI_REASONING_EFFORT=medium  # none/low/medium/high/xhigh/max
ANTHROPIC_API_KEY=...    # AI 翻譯/大綱（Claude）
GEMINI_API_KEY=...       # AI 翻譯/大綱（Gemini）
GROQ_API_KEY=...         # Whisper 語音辨識（Groq，更快速）
WHISPER_GLOSSARY=...     # 選填；逗號/換行分隔的專有名詞，作為 Whisper prompt（上限 240 字元）
WHISPER_GLOSSARY_REPLACEMENTS=...  # 選填；wrong=right 精確替換（長字優先、區分大小寫）
OLLAMA_BASE_URL=...      # Ollama daemon（:cloud 也走這裡，預設 http://localhost:11434）
OLLAMA_CLOUD_ONLY=true   # 只允許雲端模型（tag 含 cloud）；embedding 一律排除
OLLAMA_DEFAULT_MODEL=glm-5.2:cloud # API 未指定 ai_model 時的預設（UI 會送自己的選擇）；實測理由見 README
FRAME_JPEG_QUALITY=85    # 影格 JPEG 品質（1-100）；1080p storage 取捨，80 約 ×1.59
TRANSLATION_MAX_ATTEMPTS=3     # 翻譯暫時性錯誤重試次數（1-10）
TRANSLATION_RETRY_BACKOFF=1,2  # 退避秒數（逗號分隔，0-60）
```

**前端**: 若後端不在預設 `http://localhost:8000`，可設定 `REACT_APP_API_URL` 環境變數（`frontend/src/api/api.js`）。

## 核心架構

### 後端架構 (FastAPI)

**主要服務** (`backend/services/`):

1. **youtube.py**: 使用 `yt-dlp` 下載 YouTube 影片與字幕
2. **subtitle.py**: SRT 字幕解析、合併、時間軸處理
3. **frame_extractor.py**: 使用 `ffmpeg` 根據字幕時間截取影格
4. **translator.py**: Google Translate 批次翻譯（備用）
5. **ai_translator.py**: AI 翻譯服務（OpenAI/Claude/Gemini/Ollama）
   - 動態批次大小（依 provider 與字元數調整；OpenAI 目前每批上限 5 項）
   - 三種解析方法防止翻譯遺漏
6. **ai_outline.py**: AI 大綱生成服務
7. **audio_transcription.py**: Whisper API 音訊轉字幕，支援 OpenAI（`whisper-1`）與 Groq（`whisper-large-v3-turbo`）兩個提供商
8. **subtitle_optimizer.py**: 字幕斷行與格式優化

**資料模型** (`backend/models/schemas.py`):
- `ProcessVideoRequest`: 包含 `quality`, `subtitle_languages`, `translate_to`, `screenshot_position`, `generate_outline`, `ai_provider`, `ai_model`, `reasoning_effort`, `api_key`, `force_retranslate`, `use_ai_transcription`, `whisper_provider`, `whisper_api_key`
- `AIProvider` enum: `openai`, `claude`, `gemini`, `ollama`
- `JobStatusResponse`: 包含 `job_id`, `status`, `progress`, `history` (進度事件列表), `result`

**主要 API 端點** (`backend/app.py`):
- `POST /api/video/info`: 取得影片資訊
- `POST /api/video/process`: 處理影片（建立背景 job）
- `GET /api/jobs/{job_id}`: 查詢任務狀態
- `GET /api/videos/history`: 取得處理歷史記錄（從 `storage/results/` 讀取）
- `DELETE /api/video/{video_id}`: 刪除歷史記錄與檔案
- `GET /api/video/{video_id}/download-frames`: 下載影格 ZIP 包；可加 `?quality=1080` 只打包單一畫質
- `GET /api/ai-providers`: 獲取可用 AI 提供商
- `GET /api/ollama/models`: 獲取符合 `OLLAMA_CLOUD_ONLY` 的可用模型清單（embedding 一律排除）

**重要邏輯**:
- **Job 狀態儲存在記憶體** (`jobs: Dict`): 後端重啟後 job 狀態消失，但結果已持久化至 `storage/results/{video_id}_{quality}.json`（含 `signature` 與 `cache` metadata）
- **分層快取**：完整 signature 相符才直接回結果；base signature 相同但翻譯/大綱參數不同時，重用影片/字幕/截圖，只重跑翻譯/大綱。詳見 `docs/video_processing_cache.md`
- **強制重新翻譯**：`force_retranslate=true` 會跳過完整結果快取與翻譯快取，但盡量重用已存在的影片/截圖
- **URL 白名單**：`VideoInfoRequest`／`ProcessVideoRequest` 的 `url` 由 `validate_youtube_url()`（`models/schemas.py`）驗證，只接受 http(s) 的 `youtube.com`／子網域與 `youtu.be`；`file://`、內網與其他網域回 422
- **字幕渲染**：`SlideViewer` 以 React 文字節點渲染字幕，不使用 `dangerouslySetInnerHTML`；HTML 標籤會顯示為文字
- **CORS／靜態檔案**：CORS 只允許 `ALLOWED_ORIGINS`（預設 `localhost:3000`、`127.0.0.1:3000`），且 `allow_credentials=False`；`/storage` 只掛載 `frames/` 與 `subtitles/`，`videos/`、`results/`、`audio/` 不可直接 GET
- **背景處理序列化**：`process_video_task` 以 per-video 鎖（`get_video_processing_lock(video_id)`）序列化同一影片的 job，避免 `videos/`、`subtitles/`、frames／results 被並行覆寫；不同影片可並行。metadata 在取鎖前抓取（唯讀），鎖的 key 是正規化後的 `video_id`，不同 URL 形式仍互斥
- **刪除保護**：`DELETE /api/video/{id}` 在該影片有進行中 job 時回 409；`active_video_jobs` 以影片 ID 追蹤
- **字幕解析無狀態**：`SubtitleProcessor` 不保存 `segments`，`get_keyframe_timestamps()`／`get_subtitle_at_time()` 需顯式傳入
- **Whisper glossary**：`audio_transcription.resolve_whisper_prompt()` 讀取 `WHISPER_GLOSSARY`，去重、截斷後作為 `prompt` 傳給 OpenAI／Groq；未設定時不傳。偵測到 prompt 回顯（靜音／音樂段落）時自動重試一次不帶 prompt
- **Whisper 後處理替換**：`resolve_whisper_replacements()` 讀取 `WHISPER_GLOSSARY_REPLACEMENTS`（`wrong=right`），在 prompt 回顯處理後套用到全文與 segments；長字優先、區分大小寫。`transcribe_video` 會再合併 `storage/glossary/{video_id}.json`，同名 key 以 per-video 為準
- **Whisper manual revision 保護**：sidecar 記錄 `sha256`／`manual_revision`；手動修改或 provider 不同仍沿用人工修正；覆寫前備份到 `storage/backups/`；強制重轉需刪除 `.whisper.srt` 與 `.whisper.json`
- **Whisper 中文繁化（L3）**：`transcribe_video()` 對 `zh`（含 `zh-TW`／`zh-Hant`）以 OpenCC `s2tw` 產生 `{video}.{lang}.tw.srt`，並以它作為 frames／翻譯來源；原始 `.whisper.srt` 保留為 source of truth。逐段 gate（`t2s` 傳統字比例 <10%）避免 `核准→覈准`、`和面板→麵板`、`了→瞭` 等切詞誤改；已繁體或人工修正的段落維持原樣。`.tw.srt` 每次沿用時由原始檔重新產生，人工修改 `.tw.srt` 會被覆蓋。翻譯 metadata 用 `source_variant: "tw"` 區分來源；舊 metadata 無此 key 時，raw／YouTube 來源仍命中，`.tw.srt` 來源重翻一次
- **影格／字幕對齊**：`extract_frames_with_subtitles()` 與 `apply_translated_subtitles()` 都以 `frame["index"]` 對應原始 timestamp；ffmpeg 失敗少一張時不會位移
- **完整快取影格檢查**：`cached_frames_exist()` 驗證所有 frame 檔存在；缺失時不服務 full cache，改走重跑
- **AI 翻譯觸發條件**（`process_video_task()`）: 需要 `request.generate_outline and request.ai_provider` 同時為真；否則使用 Google Translate
- **OpenAI 使用 Responses API**：`client.responses.create()`、預設模型 `gpt-6-sol`、`reasoning_effort` 支援 `none/low/medium/high/xhigh/max`（預設 `medium`）；舊模型（gpt-4o 等）不送 reasoning 參數
- **翻譯錯誤處理**：`translate_batch()` 與 Google `batch_translate()` 都回傳 `TranslationOutcome`（`services/translation_outcome.py`）。暫時性錯誤重試 3 次（1s、2s；可用 `TRANSLATION_MAX_ATTEMPTS`／`TRANSLATION_RETRY_BACKOFF` 調整）；額度用盡 429／金鑰 401/403 等永久性錯誤**不重試**並中止後續批次。最終失敗的段落保留原文、記進 `failures`，結果 JSON 的 `translation.status` 標為 `partial`，且**不寫翻譯 metadata**（下次重試）；完整結果快取也不會把 partial 當命中。只有前置設定錯誤（如 Ollama 模型未指定）才會穿出給 `app.py` 降級 Google

### 前端架構 (React)

**主要組件** (`frontend/src/components/`):

1. **VideoInput.js**: 影片 URL 輸入表單（畫質、字幕語言、翻譯選項、AI 設定）
2. **ProcessingStatus.js**: 每 2 秒輪詢 `/api/jobs/{job_id}` 顯示進度
3. **SlideViewer.js**: 投影片檢視器（鍵盤導航、縮圖、字幕同步、AI 大綱）
4. **Sidebar.js**: 歷史記錄側邊欄
   - 資料夾：新增（📁+）、重新命名（✏️）、刪除（項目移到未分類）、展開/收合
   - 拖放：項目拖到資料夾可移動；拖到「未分類」可移出；同一分類內拖曳可排序
   - 刪除單一影片：呼叫 `DELETE /api/video/{video_id}`，刪除所有畫質與檔案，並移除同 `video_id` 的所有本地歷史
   - 清除全部：逐筆呼叫 DELETE，清空 localStorage `videoHistory` 與 `lastHistorySync`；**不刪資料夾定義**

**工具函數** (`frontend/src/utils/`):

1. **historyManager.js**: localStorage 管理
   - `syncHistoryFromBackend()`: 合併後端資料，保留本地 `folderId`（後端不儲存 `folderId`）
   - `moveHistoryToFolder()`, `reorderHistory()`: 資料夾與排序操作
   - localStorage keys: `videoHistory`, `historyFolders`, `lastHistorySync`

2. **settingsManager.js**: 使用者設定管理（AI provider、model、reasoning effort、API keys）→ `videoConverterSettings`

**資料流**:
1. `App.js` 呼叫 `processVideo()` → 後端建立 job，返回 `job_id`
2. `pollJobStatus()` 每 2 秒輪詢直到完成或失敗
3. 完成後儲存至 `historyManager` (localStorage) + 後端 `/api/video/history`

### 儲存結構

**storage/** 目錄（由後端管理）:
```
storage/
├── results/
│   └── {video_id}_{quality}.json  # signature + cache + result（歷史記錄來源）
├── subtitles/
│   ├── {video_id}.{lang}.srt      # YouTube 字幕
│   ├── {video_id}.{lang}.whisper.srt  # Whisper 原始字幕（source of truth）
│   ├── {video_id}.{lang}.tw.srt   # Whisper 中文 s2tw 繁化版（實際使用）
│   ├── {video_id}.{lang}.optimized.srt
│   ├── {video_id}.{lang}.translated.srt
│   └── {video_id}.{lang}.translated.meta.json
├── frames/
│   └── {video_id}/
│       └── {quality}/
│           └── frame_0001_{timestamp}s.jpg
├── videos/
│   └── {video_id}.{mp4|webm|mkv}  # 實際容器由 yt-dlp 合併結果決定
└── audio/
    └── {video_id}.mp3             # Whisper 抽取的音訊
```

注意：翻譯後字幕存至 `storage/subtitles/`，不在影片下載目錄內。影片容器可能是 `.mp4`、`.webm`（AV1）或 `.mkv`，程式以實際產生的檔案為準。

## 常見開發任務

### 新增 AI 提供商

1. 在 `backend/models/schemas.py` 的 `AIProvider` enum 新增值
2. 在 `ai_translator.py` 和 `ai_outline.py` 新增對應實作分支
3. 在 `VideoInput.js` 新增選項

### 修改 AI 翻譯提示詞

編輯 `backend/services/ai_translator.py` 的 `_get_translation_prompt()`。當前提示詞包含 7 條規則，強調自然翻譯、保留格式、42 字符長度限制。

### 調整翻譯批次大小策略

修改 `backend/services/ai_translator.py` 的 `_calculate_optimal_batch_size()`。

## 疑難排解

### ffmpeg 找不到
```bash
brew install ffmpeg          # macOS
sudo apt install ffmpeg      # Linux
choco install ffmpeg         # Windows
```

本專案實測 `ffmpeg 8.1.1-full_build`；建議使用近期 **full build**，並確認包含 `libmp3lame`（Whisper 抽音訊需要）。用 `ffmpeg -version` 確認。

### 虛擬環境問題
```bash
cd backend && uv sync
```

### AI 翻譯不觸發
必須同時勾選「AI 翻譯 & 生成 AI 影片大綱」**且**選擇 AI 提供商。邏輯在 `process_video_task()` 的 `request.generate_outline and request.ai_provider` 條件。

### 資料夾分類遺失
`syncHistoryFromBackend()` 應保留本地 `folderId`；後端不儲存此欄位。

## 文件索引

- [docs/TODO.md](docs/TODO.md)：待辦追蹤清單（含狀態標示與驗證方式）
- [docs/Review.md](docs/Review.md)：2026-12-13 code review（12 項 finding、修復狀態、驗證與優先修正清單）
- [docs/opencc_evaluation.md](docs/opencc_evaluation.md)：OpenCC L2／L3 套用評估（實測數據、誤改樣本、建議；重現腳本 `docs/opencc_eval.py`）
- [docs/herdr_tui_vs_herdr_core.md](docs/herdr_tui_vs_herdr_core.md)：Herdr TUI 與 Herdr App + herdr-core 的差異、環境變數與本專案規則
- [.claude/skills/herdr-env-detect/README.md](.claude/skills/herdr-env-detect/README.md)：跨平台 Herdr 環境偵測與驗收技能包
- [CHANGELOG.md](CHANGELOG.md)：版本與 commit 變更紀錄
- [docs/2026-11-29-change-record.md](docs/2026-11-29-change-record.md)：本次完整開發、驗收與已知問題紀錄
- [docs/video_processing_cache.md](docs/video_processing_cache.md)
- [docs/whisper_transcription.md](docs/whisper_transcription.md)
- [docs/yt_dlp_download_error_analysis.md](docs/yt_dlp_download_error_analysis.md)
- [docs/upgrade_python_and_requirements.md](docs/upgrade_python_and_requirements.md)

## 已知限制（2026-12-13）

- 舊版結果沒有 `signature`、舊翻譯沒有 metadata：升級後第一次請求會完整重跑／重新翻譯一次。
- Google Translate 429 會中止剩餘段落並標記 `partial`，不再靜默回原文。舊的 `translate_subtitle_segments()` / `translate_srt_file()` 已刪除，Google 只剩 `translate_text()`（失敗拋錯）與 `batch_translate()`（回 `TranslationOutcome`）。
- `partial` 的結果會保留在歷史記錄中；下次同參數請求會重跑翻譯。
- 修正前的舊結果（沒有 `translation` 欄位）不再當成完整快取命中，會自動 partial 重跑翻譯一次；`TRANSLATION_META_VERSION` 已升到 2，版本 1 的翻譯 metadata 一律失效重翻。這是刻意的**一次性**成本。
- 影格寬度依畫質輸出：`resolve_frame_width()`（360→640、480→854、720→1280、1080→1920），來源較窄時不放大。1080p 的 storage 約為 1280 寬的 1.82 倍（503 張實測 1.21 GB → 2.21 GB）。修正前的 1080p 結果仍是舊 1280 寬影格，需 `force_retranslate` 或清除快取才會重生。
- Whisper 語言名稱已正規化為 ISO 639-1（`Chinese` → `zh`），字幕檔為 `{video}.zh.srt`；Google 來源把 `zh` 映射為 `zh-CN`（`deep_translator` 不接受裸 `zh`）。若來源其實是繁體，Google 可能先繁→簡再翻回，用詞可能走樣（未觀測到）。
- Whisper 轉錄會寫 sidecar `{video}.{lang}.whisper.json`，`find_reusable_whisper_transcript()` 只沿用「有標記且 provider 相符」的檔案，否則退回舊命名偵測或重新轉錄。
- Whisper 字幕存為 `{video}.{lang}.whisper.srt`（A-lite），與 YouTube 的 `{video}.{lang}.srt` 並存、不再互相覆寫；舊命名檔案保留，沿用時優先 `.whisper.srt`。副作用：同語言會有兩份字幕檔（KB 級）；`DELETE /api/video/{id}` 會一併清理。
- **L3 繁化的限制**：只處理 `zh`，其他語言不轉；逐段 gate 會跳過「已繁體比例 ≥10%」的段落，因此混合段中的少量簡體字可能保留（實測 `IAv0` 364 段只改 2 段，`WjU` 203 段改 156 段）。OpenCC 的切詞錯誤無法完全避免，需人工抽查。既有結果不會自動重生 `.tw.srt`；要套用需重新轉錄（刪除 `.whisper.srt`／`.whisper.json`）。`.tw.srt` 是衍生檔，人工修改會在下次沿用時被覆蓋。
- **L2 未套 OpenCC**：翻譯輸出不做 s2t／s2twp（實測誤改多於修正，見 `docs/opencc_evaluation.md`）；若 Ollama 等模型殘留簡體，目前只能在 provider 層另行處理，尚未實作。
- **翻譯檔仍不分來源**：`{video}.{target}.translated.srt` 只有一份，YouTube 與 Whisper 來源翻同一語言會互相覆寫（既有設計）。
- Whisper 輸出本身偏簡體，目前**沒有**套 OpenCC；是否做翻譯輸出（L2）或原始字幕（L3）繁化，風險與做法見 `docs/TODO.md` #14／#15。
- `/api/ai-providers` 已排除 `.env` 佔位字串（`services/ai_keys.py`），但只影響「是否顯示為可用」；實際呼叫仍用 `.env` 的 key，佔位值會失敗並標成 `partial`。
- 「重置設定」已補清 Whisper 三欄（`useAiTranscription`／`whisperProvider`／`whisperApiKey`）；切換歷史結果時 `SlideViewer` 會透過 `slideViewerKey()` 重新掛載，`currentSlide` 回到第 1 張。
- `VideoInput.js` 已改用 `getOllamaModelsUrl()`（跟隨 `REACT_APP_API_URL`），不再硬寫 `http://localhost:8000`。
- UI 選 Ollama 時，模型清單是非同步載入；清單載入中、沒有可用模型、或選到的模型不在清單內，送出會被擋下並提示，不再送出 `ai_model:null` 或前一個 provider 的模型名。
- OpenAI Responses API 需 `openai>=2.37.0`（本專案目前 2.37.0）。
- 舊版扁平 frame 檔仍保留；新結果使用 `{video_id}/{quality}/`。清除快取會同時處理兩種格式。

## 測試

```bash
cd backend
uv run pytest -q
```

- 測試位於 `backend/tests/`，全部離線：provider 以 monkeypatch 打樁，不需金鑰、不連網。
- 已涵蓋：批次重試、額度用盡中止、數量不符視為失敗、`partial` 標記與 metadata 失效、快取不把 partial 當命中、語言正規化、Whisper 沿用與命名、URL 白名單、storage／CORS、並行鎖與刪除 409、影格對齊與快取影格存在、Whisper glossary prompt／替換表。
- 前端測試（jest，隨 react-scripts）：

```bash
cd frontend
CI=true npx react-scripts test --watchAll=false
```

- 目前涵蓋：純函式（`slideViewerKey()`、`getDefaultSettings()`、Ollama URL）＋元件互動（RTL：重置設定、取消確認、Ollama 清單請求、頁碼重置、ProcessingStatus 完成／失敗／無 jobId、SlideViewer 字幕 XSS 回歸），共 **21 項**。
- Production build 已驗證（`npm run build` 20 秒、938 KB；產物可載入並呼叫 API）。`CI=true npm run build` 也可通過；`REACT_APP_API_URL` 在建置時烘進 bundle，換後端要重新 build。
- `src/setupTests.js` 載入 jest-dom 並補 `Element.scrollTo` stub；`package.json` 的 `jest.transformIgnorePatterns` 必須保留，否則 axios 1.x ESM 會讓測試爆掉。
- 影像層（截圖、下載、跨頁導航）仍需用瀏覽器（playwright-cli）實測。
