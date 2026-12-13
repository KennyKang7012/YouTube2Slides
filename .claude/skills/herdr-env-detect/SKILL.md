---
name: herdr-env-detect
description: "偵測目前終端是 Herdr App + herdr-core、僅 herdr-core、Herdr TUI 或一般終端，並告訴 Coding Agent 該用 hc、herdr、herdr-app 還是普通 shell；含跨平台 Bash／PowerShell 偵測與驗收。當任務提到 Herdr、herdr-core、hc、Herdr TUI、Herdr App，或需要在啟動時確認執行環境時使用。"
---

# Herdr 環境偵測與操作

這個技能解決兩件事：

1. **判斷目前程序在哪裡**：Herdr App + herdr-core、僅 herdr-core、Herdr TUI、或一般終端。
2. **告訴 Agent 該用哪套 CLI 操控**：`hc`、`herdr`、`herdr-app`，或什麼都不要用。

不要憑假設；先跑偵測，再套用對應章節。

## 快速開始

在專案根目錄執行（唯讀，不會啟動或停止 server）：

```bash
# Bash（Git Bash／macOS／Linux；Windows 上的 WSL 不繼承環境變數，建議用 PowerShell）
bash .claude/skills/herdr-env-detect/scripts/detect.sh --json
```

```powershell
# PowerShell 5.1+（Windows）
pwsh -NoProfile -File .claude/skills/herdr-env-detect/scripts/detect.ps1 -Json
```

> **Windows 注意**：優先用 PowerShell 版；若用 Bash，請用 Git Bash。從 PowerShell 直接呼叫 `bash` 可能解析到 WSL，WSL 不繼承 Windows 的 `HC_*`／`HERDR_*`，會誤判為 `plain-terminal`。工具會以 `wsl_detected` 與警告提示。

需要版本與 server 狀態時加 `--verify`／`-Verify`；只想看環境變數、不碰任何指令時加 `--no-tools`／`-NoTools`。

## 判定結果

| `environment` | 意思 | 用哪個 CLI |
|---|---|---|
| `herdr-app-core` | herdr-core terminal，且 Herdr App 正在執行 | `hc`（core）＋ `herdr-app`（視窗） |
| `herdr-core` | herdr-core terminal；App 未執行、未安裝或無法偵測 | `hc` |
| `herdr-tui` | Herdr TUI pane | `herdr` |
| `plain-terminal` | 不是 Herdr terminal | 普通 shell；不要假設 `hc`／`herdr` 可用 |

判定順序：

1. `TERM_PROGRAM=herdr` + `HERDR_ENV=1` → `herdr-tui`
2. 否則 `HC_TERMINAL_ID` 非空 → `herdr-core`；若 `herdr-app status` 成功 → `herdr-app-core`
3. 否則 `HERDR_ENV=1` → `herdr-tui`（`TERM_PROGRAM` 未提供時的回退）
4. 兩者皆無 → `plain-terminal`

**重要陷阱**：Herdr TUI 從 herdr-core terminal 啟動時，TUI pane 會繼承 `HC_TERMINAL_ID`（指向 hosting terminal）。此時不能只看 `HC_TERMINAL_ID`；`TERM_PROGRAM=herdr` 才是 TUI pane 的標記。

## 各環境怎麼操控

### `herdr-app-core`：Herdr App + herdr-core

**Core terminal 用 `hc`：**

```bash
hc ls --json                          # live terminals
hc get <t>                            # argv / cwd / foreground
hc read <t> --lines 80                # screen + history
hc send <t> "command"                # paste + Enter
hc wait <t>                           # wait until it stops working
hc run --bg --name worker --cwd <dir> <cmd>
hc interrupt <t>                      # stop its current turn
hc kill <t>; hc rm <t>                # only terminals you started
```

- 本專案慣例：後端 `t21`、前端 `t22`；操作前先 `hc get` 確認 pane ID。
- 不要把服務藏在背景程序；使用者要求顯示在 Herdr pane。
- 手冊：`hc --skill`、`hc --help`。

**App 視窗用 `herdr-app`／設定檔：**

- 先讀 `~/.config/herdr-app/AGENTS.md`（App 每次啟動重寫，**不要編輯**）。
- 個人設定筆記寫 `~/.config/herdr-app/AGENTS.local.md`。
- 客製化改 `layouts/`、`keys.json`、`settings.json`、`mods/`；不要改 `AGENTS.md`、`frame/`、`*.d.ts`。
- 手冊：`herdr-app --skill`、`herdr-app commands`；除錯可用 `herdr-app shot`。

