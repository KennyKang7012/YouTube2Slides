# YouTube2Slides 程式碼審查報告

## Header

- **Scope**: `backend/app.py`, `backend/services/*.py`, `backend/models/*.py`, `frontend/src/**/*.js`；測試僅用於評估覆蓋缺口。
- **Branch / Commit**: `main` @ `72c04c8`（Merge PR #21 fix/provider-placeholder-detection）
- **Date**: 2026-12-13
- **Method**: 靜態人工閱讀（Read-only）；未執行任何測試或 runtime 驗證。所有發現皆為靜態推導，標記 `needs verification` 者尚未以最小重現實跑。
- **Tools**: 檔案閱讀（read/grep），未修改任何應用程式碼。

---

## Summary table

| ID | Severity | Location | 一句話問題 |
|----|----------|----------|-----------|
| R1 | P0 | `frontend/src/components/SlideViewer.js:311,317` | 字幕以 `dangerouslySetInnerHTML` 渲染，儲存型 XSS |
| R2 | P0 | `backend/models/schemas.py:31,79` + `services/youtube.py:15` | URL 未驗證即餵給 yt-dlp，SSRF（內網／雲 metadata；`file://` 預設停用，已實測） |
| R3 | P1 | `backend/app.py:65` | `/storage` 靜態掛載暴露完整影片檔與結果 JSON，無認證 |
| R4 | P1 | `backend/services/subtitle.py:27,88,105-156` + `app.py:1084-1098` | 共享單例 `subtitle_processor.segments` 狀態，並行 job 互相污染 |
| R5 | P1 | `backend/services/frame_extractor.py:170-173,212-217` + `app.py:1204-1209` | ffmpeg 局部失敗時，字幕文字與畫面錯位 |
| R6 | P1 | `backend/app.py:77` + `frame_extractor.py:131-137` | 同影片並行請求無鎖，互相覆寫影格與結果檔 |
| R7 | P2 | `backend/app.py:349-360` | 完整快取命中不檢查影格檔是否仍存在，回傳破圖結果 |
| R8 | P2 | `backend/app.py:1502-1546` | 刪除端點不檢查進行中的 job，刪除與處理互相干擾 |
| R9 | P2 | `backend/app.py:56-62` | CORS `allow_origins=["*"]` 同時 `allow_credentials=True`，無效組合且過度開放 |
| R10 | P2 | `backend/services/frame_extractor.py:264` | 對 ffprobe 回傳字串 `eval()` |
| R11 | P3 | `backend/app.py:468-561` | partial reprocess 走快取翻譯路徑時 `translation` metadata 遺失 |
| R12 | P3 | `backend/app.py:101-107` | `TRANSLATION_SIGNATURE_KEYS` 為死碼 |

---

## Detailed findings（依嚴重度排序）

### R1 — P0 — 儲存型 XSS：字幕以 `dangerouslySetInnerHTML` 渲染

- **file:line**: `frontend/src/components/SlideViewer.js:311`、`317`
- **失敗情境**: 使用者處理一支影片，其「原文字幕」或「AI 翻譯結果」包含 HTML／事件屬性，例如手動上傳的字幕文字為 `<img src=x onerror=alert(document.cookie)>`。React 的 `dangerouslySetInnerHTML` 會把這段字串當成 raw HTML 插入 DOM，`onerror` 在檢視器同源下執行。字幕來源三條路徑（YouTube 手動字幕、Whisper 轉錄、AI 翻譯輸出）都是不可信輸入。
- **Impact**: 任意 JS 在瀏覽器同源執行——竊取 localStorage 中的 API key（`videoConverterSettings` 會存 `apiKey`／`whisperApiKey`）、竄改歷史、偽造操作。屬於高風險資料外洩／帳號接管。
- **Suggested fix**: 移除 `dangerouslySetInnerHTML`，改用 React 的文字節點 `{frame.subtitle}`／`{frame.subtitle_translated}`（React 自動跳脫）。若需保留換行，用 CSS `white-space: pre-wrap` 或 `text.split('\n').map(...)` 產生 `<br/>`，但一律走文字節點。
- **Verification steps**: 建立一支字幕含 `<img src=x onerror=window.__xss=1>` 的測試影片，處理後檢視投影片，確認 `window.__xss` 未被設定且畫面顯示為純文字；補一個 jest 測試斷言渲染後 DOM 不含 `onerror`。
- **needs verification**: 是（未實跑瀏覽器；屬靜態推導，但 `dangerouslySetInnerHTML` 對不可信輸入是確定性風險）。

