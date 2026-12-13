#!/usr/bin/env bash
# herdr-env-detect: detect the current Herdr environment.
# Read-only: never starts or stops a server and never modifies files.

set -u

JSON=0
VERIFY=0
TOOLS=1

usage() {
  cat <<'EOF'
Usage: detect.sh [--json] [--verify] [--no-tools]

Detect one of:
  herdr-app-core  Herdr App + herdr-core terminal
  herdr-core      herdr-core terminal (core-only / app not running)
  herdr-tui       Herdr TUI pane
  plain-terminal  no Herdr terminal identity

Options:
  --json       JSON output
  --verify     Read-only version and server checks
  --no-tools   Environment variables only (no command probes)
  -h, --help   Show this help
EOF
}

for arg in "$@"; do
  case "$arg" in
    --json) JSON=1 ;;
    --verify) VERIFY=1 ;;
    --no-tools) TOOLS=0 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "detect.sh: unknown option: $arg" >&2; exit 2 ;;
  esac
done

HC_TERMINAL_ID="${HC_TERMINAL_ID:-}"
HC_TERMINAL_SOCKET="${HC_TERMINAL_SOCKET:-}"
HC_SCOPE="${HC_SCOPE:-}"
HERDR_ENV="${HERDR_ENV:-}"
HERDR_PANE_ID="${HERDR_PANE_ID:-}"
HERDR_WORKSPACE_ID="${HERDR_WORKSPACE_ID:-}"
HERDR_TAB_ID="${HERDR_TAB_ID:-}"
TERM_PROGRAM="${TERM_PROGRAM:-}"
TERM_PROGRAM_VERSION="${TERM_PROGRAM_VERSION:-}"

WSL_DETECTED=0
if [ -n "${WSL_DISTRO_NAME:-}" ] || [ -n "${WSL_INTEROP:-}" ]; then
  WSL_DETECTED=1
elif [ -r /proc/version ] && grep -qiE 'microsoft|wsl' /proc/version 2>/dev/null; then
  WSL_DETECTED=1
fi

IN_TUI=0
IN_CORE=0

if [ "$HERDR_ENV" = "1" ] && [ "$TERM_PROGRAM" = "herdr" ]; then
  IN_TUI=1
elif [ -z "$HC_TERMINAL_ID" ] && [ "$HERDR_ENV" = "1" ]; then
  IN_TUI=1
elif [ -n "$HC_TERMINAL_ID" ]; then
  IN_CORE=1
fi

HC_AVAILABLE=null
HERDR_AVAILABLE=null
HERDR_APP_AVAILABLE=null
HERDR_APP_RUNNING=null
HC_VERSION=""
CORE_RUNNING=null
HERDR_VERSION=""
TUI_SERVER_RUNNING=null
HERDR_APP_VERSION=""

if [ "$TOOLS" -eq 1 ]; then
  if command -v hc >/dev/null 2>&1; then HC_AVAILABLE=true; else HC_AVAILABLE=false; fi
  if command -v herdr >/dev/null 2>&1; then HERDR_AVAILABLE=true; else HERDR_AVAILABLE=false; fi
  if command -v herdr-app >/dev/null 2>&1; then HERDR_APP_AVAILABLE=true; else HERDR_APP_AVAILABLE=false; fi

  if [ "$IN_CORE" -eq 1 ] || [ "$VERIFY" -eq 1 ]; then
    if [ "$HERDR_APP_AVAILABLE" = true ]; then
      if herdr-app status >/dev/null 2>&1; then
        HERDR_APP_RUNNING=true
      else
        HERDR_APP_RUNNING=false
      fi
    fi
  fi

  if [ "$VERIFY" -eq 1 ]; then
    if [ "$HC_AVAILABLE" = true ]; then
      HC_VERSION="$(hc --version 2>/dev/null | head -n 1)"
      if hc server status >/dev/null 2>&1; then
        CORE_RUNNING=true
      else
        CORE_RUNNING=false
      fi
    fi
    if [ "$HERDR_AVAILABLE" = true ]; then
      HERDR_VERSION="$(herdr --version 2>/dev/null | head -n 1)"
      if herdr status 2>/dev/null | grep -q "status: running"; then
        TUI_SERVER_RUNNING=true
      else
        TUI_SERVER_RUNNING=false
      fi
    fi
    if [ "$HERDR_APP_AVAILABLE" = true ]; then
      HERDR_APP_VERSION="$(herdr-app --version 2>/dev/null | head -n 1)"
    fi
  fi
fi

ENVIRONMENT="plain-terminal"
if [ "$IN_TUI" -eq 1 ]; then
  ENVIRONMENT="herdr-tui"
elif [ "$IN_CORE" -eq 1 ]; then
  if [ "$HERDR_APP_RUNNING" = true ]; then
    ENVIRONMENT="herdr-app-core"
  else
    ENVIRONMENT="herdr-core"
  fi
fi

WARNINGS=""
add_warning() {
  if [ -n "$WARNINGS" ]; then
    WARNINGS="$WARNINGS
$1"
  else
    WARNINGS="$1"
  fi
}

if [ "$IN_TUI" -eq 1 ] && [ -n "$HC_TERMINAL_ID" ]; then
  add_warning "HC_TERMINAL_ID inherited from a hosting herdr-core terminal; it does not identify this TUI pane."
fi
if [ "$IN_TUI" -eq 1 ] && [ "$TERM_PROGRAM" != "herdr" ]; then
  add_warning "TUI detected via HERDR_ENV fallback; TERM_PROGRAM is not 'herdr'."
