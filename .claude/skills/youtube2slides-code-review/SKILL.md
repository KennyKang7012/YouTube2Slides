---
name: youtube2slides-code-review
description: Repo-specific code review checklist for YouTube2Slides (FastAPI backend + React frontend).
---

# YouTube2Slides Code Review Checklist

## Scope

審查範圍（只讀，不改應用程式碼）：

- `backend/app.py`
- `backend/services/*.py`
- `backend/models/*.py`
- `frontend/src/**/*.js`
- 測試僅用於評估覆蓋缺口

排除：`node_modules`、`build`、`.venv`、`storage`、`__pycache__`、產生檔。

只允許產出兩個檔案：`docs/Review.md` 與本 `SKILL.md`。

## Commands

```bash
# 後端測試（離線，provider 以 monkeypatch 打樁）
cd backend && uv run pytest -q

# 前端測試（jest，隨 react-scripts）
cd frontend
CI=true npx react-scripts test --watchAll=false
```

## 開始前必讀

先讀 `CLAUDE.md`：分層快取語義、`TranslationOutcome`／`partial` 語義、已知限制。以下陷阱是本 repo 特有的，審查時逐項對照：

### Repo-specific traps

> 以下標註「已修」者為 2026-12-13 已修正並合併的歷史風險；審查時當回歸檢查，除非程式碼退回舊寫法，不要重複列為新 finding。

1. **分層快取 signature**：`build_request_signature()`（`BASE_SIGNATURE_KEYS` vs 完整簽名）、`full_signature_matches`／`base_signature_matches`、`CACHE_VERSION`、`TRANSLATION_META_VERSION`。檢查 `force_retranslate` 是否同時跳過結果快取與翻譯快取；完整快取命中是否仍呼叫 `cached_frames_exist()`（R7 已修，確認沒有回歸）。
2. **partial 語義**：翻譯失敗保留原文、`translation.status="partial"`、不寫翻譯 metadata、完整快取不把 partial 當命中。確認 `is_partial_translation`／`is_legacy_translation_result` 覆蓋所有路徑，避免錯誤結果被快取固化。
3. **Windows console encoding**：檔案寫入一律 `encoding="utf-8"`；`print()` 中文是否會因 console 編碼（cp950/gbk）出錯。審查時注意任何 `open(...)` 未指定 encoding 的寫入。
4. **Whisper 命名**：`{video}.{lang}.whisper.srt` vs `{video}.{lang}.srt`（YouTube）；`{video}.{lang}.whisper.json` sidecar marker。`find_reusable_whisper_transcript` 的沿用條件（provider 相符、無標記退回舊命名）。
5. **frame width / storage**：`resolve_frame_width()`（360→640、480→854、720→1280、1080→1920）、`resolve_frame_quality()`（`FRAME_JPEG_QUALITY`）。1080p storage 約 ×1.82，注意重跑／清快取時舊 1280 影格是否殘留。
6. **共享單例狀態**：`subtitle_processor`、`frame_extractor`、`translator` 等 module-level 單例。`SubtitleProcessor` 已改為無狀態（R4 已修）；確認沒有人重新引入 `self.segments` 或其他跨 job 可變狀態。
7. **frame/subtitle index 對齊**：`extract_frames_batch` 對 ffmpeg 失敗 `continue` 時，frames 會少於 timestamps；字幕與翻譯必須用 `frame["index"]` 對齊（R5 已修），不要改回清單位置。

## Severity rubric

- **P0**：資料遺失／資安／crash（XSS、SSRF、路徑穿越、命令注入、任意檔案暴露）。
- **P1**：錯誤結果／使用者可見（錯位、快取污染、並行覆寫、契約不符）。
- **P2**：邊界／穩健性（競態、檔案存在性、無效 CORS 組合、`eval`）。

不確定就標 `needs verification`，不捏造問題。某類別無發現要明說。

## Required output format

每個 finding 必含：

- ID 與 severity
- `file:line`
- 具體失敗情境（輸入／狀態 → 錯誤結果）
- Impact
- Suggested fix
- Verification steps

`docs/Review.md` 結構：

1. Header（scope、branch/commit、date、method、tools）
2. Summary table（ID、severity、location、一句話）
3. Detailed findings（依 severity 排序）
4. "Not verified / out of scope"
5. Prioritized fix list

## 資安必查

- `dangerouslySetInnerHTML`（`SlideViewer.js` 字幕渲染，XSS 高風險）
- URL 未驗證餵給 yt-dlp（SSRF：`file://`、內網、雲 metadata）
- `/storage` 靜態掛載暴露 `videos/`、`results/`
- CORS `allow_origins=["*"]` + `allow_credentials=True`
- `delete_video`／`download-frames` 的 `video_id` 路徑穿越防護（`_safe_component` 是否為唯一防線）
- ffmpeg／yt-dlp 命令參數是否可能注入（subprocess 是否用 list、無 shell）

## Things not to flag

- 純風格、命名、排版（除非是問題根因）。
- 已在 `CLAUDE.md`「已知限制」明確記錄的既有限制（例如翻譯檔不分來源、Whisper 偏簡體未套 OpenCC、1080p 舊結果需重跑）。這類只引用，不重複列為新 finding。
- 已標記為「刻意一次性成本」的升級行為（如 `TRANSLATION_META_VERSION` 升版後重翻一次）。
