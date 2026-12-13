# YouTube2Slides

> 將 YouTube 影片轉換為靜態閱讀版本(投影片)的 Web 應用程式。

- 一鍵輸入 YouTube 連結,下載影片與字幕(手動或自動產生)。
- 智慧斷句與字幕最佳化(支援中/日/韓等 CJK 字元)。
- 擷取關鍵畫面,生成「逐頁幻燈片」觀看流程。
- 可選擇翻譯與 AI 產生影片大綱(支援 OpenAI / Claude / Gemini / 本機 Ollama)。
- AI 語音辨識生成字幕(支援 OpenAI Whisper 與 Groq Whisper,無字幕影片適用)；中文輸出會以 OpenCC `s2tw` 逐段繁化並保留原始字幕。
- 分層快取:換語言或模型時重用影片/截圖,只重跑翻譯與大綱;可強制重翻或清除快取。

## 功能特色

- ✅ 將 YouTube 影片轉換為好閱讀的投影片

![screen_1](./images/1.png)

- ✅ 一鍵下載各種檔案

![screen_2](./images/2.png)

- ✅ AI 產生影片大綱

![screen_3](./images/3.png)


| 輸入 YouTube 連結自動處理 | 支援多國語言翻譯 | 可使用多種 AI 模型 |
|-------|-------|-------|
| <img src="./images/4.png"> | <img src="./images/5.png"> | <img src="./images/6.png"> |




## API Key 設定

AI 功能需要在 `backend/.env` 設定對應的 API Key（Ollama 除外，模型走本機 daemon；參考 `backend/.env.example`）：

| 環境變數 | 用途 |
|---------|------|
| `OPENAI_API_KEY` | AI 翻譯/大綱（OpenAI Responses API，`gpt-6-sol`）、Whisper 語音辨識 |
| `ANTHROPIC_API_KEY` | AI 翻譯/大綱（Claude） |
| `GEMINI_API_KEY` | AI 翻譯/大綱（Gemini） |
| `GROQ_API_KEY` | Whisper 語音辨識（Groq，速度更快） |
| `WHISPER_GLOSSARY` | 選填。逗號／換行分隔的專有名詞，會作為 OpenAI／Groq Whisper 的 `prompt`，降低產品名與人名拼錯；去重、上限 240 字元。若 prompt 被回顯（靜音／音樂段落），會自動重試一次不帶 prompt |
| `WHISPER_GLOSSARY_REPLACEMENTS` | 選填。Whisper 轉錄後的精確替換表，格式 `wrong=right`，逗號／換行分隔；長字優先、區分大小寫。只用於無歧義的變體（例：`Hurder=Herdr,Glockbot=Grok Bot`）。per-video 可用 `storage/glossary/{video_id}.json` 覆寫 |
| `OLLAMA_BASE_URL` | Ollama daemon 位址（`:cloud` 模型也經由本機 daemon，預設 `http://localhost:11434`） |
| `OLLAMA_CLOUD_ONLY` | 設為 `true` 時只列出/允許雲端模型（tag 含 `cloud`，如 `:cloud`、`:31b-cloud`）；embedding 模型一律排除 |
| `OLLAMA_DEFAULT_MODEL` | API 未指定 `ai_model` 時的預設模型，目前預設 `glm-5.2:cloud`；選擇理由與比較見下方「Ollama 模型選擇建議」 |
| `TRANSLATION_MAX_ATTEMPTS` | 翻譯暫時性錯誤的重試次數（1–10，預設 `3`）；永久性錯誤（429／401／403）不重試並中止剩餘批次 |
| `TRANSLATION_RETRY_BACKOFF` | 重試退避秒數，逗號分隔（每個 0–60，預設 `1,2`）；非法值回退預設 |
| `FRAME_JPEG_QUALITY` | 影格 JPEG 品質 1–100，預設 `85`；1080p 輸出原生寬度後 storage 約 ×1.82，改 `80` 可降到約 ×1.59（503 張實測 2.21 GB → 1.92 GB）。非法值回退 85 |
| `ALLOWED_ORIGINS` | CORS 允許的來源，逗號分隔；未設定時預設 `http://localhost:3000,http://127.0.0.1:3000`。前端改用其他 port（如生產預覽 3001）時要加入 |

