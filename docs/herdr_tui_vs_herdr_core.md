# Herdr TUI 與 Herdr App + herdr-core 的差異

最後更新：2026-12-14

## 目的與範圍

本文件記錄 **Herdr TUI**（舊 `herdr` CLI）與 **Herdr App + herdr-core**（`herdr-app` + `hc`）的差異，特別是環境變數與「是否在 Herdr 內」的判斷方式。

- 適用：本專案的三態開發環境（Herdr App + herdr-core 為主要、Herdr TUI 為使用者有時使用、一般終端）。
- 不教：Herdr TUI pane／workspace 的完整指令語法；需要時以 `herdr --help` 為準。
- 本次為文件變更，未修改程式碼。

## 結論

**兩者是不同產品，環境變數不可混用。**

| 項目 | Herdr TUI | Herdr App + herdr-core |
|---|---|---|
| CLI | `herdr` | `hc`（另有視窗程式 `herdr-app`） |
| 在 pane／terminal 內注入的變數 | `HERDR_ENV=1`、`HERDR_PANE_ID`、`HERDR_TAB_ID`、`HERDR_WORKSPACE_ID`、`HERDR_BIN_PATH`、`HERDR_SOCKET_PATH` | `HC_TERMINAL_ID`、`HC_TERMINAL_SOCKET`、`HC_SCOPE` |
| 官方文件入口 | <https://herdr.dev/tui/docs/cli-reference/>、<https://herdr.dev/agent-guide.md> | `hc --skill`、`herdr-app --skill`、`~/.config/herdr-app/AGENTS.md` |
| 本專案使用情形 | 使用者有時使用 | 主要使用 |

`hc --skill`（herdr-core 內建手冊）開頭原文：

> The current manual for herdr-core's CLI, `hc`. It is not `herdr`, the older
> terminal multiplexer.

> `$HC_TERMINAL_ID` is your address. Terminals you start are your children.

因此本專案判斷**本程序**是否在 Herdr terminal 內時，不能只看單一變數：先以 `TERM_PROGRAM=herdr` 加 `HERDR_ENV=1` 判 TUI pane，再以 `HC_TERMINAL_ID` 判 core terminal；`hc ls` 只代表 core 可達，不能當作身分判斷。

## 三態自動偵測

判斷依據是**目前程序的環境變數**，不是 `hc` 是否存在。`hc ls` 成功只代表本機有 core 可達；從普通終端一樣可以 `hc ls` 並控制 core，因此不能用它判斷「本程序是否在 Herdr terminal 內」。

關鍵：Herdr TUI 若從 herdr-core terminal 啟動，TUI server 會繼承 `HC_TERMINAL_ID`／`HC_TERMINAL_SOCKET`／`HC_SCOPE`，再傳給所有 TUI pane。此時 TUI pane 會同時有 `HC_*` 與 `HERDR_*`，不能只看 `HC_TERMINAL_ID`。以 `TERM_PROGRAM` 區分：

- `TERM_PROGRAM=herdr`：Herdr TUI pane（2026-12-13 在 0.9.5 實測；`herdr --skill` 未明文記載）。
- `TERM_PROGRAM=ghostty`：herdr-core terminal（`hc --skill` 明載 core 會設定）。

優先順序：`TERM_PROGRAM=herdr` + `HERDR_ENV=1` → Herdr TUI；否則 `HC_TERMINAL_ID` → herdr-core；否則 `HERDR_ENV=1` → Herdr TUI；兩者皆無 → 一般終端。

> 技能包會把 core terminal 再分為 `herdr-app-core`（App 執行中）與 `herdr-core`（core-only／App 未執行）；這裡的「三態」是產品層級的分類，判定邏輯相同。

Bash（Git Bash／macOS／Linux；WSL 不繼承 Windows 環境變數，Windows 請用 PowerShell 版或 Git Bash）：

```bash
if [ "${TERM_PROGRAM:-}" = "herdr" ] && [ "${HERDR_ENV:-}" = "1" ]; then
  echo "herdr-tui: ${HERDR_PANE_ID:-unknown}"
elif [ -n "${HC_TERMINAL_ID:-}" ]; then
  echo "herdr-core: $HC_TERMINAL_ID"
  if [ "${HERDR_ENV:-}" = "1" ]; then
    echo "warning: HERDR_ENV=1 also set (inherited from TUI? cf. herdr-core#86)"
  fi
elif [ "${HERDR_ENV:-}" = "1" ]; then
  echo "herdr-tui: ${HERDR_PANE_ID:-unknown}"
else
  echo "plain terminal"
fi
```

PowerShell（Windows）：

```powershell
if ($env:TERM_PROGRAM -eq 'herdr' -and $env:HERDR_ENV -eq '1') {
  "herdr-tui: $($env:HERDR_PANE_ID)"
} elseif ($env:HC_TERMINAL_ID) {
  "herdr-core: $($env:HC_TERMINAL_ID)"
  if ($env:HERDR_ENV -eq '1') { "warning: HERDR_ENV=1 also set (inherited from TUI? cf. herdr-core#86)" }
} elseif ($env:HERDR_ENV -eq '1') { "herdr-tui: $($env:HERDR_PANE_ID)" }
else { "plain terminal" }
```