### R2 — P0 — SSRF：URL 未驗證即餵給 yt-dlp

- **file:line**: `backend/models/schemas.py:31`（`VideoInfoRequest.url: str`）、`79`（`ProcessVideoRequest.url: str`）、`backend/services/youtube.py:15-27,46-57`
- **失敗情境**: `POST /api/video/info` 或 `/api/video/process` 傳入 `"url": "http://169.254.169.254/latest/meta-data/iam/security-credentials/"` 或 `"http://127.0.0.1:8000/health"`。`url` 型別是 `str`（`HttpUrl` 已 import 卻未使用），`yt_dlp.extract_info(url)` 會用 generic extractor 抓取任意 http(s) host。無任何 YouTube 網域白名單。
- **已實測（2026-12-13）**:
  - `file:///C:/Windows/win.ini` → yt-dlp 預設拒絕：`file:// URLs are disabled by default in yt-dlp for security reasons`。**`file://` 不適用。**
  - `http://127.0.0.1:8000/health` → generic extractor 成功抓取，回傳 title `health`。**任意 http(s) 內網 URL 的 SSRF 成立。**
- **Impact**: 攻擊者可藉後端探測內網服務、觸發內部請求、掃描內部網路；回應只取 yt-dlp 解析出的 metadata（不是任意 response body），但對自架部署仍是內部網路橫向移動入口。若後端綁定 `0.0.0.0`（`app.py` 的 `__main__` 預設），同網段即可利用。
- **Suggested fix**: 在進入任何 yt-dlp 呼叫前，以正則或 `urllib.parse` 驗證 scheme 為 `http(s)` 且 host 為 `youtube.com`／`youtu.be`（或明確的允許清單）；改用 Pydantic `HttpUrl` 並在 service 層做 host 白名單。拒絕其餘一律 400。
- **Verification steps**: `POST /api/video/info` body `{"url":"file:///etc/passwd"}`，預期 400 而非 yt-dlp 錯誤；補單元測試覆蓋白名單外 host。
- **needs verification**: 否（http SSRF 與 `file://` 被拒皆已實測，見上）。

### R3 — P1 — `/storage` 靜態掛載暴露完整影片與結果

- **file:line**: `backend/app.py:65`（`app.mount("/storage", StaticFiles(directory="../storage"))`）
- **失敗情境**: 任何未認證客戶端可 `GET /storage/videos/{id}.mp4` 直接下載完整下載的影片原始檔，也可讀 `/storage/results/{id}_{q}.json` 取得所有處理結果與 metadata。配合 R9 的 wildcard CORS，任何網站都能跨域讀取。
- **Impact**: 版權內容與使用者處理紀錄無保護對外暴露；無驗證的資料外洩。
- **Suggested fix**: 不要把整個 `storage` 掛成靜態目錄。改為受控端點只服務 `frames/` 與 `subtitles/`（並對 `video_id` 做白名單校驗），或至少把 `videos/`、`results/`、`audio/` 從掛載範圍排除；若需公開影格，用中介軟體／路徑白名單限制。
- **Verification steps**: 部署後 `GET /storage/videos/<id>.mp4` 預期 404 或 403；`GET /storage/results/*.json` 預期 404。
- **needs verification**: 否（`StaticFiles(directory=...)` 服務整個目錄樹是確定行為）。

### R4 — P1 — 共享單例 `SubtitleProcessor.segments` 造成並行污染

