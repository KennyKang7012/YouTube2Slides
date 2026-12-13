# Handoff 交接文檔

> 專案：`YouTube2Slides` ｜ 產出時間：`2026-12-13 22:47` ｜ 分支：`docs/deepseek-backup-path` ｜ main HEAD：以 `git log --oneline -1` 為準（不寫死 hash）

---

## 1. 目前任務目標

**目標**：code review 12 項修正、E2E、Whisper glossary 功能與 `WjUafw0p528` 驗證已完成；剩下文件與可選測試。

**完成定義（DoD）**：
- [x] 12 項 review finding 已合併至 `main`
- [x] 修正後完整轉檔 E2E 通過（360p 短片；1080p＋Groq Whisper＋翻譯＋大綱）
- [x] Whisper glossary prompt 已合併並用新影片實測
- [x] Whisper glossary 後處理替換表已合併並實測
- [x] `WjUafw0p528` 的字幕與翻譯已人工修正
- [x] 後端 `uv run pytest -q` 全綠、前端 jest 全綠
- [x] 背景處理鎖改為 per-video（不同影片可並行），單元測試＋runtime 驗證
- [x] OpenCC 評估完成；Whisper 中文 L3 繁化（`s2tw`＋gate）已實作並實測

---

## 2. 已完成內容

- ✅ **12 項 review finding 全部修正並合併**：
  - R1／R2 → PR #23（`24edfe0`）
  - R3／R9 → PR #24（`2355566`）
  - R4／R6／R8 → PR #25（`64e25d1`）
  - R5／R7 → PR #26（`9d1b141`）
  - R10／R11／R12 → PR #27（`c84da15`）