> API Key 也可以在 UI 上直接輸入，優先於環境變數。若伺服器已設定環境變數，UI 欄位可留空。
> `.env.example` 的佔位字串（`your_*_key_here`、`changeme` 等）不算已設定，`/api/ai-providers` 不會列出該 provider。
> OpenAI 翻譯/大綱使用 **Responses API** 與 `gpt-6-sol`；思考強度可在 UI 選擇 `none / low / medium / high / xhigh / max`（預設 `medium`）。`gpt-4o` 等舊模型保留為 Legacy 選項，不會送出思考強度參數。
> 預設值可用 `OPENAI_DEFAULT_MODEL`、`OPENAI_REASONING_EFFORT` 設定；UI 模型欄位可自由輸入，留空或無效值會回退到這兩個預設。
> Ollama 模型由 UI 或 API 的 `ai_model` 決定，`OLLAMA_DEFAULT_MODEL` 只作為未指定時的後備。
> Ollama Cloud 模型需先在該機器完成 `ollama signin`，且模型需存在於 `ollama list`；UI 只會列出符合 `OLLAMA_CLOUD_ONLY` 的模型。

### Ollama 模型選擇建議（2026-12-13 實測）

以 `5xuQ1HxImuY`（488 秒、89 段中文，zh→zh-TW）比較兩個已測模型：

| 面向 | `glm-5.2:cloud`（目前預設） | `deepseek-v4.1-flash:cloud`（備選） |
|---|---|---|
| 翻譯 | **80.6s、89/89、0 失敗** | 125s、89/89、0 失敗 |
| 繁體／簡體 | 0 個真正簡體殘留 | 0 個真正簡體殘留 |
| 台灣用語 | **較一致**：`影片` 27／`視頻` 0、`專案` 4／`項目` 1 | `影片` 12／`視頻` 15、`專案` 0／`項目` 5 |
| 標點 | 11 段保留半形逗號 | **較好**：3 段半形逗號 |
| 風格 | 較直譯、貼近原句 | **較順稿**，但 `#28` 出現語意偏移（來源「省時間」→「花時間」） |
| 大綱 | **1,885 字**、三章完整、細節多 | 833 字、精簡但涵蓋數字細節 |
| 注意 | thinking 模型，大綱需 `num_predict=8000`（後端已設定） | — |

**預設選 `glm-5.2:cloud`**：產出目標是台灣繁體，GLM 的用語一致性、速度與大綱完整度較好。若要更順的句子與較好的標點，切 `deepseek-v4.1-flash:cloud`；GLM 的半形逗號需要後處理或人工整理。

限制：以上是一支中文科技影片、89 段樣本；其他語言、長篇內容與其他 Ollama 模型尚未驗證。專有名詞錯誤（如 `Gimini`、`ChapT`）來自 Whisper ASR，換模型不會修。UI 會送自己的模型選擇，`OLLAMA_DEFAULT_MODEL` 只影響未指定 `ai_model` 的 API 呼叫；修改 `.env` 後需重啟後端。

## 🚀 快速啟動說明


### 🪟 Windows 用戶