- **file:line**: `backend/services/subtitle.py:27`（`self.segments`）、`88`（`parse_srt` 寫入）、`105-156`（`get_keyframe_timestamps`／`get_subtitle_at_time` 讀取）；`backend/app.py:1084-1098`（依賴 `self.segments`）
- **失敗情境**: `subtitle_processor` 是 module-level 單例（`app.py:69`）。`process_video_task` 在 threadpool 中並行執行：job A 的 `parse_srt(pathA)` 設 `self.segments=A`，隨後 job B 的 `parse_srt(pathB)` 覆寫 `self.segments=B`，job A 再呼叫 `get_keyframe_timestamps()`／`get_subtitle_at_time()` 時讀到的卻是 B 的片段。兩支影片同時處理（前端可連續送出）會產生錯位的截圖時間點與字幕文字，且無例外、結果照樣寫入快取。
- **Impact**: 靜默的錯誤結果（錯位影格／字幕）被固化進結果 JSON 並可能命中後續快取；難重現、難排查。
- **Suggested fix**: 讓 `SubtitleProcessor` 無狀態——`parse_srt` 改回傳純函式結果，`get_keyframe_timestamps(segments, ...)`、`get_subtitle_at_time(segments, ...)` 明確接收 `segments` 參數，移除 `self.segments`。或為每 job 建立獨立 `SubtitleProcessor` 實例。
- **Verification steps**: 同時對兩支影片呼叫 `/api/video/process`，比對產出的 `keyframe_timestamps` 與各自字幕是否一致；補一個測試直接交錯呼叫 `parse_srt`／`get_keyframe_timestamps` 驗證互不影響。
- **needs verification**: 是（未實跑並行；但共享可變狀態 + threadpool 是確定性競態條件）。

### R5 — P1 — ffmpeg 局部失敗造成字幕／畫面錯位

- **file:line**: `backend/services/frame_extractor.py:170-173`（`except ffmpeg.Error: continue`）、`212-217`（以壓縮後的 index 對應 `subtitles`）；`backend/app.py:1204-1209`（翻譯字幕同樣以壓縮 index 對應）
- **失敗情境**: `extract_frames_batch` 在任一 timestamp 的 ffmpeg 擷取失敗時 `continue`，回傳的 `frames` 數量 < `timestamps` 數量且 index 不再對齊原始時間點。`extract_frames_with_subtitles` 用 `subtitles[i]` 對應 `frames[i]`，於是第 `i` 張畫面對應的字幕其實是第 `j>i` 個時間點的文字。翻譯階段 `app.py` 又用同一壓縮 index 對應 `translated_subtitle_texts`。畫面、原文、譯文三者與真實時間點集體錯位。
- **Impact**: 使用者看到錯誤投影片內容（圖文不符），且無任何錯誤提示；結果照樣儲存與命中快取。
- **Suggested fix**: 失敗時保留佔位（例如 `frames.append(None)` 或帶 `index=i` 的失敗記錄），確保 `frames` 與 `timestamps` 逐一對應；或在後續以 frame 自帶的 `timestamp`／`index` 做對應而非清單位置。至少失敗時應回報（log 已在，但未反映到產出長度）。
- **Verification steps**: 以一支含壞時間點（如 seek 超出片長）的影片實跑，確認 frames 數量與時間點一致、字幕不位移；補測試：mock ffmpeg 拋錯，斷言回傳長度與字幕對齊。
- **needs verification**: 是（ffmpeg 失敗路徑未實跑，但 `continue` 造成的 index 壓縮是確定性邏輯）。

### R6 — P1 — 同影片並行請求無鎖，互相覆寫

- **file:line**: `backend/app.py:77`（`jobs` 為記憶體 dict、無排程鎖）；`backend/services/frame_extractor.py:131-137`（`output_dir.exists()` 即清空該畫質目錄）；`backend/app.py:657-681`（`save_result_to_file` 寫同一檔名）
- **失敗情境**: 對同一影片（同 `video_id`＋同 `quality`）在短時間內送出兩次請求（例如前端連點、或換參數重跑）。兩個背景 task 併行寫入 `storage/frames/{video_id}/{quality}/`：後到者的「清空舊影格」會刪掉先到者已產生的影格；`save_result_to_file` 也寫同一個 `{video_id}_{quality}.json`。任一 job 中途失敗都可能留下半套影格或半套結果。
- **Impact**: 影格／結果互相覆寫導致資料遺失或不可用的結果檔；R4 的共享狀態使危害加劇。
- **Suggested fix**: 以 `video_id`（+`quality`）為 key 加程序內鎖或去重：同 key 已有進行中 job 時，直接回傳現有 `job_id` 或排隊等待，避免並行寫同一輸出。
- **Verification steps**: 對同一 URL 快速連送兩次 `/api/video/process`，比對兩個 job 完成後 `storage/frames/{id}/{q}/` 檔案數與 `results/{id}_{q}.json` 是否一致；確認未互相刪檔。
- **needs verification**: 是（未實跑；但無鎖 + 清空目錄是確定性競態）。