- ✅ **測試**：後端 **221 passed**、前端 **21 passed**。
- ✅ **Review 文件**：PR #22 已合併（merge commit `d245d50`）；`docs/Review.md` 有修復狀態表，review skill 已改為回歸檢查。
- ✅ **文件索引**：`docs/Review.md` 已加入 README「文件」與 CLAUDE.md「文件索引」。
- ✅ **修正後 E2E（360p 短片）**：`jNQXAC9IVRw`、6 張影格、6/6 字幕對齊、同參數命中完整快取 — `storage/results/jNQXAC9IVRw_360.json`
- ✅ **修正後 E2E（1080p＋Groq Whisper）**：`IAv0Yi5aDGA`、364 張 1920×1080、Groq sidecar、翻譯 `complete`（`zh` → `zh-TW`，OpenAI）、大綱 1,747 字、364/364 對齊 — `storage/results/IAv0Yi5aDGA_1080.json`
- ✅ **Groq Whisper 校對**：以人工 zh-TW 字幕比對 364 段，全域相似度 **0.8913**；發現專有名詞（Hurder／Herder／Cloud Code／Herdacord）、同音錯字（總攬／玉三家／動態導／城市／懸角／城中于静）與 26 個簡體字（9 段）。
- ✅ **建議修正版**：`IAv0Yi5aDGA.zh.whisper.suggested.srt`，68 段變更，相似度提升到 **0.9395**；套用 glossary、10 個高信心錯字與 19 個繁簡字。
- ✅ **重譯與套用**：`IAv0Yi5aDGA.zh-TW.suggested.translated.srt`（364/364、`complete`、OpenAI）；已替換標準 `.whisper.srt`、`.translated.srt`、meta，並更新 `IAv0Yi5aDGA_1080.json` 的 364 幀；備份在 `storage/backups/*.bak-20261213-182824`。
- ✅ **Whisper glossary prompt**：PR #31（`9254a0e`）、註解 PR #32（`ae296e3`）；`WHISPER_GLOSSARY`、240 字元上限、prompt 回顯重試。
- ✅ **Whisper glossary 後處理替換表**：PR #34（`43670e9`）；`WHISPER_GLOSSARY_REPLACEMENTS`（`wrong=right`、長字優先、區分大小寫）套用全文與 segments；8 項測試；30 秒實測 6 次替換，`Cloud`／`Codes`／`Glockbot`／`AntiGraphity` 全修正。
- ✅ **本機 `.env`**：`WHISPER_GLOSSARY`（69 字元）＋ `WHISPER_GLOSSARY_REPLACEMENTS`（5 組：Hurder／Herder／Herdacord／Glockbot／Glock Bots）；後端已重啟。
- ✅ **Per-video 替換表**：`storage/glossary/{video_id}.json` 與全域表合併，同名 key 以 per-video 為準；`WjUafw0p528.json` 已建 4 組；5 項測試。
- ✅ **IAv0Yi5aDGA 15 段交叉檢查**：15 段無人工對照的內容已抽音檔並用第二次 Groq ASR 比對；11 段原文正確、#6／#11 為短音檔 ASR 誤導、#7 為真錯（`Cloud`→`Claude`）、#14 為命名變體（`herdr-swarm-kit`）。報告：`storage/audio/review/IAv0Yi5aDGA.no_ref_manifest.md`。
- ✅ **IAv0Yi5aDGA Cloud 修正**：`Cloud`／`Cloud.md` 共 9 處 → `Claude`／`CLAUDE.md`；來源、翻譯、結果 JSON（364 幀）已同步；備份 `storage/backups/*.bak-20261213-201627`。
- ✅ **並行競態 runtime 測試**：`jNQXAC9IVRw` 720p 同時送 `middle`／`start` 兩個完整處理請求；第二個 job 在第一個完成後 **0.0005s** 才開始，兩者 completed、各 6 幀；最終結果 6 幀、0 缺檔、frames 目錄 6 張（無殘留）。
- ✅ **ffmpeg 局部失敗 runtime 測試**：`jNQXAC9IVRw` 3 個 timestamps，其中 9999s 模擬 `ffmpeg.Error`；frames 2 張（index 1、3），字幕 A／C、翻譯 甲／丙 正確對齊；其他 timestamp 用真 ffmpeg。
- ✅ **Whisper manual revision 保護**：sidecar 記錄 `sha256`／`manual_revision`；provider 不同仍沿用人工修正；覆寫前備份到 `storage/backups/`；`IAv0Yi5aDGA`／`WjUafw0p528` 已標記。
- ✅ **`WjUafw0p528` 首次測試（69 字元 prompt）**：1080p、Groq、zh-TW、大綱；221 幀；`Codex`／`Antigravity` 正確，但比較句仍是 `Cloud, Codes, Glockbot, Antigravity`。
- ✅ **加入 `Claude`／`Grok Bot`（87 字元）重轉**：203 幀；`Glockbot` → `Glock Bots`；`Claude` 被誤植到結尾。判定 prompt 不穩定，`.env` 已還原為 69 字元。
- ✅ **`WjUafw0p528` 最終人工修正**：`Cloud` → `Claude`（3）、`Codes` → `Codex`、`Glock Bots` → `Grok Bot`（2）、`DUIT` → `Duet`、結尾 → `科技兔的頻道`；API 快取命中、203 幀；備份見 `storage/backups/*.bak-20261213-193340`／`195226`／`195428`。
- ✅ **GLM 完整 job（2026-12-13，`5xuQ1HxImuY`，partial cache）**：重用影片／Whisper `.tw.srt`／89 幀，重跑翻譯與大綱：總計 **1m37s**、翻譯 **80.6s**、89/89、`complete`、0 失敗；大綱 **1,885 字**、12.5s、三章完整。譯文 `s2t` 2 字皆誤判（`面`／`只`）；11 段半形逗號；台灣用語比 deepseek 一致（`影片` 27／`視頻` 0、`專案` 4／`項目` 1）。結果檔已更新為 GLM；deepseek 版本備份在 `storage/backups/5xuQ1HxImuY_360.json.bak-20261213-2246-deepseek`、`storage/backups/5xuQ1HxImuY.zh-TW.translated.srt.bak-20261213-2246-deepseek`、`storage/backups/5xuQ1HxImuY.zh-TW.translated.meta.json.bak-20261213-2246-deepseek`（要還原就複製回原路徑）。
- ✅ **Ollama 大綱 token 修正（`fix/ollama-outline-token-budget`）**：`ai_outline._generate_with_ollama` 的 `num_predict` 2000→8000。`glm-5.2:cloud` 的 thinking tokens 原本用盡 2000，大綱在 465 字截斷；修正後 service 實測 8.6s、1,421 字、三章完整。新增 1 項測試，後端 **235 passed**。詳見 `docs/TODO.md` #36。
- ✅ **GLM 大綱實測（2026-12-13）**：同一支影片 89 段、同一 prompt：修正前 6.5s／465 字截斷（`eval_count=2000`）；修正後 8.6s／1,421 字／三章完整（`eval_count=2101`，含 thinking）。診斷也確認 `num_predict=8000` 或 `think=false` 都能完整輸出。
- ✅ **GLM 翻譯對照（2026-12-13，`glm-5.2:cloud`）**：同一份 `5xuQ1HxImuY` 89 段來源，zh→zh-TW：**79.2s、89/89、0 失敗、全繁體**（s2t 2 字皆誤判）。與 `deepseek-v4.1-flash:cloud` 相比 27/89 段完全相同，差異主要是標點（GLM 13 段半形逗號 vs DS 3）與台灣用語（GLM `影片` 27／`視頻` 0、`專案` 4／`項目` 1；DS `影片` 12／`視頻` 15、`專案` 0／`項目` 5）。語意取捨：#24／#25／#27 較直譯，#28 GLM 正確（省時間）、DS 錯（花時間）。ASR 專有名詞錯誤仍在。
- ✅ **Ollama 完整影片 E2E（2026-12-13，`5xuQ1HxImuY`）**：488 秒、無 YouTube 字幕 → Groq Whisper 89 段（8.7s）；L3 繁化 83/89 段；Ollama `deepseek-v4.1-flash:cloud` 翻譯 89/89、`complete`、0 失敗（125s）；89 幀；大綱 833 字（11.6s）；總計 3m16s。譯文 OpenCC `s2t` 僅 2 字變動（`裡面`／`只是`，皆誤判），**0 個真正簡體殘留**。ASR 專有名詞仍有 `Gimini`／`ChapT`／`ChetPT`／`ClaudeCode`／`CloudOps` 等錯誤，`#74` 有重複幻覺，需 glossary／替換或人工修正。
- ✅ **Ollama smoke（2026-12-13）**：`deepseek-v4.1-flash:cloud` 翻譯 10 段 en→zh-TW：2 批、7.5s、10/10、0 失敗、`s2t` 可轉換字元 0；大綱（前 15 段）10.6s、1,374 字；`/api/ai-providers` 與 `/api/ollama/models` 正常。樣本小，未做完整影片 E2E。
- ✅ **OpenCC 評估**（PR #51）：7 份譯文實測 `s2t`／`s2twp` 誤改多於修正；L2 不採用，L3 可用 `s2tw`＋gate。報告 `docs/opencc_evaluation.md`。
- ✅ **Whisper 中文繁化（L3）**（PR #52，merge `8e16978`）：`zh` 轉錄後產生 `{video}.{lang}.tw.srt`，原始 `.whisper.srt` 保留；逐段 gate（傳統字比例 <10%）；翻譯 metadata 加 `source_variant: "tw"`。新增 9 項測試，後端 **234 passed**；真實 Groq 20 秒 7/7 段轉換、`WjU` 156/203 段、`IAv0` 2/364 段、二次轉換 0。詳見 `docs/TODO.md` #15。
- ✅ **背景處理鎖改為 per-video**（PR #47，merge `ddc912d`）：`processing_lock` → `get_video_processing_lock(video_id)`；同一影片（含不同畫質／URL 形式）仍序列化，不同影片可並行；metadata 在取鎖前抓取。新增 `tests/test_per_video_processing_lock.py` 4 項，後端 **225 passed**；runtime 實測（port 8010）見第 5 節。詳見 `docs/TODO.md` #35。

