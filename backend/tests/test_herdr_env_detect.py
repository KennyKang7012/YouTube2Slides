"""Tests for the project-level herdr-env-detect skill scripts.

The scripts are run with --no-tools so the tests do not depend on installed
Herdr binaries or a running app/server. Cases cover the four environments and
the inherited-HC_* pitfall.
"""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = REPO_ROOT / ".claude" / "skills" / "herdr-env-detect"
BASH_SCRIPT = SKILL_DIR / "scripts" / "detect.sh"
PS_SCRIPT = SKILL_DIR / "scripts" / "detect.ps1"

ENV_KEYS = [
    "HC_TERMINAL_ID",
    "HC_TERMINAL_SOCKET",
    "HC_SCOPE",
    "HERDR_ENV",
    "HERDR_PANE_ID",
    "HERDR_WORKSPACE_ID",
    "HERDR_TAB_ID",
    "TERM_PROGRAM",
    "TERM_PROGRAM_VERSION",
    "WSL_DISTRO_NAME",
    "WSL_INTEROP",
]

CASES = [
    ("plain", {}, "plain-terminal", None),
    (
        "tui-from-plain",
        {"TERM_PROGRAM": "herdr", "HERDR_ENV": "1", "HERDR_PANE_ID": "w1:p1"},
        "herdr-tui",
        None,
    ),
    (
        "tui-from-core",
        {
            "HC_TERMINAL_ID": "tX",
            "HERDR_ENV": "1",
            "TERM_PROGRAM": "herdr",
            "HERDR_PANE_ID": "w1:p1",
        },
        "herdr-tui",
        "inherited from a hosting",
    ),
    (
        "core-normal",
        {"HC_TERMINAL_ID": "tX", "TERM_PROGRAM": "ghostty"},
        "herdr-core",
        None,
    ),
    (
        "core-leak",
        {"HC_TERMINAL_ID": "tX", "HERDR_ENV": "1", "TERM_PROGRAM": "ghostty"},
        "herdr-core",
        "HERDR_ENV=1 also set",
    ),
    (
        "wsl",
        {"WSL_DISTRO_NAME": "Ubuntu"},
        "plain-terminal",
        "WSL environment detected",
    ),
]


def _find_bash():
    """Prefer Git Bash on Windows; System32\\bash.exe is WSL and cannot run
    a C:\\... script path directly."""
    candidates = []
    if os.name == "nt":
        program_files = os.environ.get("ProgramFiles", r"C:\Program Files")
        candidates.extend(
            [
                Path(program_files) / "Git" / "bin" / "bash.exe",
                Path(program_files) / "Git" / "usr" / "bin" / "bash.exe",
            ]
        )
    found = shutil.which("bash")
    if found:
        candidates.append(Path(found))
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    return None


def _clean_env(overrides):
    drop = {key.lower() for key in ENV_KEYS}
    env = {k: v for k, v in os.environ.items() if k.lower() not in drop}
    env.update(overrides)
    return env


def _assert_result(proc, expected_environment, warning):
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)

    assert data["environment"] == expected_environment
    assert data["in_core_terminal"] is (
        expected_environment in {"herdr-core", "herdr-app-core"}
    )
    assert data["in_tui_pane"] is (expected_environment == "herdr-tui")
    assert isinstance(data["wsl_detected"], bool)
    assert data["hc_available"] is None  # --no-tools

    warnings = data.get("warnings", [])
    if warning:
        assert any(warning in item for item in warnings), warnings
    else:
        assert warnings == []


@pytest.mark.parametrize("name,overrides,expected,warning", CASES)
def test_detect_bash(name, overrides, expected, warning):
    bash = _find_bash()
    if not bash:
        pytest.skip("bash not available")

    proc = subprocess.run(
        [bash, BASH_SCRIPT.as_posix(), "--json", "--no-tools"],
        cwd=REPO_ROOT,
        env=_clean_env(overrides),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    _assert_result(proc, expected, warning)


@pytest.mark.parametrize("name,overrides,expected,warning", CASES)
def test_detect_powershell(name, overrides, expected, warning):
    shell = shutil.which("pwsh") or shutil.which("powershell")
    if not shell:
        pytest.skip("PowerShell not available")

    proc = subprocess.run(
        [shell, "-NoProfile", "-File", str(PS_SCRIPT), "-Json", "-NoTools"],
        cwd=REPO_ROOT,
        env=_clean_env(overrides),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    _assert_result(proc, expected, warning)
