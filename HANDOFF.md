# Handoff 交接文檔

> 專案：`YouTube2Slides` ｜ 產出時間：`2026-12-13 17:27` ｜ 分支：`docs/code-review-2026-12-13` ｜ 撰寫時 HEAD：`262005a`（main：`42b68e4`）

---

## 1. 目前任務目標

**目標**：完成本次 code review 的收尾——更新 review 文件並合併 PR #22，確認 `main` 已包含全部 12 項修正。

**完成定義（DoD）**：
- [ ] PR #22（Review、skill、HANDOFF）更新後合併
- [ ] `main` 包含 R1–R12 的修正
- [ ] 後端 `uv run pytest -q` 全綠、前端 jest 全綠

---

## 2. 已完成內容

- ✅ **12 項 review finding 全部修正並合併**：
  - R1／R2 → PR #23（`24edfe0`）
  - R3／R9 → PR #24（`2355566`）
  - R4／R6／R8 → PR #25（`64e25d1`）
  - R5／R7 → PR #26（`9d1b141`）
  - R10／R11／R12 → PR #27（`c84da15`）
- ✅ **測試**：後端 **194 passed**、前端 **21 passed**。
- ✅ **Review 文件更新**：`docs/Review.md` 新增修復狀態表；review skill 將 R4／R5／R7 改為「已修，當回歸檢查」— `docs/Review.md`、`.claude/skills/youtube2slides-code-review/SKILL.md`
- ✅ **E2E baseline**：`msYtbYxUxFY` 1080p、288 張影格、翻譯 `status=complete`（OpenAI `gpt-6-sol`）、AI 大綱 1,379 字 — `storage/results/msYtbYxUxFY_1080.json`
- ⏸ **PR #22 尚未合併**

---

## 3. 關鍵文件和位置

| 路徑 | 作用 | 狀態 |
|------|------|------|
| `docs/Review.md` | 12 項 finding、獨立驗證、修復狀態表 | 已更新 |
| `.claude/skills/youtube2slides-code-review/SKILL.md` | repo 專屬 review checklist（含回歸檢查） | 已更新 |
| `HANDOFF.md` | 本文件 | 已改 |
| `docs/TODO.md` | #19–#30 對應 12 項 review 修正 | 已同步 |
| `CHANGELOG.md` | R1–R12 修正與測試數 | 已同步 |
| `README.md`／`CLAUDE.md` | URL 白名單、CORS、storage、鎖與對齊規則 | 已同步 |
| `backend/app.py` | 快取、鎖、active job、CORS、storage 掛載 | 已合併 |
| `backend/services/subtitle.py` | 無狀態 `SubtitleProcessor` | 已合併 |
| `backend/services/frame_extractor.py` | 影格 index 對齊、`Fraction` fps | 已合併 |
| `storage/results/msYtbYxUxFY_1080.json` | E2E 驗證產物 | 參考 |

---

## 4. 重要規則和限制

- **專案流程**：依 `CLAUDE.md`——從 `main` 切分支、先寫失敗測試、改完跑 `cd backend && uv run pytest -q`、同步文件。
- **環境**：後端 `uv run`（Python 3.11.12）、ffmpeg 8.1.1、Node 24；所有 Python 指令加 `uv run`。
- **本分支限制**：`docs/code-review-2026-12-13` 只放文件；已 rebase 到 `main`（`42b68e4`），但不含未提交的程式碼變更。
- **全域處理鎖**：`process_video_task` 一次只跑一個 job；不同影片也會排隊。若需要並行，改成 per-video+quality 鎖。
- **刪除保護**：處理中的影片 DELETE 回 409；檢查與刪除之間仍有極小時序窗口。
- **靜態檔案**：只公開 `frames/`、`subtitles/`；`videos/`、`results/`、`audio/` 不可直接 GET。
- **CORS**：只允許 `ALLOWED_ORIGINS`（預設 localhost:3000、127.0.0.1:3000）；其他 port 要設定環境變數。
- **執行中的服務**：Herdr pane `t21` 後端（8000）、`t22` 前端（3000）。切換 git 分支會觸發 uvicorn reload，工作區的程式碼會跟著變。

---

## 5. 已確認結論

以下已驗證或已拍板，**不需要重新論證**：

- **12 項 finding 全部完成程式碼對照並修正**；對照表見 `docs/Review.md` 的「修復狀態」。
- **R2 的 `file://` 不適用**：yt-dlp 預設拒絕；但 `http(s)` 內網 SSRF 已實測成立（`http://127.0.0.1:8000/health` 被 generic extractor 抓取）。
- **標題亂碼不是專案 bug**：API、result JSON、SRT、前端都正常；先前是 curl → cp950 console 的解碼假象。
- **測試**：後端 194 passed、前端 21 passed。
- **E2E 快取行為**：第二次請求重用影片／字幕／截圖，只重跑翻譯與大綱；`translation.status=complete`、`cache.mode=partial`。
- **Review skill 可被發現**：已出現在可用 skill 清單。

---

## 6. 待確認事項

- [ ] **PR #22 是否直接合併** — 卡在：使用者尚未確認更新後的內容；需：使用者 review — **待確認**
- [ ] **`HANDOFF.md` 是否進版控** — 卡在：目前會隨 PR #22 進 repo；若不想保留，需加入 `.gitignore`；需：使用者決定 — **待確認**
- [ ] **是否把 `docs/Review.md` 加進 README／CLAUDE 文件索引** — 卡在：目前文件索引未列；需：使用者決定 — **待確認**
- [ ] **並行與 ffmpeg 失敗的 runtime 重現** — 卡在：只用單元測試與連續 job 驗證，沒有真正的雙執行緒競態與 ffmpeg 失敗實跑；需：安排測試時間 — **待確認**
- [ ] **修正後完整轉檔 E2E** — 卡在：只跑過完整快取命中的 smoke test，沒有重新下載／截圖；需：選一支短影片實跑 — **待確認**

---

## 7. 不要重複做的事情

| 已排除的方向 | 失敗原因 |
|--------------|----------|
| 重跑完整 OpenCode review | 12 項已完成並修正；重跑只會產生重複內容 |
| 把標題亂碼當成應用程式 bug 追 | API／結果 JSON／SRT／前端都正常；是 console 解碼假象 |
| 用隱藏背景程序啟動前後端 | 使用者要求顯示在 Herdr pane；且會與 pane 佔用同埠 |
| 直接相信 review 的每個 finding | R2 的 `file://` 已證明是錯的；必須對照程式碼或實測 |
| 在 OpenCode TUI 加 `--model` | TUI 不認得；`--model` 只適用 `opencode run` |
| 用 `hc run ... opencode "<長 prompt>"` 一次送出 | Windows batch proxy 失敗：`InvalidBatchScriptArg` |

---

## 8. 建議下一步

1. **合併 PR #22**（`docs/code-review-2026-12-13`）— 文件已更新，mergeable。
2. **跑一次修正後的完整轉檔 E2E**（短影片，1080p 或 720p）— 驗證 R1–R12 沒有破壞正常路徑；目前只跑過快取命中。
3. **若需要並行處理**：把 `processing_lock` 改成 per-`video_id:quality` 鎖（`backend/app.py`）— 現在全域鎖會讓不同影片排隊。
4. **決定 `HANDOFF.md` 與 Review 文件索引**（`.gitignore`／README、CLAUDE 文件清單）— 避免下次交接找不到。
