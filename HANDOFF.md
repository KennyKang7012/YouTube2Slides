# Handoff 交接文檔

> 專案：`YouTube2Slides` ｜ 產出時間：`2026-12-13 16:48` ｜ 分支：`docs/code-review-2026-12-13` ｜ 撰寫時 HEAD：`72c04c8`

---

## 1. 目前任務目標

**目標**：把本次 code review 的交付物收尾（提交／PR），並依優先序處理高風險 finding；未修正的項目要留下明確決策。

**完成定義（DoD）**：
- [ ] `docs/Review.md` 與 `.claude/skills/youtube2slides-code-review/SKILL.md` 已提交到 `docs/code-review-2026-12-13`（或開 PR）
- [ ] R1／R2／R3／R9 至少完成修正與對應測試，或明確記錄「不修」的理由
- [ ] `README.md`、`CLAUDE.md`、`docs/TODO.md` 的索引與狀態已同步

---

## 2. 已完成內容

- ✅ **Code review 報告**：OpenCode agent（`t24`，`deepseek-v4-pro:cloud` via Ollama）完成 12 項 finding（P0×2、P1×4、P2×4、P3×2），並由 Claude Code 逐項對照程式碼驗證；R2 的 `file://` 說法已依實測修正 — `docs/Review.md:153`
- ✅ **專案層級 review skill**：含 repo 專屬陷阱、severity rubric、輸出格式與「不要 flag」清單 — `.claude/skills/youtube2slides-code-review/SKILL.md:1`（已出現在可用 skill 清單）
- ✅ **測試現況**：後端 `uv run pytest -q` → **160 passed**（11.26s）；前端 6 suites／20 tests 今日稍早通過，之後未改程式碼
- ✅ **E2E baseline**：`msYtbYxUxFY` 1080p、288 張影格、翻譯 `status=complete`（OpenAI `gpt-6-sol`）、AI 大綱 1,379 字 — `storage/results/msYtbYxUxFY_1080.json`
- 🚧 **交付物尚未 commit**：`git status` 顯示 `?? .claude/`、`?? docs/Review.md`
- ⏸ **應用程式碼修正**：尚未開始

---

## 3. 關鍵文件和位置

| 路徑 | 作用 | 狀態 |
|------|------|------|
| `docs/Review.md` | 12 項 finding、獨立驗證表、優先修正清單 | 新（未提交） |
| `.claude/skills/youtube2slides-code-review/SKILL.md` | repo 專屬 code review checklist | 新（未提交） |
| `docs/TODO.md` | 應把 review findings 轉成待辦項目 | 待改 |
| `README.md`／`CLAUDE.md` | 文件索引與已知限制同步 | 待改 |
| `frontend/src/components/SlideViewer.js:311,317` | R1：`dangerouslySetInnerHTML` 字幕渲染 | 待修 |
| `backend/models/schemas.py:31,79` | R2：`url: str` 無白名單 | 待修 |
| `backend/app.py:56-65` | R3／R9：`/storage` 全目錄掛載、CORS wildcard | 待修 |
| `backend/app.py:77` | R6：`jobs` 無 per-video 鎖 | 待修 |
| `backend/app.py:349-360` | R7：full-cache 不驗影格存在 | 待修 |
| `backend/services/subtitle.py:27,88` | R4：共享 `self.segments` | 待修 |
| `backend/services/frame_extractor.py:170-173,212-217` | R5：ffmpeg 失敗造成字幕錯位 | 待修 |
| `storage/results/msYtbYxUxFY_1080.json` | E2E 驗證產物 | 參考 |
| `HANDOFF.md` | 本文件 | 新 |

---

## 4. 重要規則和限制

- **專案流程**：依 `CLAUDE.md`「開發流程」——從 `main` 切分支、先寫失敗測試、改完必跑 `cd backend && uv run pytest -q`、文件同步；純文件變更不強制測試。
- **環境**：後端用 `uv run`（Python 3.11.12）；ffmpeg 8.1.1；前端 Node 24；所有 Python 指令都要 `uv run` 前綴。
- **本分支限制**：`docs/code-review-2026-12-13` 只放審查交付物；**不要在 docs 分支改應用程式碼**，修正應另開 `fix/*` 分支。
- **Review 性質**：12 項皆為靜態推論 + 程式碼對照；R4／R6／R8 的並行時序與 R5 的 ffmpeg 失敗路徑**沒有 runtime 重現**。
- **執行中的服務**：Herdr pane `t21` 後端（`uv run python app.py`，`0.0.0.0:8000`）、`t22` 前端（`npm start`，`localhost:3000`）、`t24` OpenCode TUI（已 idle）。關 pane 或 Ctrl+C 即停止；不要假設重開機後還在。
- **使用者偏好**：服務與 agent 要顯示在 pane，不要用隱藏背景程序啟動。