---

## 3. 關鍵文件和位置

| 路徑 | 作用 | 狀態 |
|------|------|------|
| `docs/Review.md` | 12 項 finding、獨立驗證、修復狀態表 | 已更新 |
| `.claude/skills/youtube2slides-code-review/SKILL.md` | repo 專屬 review checklist（含回歸檢查） | 已更新 |
| `HANDOFF.md` | 本文件 | 已改 |
| `docs/TODO.md` | #19–#31：12 項 review 修正＋Whisper glossary | 已同步 |
| `CHANGELOG.md` | R1–R12、Whisper glossary 與測試數 | 已同步 |
| `README.md`／`CLAUDE.md` | URL 白名單、CORS、storage、鎖與對齊規則 | 已同步 |
| `backend/app.py` | 快取、鎖、active job、CORS、storage 掛載 | 已合併 |
| `backend/services/subtitle.py` | 無狀態 `SubtitleProcessor` | 已合併 |
| `backend/services/frame_extractor.py` | 影格 index 對齊、`Fraction` fps | 已合併 |
| `storage/results/msYtbYxUxFY_1080.json` | 早期 1080p＋AI 翻譯／大綱 baseline | 參考 |
| `storage/results/jNQXAC9IVRw_360.json` | 修正後 360p E2E 產物 | 參考 |
| `storage/results/IAv0Yi5aDGA_1080.json` | 修正後 1080p＋Groq Whisper E2E 產物 | 參考 |
| `storage/subtitles/IAv0Yi5aDGA.zh.whisper.suggested.srt` | 校正版 Whisper 字幕 | 參考 |
| `storage/subtitles/IAv0Yi5aDGA.zh-TW.suggested.translated.srt` | 校正版重譯 | 已套用 |
| `storage/backups/*.bak-20261213-182824` | `IAv0Yi5aDGA` 替換前備份 | 回滾用 |
| `storage/results/WjUafw0p528_1080.json` | `WjUafw0p528` 1080p＋Groq＋翻譯＋大綱 | 已修正 |
| `storage/subtitles/WjUafw0p528.zh.whisper.srt` | `WjUafw0p528` Whisper 字幕（已校正） | 已修正 |
| `storage/subtitles/WjUafw0p528.zh-TW.translated.srt` | `WjUafw0p528` 翻譯（已校正） | 已修正 |
| `storage/backups/*.bak-20261213-193340` | `WjUafw0p528` 重轉前（221 幀） | 回滾用 |
| `storage/backups/*.bak-20261213-195226` | `WjUafw0p528` 術語修正前（203 幀） | 回滾用 |
| `storage/backups/*.bak-20261213-195428` | `WjUafw0p528` 結尾修正前 | 回滾用 |
| `backend/.env`（未版控） | 本機 glossary prompt＋替換表設定 | 本機 |
| `storage/glossary/WjUafw0p528.json` | `WjUafw0p528` per-video 替換（4 組） | 本機 |
| `storage/audio/review/IAv0Yi5aDGA.no_ref_manifest.md` | 15 段交叉檢查報告 | 新 |
| `storage/audio/review/IAv0Yi5aDGA_noref_*.mp3` | 15 段抽聽音檔 | 參考 |
| `storage/backups/*.bak-20261213-201627` | `IAv0Yi5aDGA` Cloud 修正前備份 | 回滾用 |

