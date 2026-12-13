# 影片處理快取機制

本專案採**分層快取**：影片、字幕、截圖與翻譯/大綱分開保存。換翻譯語言或 AI 模型時，會重用影片與截圖，只重跑翻譯/大綱；改畫質、截圖位置或字幕來源時才完整重跑。

## 快取層級

| 層級 | 路徑 | 何時重用 |
|---|---|---|
| 影片 | `storage/videos/{video_id}.{mp4\|webm\|mkv}` | 下載步驟可跳過 |
| 字幕 | `storage/subtitles/{video_id}.{lang}.srt`、`.whisper.srt`、`.tw.srt` 或 `.optimized.srt` | 字幕來源/語言相同；Whisper 中文使用 `.tw.srt` |
| 截圖 | `storage/frames/{video_id}/{quality}/frame_*.jpg` | 畫質、截圖位置/偏移、字幕來源相同 |
| 翻譯 | `storage/subtitles/{video_id}.{lang}.translated.srt` + `.translated.meta.json` | 目標語言、AI provider/model、reasoning effort 相同 |
| 結果 | `storage/results/{video_id}_{quality}.json` + `signature` | 全部請求參數相同 |

截圖以 `{video_id}/{quality}` 分資料夾，不同影片、不同畫質不會互相覆寫。完整重跑時會先清空該畫質資料夾的舊 frame，避免字幕段數變少後殘留舊圖片。

```
storage/
├── videos/
│   └── {video_id}.{mp4|webm|mkv}
├── subtitles/
│   ├── {video_id}.{lang}.srt
│   ├── {video_id}.{lang}.whisper.srt      # Whisper 原始字幕
│   ├── {video_id}.{lang}.tw.srt           # Whisper 中文 s2tw 繁化版
│   ├── {video_id}.{lang}.optimized.srt
│   ├── {video_id}.{lang}.translated.srt
│   └── {video_id}.{lang}.translated.meta.json
├── frames/
│   └── {video_id}/
│       └── {quality}/
│           └── frame_0001_{timestamp}s.jpg
├── results/
│   └── {video_id}_{quality}.json   # signature + cache + result
└── audio/
    └── {video_id}.mp3
```

## 請求 signature

結果 JSON 會保存 `signature`，分成兩組：

**Base（決定能否重用影片/字幕/截圖）**

- `version`
- `quality`
- `screenshot_position` / `screenshot_offset`
- `subtitle_languages`
- `use_ai_transcription` / `whisper_provider`

**翻譯/大綱（決定要不要重跑翻譯/大綱）**

- `translate_to`
- `generate_outline`
- `ai_provider`
- `ai_model`
- `reasoning_effort`

API key 不會進入 signature，也不會寫入結果檔。

## 命中行為

| 請求變化 | 行為 |
|---|---|
| 全部參數相同 | 完整快取命中，直接回結果 |
| 只換翻譯語言 | **partial**：重用影片/字幕/截圖，重跑翻譯與大綱 |
| 只換 AI provider / model / reasoning effort | **partial**：重用影片/字幕/截圖，重跑翻譯與大綱 |
| 只切換 `generate_outline` | **partial**：重跑翻譯/大綱（AI 翻譯目前與大綱開關耦合） |
| 改畫質 | 完整重跑（不同結果快取與 frame 資料夾） |
| 改截圖位置/偏移 | 完整重跑（base signature 不同） |
| 改字幕來源（Whisper/YouTube、語言） | 完整重跑 |
| 勾選「強制重新翻譯」 | 跳過完整快取與翻譯快取；若 base 相同則 partial 重翻 |

## 結果快取

`process_video_task()` 取得 `video_id` 後，先讀取：

```python
result_file = RESULTS_DIR / f"{video_id}_{quality}.json"
```

只有當 JSON 內的 `signature` 與目前請求完全相同，才直接回傳結果。若 base 相同但翻譯/大綱參數不同，會呼叫 partial reprocess；否則走完整流程。

結果 JSON 範例：

```json
{
  "job_id": "...",
  "video_id": "...",
  "quality": "1080",
  "timestamp": "...",
  "signature": { "version": 2, "quality": "1080", "...": "..." },
  "cache": {
    "mode": "partial",
    "signature": { "...": "..." },
    "note": "reused video/subtitles/frames; reran translation/outline"
  },
  "result": { "...": "..." }
}
```

`cache.mode` 可能是：

- `fresh`：完整流程產生
- `partial`：重用影片/字幕/截圖，只重跑翻譯/大綱
- `cache`：本次請求完整命中（僅在 job 回應中標示，不覆寫原結果）

## 翻譯快取

翻譯檔與 metadata 分開：

```
storage/subtitles/{video_id}.{lang}.translated.srt
storage/subtitles/{video_id}.{lang}.translated.meta.json
```

metadata 記錄 `source_lang`、`target_lang`、`provider`、`model`、`reasoning_effort`。只有完全符合才重用，因此換模型不會誤用舊翻譯。

Whisper 中文來源會多記 `source_variant: "tw"`（`{video}.{lang}.tw.srt`）。舊 metadata 沒有這個欄位視為 `null`：raw／YouTube 來源仍可命中，`.tw.srt` 來源會重翻一次。

舊版翻譯檔沒有 metadata 時，會視為不相符，重新翻譯一次。

## 強制重新翻譯

前端表單有：

> 強制重新翻譯（忽略翻譯/結果快取，重用影片與截圖）

勾選後請求會帶 `force_retranslate: true`：

- 不直接回完整結果快取。
- base signature 相同時走 partial，重用影片/字幕/截圖。
- partial 時跳過翻譯檔快取，重新呼叫 AI 或 Google。
- 適合更換模型、提示詞或要重新產生大綱時使用。

## 清除快取

`SlideViewer` 提供「清除此影片快取」：

- 呼叫 `DELETE /api/video/{video_id}`。
- 刪除該影片**所有畫質**的結果 JSON、影片、字幕、翻譯 metadata、frame 資料夾。
- 同時移除本機歷史記錄項目。

舊版扁平 frame 檔名也會一併清除。

## 舊版快取相容

- 舊結果沒有 `signature`：第一次請求會走完整流程。
- 舊翻譯檔沒有 `.meta.json`：第一次會重新翻譯。
- 舊 frame 是扁平檔名：仍可顯示、下載與刪除；新結果使用 `{video_id}/{quality}/`。
- `GET /api/video/{video_id}/download-frames` 同時支援新舊路徑；可加 `?quality=1080` 只打包單一畫質。

## 相關檔案

| 檔案 | 說明 |
|---|---|
| `backend/app.py` | signature、partial reprocess、翻譯 metadata、結果快取、下載/刪除 |
| `backend/models/schemas.py` | `force_retranslate`、`cache` 回應欄位 |
| `backend/services/frame_extractor.py` | `{video_id}/{quality}/` frame 輸出與清理 |
| `frontend/src/components/VideoInput.js` | 強制重新翻譯選項 |
| `frontend/src/components/SlideViewer.js` | 快取資訊、清除快取按鈕、ZIP 畫質參數 |