預期輸出：

| 情境 | 判定依據 | 輸出 |
|---|---|---|
| Herdr App + herdr-core terminal | `HC_TERMINAL_ID` 非空、`TERM_PROGRAM=ghostty` | `herdr-core: t1y`（ID 依實際 terminal） |
| Herdr TUI pane（從一般終端啟動） | `HERDR_ENV=1`、無 `HC_TERMINAL_ID`、`TERM_PROGRAM=herdr` | `herdr-tui: w1:p1`（pane ID 依實際值） |
| Herdr TUI pane（從 herdr-core terminal 啟動） | `HERDR_ENV=1`、繼承 `HC_TERMINAL_ID`、`TERM_PROGRAM=herdr` | `herdr-tui: wF:p1` |
| 一般終端 | 兩者皆無 | `plain terminal` |

驗證五個分支（不會開啟新 terminal，只在本程序覆寫變數）：

```bash
env -u HC_TERMINAL_ID -u HERDR_ENV -u TERM_PROGRAM bash -c '<上面的 Bash 片段>'                    # plain
env -u HC_TERMINAL_ID TERM_PROGRAM=herdr HERDR_ENV=1 HERDR_PANE_ID=w1:p1 bash -c '<...>'            # TUI
HC_TERMINAL_ID=tX TERM_PROGRAM=herdr HERDR_ENV=1 HERDR_PANE_ID=w1:p1 bash -c '<...>'                # TUI + 繼承 core
HC_TERMINAL_ID=tX TERM_PROGRAM=ghostty HERDR_ENV=1 bash -c '<...>'                                  # core + 外洩 TUI
bash -c '<上面的 Bash 片段>'                                                                        # 目前環境
```

本機 2026-12-13 實測：

- Herdr Core pane `t26`：`HC_TERMINAL_ID=t26`、`HERDR_ENV` 空、`TERM_PROGRAM=ghostty` → `herdr-core: t26`。
- Herdr TUI（`t27` 內啟動，TUI pane `wF:p1`）：`HC_TERMINAL_ID=t27`（繼承）、`HERDR_ENV=1`、`HERDR_PANE_ID=wF:p1`、`TERM_PROGRAM=herdr` → 新判定 `herdr-tui: wF:p1`；舊的 `HC_TERMINAL_ID` 優先會誤判為 `herdr-core: t27`。
- Core 模擬外洩（`t28`）：`HC_TERMINAL_ID=t28`、`HERDR_ENV=1`、`TERM_PROGRAM=ghostty` → `herdr-core: t28`。
- 五個分支的覆寫測試均符合上表，exit code 皆為 0。測試 pane `t26`／`t28` 已移除。

## Coding Agent 啟動時的條件式確認

1. 先讀 `CLAUDE.md`（專案規範）與本文件。
2. 執行上節的環境偵測。
3. 依判定套用：
   - `herdr-core`／`herdr-app-core`：用 `hc`；服務顯示在 Herdr pane；遵守 `CLAUDE.md` 的 `t21`／`t22` 慣例。
   - `herdr-tui`：用 `herdr`；不要用 `hc`；不要修改使用者的 TUI skill／hook。
   - `plain terminal`：照平常方式啟動前後端；不要呼叫 `hc`／`herdr`。
4. 兩者同時存在：先看 `TERM_PROGRAM`（`herdr`＝TUI pane、`ghostty`＝core terminal）；仍無法判定時回報並詢問（herdr-core#86），不要猜。

## 官方依據與實測

官方與 issue：

- Herdr TUI 文件把 `HERDR_ENV` 定義為「Set to `1` inside Herdr-managed pane processes」。
- herdr-app issue #358：內建整合等待 `HERDR_ENV`／`HERDR_PANE_ID`，但 herdr-core terminal 只給 `HC_*`，因此不會回報。
  <https://github.com/herdrdev/herdr-app/issues/358>
- herdr-core issue #86：從 TUI pane 自動啟動 core 時，TUI 的 `HERDR_ENV=1` 等變數會外洩到所有 terminal；core 自己以 `HC_TERMINAL_ID` 識別 terminal。
  <https://github.com/herdrdev/herdr-core/issues/86>

本機實測（2026-12-13，Windows 11 Pro）：

1. 本 session 環境：`HC_TERMINAL_ID=t1y`、`HC_TERMINAL_SOCKET=\\.\pipe\herdr-core-Elan-default.sock`、`HC_SCOPE=0-2adf…`；`HERDR_ENV` 不存在。
2. 以 `hc run --bg` 開臨時 terminal `t25` 執行 `Get-ChildItem Env:`，輸出同樣只有 `HC_SCOPE`、`HC_TERMINAL_ID=t25`、`HC_TERMINAL_SOCKET`；確認後已 `hc rm t25`。
3. `hc get t1y` 顯示終端 identity 為 `ghostty 1.3.2-dev`，前景為 `pwsh.exe`，本 session 的 `claude.exe` 是其子程序。

## 本專案的使用規則