---

## 5. 已確認結論

以下已驗證或已拍板，**不需要重新論證**：

- **12 項 finding 全部完成程式碼對照**；R1、R3、R4、R5、R6、R7、R8、R9、R10、R11、R12 確認，R2 修正為「http(s) SSRF 成立、`file://` 不適用」— `docs/Review.md:147-169`
- **`file://` 被 yt-dlp 預設拒絕**：`file:// URLs are disabled by default in yt-dlp`（實測）。
- **http(s) SSRF 成立**：`http://127.0.0.1:8000/health` 被 generic extractor 抓取並回傳 title `health`（實測）。
- **標題亂碼不是專案 bug**：`/api/video/info` 原始 JSON、`result.title`、SRT、前端顯示全部正常；先前 `ã€\udc90...` 是 curl → cp950 console 的解碼假象。
- **測試**：後端 160 passed；前端 20 passed（今日稍早）。
- **E2E 快取行為**：第二次請求顯示「重用影片/字幕/截圖」，只重跑翻譯與大綱；`translation.status=complete`、`cache.mode=partial`。
- **Review skill 可被發現**：建立後已出現在本 session 的可用 skill 清單。

---

## 6. 待確認事項

- [ ] **交付物要 commit 還是開 PR？** — 卡在：使用者尚未指示；需：使用者決定提交方式與 commit message — **待確認**
- [ ] **部署威脅模型**：後端目前綁 `0.0.0.0:8000`；R1／R2／R3 的 P0 是否成立取決於是否只在 localhost 使用 — 卡在：使用者的實際部署方式；需：使用者確認 — **待確認**
- [ ] **R11 是否要修**：翻譯快取命中時 `translation: null` 只影響 UI 顯示與 JSON 語意，不影響譯文 — 卡在：產品優先序；需：使用者決定 — **待確認**
- [ ] **`HANDOFF.md` 是否進版控**：目前為未追蹤檔；若不想進 repo 應加入 `.gitignore` — 卡在：使用者偏好；需：使用者決定 — **待確認**
- [ ] **R4／R6／R8 的 runtime 重現**：尚未用雙請求或「處理中刪除」實測 — 卡在：需要可控的並行測試腳本與測試影片；需：排定測試時間 — **待確認**
- [ ] **文件索引同步範圍**：`README.md`／`CLAUDE.md` 的文件清單是否要加入 `docs/Review.md` — 卡在：避免擴大本次 docs 變更；需：使用者確認 — **待確認**

---

## 7. 不要重複做的事情

| 已排除的方向 | 失敗原因 |
|--------------|----------|
| 重跑一次完整 OpenCode review | 已完成且逐項驗證；重跑只會產生重複內容與額外成本 |
| 把標題亂碼當成應用程式 bug 追 | API／結果 JSON／SRT／前端都正常；是 curl → cp950 console 的解碼假象 |
| `hc run ... opencode "<長 prompt>"` 一次送出 | Windows batch proxy 失敗：`InvalidBatchScriptArg`（長參數） |
| 在 OpenCode TUI 加 `--model` | TUI 不認得；`--model` 只適用 `opencode run` |
| 用隱藏背景程序啟動前後端 | 使用者要求顯示在 pane；且會與 pane 佔用同埠 |
| 直接相信 review 的每個 finding | R2 的 `file://` 已證明是錯的；務必對照程式碼或實測 |

---

## 8. 建議下一步

1. **決定並執行交付物提交**（`docs/Review.md`、`.claude/skills/youtube2slides-code-review/SKILL.md`）— 目前是 untracked，先 `git add` 再 commit 或開 PR。
2. **先確認威脅模型**（localhost 或 LAN 暴露）— 這決定 R1／R2／R3 是否維持 P0，以及修正排程。
3. **開 `fix/review-high-risk`**（從 `main`）修 R1＋R2：`SlideViewer.js:311,317` 改純文字節點並補 jest XSS 測試；`schemas.py:31,79` 加 YouTube host 白名單並補 pytest。
4. **同分支或接續修 R3＋R9**：收斂 `/storage` 掛載範圍（排除 `videos/`、`results/`、`audio/`）與 CORS origin 白名單。
5. **排 R4／R5／R7 的測試與重構**：R4 需把 `SubtitleProcessor` 去狀態化；R5 需在 ffmpeg 失敗時保留 index 對齊；R7 在 full-cache 加影格存在檢查。
6. **文件同步**：修正完成後更新 `docs/TODO.md`、`README.md`、`CLAUDE.md` 的文件索引與已知限制。