---

## 4. 重要規則和限制

- **專案流程**：依 `CLAUDE.md`——從 `main` 切分支、先寫失敗測試、改完跑 `cd backend && uv run pytest -q`、同步文件。
- **環境**：後端 `uv run`（Python 3.11.12）、ffmpeg 8.1.1、Node 24；所有 Python 指令加 `uv run`。
- **分支現況**：本文件在 `docs/handoff-l3-merged` 撰寫；`main` 最新 HEAD 以 `git log --oneline -1` 為準，不寫死 hash（每次 docs PR 合併都會產生新 hash，寫死只會永遠落後一格）。`main` 已包含 R1–R12、Whisper glossary prompt／替換表／per-video／manual revision、per-video 處理鎖、Whisper 中文 L3 繁化與文件。
- **Per-video 處理鎖**：`process_video_task` 以 `get_video_processing_lock(video_id)` 序列化同一影片的 job（含不同畫質／URL 形式），不同影片可並行。metadata（yt-dlp）在取鎖前抓取，因此同影片的並行請求會各自抓一次 metadata（唯讀）。鎖物件不回收，跨程序無保護（多 worker 仍會互撞）。粒度用 per-video 而非 per-video+quality：`storage/videos/`、`storage/subtitles/`、`storage/audio/` 都只以 video_id 區分。
- **刪除保護**：處理中的影片 DELETE 回 409；檢查與刪除之間仍有極小時序窗口。
- **靜態檔案**：只公開 `frames/`、`subtitles/`；`videos/`、`results/`、`audio/` 不可直接 GET。
- **CORS**：只允許 `ALLOWED_ORIGINS`（預設 localhost:3000、127.0.0.1:3000）；其他 port 要設定環境變數。
- **Manual revision**：sidecar 有 `sha256`／`manual_revision`；provider 不同仍沿用人工修正；覆寫前備份到 `storage/backups/`；強制重轉需刪除 `.whisper.srt` 與 `.whisper.json`。
- **Ollama 大綱 token 預算**：`num_predict=8000`；thinking 模型（`glm-5.2:cloud`）的 reasoning tokens 也計入上限，2000 會截斷。`num_predict` 是上限不是目標，正常模型不會因此多花 token。
- **Whisper L3 繁化**：只對 `zh`；`s2tw`＋逐段 gate（`t2s` 傳統字比例 <10%）；`.tw.srt` 是衍生檔，每次沿用由 `.whisper.srt` 重新產生，人工修改 `.tw.srt` 會被覆蓋；既有結果不會自動重生，需重新轉錄。翻譯 metadata 的 `source_variant: "tw"` 會讓舊翻譯重翻一次。
- **執行中的服務**：Herdr pane `t21` 後端（8000）、`t22` 前端（3000）。切換 git 分支會觸發 uvicorn reload，工作區的程式碼會跟著變。

