# herdr-env-detect

判斷目前終端屬於哪一種 Herdr 環境，並告訴 Coding Agent 該用哪套 CLI 操控。設計成專案層級技能包，可直接複製到其他專案或分享。

## 支援的環境

| `environment` | 情境 | 使用的 CLI |
|---|---|---|
| `herdr-app-core` | Herdr App + herdr-core terminal，App 正在執行 | `hc`（terminal）＋ `herdr-app`（視窗） |
| `herdr-core` | 只安裝／只執行 herdr-core；App 未執行或未安裝 | `hc` |
| `herdr-tui` | Herdr TUI pane（舊 `herdr` 產品） | `herdr` |
| `plain-terminal` | 一般終端，沒有 Herdr terminal 身分 | 普通 shell |

## 需求

- Bash 版本：Bash 3.2+（Git Bash、macOS、Linux）。WSL 不繼承 Windows 的 `HC_*`／`HERDR_*`；Windows 請用 PowerShell 版或 Git Bash。
- PowerShell 版本：Windows PowerShell 5.1+ 或 PowerShell 7+。
- 不需要 `jq`、Node 或 Python。
- 偵測本身唯讀；`--verify` 只執行版本與 status 查詢，不會啟動或停止 server。

## 快速開始

從專案根目錄：

```bash
bash .claude/skills/herdr-env-detect/scripts/detect.sh --json
```

```powershell
pwsh -NoProfile -File .claude/skills/herdr-env-detect/scripts/detect.ps1 -Json
```

> **Windows 注意**：優先用 PowerShell 版；若用 Bash，請用 Git Bash。從 PowerShell 直接呼叫 `bash` 可能解析到 WSL；WSL 不繼承 Windows 的 `HC_*`／`HERDR_*`，會得到 `plain-terminal` 並附 `wsl_detected` 警告。

人類可讀輸出（預設）：

```bash
bash .claude/skills/herdr-env-detect/scripts/detect.sh
```

```powershell
pwsh -NoProfile -File .claude/skills/herdr-env-detect/scripts/detect.ps1
```

選項：

| Bash | PowerShell | 作用 |
|---|---|---|
| `--json` | `-Json` | JSON 輸出 |
| `--verify` | `-Verify` | 額外檢查版本與 server 狀態 |
| `--no-tools` | `-NoTools` | 只看環境變數，不探測任何指令 |
| `--help` | — | 說明 |

## 範例輸出

Herdr App + herdr-core（本機實測，`--verify`）：

```json
{"environment":"herdr-app-core","in_core_terminal":true,"in_tui_pane":false,"terminal_id":"t1y","pane_id":null,"workspace_id":null,"tab_id":null,"term_program":"ghostty","term_program_version":"1.3.2-dev","wsl_detected":false,"hc_available":true,"herdr_available":true,"herdr_app_available":true,"herdr_app_running":true,"hc_version":"hc 0.1.23","core_running":true,"herdr_version":"herdr 0.9.5","tui_server_running":false,"herdr_app_version":"herdr-app 0.1.21","warnings":[]}
```

Herdr TUI pane（從 herdr-core terminal 啟動時）：

```json
{"environment":"herdr-tui","in_core_terminal":false,"in_tui_pane":true,"terminal_id":"t27","pane_id":"wF:p1","workspace_id":"wF","tab_id":"wF:t1","term_program":"herdr","term_program_version":"0.9.5","wsl_detected":false,"hc_available":true,"herdr_available":true,"herdr_app_available":true,"herdr_app_running":null,"hc_version":null,"core_running":null,"herdr_version":null,"tui_server_running":null,"herdr_app_version":null,"warnings":["HC_TERMINAL_ID inherited from a hosting herdr-core terminal; it does not identify this TUI pane."]}
```

> TUI 從 herdr-core terminal 啟動時，`HC_TERMINAL_ID` 會繼承 hosting terminal 的值；`TERM_PROGRAM=herdr` 才是目前 pane 的 TUI 標記。

## 判定邏輯

