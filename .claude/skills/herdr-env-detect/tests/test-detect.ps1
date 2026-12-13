# Self-test for detect.ps1. Uses -NoTools so results do not depend on installed
# Herdr binaries or a running app/server.

$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $PSScriptRoot
$detect = Join-Path $root 'scripts/detect.ps1'
$names = @(
    'HC_TERMINAL_ID', 'HC_TERMINAL_SOCKET', 'HC_SCOPE',
    'HERDR_ENV', 'HERDR_PANE_ID', 'HERDR_WORKSPACE_ID', 'HERDR_TAB_ID',
    'TERM_PROGRAM', 'TERM_PROGRAM_VERSION',
    'WSL_DISTRO_NAME', 'WSL_INTEROP'
)
$failures = 0

function Invoke-Case([string]$Name, [string]$Expected, [string]$Warning, [hashtable]$Vars) {
    $script:saved = @{}
    foreach ($n in $script:names) {
        $script:saved[$n] = [Environment]::GetEnvironmentVariable($n, 'Process')
    }

    try {
        foreach ($n in $script:names) {
            [Environment]::SetEnvironmentVariable($n, $null, 'Process')
        }
        foreach ($k in $Vars.Keys) {
            [Environment]::SetEnvironmentVariable($k, $Vars[$k], 'Process')
        }

        $text = & $script:detect -Json -NoTools | Out-String
        $obj = $text | ConvertFrom-Json

        if ($obj.environment -ne $Expected) {
            Write-Output "FAIL ${Name}: expected environment $Expected, got $($obj.environment)"
            Write-Output $text
            $script:failures++
            return
        }

        $items = @($obj.warnings)
        if ($Warning) {
            if (-not (($items -join ' ') -like "*$Warning*")) {
                Write-Output "FAIL ${Name}: missing warning: $Warning"
                Write-Output $text
                $script:failures++
                return
            }
        } elseif ($items.Count -ne 0) {
            Write-Output "FAIL ${Name}: unexpected warnings"
            Write-Output $text
            $script:failures++
            return
        }

        Write-Output "PASS $Name"
    } finally {
        foreach ($n in $script:names) {
            [Environment]::SetEnvironmentVariable($n, $script:saved[$n], 'Process')
        }
    }
}

Invoke-Case 'plain' 'plain-terminal' '' @{}
Invoke-Case 'tui-from-plain' 'herdr-tui' '' @{
    TERM_PROGRAM = 'herdr'; HERDR_ENV = '1'; HERDR_PANE_ID = 'w1:p1'
}
Invoke-Case 'tui-from-core' 'herdr-tui' 'inherited from a hosting' @{
    HC_TERMINAL_ID = 'tX'; HERDR_ENV = '1'; TERM_PROGRAM = 'herdr'; HERDR_PANE_ID = 'w1:p1'
}
Invoke-Case 'core-normal' 'herdr-core' '' @{
    HC_TERMINAL_ID = 'tX'; TERM_PROGRAM = 'ghostty'
}
Invoke-Case 'core-leak' 'herdr-core' 'HERDR_ENV=1 also set' @{
    HC_TERMINAL_ID = 'tX'; HERDR_ENV = '1'; TERM_PROGRAM = 'ghostty'
}
Invoke-Case 'wsl' 'plain-terminal' 'WSL environment detected' @{
    WSL_DISTRO_NAME = 'Ubuntu'
}

if ($failures -ne 0) {
    Write-Output "$failures test(s) failed"
    exit 1
}

Write-Output 'all tests passed'