### R7 — P2 — 完整快取命中不檢查影格檔是否存在

- **file:line**: `backend/app.py:349-360`（`should_serve_full_cache`）對比 `468-482`（partial reprocess 有檢查 `Path(frame.path).exists()`）
- **失敗情境**: 結果 JSON 存在、簽名完全相符，但對應的影格檔已被外部刪除（例如手動清掉 `storage/frames`、或部分刪除）。`should_serve_full_cache` 只看簽名與 partial/legacy 狀態，不回驗影格檔，直接回傳 `cached_result`。前端 `SlideViewer` 渲染出一整排破圖。
- **Impact**: 使用者看到滿屏破圖的「完整快取命中」，且無法自動觸發重跑。
- **Suggested fix**: 在 full-cache 分支也驗證 `frames` 所有 `path` 存在（複用 partial 分支的檢查），不通過則落入 reprocess／full processing。
- **Verification steps**: 刪除某結果的部分影格後重新請求同參數，預期不直接回快取而重跑；補測試模擬 frames 缺失。
- **needs verification**: 否（邏輯確定：full-cache 分支無檔案存在性檢查）。

### R8 — P2 — 刪除端點不檢查進行中的 job

- **file:line**: `backend/app.py:1502-1546`（`delete_video`）
- **失敗情境**: job 處理中，使用者（或前端 `clearAllHistory`／`handleClearCache`）呼叫 `DELETE /api/video/{id}`。刪除端點清掉 frames／subtitles／results 的同時，背景 task 仍在寫入，可能留下孤立檔案、或 task 因檔案消失而失敗；刪除後 task 又可能把結果寫回，讓「已刪除」的內容復活。
- **Impact**: 不一致的儲存狀態、復活的結果檔；使用者以為刪乾淨了，實際上仍有殘留。
- **Suggested fix**: 刪除前檢查 `jobs` 中是否有該 `video_id` 的進行中 job，若有則拒絕（409）或先取消／等待；刪除後不讓背景 task 再寫回。
- **Verification steps**: 處理中呼叫 DELETE，觀察 job 是否被拒絕或安全收尾；處理完確認無殘留檔。
- **needs verification**: 是（未實跑刪除與處理並行的時序）。

### R9 — P2 — CORS 全開放 + allow_credentials 衝突

- **file:line**: `backend/app.py:56-62`
- **失敗情境**: `allow_origins=["*"]` 與 `allow_credentials=True` 並存。依 CORS 規範，帶 credentials 的請求不能配 wildcard origin；瀏覽器會拒絕這類跨域憑證請求。同時 `*` 讓任意網站都能呼叫 API（配合 R3 讀取 storage）。
- **Impact**: 憑證型跨域行為不可預期；API 過度暴露。
- **Suggested fix**: 若要 credentials，改為明確的 origin 白名單；否則移除 `allow_credentials=True` 並明確列出允許 origin。
- **Verification steps**: 從不同 origin 發起帶 credentials 的請求，確認瀏覽器 console 無 CORS 錯誤且符合預期政策。
- **needs verification**: 否（規範層面的確定問題）。

### R10 — P2 — `eval()` 於 ffprobe 回傳值

