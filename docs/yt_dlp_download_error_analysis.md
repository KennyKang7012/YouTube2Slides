# yt-dlp 下載錯誤分析

## 問題 1：影片下載 403 錯誤（SABR 串流）

### 問題描述
從伺服器日誌可看到兩個關鍵訊息：

1. `WARNING: [youtube] ... YouTube is forcing SABR streaming for this client`，表示 YouTube 已改用 **SABR (Segmented Adaptive‑Bitrate) 影片流**，而當時安裝的 `yt-dlp==2025.10.14` 無法取得這些格式的實際下載 URL，導致之後的影片請求只剩下缺少簽名的連結（現已升級至 `2026.11.23`）。
2. `ERROR: unable to download video data: HTTP Error 403: Forbidden`，在嘗試下載缺少 URL 的格式時，YouTube 回傳 403，最終拋出 `DownloadError`。

簡而言之：**YouTube 的播放格式變更（SABR）超出目前 yt‑dlp 版本的支援範圍**，即使 `format` 參數正確（`best[height<=720]` 會挑選到被 SABR 強制的格式），最終仍拿不到可下載的 URL，導致 403 失敗。

另外，日誌中還出現 `Deprecated Feature: Support for Python version 3.9 has been deprecated`，未來若 yt‑dlp 在新版本中依賴 3.10+ 的語法，可能會出現相容性問題。

### 解決方案

#### 已實作：多重客戶端重試機制（2025-05-17，2026-11-29 調整順序）

在 `backend/services/youtube.py` 中實作了多重客戶端重試機制，**預設 client 優先**（格式最完整、可取得 1080p），失敗時才依序退回 Android / TV / Web：

1. **預設 client**（`{}`，格式最完整）
2. **Android 客戶端** - 穩定，但常只提供 360p，僅作備援
3. **TV 客戶端**
4. **Web 客戶端**

```python
# 預設 client 優先，避免 Android 只回 360p 導致畫質被降級
client_configs = [
    {},
    {'extractor_args': {'youtube': {'player_client': ['android']}}},
    {'extractor_args': {'youtube': {'player_client': ['tv']}}},
    {'extractor_args': {'youtube': {'player_client': ['web']}}},
]
```

若某個客戶端返回 403、`Requested format is not available` 或 `page needs to be reloaded`，會自動嘗試下一個客戶端。

#### 其他選項

| 步驟 | 操作 | 為什麼<br/>(說明) |
|------|------|-------------------|
| **1️⃣ 更新 yt‑dlp** | ```bash\nuv add -U yt-dlp   # 或 pip install -U yt-dlp\n```<br>確保安裝的是 **最新的發行版**（目前專案使用 `2026.11.23`），新版已加入 **SABR 流支援**，能解析出正確的分段 URL，避免 403。 | 新版會解析 YouTube 產生的 `sabr` 片段 URL，產生有效的下載連結。 |
| **2️⃣ 升級 Python** (可選) | ```bash\nuv python install 3.11\nuv sync   # 重新安裝依賴\n``` | 移除「Python 3.9 已棄用」的警告，確保未來 yt‑dlp 與其他套件不因語法差異而失效。 |
| **3️⃣ 手動指定保守的 format** (若仍失敗) | 在 `backend/services/youtube.py` `download_video` 的 `ydl_opts` 改為：```python\n'format': 'bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[height<=720][ext=mp4]',\n``` | 讓 yt‑dlp 優先挑選單一合併檔（mp4），避免需要分段或 DASH 的 Web‑client 格式。 |
| **4️⃣ 加上 `geo_bypass` / cookies** (若影片受區域或年齡限制) | 在 `ydl_opts` 中加入：```python\n'geo_bypass': True,\n# 'cookies': str(Path('../cookies.txt'))\n``` | 某些影片僅在特定區域可下載或需要登入，`geo_bypass` 會自動繞過區域限制，cookies 則可取得已登入的授權。 |

---

## 問題 2：沒有字幕可用

### 問題描述
即使影片下載成功（有時會用到 Android 客戶端），但某些 YouTube 影片**沒有提供字幕**。

錯誤訊息：
```
ERROR: There are no subtitles for the requested languages
Exception: No subtitles available for this video. Try enabling 'AI字幕生成' option.
```

### 解決方案

#### 選項 A：使用 AI 字幕生成（Whisper）

當 YouTube 沒有字幕時，可使用 Whisper 進行語音辨識生成字幕：