#### 🔧 前置準備(必須)
1. **安裝 Python 3.11+**
   - [下載連結](https://www.python.org/downloads/)
   - 安裝時請勾選 **「Add Python to PATH」**
   - **建議使用 Python 3.11.x**（本專案以 `backend/.python-version` 指定 3.11；實測 3.11.12；3.12+ 尚未驗證）


2. **安裝 Node.js 16+**
   - [下載連結](https://nodejs.org/)
   - 建議下載 **LTS(長期支援)版本**


3. **安裝 uv(Python 套件管理工具)**
   - 開啟 PowerShell 並執行以下指令:
   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```
   - 完成後重新開啟終端機,輸入 `uv --version` 驗證安裝成功


4. **安裝 ffmpeg(必須)**
   ffmpeg 是影片處理核心工具,必須安裝才能正常使用。

   *方法 1:使用 Scoop(推薦)*
   - 開啟 PowerShell 並執行以下指令安裝 Scoop:
   ```powershell
   Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
   Invoke-RestMethod -Uri https://get.scoop.sh | Invoke-Expression
   ```
   - 完成後輸入 `scoop --version` 驗證安裝成功
   - 透過 Scoop 安裝 ffmpeg:
   ```powershell
   scoop install ffmpeg
   ```
   - 完成後輸入 `ffmpeg -version` 驗證安裝成功
   - ⚠️ 請重新開機

   *方法 2:手動安裝*
   - [下載 ffmpeg](https://www.gyan.dev/ffmpeg/builds/) → 選擇 **ffmpeg-release-essentials.zip**
   - 解壓縮到任意位置(例:`C:\ffmpeg`)
   - 將 `bin` 路徑加入 **系統環境變數 PATH**
   - 重新開啟命令提示字元並輸入 `ffmpeg -version` 驗證
   - **本專案實測 `ffmpeg 8.1.1-full_build`；建議使用近期 full build，並確認包含 `libmp3lame`（Whisper 抽音訊需要）**
   - ⚠️ 請重新開機


---


#### ▶️ 快速啟動步驟


1️⃣ `git clone https://github.com/FlagTech/YouTube2Slides` 或直接下載、解壓縮專案

2️⃣ 進入 `YouTube2Slides` 資料夾

3️⃣ 雙擊執行 **`setup_and_start.bat`**


此腳本會自動完成:
- ✅ 檢查 Python / Node.js / ffmpeg / uv（Python 建議 3.11.x）
- ✅ 建立 Python 虛擬環境，**每次啟動都執行 `uv sync`** 更新依賴
- ✅ 啟動前後端服務器(port 8000;port 3000)
- ✅ 自動開啟瀏覽器

**注意事項:**
- 缺少必要環境會提示錯誤並提供安裝指引
- 首次執行會需要較長時間安裝依賴
- 程式會在 cmd 視窗中運行,關閉即可停止

---

### 🍏 macOS / Linux 用戶

#### 🔧 前置準備
1. **安裝 Python 3.11+、Node.js 16+、ffmpeg**
   - macOS: `brew install python node ffmpeg`
   - Ubuntu/Debian: `sudo apt install python3 nodejs npm ffmpeg`
   - **建議使用 Python 3.11.x**；本專案以 `backend/.python-version` 指定 3.11，uv 會建立 3.11 環境（必要時 `uv python install 3.11`），3.12+ 尚未驗證
   - **ffmpeg 實測 `8.1.1-full_build`**；建議近期 full build，需含 `libmp3lame`。用 `ffmpeg -version` 確認

2. **安裝 uv**
   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

#### ▶️ 啟動步驟
進入專案根目錄後執行任一：
```bash
./start.sh
# 或
python3 setup_and_start.py
```

兩者都會檢查 ffmpeg、執行 `uv sync`，再啟動前後端。

---

## 🧰 手動啟動（uv，開發者）

後端使用 **uv** 管理 Python 3.11 環境；`backend/.python-version` 指定 Python 版本（建議 3.11.x，實測 3.11.12），`backend/pyproject.toml` 與 `backend/uv.lock` 鎖定依賴。

### 一鍵腳本

| 平台 | 指令 |
|---|---|
| Windows | 雙擊 `setup_and_start.bat` |
| macOS / Linux | `./start.sh` 或 `python3 setup_and_start.py` |

| 腳本 | 實際行為 |
|---|---|
| `setup_and_start.bat` | 檢查 Python / Node / ffmpeg / uv（Python 建議 3.11.x）；**每次啟動執行 `uv sync`**；在兩個新視窗啟動前後端 |
| `start.sh` | 切到專案根目錄；檢查 uv / Node / ffmpeg；**每次執行 `uv sync`**；缺少 `node_modules` 時 `npm install`；日誌寫入 `backend.log` / `frontend.log` |
| `setup_and_start.py` | 跨平台；自動切到專案根目錄、檢查/安裝依賴、`uv venv` / `uv sync`、啟動前後端 |

- **ffmpeg 是必要項目**，缺少時腳本會停止並提示安裝方式；建議近期 full build，需含 `libmp3lame`。本專案實測 `8.1.1-full_build`。
- 後端由 uv 依 `backend/.python-version` 使用 Python 3.11；**建議 3.11.x**（實測 3.11.12，3.12+ 未驗證）；依賴由 `backend/uv.lock` 鎖定。
- Windows 可直接雙擊 `.bat`；macOS/Linux 建議 `chmod +x start.sh` 後執行 `./start.sh`。

### 後端

```bash
cd backend
uv sync                    # 建立/更新 .venv 與依賴
uv run python app.py       # FastAPI，http://localhost:8000
# 或：uv run uvicorn app:app --reload --host 0.0.0.0 --port 8000
```

- 必須在 `backend/` 目錄執行，程式使用 `../storage` 相對路徑。
- API 文件：http://localhost:8000/docs
- 新增套件使用 `uv add <package>`；同步依賴使用 `uv sync`。

### 前端

```bash
cd frontend
npm install                # 首次執行
npm start                  # http://localhost:3000
```

### 生產建置

```bash
cd frontend
npm run build              # 產物在 frontend/build（已 gitignore），需用靜態伺服器提供
# 例：cd build && python -m http.server 3001
```

- 實測 20 秒、938 KB。`REACT_APP_API_URL` 會在**建置時**烘進 bundle，換後端要重新 build。
- `CI=true npm run build` 也可通過（警告視為錯誤的環境下可建置）。

### 驗證

```bash
cd backend
uv --version
uv run python -c "import fastapi, yt_dlp; print('deps ok')"
```

### 測試

```bash
cd backend
uv run pytest -q    # 離線單元測試：打樁 provider，不需金鑰、不連網

cd frontend
CI=true npx react-scripts test --watchAll=false   # jest：slideViewerKey、預設值、Ollama URL
```

`setup_and_start.bat` / `setup_and_start.py` 會自動執行 `uv venv`、`uv sync`、`uv run uvicorn`；上面的手動流程適合開發與除錯。

## API 端點

### 影片資訊
```http
POST /api/video/info
Content-Type: application/json

{
  "url": "https://www.youtube.com/watch?v=VIDEO_ID"
}
```

### 處理影片
```http
POST /api/video/process
Content-Type: application/json

{
  "url": "https://www.youtube.com/watch?v=VIDEO_ID",
  "quality": "720",
  "subtitle_languages": ["zh-TW", "en"],
  "translate_to": "zh-TW",
  "frame_threshold": 2.0
}
```

`url` 只接受 http(s) 的 YouTube 網址（`youtube.com`、其子網域、`youtu.be`）；其他 scheme 或網域會回 `422`。`/api/video/info` 同樣適用。

### 查詢任務狀態
```http
GET /api/jobs/{job_id}
```

### 下載影格 ZIP
```http
GET /api/video/{video_id}/download-frames?quality=1080
```

`quality` 可省略；省略時會打包該影片所有畫質，ZIP 內保留畫質子目錄。

`/storage/` 只公開 `frames/` 與 `subtitles/`；`videos/`、`results/`、`audio/` 不再提供靜態下載（直接 GET 會回 404）。

背景處理以影片為單位序列化：同一影片（含不同畫質、不同 URL 形式）的請求會排隊；不同影片可同時處理。

### 翻譯文字
```http
POST /api/translate
Content-Type: application/json

{
  "text": "Hello world",
  "source_lang": "en",
  "target_lang": "zh-TW"
}
```

成功時回應 `200`：

```json
{
  "original_text": "Hello world",
  "translated_text": "世界，你好",
  "source_lang": "en",
  "target_lang": "zh-TW"
}
```

**錯誤行為**：這是單次 Google 翻譯呼叫（不經 AI provider、不做重試），失敗時回 `400`，`detail` 帶原始錯誤，**不會靜默回傳原文**：

| 情況 | 狀態 | `detail` 範例 |
|---|---|---|
| Google 額度用盡（429） | 400 | `Server Error: You made too many requests to the server...` |
| 不支援的目標語言 | 400 | `xx-nope --> No support for the provided language.` |

**語言參數**：

- `source_lang` 可填 ISO 639-1 代碼或語言名稱（`en`／`English`）。中文會正規化為 `zh` 再映射成 `zh-CN`（`deep_translator` 不接受裸 `zh`／`Chinese`）。
- `target_lang` 必須是 `deep_translator` 支援的代碼，例如 `zh-TW`、`zh-CN`、`ja`、`en`；填語言名稱不一定會被接受。
- 此端點與批次字幕翻譯共用同一個 Google 額度，前端目前沒有呼叫端。

### 獲取支援語言
```http
GET /api/languages
```

## 專案結構

```
YouTube2Slides/
├── backend/
│   ├── app.py                      # FastAPI 主應用
│   ├── pyproject.toml              # uv 專案設定檔
│   ├── uv.lock                     # uv 依賴鎖定
│   ├── .python-version             # Python 3.11
│   ├── services/
│   │   ├── youtube.py              # YouTube 影片下載 (yt-dlp)
│   │   ├── subtitle.py             # 字幕解析、合併、時間軸處理
│   │   ├── subtitle_optimizer.py   # 字幕斷行與格式優化
│   │   ├── frame_extractor.py      # 影格擷取 (ffmpeg)
│   │   ├── translator.py           # Google 翻譯服務
│   │   ├── ai_translator.py        # AI 翻譯 (OpenAI/Claude/Gemini/Ollama)
│   │   ├── ai_outline.py           # AI 大綱生成服務
│   │   ├── audio_transcription.py  # Whisper 音訊轉字幕
│   │   ├── openai_config.py        # OpenAI Responses API 預設模型/思考強度
│   │   └── ollama_config.py        # Ollama 雲端模型過濾與解析
│   └── models/
│       └── schemas.py              # Pydantic 資料模型
├── frontend/
│   ├── public/
│   │   └── index.html
│   ├── src/
│   │   ├── App.js                  # 主應用組件
│   │   ├── App.css                 # 全域樣式
│   │   ├── components/
│   │   │   ├── VideoInput.js       # 影片輸入表單與 AI 設定
│   │   │   ├── ProcessingStatus.js # 處理進度顯示
│   │   │   ├── SlideViewer.js      # 投影片檢視器(含鍵盤導航)
│   │   │   └── Sidebar.js          # 歷史記錄與資料夾管理
│   │   ├── api/
│   │   │   └── api.js              # API 客戶端
│   │   └── utils/
│   │       ├── historyManager.js   # localStorage 歷史記錄管理
│   │       └── settingsManager.js  # 使用者設定管理
│   └── package.json
├── storage/                        # 後端儲存目錄（gitignored）
│   ├── videos/
│   │   └── {video_id}.{mp4|webm|mkv}   # 下載的影片，容器由 yt-dlp 決定
│   ├── subtitles/
│   │   ├── {video_id}.{lang}.srt
│   │   ├── {video_id}.{lang}.whisper.srt   # Whisper 原始字幕
│   │   ├── {video_id}.{lang}.tw.srt        # Whisper 中文繁化版（實際使用）
│   │   ├── {video_id}.{lang}.optimized.srt
│   │   ├── {video_id}.{lang}.translated.srt
│   │   └── {video_id}.{lang}.translated.meta.json
│   ├── frames/
│   │   └── {video_id}/
│   │       └── {quality}/
│   │           └── frame_0001_{timestamp}s.jpg
│   ├── results/
│   │   └── {video_id}_{quality}.json   # signature + cache + result
│   └── audio/
│       └── {video_id}.mp3              # Whisper 抽取的音訊
├── setup_and_start.bat             # Windows 自動啟動腳本
├── setup_and_start.py              # 跨平台自動啟動腳本（Windows/macOS/Linux）
├── start.sh                        # macOS/Linux 啟動腳本
├── CLAUDE.md                       # Claude Code 專案說明
└── README.md
```

## 疑難排解

### ffmpeg 未找到
```
Error: ffmpeg not found
```
**解決方案**:
1. 安裝 ffmpeg(參考上方安裝說明)
2. 確保 ffmpeg 已加入系統 PATH
3. 重新開啟命令提示字元或重啟電腦
4. 執行 `ffmpeg -version` 驗證安裝成功

### 字幕不可用
```
Error: No subtitles available
```
**解決方案**:
- 勾選「使用 AI 生成字幕」，選擇 Whisper 提供商：
  - **OpenAI**：使用 `whisper-1`，需要 OpenAI API Key
  - **Groq**：使用 `whisper-large-v3-turbo`，速度更快，需要 Groq API Key（[免費申請](https://console.groq.com/)）

### CORS 錯誤
```
Access to fetch has been blocked by CORS policy
```
**解決方案**: 確認後端 CORS 設定正確,或在生產環境中設定具體的 origin

## 文件

- [CHANGELOG.md](CHANGELOG.md)：版本與 commit 變更紀錄
- [docs/TODO.md](docs/TODO.md)：待辦追蹤清單（含狀態標示與驗證方式）
- [docs/Review.md](docs/Review.md)：2026-12-13 code review（12 項 finding、修復狀態與驗證結果）
- [docs/opencc_evaluation.md](docs/opencc_evaluation.md)：OpenCC L2／L3 套用評估（數據、誤改樣本、建議）
- [docs/herdr_tui_vs_herdr_core.md](docs/herdr_tui_vs_herdr_core.md)：Herdr TUI 與 Herdr App + herdr-core 的環境變數差異與判斷方式
- [.claude/skills/herdr-env-detect/README.md](.claude/skills/herdr-env-detect/README.md)：跨平台 Herdr 環境偵測與驗收技能包
- [HANDOFF.md](HANDOFF.md)：目前交接狀態、E2E 結果與待確認事項
- [docs/2026-11-29-change-record.md](docs/2026-11-29-change-record.md)：本次完整開發、驗收與已知問題紀錄
- [docs/video_processing_cache.md](docs/video_processing_cache.md)
- [docs/whisper_transcription.md](docs/whisper_transcription.md)
- [docs/yt_dlp_download_error_analysis.md](docs/yt_dlp_download_error_analysis.md)
- [docs/upgrade_python_and_requirements.md](docs/upgrade_python_and_requirements.md)

## 快取行為

- 同影片、同畫質、同參數：完整快取，直接回結果。
- 完整快取命中前會檢查所有影格檔存在；缺檔會自動重跑，不回傳破圖結果。
- 只換翻譯語言／AI 模型／思考強度：重用影片、字幕、截圖，只重跑翻譯與大綱。
- 改畫質、截圖位置或字幕來源：完整重跑。
- 表單「強制重新翻譯」：跳過完整與翻譯快取，重用截圖重翻。
- Viewer 會顯示快取模式與參數，並提供「清除此影片快取」。

詳細規則見 [docs/video_processing_cache.md](docs/video_processing_cache.md)。

## Web UI：歷史記錄與資料夾

點左上角 **☰** 開啟側邊欄；**✕** 關閉。

### 資料夾

| 操作 | 方式 | 結果 |
|---|---|---|
| 新增資料夾 | 點 **📁+**，輸入名稱 | 新增一個資料夾，項目歸類用 |
| 重新命名 | 點資料夾右側 **✏️**，輸入後按 Enter 或點空白處 | 只改資料夾名稱 |
| 刪除資料夾 | 點資料夾右側 **🗑️** 並確認 | 資料夾內的項目移到「未分類」，**不會刪除影片或檔案** |
| 展開／收合 | 點資料夾名稱或 📁/📂 圖示 | 顯示或隱藏資料夾內項目 |
| 移入資料夾 | 把歷史項目拖到資料夾標題 | 該項目 `folderId` 改為此資料夾 |
| 移出資料夾 | 把項目拖到「未分類」區域 | `folderId` 設回 `null` |
| 排序 | 在同一資料夾或「未分類」內拖曳項目 | 只會在同一個分類內重新排序；跨分類請先移到同一區 |

資料夾與排序只存在瀏覽器 `localStorage`（`historyFolders`、項目 `folderId`），**不會同步到後端或其他裝置**。後端歷史同步會保留本地 `folderId`；清除瀏覽器資料會失去資料夾分類。

### 刪除歷史

| 操作 | 方式 | 影響 |
|---|---|---|
| 刪除單一影片 | 項目右側 **🗑️** 並確認 | 呼叫後端刪除該影片**所有畫質**的結果、影片、字幕、翻譯 metadata、frame 資料夾；同時移除同一個 `video_id` 的所有本地歷史項目 |

> 後端 DELETE 是依 `video_id` 執行，會刪除該影片所有畫質/檔案；本地同影片的歷史會一起移除，避免留下失效項目。
> 若該影片仍在處理中，後端會回 `409`，請等 job 完成後再刪。
| 清除全部 | 歷史記錄標題右側 **清除全部** 並確認 | 逐筆呼叫後端刪除目前歷史中的所有影片，然後清空本地歷史與 `lastHistorySync` |

「清除全部」的注意事項：

- 只清歷史項目涉及的影片；**不會刪除資料夾定義**，資料夾會保留（可能顯示 0 筆）。要刪資料夾請用資料夾右側 **🗑️**。
- 若某支影片後端刪除失敗，會計入失敗數量並以 alert 顯示；本地歷史仍會被清空，但該影片檔案可能還在。
- 清除全部會移除 `lastHistorySync`，避免下一次同步把已刪除的項目從後端帶回來。
- 這和 Viewer 的「清除此影片快取」不同：Viewer 只清**當前這一支影片**（所有畫質），清除全部是清**所有歷史影片**。

## 已知限制

- 舊版結果沒有 `signature`、舊翻譯沒有 metadata：升級後第一次請求會完整重跑／重新翻譯一次。
- Google Translate 或 AI 翻譯失敗時會保留原文並把 `translation.status` 標為 `partial`；429／401／403 等永久性錯誤不重試並中止剩餘批次。`partial` 結果不寫翻譯 metadata，也不會被完整快取當成命中。
- 影格寬度依畫質輸出（360→640、480→854、720→1280、1080→1920），來源較窄時不放大。1080p 的 storage 佔用約為 1280 寬的 1.82 倍（503 張影片實測 1.21 GB → 2.21 GB），細節見 `docs/TODO.md` #4。
- Whisper 回傳的語言名稱會正規化為 ISO 639-1（`Chinese` → `zh`）。中文輸出會以 OpenCC `s2tw` 產生 `{video}.{lang}.tw.srt` 並作為字幕來源；原始 `.whisper.srt` 保留。逐段 gate 會跳過已繁體比例 ≥10% 的段落，因此混合段中的少量簡體字可能保留；OpenCC 仍可能有切詞誤改，需人工抽查。既有結果不會自動重生，需重新轉錄。
- Whisper glossary prompt 只降低拼錯機率，不保證；靜音／音樂段落可能回顯（程式會自動重試一次不帶 prompt）。需要 deterministic 拼法時用 `WHISPER_GLOSSARY_REPLACEMENTS`（精確替換；generic 詞如 `Cloud`／`Codes` 可能誤改）。
- 人工修正過的 Whisper 字幕會在 sidecar 記錄 `sha256`／`manual_revision`；provider 更換仍沿用，覆寫前會備份到 `storage/backups/`。要強制重轉，刪除 `.whisper.srt` 與 `.whisper.json`。

## 未來改進

- [ ] OCR 文字辨識(從投影片提取額外文字)
- [ ] 匯出 PDF/PPT 格式
- [ ] 批次處理多個影片
- [ ] 使用者帳號系統與分享功能
- [ ] Redis 快取與 Celery 任務佇列

## 授權

MIT License

## 貢獻