- **file:line**: `backend/services/frame_extractor.py:264`（`fps = eval(video_info['r_frame_rate'])`）
- **失敗情境**: `r_frame_rate` 來自 ffprobe 解析本地影片檔。以 `eval` 求值字串（如 `"30000/1001"`），若惡意／異常影片檔使該欄位包含可執行片段，理論上有程式碼執行風險。
- **Impact**: 潛在程式碼執行；即使實務風險低，仍是可避免的危險寫法。此方法（`get_video_info`）目前未在主流程呼叫，影響有限。
- **Suggested fix**: 自行解析 `num/den`（`Fraction` 或 `split('/')` 後相除），或至少用 `ast.literal_eval`。
- **Verification steps**: 以含異常 `r_frame_rate` 的影片呼叫 `get_video_info`，確認不執行任意程式碼。
- **needs verification**: 部分（實際可利用性未驗證）。

### R11 — P3 — partial reprocess 走快取翻譯時 `translation` metadata 遺失

- **file:line**: `backend/app.py:516-561`（`cached_translation is not None` 分支不設定 `translation_info`）
- **失敗情境**: 使用者只改 AI provider／model／大綱參數（base signature 相同），觸發 partial reprocess。翻譯走 `load_cached_translation` 命中時，`translation_info` 維持 `None`，最終 `cached_result["translation"] = None`。前端因此不顯示翻譯來源／狀態；結果 metadata 不一致（有 `translated_subtitle` 卻無 `translation`）。
- **Impact**: UI 少顯示翻譯資訊、結果 JSON 語意不一致；無資料遺失。
- **Suggested fix**: 快取命中時也補上 `translation_info = {"provider": <meta provider>, "status": "complete"}`（可從 meta 檔讀取）。
- **Verification steps**: 換 AI model 後 partial reprocess，確認回傳 `translation.provider` 與 `status` 存在。
- **needs verification**: 否（邏輯確定）。

### R12 — P3 — 死碼 `TRANSLATION_SIGNATURE_KEYS`

- **file:line**: `backend/app.py:101-107`
- **失敗情境**: 無功能影響。`TRANSLATION_SIGNATURE_KEYS` 定義後從未被使用（`full_signature_matches` 用 `current.keys()`，翻譯簽名由 `translation_signature` 自行建構）。
- **Impact**: 混淆讀者對快取鍵的認知，易在維護時誤用。
- **Suggested fix**: 刪除或註明保留原因。
- **Verification steps**: `grep` 確認僅定義處出現。
- **needs verification**: 否。

---

## 獨立驗證（Claude Code，2026-12-13）

由另一個 session 對 OpenCode 的 12 項 finding 逐項對照目前程式碼；只驗證靜態事實，未修改應用程式碼。

| ID | 驗證結果 | 備註 |
|---|---|---|
| R1 | 確認 | `SlideViewer.js:311,317` 確實使用 `dangerouslySetInnerHTML`；YouTube 字幕、Whisper、AI 翻譯皆為不可信輸入。 |
| R2 | 確認，修正 `file://` 說法 | `url` 為 `str`、無白名單；實測 `http://127.0.0.1:8000/health` 被 generic extractor 抓取（回傳 title `health`）；`file://` 預設被 yt-dlp 拒絕。 |
| R3 | 確認 | `app.py:65` 掛載整個 `../storage`；`videos/`、`results/`、`audio/` 皆可直接 GET。 |
| R4 | 確認 | `SubtitleProcessor.segments` 為共享可變狀態；`app.py:1084-1098` 依賴它；`process_video_task` 是 sync function，由 Starlette threadpool 執行，可並行。 |
| R5 | 確認（邏輯） | `frame_extractor.py:170-173` 失敗時 `continue`；`extract_frames_with_subtitles` 用清單位置配字幕，造成位移。 |
| R6 | 確認（邏輯） | `app.py:77` 無 per-video 鎖；同畫質輸出目錄會被清空、結果檔同名覆寫。 |
| R7 | 確認 | `should_serve_full_cache` 未檢查 frame 檔存在；partial 分支有檢查（`app.py:482`）。 |
| R8 | 確認（邏輯） | `delete_video` 未檢查 `jobs` 中是否有同 `video_id` 的進行中 task。 |
| R9 | 確認 | `allow_origins=["*"]` 與 `allow_credentials=True` 並存；Starlette 會回顯 origin，屬過度開放。 |
| R10 | 確認（影響低） | `frame_extractor.py:264` 使用 `eval`；但 `FrameExtractor.get_video_info()` 目前無呼叫端，屬潛在風險。 |
| R11 | 確認 | `app.py:530-537` 快取翻譯命中時未設定 `translation_info`，最後寫入 `translation: null`。 |
| R12 | 確認 | `TRANSLATION_SIGNATURE_KEYS` 僅出現在定義處（`app.py:101`），無其他引用。 |