---

## 5. 已確認結論

以下已驗證或已拍板，**不需要重新論證**：

- **12 項 finding 全部完成程式碼對照並修正**；對照表見 `docs/Review.md` 的「修復狀態」。
- **R2 的 `file://` 不適用**：yt-dlp 預設拒絕；但 `http(s)` 內網 SSRF 已實測成立（`http://127.0.0.1:8000/health` 被 generic extractor 抓取）。
- **標題亂碼不是專案 bug**：API、result JSON、SRT、前端都正常；先前是 curl → cp950 console 的解碼假象。
- **測試**：後端 **221 passed**、前端 21 passed。
- **E2E 快取行為**：第二次請求重用影片／字幕／截圖，只重跑翻譯與大綱；`translation.status=complete`、`cache.mode=partial`。
- **Groq Whisper 已實測**：`IAv0Yi5aDGA.zh.whisper.json` 為 `{provider: "groq", language: "zh", raw_language: "Chinese"}`；結果 `subtitles` key 為 `zh`。
- **R5 真實資料對齊**：`IAv0Yi5aDGA` 的 364 張影格與 Whisper SRT 段落 **364/364 一致**；`jNQXAC9IVRw` 6/6。
- **E2E 靜態與前端**：`/storage/results/*.json` 與 `/storage/videos/*` 回 404，影格回 200；前端顯示 364 張、主圖 `naturalWidth=1920`、翻譯與大綱正常。
- **Review skill 可被發現**：已出現在可用 skill 清單。
- **Whisper 校對結果**：`IAv0Yi5aDGA` 364 段對人工字幕全域相似度 **0.8913**；主要問題是專有名詞、同音字與 26 個簡體字（9 段）。校正版提升到 **0.9395**。
- **標準檔已替換**：`IAv0Yi5aDGA` 的 `.whisper.srt`／`.translated.srt`／meta 與結果 JSON 已同步；API 快取命中回傳新內容，前端第 4 張顯示 `Herdr`。備份可回滾。
- **這是單支影片的人工資料修正**，不是 app 的自動功能；其他影片仍用原始 Whisper 輸出。
- **Whisper glossary 實測**：prompt 確實送出（log 69／87 字元），但效果不穩定。30 秒 A/B：無 prompt 為 `Cloud, Codex, Glockbot, AntiGraphity`；帶 prompt 為 `Claude, Codes, Glockbot, Antigravity`。87 字元版把結尾「科技兔」聽成 `Claude`，因此 `.env` 已移除 `Claude`／`Grok Bot`。
- **Whisper 後處理替換已實測**：30 秒片段、5 組替換、6 次命中；`Cloud`／`Codes`／`Glockbot`／`AntiGraphity` 全部歸零。長字優先、區分大小寫；generic `Cloud`／`Codes` 未放入全域 `.env`。
- **Per-video 替換已實測**：`WjUafw0p528.json`（4 組）與全域（5 組）合併 9 組；30 秒片段 6 hits，壞詞歸零；同名 key 以 per-video 為準。
- **IAv0Yi5aDGA 15 段交叉檢查**：11 段正確、#6／#11 為短音檔 ASR 誤導、#7 真錯已修、#14 命名變體。第二次 ASR 不等於真人聽音檔。
- **IAv0Yi5aDGA Cloud 修正**：`Cloud` 0、`Claude` 15、`CLAUDE.md` 2；API 同參數回「已載入完整快取結果」。
- **並行序列化已實測**：兩個 720p job 的時間戳顯示第二個在第一個完成後 0.0005s 才開始；最終 frames 與 signature 一致，沒有混合或殘留。
- **R5 ffmpeg 局部失敗已實測**：單一 timestamp 失敗時 frames 少一張，但 `frame["index"]` 對齊，字幕與翻譯不位移；測試以模擬 `ffmpeg.Error` 觸發，不是損壞影片。
- **`WjUafw0p528` 最終結果**：203 幀；`Cloud`／`Codes`／`Glock`／`DUIT` 皆為 0；`Claude` 3、`Codex` 3、`Grok Bot` 2、`Duet` 1、`科技兔` 1；API 同參數回「已載入完整快取結果」。
- **GLM 完整 job 已通過**：`glm-5.2:cloud` 在既有 `5xuQ1HxImuY` 結果上 partial reprocess：1m37s、翻譯 89/89、`complete`、0 失敗、0 真正簡體；大綱 1,885 字完整。與 deepseek 32/89 段相同，差異主要是標點（11 段半形逗號）與台灣用語。這是 cache partial，不是重新 Whisper／截圖。
- **Ollama 思考模型大綱截斷已修正**：`glm-5.2:cloud` 修正前 465 字截斷（thinking 用盡 2000）；`num_predict=8000` 後 1,421 字完整。`think=false` 也可行（4.9s），但目前保留思考、只提高上限，避免改變各模型行為。
- **GLM 翻譯可用，但風格不同**：`glm-5.2:cloud` 79.2s 完成 89 段、0 失敗、全繁體；台灣用語比 deepseek 更一致（`視頻` 全改 `影片`、`項目` 多改 `專案`），但半形逗號較多（13 段）、部分句子較直譯。兩者都可用；要標點一致需後處理或選 deepseek。GLM 大綱已測（修正 token 上限後完整），完整 job 未測。
- **Ollama 完整影片 E2E 已通過**：`5xuQ1HxImuY` 360p、89 段／89 幀、`translation.status=complete`、0 失敗、總計 3m16s；輸出全繁體（s2t 2 字皆誤判）。**問題在 ASR 專有名詞與一段幻覺，不在 Ollama 翻譯**：`Gimini`／`ChapT`／`ChetPT`／`ClaudeCode`／`CloudOps`、`#74` 重複「風格有一個風格…」。要改善需 glossary／per-video 替換或人工修，不是換 provider。
- **Ollama 服務層 smoke 已通過**：`deepseek-v4.1-flash:cloud` 翻譯 10 段英文字幕 7.5s、10/10、0 失敗，輸出全繁體（OpenCC `s2t` 0 變動）；大綱 10.6s、1,374 字、1,863 tokens。只測服務層與前 15 段大綱，不是完整影片 E2E；樣本小，不能保證長篇無簡體殘留。
- **L3 繁化已實測**：20 秒 Groq 片段 7/7 段簡體→繁體；`WjU` 203 段改 156 段；`IAv0`（人工繁體化）364 段只改 2 段（`够→夠`、`贴→貼`），已繁體段未被誤改；二次轉換 0 段。gate 會跳過混合段，OpenCC 切詞錯誤仍可能殘留，需抽查。
- **Per-video 鎖已 runtime 驗證**（port 8010，另起 uvicorn，不動 Herdr 的 8000）：`WjUafw0p528` 與 `IAv0Yi5aDGA` 同時送出 → 兩個 job 的 `prepare` 相隔 1.5 ms、metadata 時段重疊（14.146–18.846 與 14.147–19.729），都 completed、命中完整快取（203／364 幀）。舊全域鎖下第二個 job 的 `prepare` 會在第一個 complete 之後。同影片兩個 1080p 請求：metadata 並行、processing 依鎖序列化，皆 completed、203 幀；因快取命中只需毫秒，runtime 無法直接觀察互斥區間，同影片互斥由單元測試（sleep＋重疊計數）證明。