### `herdr-core`：單獨安裝 herdr-core／App 未執行

只用 `hc`，操作方式同上。沒有 `herdr-app` 不代表環境異常；這是合法的 core-only／headless 情境。

- 遠端：`hc machine ls`、`hc run --on <machine> ...`、`hc exec --on <machine> ...`。
- 手冊：`hc --skill`。
- 不要呼叫 `herdr`（那是舊 TUI）或 `herdr-app`。

### `herdr-tui`：Herdr TUI

用 `herdr`，**不要用 `hc`**，也不要套用 core 的 `t21`／`t22` 慣例：

```bash
herdr pane list
herdr pane get <pane>
herdr pane read <pane> --lines 80
herdr pane run <pane> "command"
herdr pane send-text <pane> "text"
herdr pane send-keys <pane> enter
herdr pane split --current --direction right --cwd "$PWD" --no-focus
herdr pane close <pane>
herdr --skill
```

- 不要修改 `~/.claude/skills/herdr/SKILL.md` 或 `~/.claude/hooks/herdr-agent-state.ps1`；那是使用者的 TUI 環境。
- 服務啟動／重啟依 TUI 當下 pane 狀態操作；使用者要求顯示在 pane 時，不要用隱藏背景程序。

### `plain-terminal`：一般終端

照平常方式使用 shell；不要呼叫 `hc` 或 `herdr`，除非使用者明確要求。

- 若 `--verify` 顯示 `hc_available=true`／`core_running=true`，代表機器上有 core 可控制，但**這個 shell 不在 core terminal 內**；不要因此假設 `HC_TERMINAL_ID` 可用。
- 一般終端若要啟動本專案：後端 `cd backend && uv run python app.py`；前端 `cd frontend && npm start`。

## 輸出欄位

| 欄位 | 說明 |
|---|---|
| `environment` | 四種環境之一 |
| `in_core_terminal` / `in_tui_pane` | 布林值 |
| `terminal_id` | `HC_TERMINAL_ID`（core） |
| `pane_id` / `workspace_id` / `tab_id` | TUI pane 資訊 |
| `term_program` / `term_program_version` | `ghostty`（core）或 `herdr`（TUI） |
| `wsl_detected` | 是否在 WSL；WSL 不繼承 Windows 環境變數，會附加警告 |
| `hc_available` / `herdr_available` / `herdr_app_available` | 指令是否在 PATH；`--no-tools` 時為 `null` |
| `herdr_app_running` | `herdr-app status` 是否成功；App + core 判定用 |
| `hc_version` / `core_running` | `--verify` 時提供 |
| `herdr_version` / `tui_server_running` / `herdr_app_version` | `--verify` 時提供 |
| `warnings` | 例如 TUI 繼承 `HC_*`、`HERDR_ENV=1` 同時存在、指令不在 PATH |

## 驗收模式

`--verify`／`-Verify` 會額外做唯讀檢查：

- `hc --version`、`hc server status` → `hc_version`、`core_running`
- `herdr --version`、`herdr status` → `herdr_version`、`tui_server_running`
- `herdr-app --version`、`herdr-app status` → `herdr_app_version`、`herdr_app_running`

不會啟動、停止或重啟任何 server。

## 測試

```bash
bash .claude/skills/herdr-env-detect/tests/test-detect.sh
```

```powershell
pwsh -NoProfile -File .claude/skills/herdr-env-detect/tests/test-detect.ps1
```

專案 pytest 也會跑 `backend/tests/test_herdr_env_detect.py`（Bash 與 PowerShell，若該平台有對應 shell）。

## 安全與已知限制

- 偵測本身唯讀；不要用這個技能停掉使用者的 core／TUI server。
- 只清理自己啟動的 terminal；`hc ls` 會包含使用者的其他工作。
- `TERM_PROGRAM=herdr` 是 Herdr TUI 0.9.5 的實測值，`herdr --skill` 未明文記載；未來版本若改值需重新確認。`TERM_PROGRAM=ghostty` 則由 `hc --skill` 明載。
- Herdr App 是否執行以 `herdr-app status` 的 exit code 判斷；App 未執行或未安裝時，core terminal 會標為 `herdr-core`（core-only）。
- WSL 不繼承 Windows 環境變數；在 WSL 內執行 Bash 版會得到 `plain-terminal` 並附 WSL 警告。Windows 請用 PowerShell 或 Git Bash。
- 跨平台：Bash 3.2+；Windows PowerShell 5.1+。macOS／Linux 尚未在本專案實測，只以 POSIX Bash 撰寫。
