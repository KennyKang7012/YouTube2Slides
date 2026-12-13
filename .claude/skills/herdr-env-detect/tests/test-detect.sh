#!/usr/bin/env bash
# Self-test for detect.sh. Uses --no-tools so results do not depend on installed
# Herdr binaries or a running app/server.

set -u

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DETECT="$ROOT/scripts/detect.sh"
BASE=(env -u HC_TERMINAL_ID -u HC_TERMINAL_SOCKET -u HC_SCOPE -u HERDR_ENV -u HERDR_PANE_ID -u HERDR_WORKSPACE_ID -u HERDR_TAB_ID -u TERM_PROGRAM -u TERM_PROGRAM_VERSION -u WSL_DISTRO_NAME -u WSL_INTEROP)
FAILURES=0

run_case() {
  name="$1"
  expected="$2"
  warning="$3"
  shift 3

  out="$("${BASE[@]}" "$@" bash "$DETECT" --json --no-tools 2>&1)"
  status=$?

  if [ "$status" -ne 0 ]; then
    echo "FAIL $name: exit $status"
    echo "$out"
    FAILURES=$((FAILURES + 1))
    return
  fi

  if ! printf '%s' "$out" | grep -Fq "\"environment\":\"$expected\""; then
    echo "FAIL $name: expected environment $expected"
    echo "$out"
    FAILURES=$((FAILURES + 1))
    return
  fi

  if [ -n "$warning" ]; then
    if ! printf '%s' "$out" | grep -Fq "$warning"; then
      echo "FAIL $name: missing warning: $warning"
      echo "$out"
      FAILURES=$((FAILURES + 1))
      return
    fi
  elif printf '%s' "$out" | grep -q '"warnings":\[[^]]'; then
    echo "FAIL $name: unexpected warnings"
    echo "$out"
    FAILURES=$((FAILURES + 1))
    return
  fi

  echo "PASS $name"
}

run_case "plain" "plain-terminal" ""
run_case "tui-from-plain" "herdr-tui" "" TERM_PROGRAM=herdr HERDR_ENV=1 HERDR_PANE_ID=w1:p1
run_case "tui-from-core" "herdr-tui" "inherited from a hosting" HC_TERMINAL_ID=tX HERDR_ENV=1 TERM_PROGRAM=herdr HERDR_PANE_ID=w1:p1
run_case "core-normal" "herdr-core" "" HC_TERMINAL_ID=tX TERM_PROGRAM=ghostty
run_case "core-leak" "herdr-core" "HERDR_ENV=1 also set" HC_TERMINAL_ID=tX HERDR_ENV=1 TERM_PROGRAM=ghostty
run_case "wsl" "plain-terminal" "WSL environment detected" WSL_DISTRO_NAME=Ubuntu

if [ "$FAILURES" -ne 0 ]; then
  echo "$FAILURES test(s) failed"
  exit 1
fi

echo "all tests passed"