**Severity 校準**：R1／R2／R3 的 P0/P1 取決於部署方式。`app.py` 的 `__main__` 綁 `0.0.0.0:8000`；若在不可信網路暴露，P0 成立。僅 localhost 單人使用時實務風險較低，但仍應修。

**未以 runtime 重現**：R4／R6／R8 的並行時序（雙請求、邊處理邊刪除）與 R5 的 ffmpeg 失敗路徑，這次只做程式碼對照，沒有實際觸發。

## 修復狀態（2026-12-13 更新）

12 項 finding 已全部修正並合併至 `main`。

| ID | 狀態 | PR | PR head commit |
|---|---|---|---|
| R1、R2 | ✅ 已合併 | #23 | `24edfe0` |
| R3、R9 | ✅ 已合併 | #24 | `2355566` |
| R4、R6、R8 | ✅ 已合併 | #25 | `64e25d1` |
| R5、R7 | ✅ 已合併 | #26 | `9d1b141` |
| R10、R11、R12 | ✅ 已合併 | #27 | `c84da15` |

- 後端測試：R1–R12 修正當時 194 passed；目前 **225 passed**（含後續 Whisper glossary prompt／替換表、manual revision、per-video 鎖）。前端 **21 passed**。
- 表中是 PR head commit；merge commit 見各 PR。
- **R6 後續（2026-12-13）**：全域 `processing_lock` 已改為 per-video 鎖，不同影片可並行、同影片仍序列化；理由與驗證見 `docs/TODO.md` #35。R6 的同影片互斥仍成立，但保護單位從「所有 job」縮小到「同一 video_id」。
- 未以 runtime 重現的項目（R4／R8 的完整時序、R5 的 ffmpeg 失敗）仍以「Not verified」章節為準；R6 已補 runtime 測試（見 #35）。

## Not verified / out of scope

- **未執行測試**：本審查為 Read-only 靜態分析，未跑 `cd backend && uv run pytest -q` 或前端 jest；無法確認現有測試全綠。所有「並行／刪除時序／SSRF／XSS」類發現皆為靜態推導，除標明外未以最小重現實跑。
- **影像層（yt-dlp 下載、ffmpeg 截圖、Whisper、瀏覽器互動）**：未實際操作，其行為依賴外部服務與本機 ffmpeg，未驗證。
- **`node_modules`、`build`、`.venv`、`storage`、`__pycache__`、產生檔**：依 brief 排除。
- **第三方依賴版本與已知 CVE**：未做供應鏈掃描。
- **測試品質細節**：僅以「是否涵蓋高風險路徑」評估覆蓋缺口，未逐行審查測試正確性。

---

## Prioritized fix list

1. **R1（XSS）**：`SlideViewer.js` 移除 `dangerouslySetInnerHTML`，改純文字渲染——最高優先，攻擊面直接、影響大。
2. **R2（SSRF）**：URL 白名單（YouTube domain + http/https）＋改用 `HttpUrl` 驗證。
3. **R4（並行污染）**：`SubtitleProcessor` 去狀態化（`parse_srt` 純函式、顯式傳 `segments`）。
4. **R3（storage 暴露）＋ R9（CORS）**：收斂靜態掛載與 CORS 政策，限制只服務影格／字幕並加路徑白名單。
5. **R5（字幕錯位）＋ R7（快取破圖）**：修正 ffmpeg 失敗時的 index 對齊，並讓 full-cache 驗證影格檔存在。
6. **R6（同影片並行）＋ R8（刪除競態）**：加 per-video 程序內鎖／去重，刪除前檢查進行中 job。
7. **R10／R11／R12**：低優先清理（`eval`、metadata 一致性、死碼）。
8. **測試補強**：針對 R1/R2/R4/R5/R6/R7 各補最小重現測試（XSS 渲染、URL 白名單、並行 subtitle、影格錯位、快取破圖）。