---

## 6. 待確認事項

- [ ] **`HANDOFF.md` 是否進版控** — 卡在：目前已進 repo；若不想保留，需加入 `.gitignore`；需：使用者決定 — **待確認**
- [ ] **IAv0 15 段仍待真人聽音檔** — 卡在：已完成第二次 ASR＋人工字幕交叉檢查，但沒有真人逐段聽；#14 命名變體也待確認；需：使用者抽聽 `storage/audio/review/*.mp3` — **待確認**
- [ ] **Per-video 檔案需人工維護** — 卡在：沒有 UI／API，需手動建立 `storage/glossary/{video_id}.json`；需：決定是否加 UI 或維持檔案式 — **待確認**
- [ ] **其他 AI provider 未實測** — 卡在：Claude／Gemini／Ollama 的翻譯／大綱路徑沒有 E2E；需：可用金鑰與排定測試 — **待確認**
- [ ] **L2 翻譯繁化（TODO #14）** — 卡在：已評估不建議直接套 `s2t`／`s2twp`；2026-12-13 Ollama smoke 的 10 段譯文全繁體，但樣本小。若要做，需決定是否在 provider 層偵測簡體＋重試 — **待確認**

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
| 把 generic `Claude` 放進 glossary | 會把「科技兔」聽成 `Claude`；已從 `.env` 移除 |
| 把 `Cloud=Claude`／`Codes=Codex` 放進全域替換 | 會在一般語境（cloud computing、codes）誤改；只建議 per-video |
| 把 per-video 詞放進全域替換 | 會影響其他影片；只放在 `storage/glossary/{video_id}.json` |
| 把 per-video 鎖改回全域 `processing_lock` | 不同影片又會互相排隊；R6 只需要同一 video_id 互斥 |
| 用 per-`video_id:quality` 鎖 | 同影片不同畫質仍共用 `videos/`、`subtitles/`、`audio/` 路徑，會互撞 |

---

## 8. 建議下一步

1. **決定 `HANDOFF.md` 是否進版控**（若不想保留，加入 `.gitignore`）— Review 文件索引已補。
2. **真人抽聽 15 段 mp3**（`storage/audio/review/IAv0Yi5aDGA_noref_*.mp3`）— 已完成第二次 ASR 交叉檢查；#14 命名變體待確認。
3. **Per-video 替換表**：已實作 `storage/glossary/{video_id}.json`（與全域合併、per-video 優先）；下一步是決定是否加 UI／API 欄位。
4. **可選：用真實損壞影片重現 ffmpeg 失敗** — 目前以模擬 `ffmpeg.Error` 驗證；真實損壞影片尚未測試。
5. **可選：跨程序鎖** — 目前 per-video 鎖只在單一 uvicorn 程序內有效；若改多 worker 部署，需要用檔案鎖或外部鎖。