fi
if [ "$IN_CORE" -eq 1 ] && [ "$HERDR_ENV" = "1" ]; then
  add_warning "HERDR_ENV=1 also set; verify TUI/core lineage with TERM_PROGRAM."
fi
if [ "$IN_CORE" -eq 1 ] && [ -n "$TERM_PROGRAM" ] && [ "$TERM_PROGRAM" != "ghostty" ]; then
  add_warning "TERM_PROGRAM is not 'ghostty'; core identity may be inherited or overridden."
fi
if [ "$TOOLS" -eq 1 ] && [ "$IN_CORE" -eq 1 ] && [ "$HC_AVAILABLE" = false ]; then
  add_warning "HC_TERMINAL_ID is set but 'hc' is not in PATH."
fi
if [ "$TOOLS" -eq 1 ] && [ "$IN_TUI" -eq 1 ] && [ "$HERDR_AVAILABLE" = false ]; then
  add_warning "HERDR_ENV=1 but 'herdr' is not in PATH."
fi
if [ "$TOOLS" -eq 1 ] && [ "$VERIFY" -eq 1 ] && [ "$HERDR_APP_RUNNING" = true ] && [ "$IN_CORE" -eq 0 ] && [ "$IN_TUI" -eq 0 ]; then
  add_warning "Herdr App is running but this process is not in a herdr-core terminal."
fi
if [ "$WSL_DETECTED" -eq 1 ]; then
  add_warning "WSL environment detected; Windows host HC_*/HERDR_* variables are not inherited. Use the PowerShell detector on Windows, or Git Bash for the Windows terminal identity."
fi

bool() {
  if [ "$1" -eq 1 ]; then echo true; else echo false; fi
}

json_escape() {
  printf '%s' "$1" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g'
}

json_str_or_null() {
  if [ -n "$1" ]; then
    printf '"%s"' "$(json_escape "$1")"
  else
    printf 'null'
  fi
}

warnings_json=""
if [ -n "$WARNINGS" ]; then
  old_ifs="$IFS"
  IFS='
'
  for w in $WARNINGS; do
    if [ -n "$warnings_json" ]; then warnings_json="$warnings_json,"; fi
    warnings_json="$warnings_json\"$(json_escape "$w")\""
  done
  IFS="$old_ifs"
fi

if [ "$JSON" -eq 1 ]; then
  printf '{"environment":"%s","in_core_terminal":%s,"in_tui_pane":%s,"terminal_id":%s,"pane_id":%s,"workspace_id":%s,"tab_id":%s,"term_program":%s,"term_program_version":%s,"wsl_detected":%s,"hc_available":%s,"herdr_available":%s,"herdr_app_available":%s,"herdr_app_running":%s,"hc_version":%s,"core_running":%s,"herdr_version":%s,"tui_server_running":%s,"herdr_app_version":%s,"warnings":[%s]}\n' \
    "$ENVIRONMENT" "$(bool "$IN_CORE")" "$(bool "$IN_TUI")" \
    "$(json_str_or_null "$HC_TERMINAL_ID")" \
    "$(json_str_or_null "$HERDR_PANE_ID")" \
    "$(json_str_or_null "$HERDR_WORKSPACE_ID")" \
    "$(json_str_or_null "$HERDR_TAB_ID")" \
    "$(json_str_or_null "$TERM_PROGRAM")" \
    "$(json_str_or_null "$TERM_PROGRAM_VERSION")" \
    "$(bool "$WSL_DETECTED")" \
    "$HC_AVAILABLE" "$HERDR_AVAILABLE" "$HERDR_APP_AVAILABLE" "$HERDR_APP_RUNNING" \
    "$(json_str_or_null "$HC_VERSION")" \
    "$CORE_RUNNING" \
    "$(json_str_or_null "$HERDR_VERSION")" \
    "$TUI_SERVER_RUNNING" \
    "$(json_str_or_null "$HERDR_APP_VERSION")" \
    "$warnings_json"
  exit 0
fi

echo "environment: $ENVIRONMENT"
echo "in_core_terminal: $(bool "$IN_CORE")"
echo "in_tui_pane: $(bool "$IN_TUI")"
echo "terminal_id: $HC_TERMINAL_ID"
echo "pane_id: $HERDR_PANE_ID"
echo "workspace_id: $HERDR_WORKSPACE_ID"
echo "tab_id: $HERDR_TAB_ID"
echo "term_program: $TERM_PROGRAM"
echo "term_program_version: $TERM_PROGRAM_VERSION"
echo "wsl_detected: $(bool "$WSL_DETECTED")"
echo "hc_available: $HC_AVAILABLE"
echo "herdr_available: $HERDR_AVAILABLE"
echo "herdr_app_available: $HERDR_APP_AVAILABLE"
echo "herdr_app_running: $HERDR_APP_RUNNING"
if [ -n "$HC_VERSION" ]; then echo "hc_version: $HC_VERSION"; fi
if [ "$CORE_RUNNING" != null ]; then echo "core_running: $CORE_RUNNING"; fi
if [ -n "$HERDR_VERSION" ]; then echo "herdr_version: $HERDR_VERSION"; fi
if [ "$TUI_SERVER_RUNNING" != null ]; then echo "tui_server_running: $TUI_SERVER_RUNNING"; fi
if [ -n "$HERDR_APP_VERSION" ]; then echo "herdr_app_version: $HERDR_APP_VERSION"; fi
if [ -n "$WARNINGS" ]; then
  echo "warnings:"
  printf '%s\n' "$WARNINGS" | while IFS= read -r w; do echo "  - $w"; done
else
  echo "warnings: none"
fi