1. 在前端勾選「**使用 AI 生成字幕（無字幕或字幕品質不佳時適用）**」
2. 選擇 **Whisper 服務提供商**：
   - **OpenAI**（`whisper-1`）：穩定，輸入 OpenAI API Key（`sk-...`）
   - **Groq**（`whisper-large-v3-turbo`）：速度更快、費用更低，輸入 Groq API Key（`gsk_...`，[免費申請](https://console.groq.com/)）
3. 重新執行影片處理

> API Key 也可以設定在 `backend/.env`（`OPENAI_API_KEY` 或 `GROQ_API_KEY`），UI 欄位留空即可自動使用。  
> 注意：Whisper 會消耗 API 額度，但能處理任何影片的音訊。

#### 選項 B：更換 YouTube 影片

有些 YouTube 影片有字幕，有些沒有。嘗試其他影片可能是最快的解決方案。

---

## 實作範例 (只需調整 `download_video` 的 `ydl_opts`)
```python
ydl_opts = {
    # 若已升級到支援 SABR 的 yt‑dlp，原本的 format 可以保留。
    # 若需要保守做法，可改成以下設定：
    'format': 'bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[height<=720][ext=mp4]',
    'outtmpl': str(output_path),
    'quiet': False,
    'no_warnings': True,
    'progress_hooks': [progress_hook],
    # 針對區域或年齡限制的影片
    'geo_bypass': True,
    # 若有登入 cookies，可取消註解以下行
    # 'cookies': str(Path('../cookies.txt')),
}
```

**後續驗證**
1. 完成 `uv add -U yt-dlp` 後重新啟動後端 (`uv run uvicorn ...`)。
2. 用相同影片 (`-I44R13iLAU`) 再次呼叫 `/api/video/process`。
3. 若仍回傳 403，檢查是否已套用 **手動 format** 或 `geo_bypass`，或改用不受限制的測試影片（例如 `https://www.youtube.com/watch?v=dQw4w9WgXcQ`）。
4. 成功產生 `storage/videos/<video_id>.mp4`（或 `.webm` / `.mkv`，取決於合併容器）表示問題已解決。

---

## 問題 3：1080p 畫質無法使用（2026-05-30 修正）

### 問題描述

前端雖然提供 1080p 選項，但實際上有兩個 bug 導致根本無法正常運作：

**Bug 1 — `schemas.py` 缺少 1080p enum 值**

`VideoQuality` enum 只定義到 720p，導致前端送出 `quality: "1080"` 時後端直接回傳 422 驗證錯誤：

```python
# 修正前（只有三個值）
class VideoQuality(str, Enum):
    Q360 = "360"
    Q480 = "480"
    Q720 = "720"
```

**Bug 2 — `youtube.py` format 硬寫死 720p**

`download_video()` 雖然定義了 `format_map`，但實際下載時完全沒有使用，format 永遠是 720p：

```python
# 修正前：format_map 定義了卻沒用到
format_map = {
    "360": "best[height<=360]",
    ...
    "1080": "best[height<=1080]",   # ← 從未被使用
}
ydl_opts = {
    'format': 'bestvideo[height<=720]+bestaudio/best[height<=720]',  # ← 永遠 720p
    ...
}
```

### 解決方案（已實作）

**修正 `backend/models/schemas.py`**：補上 `Q1080`

```python
class VideoQuality(str, Enum):
    Q360 = "360"
    Q480 = "480"
    Q720 = "720"
    Q1080 = "1080"   # 新增
```

**修正 `backend/services/youtube.py`**：改用 `bestvideo+bestaudio` 格式並實際套用 quality 參數

```python
format_map = {
    "360": "bestvideo[height<=360]+bestaudio/best[height<=360]",
    "480": "bestvideo[height<=480]+bestaudio/best[height<=480]",
    "720": "bestvideo[height<=720]+bestaudio/best[height<=720]",
    "1080": "bestvideo[height<=1080]+bestaudio/best[height<=1080]",
}
selected_format = format_map.get(quality, format_map["720"])

ydl_opts = {
    'format': selected_format,   # 正確套用使用者選擇的畫質
    ...
}
```

> `bestvideo+bestaudio` 格式支援 YouTube 的 DASH 分離串流，1080p 影片通常以此方式提供；原本的 `best[height<=XXX]` 只能選到合併好的單一檔案，在 1080p 通常找不到。

### 2026-11-29 補充：1080p 仍有兩個殘留問題（已修）

**問題 A — 下載被 Android client 降成 360p**

`client_configs` 原本把 Android 排在第一位。Android client 對部分影片只提供 360p，且下載「成功」，所以不會再試其他 client。實測同一支影片：來源有 1920×1080，App 選 1080p 卻下載成 640×360。

修法：預設 client 優先，Android 只當 fallback（見上方）。

**問題 B — 截圖仍固定 720 高**

`frame_extractor.py` 的 `resolution_map` 原本只有 `360/480/720`，`"1080"` 會落到預設 `720`。實測 1080p 來源截圖仍為 1280×720。

修法：

```python
resolution_map = {
    "360": 360,
    "480": 480,
    "720": 720,
    "1080": 1080,
}
```

**仍存在的限制：截圖壓縮寬度**

即使下載到 1080p，`frame_extractor.compress_frame()` 的最終 `max_width=1280` 仍會把畫面縮到 1280 寬（16:9 為 1280×720）。這是壓縮階段的上限，不是 `resolution_map` 的問題；若要真正的 1080 截圖，需調整 `compress_frame` 的 `max_width` 或依畫質傳入。

> 後續（2026-11-30）：已改為依畫質傳入寬度（1080→1920），量測與風險見 `docs/TODO.md` #4 與 `docs/2026-11-29-change-record.md` 4.18。

**連帶調整：影片容器不一定是 `.mp4`**

預設 client 的 `bestvideo+bestaudio` 可能合併成 `.webm`（AV1）或 `.mkv`。因此 `download_video()` 改用 `{video_id}.%(ext)s` 輸出模板，下載後以 `glob` 取實際產生的檔案；`DELETE /api/video/{video_id}` 也改為刪除 `.mp4/.webm/.mkv`。這段全部使用 `pathlib.Path`，Windows 與 macOS 皆可運作。

---

*以上為對錯誤原因的分析、解決方案與程式碼範例，已保存於此文件供後續升級 Python 3.11 時參考。*