1. `TERM_PROGRAM=herdr` + `HERDR_ENV=1` → `herdr-tui`
2. 否則 `HC_TERMINAL_ID` 非空：
   - `herdr-app status` 成功 → `herdr-app-core`
   - 否則 → `herdr-core`
3. 否則 `HERDR_ENV=1` → `herdr-tui`（`TERM_PROGRAM` 未提供時的回退）
4. 兩者皆無 → `plain-terminal`

`hc ls` 只代表 core 可達，不代表本程序在 core terminal 內；本工具不以 `hc ls` 判斷身分。

## 驗收模式

`--verify`／`-Verify` 會加入：

| 欄位 | 來源 |
|---|---|
| `hc_version` | `hc --version` |
| `core_running` | `hc server status` exit code |
| `herdr_version` | `herdr --version` |
| `tui_server_running` | `herdr status` 是否顯示 `status: running` |
| `herdr_app_version` | `herdr-app --version` |
| `herdr_app_running` | `herdr-app status` exit code |

## 測試

```bash
bash .claude/skills/herdr-env-detect/tests/test-detect.sh
```

```powershell
pwsh -NoProfile -File .claude/skills/herdr-env-detect/tests/test-detect.ps1
```

測試使用 `--no-tools`／`-NoTools` 搭配環境變數覆寫，不依賴實際安裝的 Herdr；涵蓋：

- 一般終端
- TUI（從一般終端啟動）
- TUI（從 herdr-core 啟動，繼承 `HC_*`）
- herdr-core 正常
- herdr-core 被外洩 `HERDR_ENV=1`
- WSL（不繼承 Windows 環境變數）

專案 `backend/tests/test_herdr_env_detect.py` 也會在 `uv run pytest -q` 中呼叫兩個腳本（有對應 shell 才跑）。

## 分享到其他專案

把整個 `.claude/skills/herdr-env-detect/` 資料夾複製到目標專案的同路徑即可；腳本沒有寫死本專案路徑。也可以直接複製 `scripts/detect.sh`／`detect.ps1` 單獨使用。

## 檔案結構

```
.claude/skills/herdr-env-detect/
├── SKILL.md
├── README.md
├── scripts/
│   ├── detect.sh
│   └── detect.ps1
└── tests/
    ├── test-detect.sh
    └── test-detect.ps1
```

## 疑難排解

| 現象 | 可能原因 | 處理 |
|---|---|---|
| `environment: plain-terminal`，但 `hc_available: true` | 你在一般終端，core 只是可達 | 不要用 `HC_TERMINAL_ID`；照一般終端操作 |
| `plain-terminal` 且 `wsl_detected: true` | 在 WSL 內執行，未繼承 Windows 環境 | 改用 PowerShell 版或 Git Bash |
| TUI pane 被判成 `herdr-core` | 只看 `HC_TERMINAL_ID` | 用本工具；它會先看 `TERM_PROGRAM=herdr` |
| `herdr_app_available: false` | 未安裝 App，或 PATH 沒有 | core-only 正常；用 `hc` |
| `herdr_app_running: false` | App 沒開或無法連上 | 視為 core-only；需要 App 時請使用者開啟 |
| `hc: command not found` | 不在 herdr-core terminal 或 PATH 未含 `hc` | 先確認環境；不要假設可用 |
| PowerShell 版本顯示舊資料 | 腳本版本舊 | 更新技能包 |

## 已知限制

- `TERM_PROGRAM=herdr` 是 Herdr TUI 0.9.5 的實測值；`herdr --skill` 未明文記載，未來版本若改值需重新確認。
- Herdr App 是否執行以 `herdr-app status` exit code 判斷；headless／未開窗時會標為 `herdr-core`。
- macOS／Linux 尚未在本專案實測；Bash 腳本以 POSIX Bash 3.2+ 撰寫。
- WSL 不繼承 Windows 的 `HC_*`／`HERDR_*`；在 WSL 內執行 Bash 版會得到 `plain-terminal` 並附 WSL 警告。Windows 請用 PowerShell 或 Git Bash。
- 偵測不控制 server；不會啟動、停止或重啟任何 Herdr 服務。