- 依判定使用對應 CLI：`herdr-core` 用 `hc`（`hc ls`、`hc get`、`hc read`、`hc send`、`hc wait`）；`herdr-tui` 用 `herdr` 的 pane 指令；一般終端照平常方式。不要混用兩套指令。
- **不要修改使用者層級的 Herdr TUI 檔案**：
  - `~/.claude/skills/herdr/SKILL.md`
  - `~/.claude/hooks/herdr-agent-state.ps1`
  這兩者屬 Herdr TUI 環境，內文與 gate 是 TUI 專用；本專案不需要、也不應該為了 herdr-core 修改它們。
- Herdr App 的 AI 說明入口：
  - 讀 `~/.config/herdr-app/AGENTS.md`（App 每次啟動覆寫，**不要編輯**）。
  - 個人設定筆記寫 `~/.config/herdr-app/AGENTS.local.md`（Herdr 不會寫或覆蓋）。
  - 客製化介面時改 `layouts/`、`keys.json`、`settings.json`、`mods/`；不要改 `AGENTS.md`、`frame/`、`*.d.ts`。
- herdr-core 的操作手冊：`hc --skill`；視窗／layout：`herdr-app --skill`、`herdr-app commands`。
- 快速偵測與驗收：`.claude/skills/herdr-env-detect/`（`detect.sh`／`detect.ps1`；`--verify` 檢查版本與 server 狀態；Windows 用 PowerShell 版或 Git Bash）。

## 失敗模式與排查順序

1. **`hc: command not found`**：可能不在 herdr-core 的 terminal，或 `PATH` 未含 `hc`。先確認 `hc --version`；若判定為 `herdr-tui` 或一般終端，依對應章節操作，不要假設 `hc` 可用。
2. **`HERDR_ENV` 是空的，但 `hc` 可用**：正常。herdr-core 不使用 `HERDR_ENV`；用 `HC_TERMINAL_ID` 判斷。
3. **`HERDR_ENV=1` 與 `HC_TERMINAL_ID` 同時存在**：可能是 core 繼承 TUI 變數（issue #86），也可能是 TUI 從 core terminal 啟動而繼承 `HC_*`（2026-12-13 實測）。以 `TERM_PROGRAM` 區分：`herdr` → TUI pane、`ghostty` → core terminal；不要只看 `HC_TERMINAL_ID`。
4. **skill 說「不是在 Herdr 內」**：該 skill 是 Herdr TUI 專用，gate 是 `HERDR_ENV=1`，在 herdr-core 下本來就不成立；不要因此修改 skill。
5. **TUI hook 沒有回報狀態**：同一原因（`HERDR_ENV` gate）；herdr-core 的狀態來自程式的 OSC 7501 報告（`hc --skill`）。實際整合方式未驗證，勿直接改使用者 hook。
6. **WSL 內執行 Bash 版得到 `plain-terminal`**：WSL 不繼承 Windows 的 `HC_*`／`HERDR_*`。改用 PowerShell 版或 Git Bash；技能包會回報 `wsl_detected: true` 與警告。

## 已知限制

- `hc --skill` 只明確說明 `HC_TERMINAL_ID` 是 terminal 位址；`HC_TERMINAL_SOCKET`、`HC_SCOPE` 與完整環境變數清單未逐一列舉。
- `herdr.dev/llms-full.txt` 只涵蓋 `/tui/docs/`，沒有 herdr-core 的環境變數章節；桌面版的說明以 `AGENTS.md` 與 `--skill` 手冊為準。
- TUI 與 core 可同時存在；從 TUI 啟動 core 時可能發生環境變數外洩。
- 本次未實作 herdr-core 的 agent 狀態回報整合，只記錄差異。
- `TERM_PROGRAM=herdr` 是 Herdr TUI 0.9.5 的實測值；`herdr --skill` 未明文記載，未來版本若改值需重新確認判定。
- Herdr TUI 從 herdr-core terminal 啟動時，TUI pane 會繼承 `HC_*`；此時 `HC_TERMINAL_ID` 指向 hosting terminal，不代表目前 pane。
- WSL 不繼承 Windows 環境變數；在 WSL 內執行 Bash 版會得到 `plain-terminal` 並附 WSL 警告。Windows 請用 PowerShell 或 Git Bash。

## 重現步驟

1. 在 Herdr App 的 terminal 內執行 `$env:HC_TERMINAL_ID`，應得到 terminal ID。
2. 執行 `$env:HERDR_ENV`，herdr-core 管理的 terminal 應為空。
3. 執行 `hc ls --json`，應看到自己的 terminal 與其他 live terminal。
4. 需要新的乾淨 terminal 驗證時：`hc run --bg --name envprobe pwsh -NoProfile -Command 'Get-ChildItem Env: | Where-Object Name -match "HERDR|^HC_"'`，讀完輸出後 `hc rm envprobe`。
5. （選用）在 herdr-core terminal 內啟動 `herdr`，於 TUI pane 執行 `$env:TERM_PROGRAM`／`$env:HC_TERMINAL_ID`／`$env:HERDR_ENV`；應看到 `herdr`、hosting terminal ID、`1`，判定應為 `herdr-tui`。
