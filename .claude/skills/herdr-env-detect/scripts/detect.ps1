param(
    [switch]$Json,
    [switch]$Verify,
    [switch]$NoTools
)

# herdr-env-detect: detect the current Herdr environment.
# Read-only: never starts or stops a server and never modifies files.

$ErrorActionPreference = 'SilentlyContinue'

function Get-NullIfEmpty([string]$Value) {
    if ([string]::IsNullOrEmpty($Value)) { return $null }
    return $Value
}

function Test-Command([string]$Name) {
    return [bool](Get-Command $Name -ErrorAction SilentlyContinue)
}

function Get-FirstLine([string]$Command, [string[]]$Arguments) {
    $out = & $Command @Arguments 2>&1 | Select-Object -First 1
    if ($null -eq $out) { return '' }
    return $out.ToString()
}

function Format-Value($Value) {
    if ($null -eq $Value) { return 'unknown' }
    if ($Value -is [bool]) { return $Value.ToString().ToLower() }
    return [string]$Value
}

$hcTerminal = $env:HC_TERMINAL_ID
$hcSocket = $env:HC_TERMINAL_SOCKET
$hcScope = $env:HC_SCOPE
$herdrEnv = $env:HERDR_ENV
$herdrPane = $env:HERDR_PANE_ID
$herdrWorkspace = $env:HERDR_WORKSPACE_ID
$herdrTab = $env:HERDR_TAB_ID
$termProgram = $env:TERM_PROGRAM
$termProgramVersion = $env:TERM_PROGRAM_VERSION

$wslDetected = $false
if (-not [string]::IsNullOrEmpty($env:WSL_DISTRO_NAME) -or -not [string]::IsNullOrEmpty($env:WSL_INTEROP)) {
    $wslDetected = $true
} elseif (Test-Path '/proc/version') {
    $procVersion = Get-Content '/proc/version' -Raw -ErrorAction SilentlyContinue
    if ($procVersion -match 'microsoft|wsl') { $wslDetected = $true }
}

$inTui = $false
$inCore = $false

if ($herdrEnv -eq '1' -and $termProgram -eq 'herdr') {
    $inTui = $true
} elseif ([string]::IsNullOrEmpty($hcTerminal) -and $herdrEnv -eq '1') {
    $inTui = $true
} elseif (-not [string]::IsNullOrEmpty($hcTerminal)) {
    $inCore = $true
}

$hcAvailable = $null
$herdrAvailable = $null
$herdrAppAvailable = $null
$herdrAppRunning = $null
$hcVersion = $null
$coreRunning = $null
$herdrVersion = $null
$tuiServerRunning = $null
$herdrAppVersion = $null

if (-not $NoTools) {
    $hcAvailable = Test-Command 'hc'
    $herdrAvailable = Test-Command 'herdr'
    $herdrAppAvailable = Test-Command 'herdr-app'

    if ($inCore -or $Verify) {
        if ($herdrAppAvailable -eq $true) {
            & herdr-app status 2>&1 | Out-Null
            $herdrAppRunning = ($LASTEXITCODE -eq 0)
        }
    }

    if ($Verify) {
        if ($hcAvailable -eq $true) {
            $hcVersion = Get-FirstLine 'hc' @('--version')
            & hc server status 2>&1 | Out-Null
            $coreRunning = ($LASTEXITCODE -eq 0)
        }
        if ($herdrAvailable -eq $true) {
            $herdrVersion = Get-FirstLine 'herdr' @('--version')
            $herdrStatusText = (& herdr status 2>&1 | Out-String)
            $tuiServerRunning = ($herdrStatusText -match 'status:\s*running')
        }
        if ($herdrAppAvailable -eq $true) {
            $herdrAppVersion = Get-FirstLine 'herdr-app' @('--version')
        }
    }
}

$environment = 'plain-terminal'
if ($inTui) {
    $environment = 'herdr-tui'
} elseif ($inCore) {
    if ($herdrAppRunning -eq $true) {
        $environment = 'herdr-app-core'
    } else {
        $environment = 'herdr-core'
    }
}

$warnings = New-Object System.Collections.Generic.List[string]

if ($inTui -and -not [string]::IsNullOrEmpty($hcTerminal)) {
    $warnings.Add('HC_TERMINAL_ID inherited from a hosting herdr-core terminal; it does not identify this TUI pane.')
}
if ($inTui -and $termProgram -ne 'herdr') {
    $warnings.Add('TUI detected via HERDR_ENV fallback; TERM_PROGRAM is not ''herdr''.')
}
if ($inCore -and $herdrEnv -eq '1') {
    $warnings.Add('HERDR_ENV=1 also set; verify TUI/core lineage with TERM_PROGRAM.')
}
if ($inCore -and -not [string]::IsNullOrEmpty($termProgram) -and $termProgram -ne 'ghostty') {
    $warnings.Add('TERM_PROGRAM is not ''ghostty''; core identity may be inherited or overridden.')
}
if (-not $NoTools -and $inCore -and $hcAvailable -eq $false) {
    $warnings.Add('HC_TERMINAL_ID is set but ''hc'' is not in PATH.')
}
if (-not $NoTools -and $inTui -and $herdrAvailable -eq $false) {
    $warnings.Add('HERDR_ENV=1 but ''herdr'' is not in PATH.')
}
if (-not $NoTools -and $Verify -and $herdrAppRunning -eq $true -and -not $inCore -and -not $inTui) {
    $warnings.Add('Herdr App is running but this process is not in a herdr-core terminal.')
}
if ($wslDetected) {
    $warnings.Add('WSL environment detected; Windows host HC_*/HERDR_* variables are not inherited. Use the PowerShell detector on Windows, or Git Bash for the Windows terminal identity.')
}

if ($Json) {
    $result = [ordered]@{
        environment          = $environment
        in_core_terminal     = $inCore
        in_tui_pane          = $inTui
        terminal_id          = (Get-NullIfEmpty $hcTerminal)
        pane_id              = (Get-NullIfEmpty $herdrPane)
        workspace_id         = (Get-NullIfEmpty $herdrWorkspace)
        tab_id               = (Get-NullIfEmpty $herdrTab)
        term_program         = (Get-NullIfEmpty $termProgram)
        term_program_version = (Get-NullIfEmpty $termProgramVersion)
        wsl_detected         = $wslDetected
        hc_available         = $hcAvailable
        herdr_available      = $herdrAvailable
        herdr_app_available  = $herdrAppAvailable
        herdr_app_running    = $herdrAppRunning
        hc_version           = (Get-NullIfEmpty $hcVersion)
        core_running         = $coreRunning
        herdr_version        = (Get-NullIfEmpty $herdrVersion)
        tui_server_running   = $tuiServerRunning
        herdr_app_version    = (Get-NullIfEmpty $herdrAppVersion)
        warnings             = @($warnings)
    }
    $result | ConvertTo-Json -Compress
    exit 0
}

Write-Output "environment: $environment"
Write-Output "in_core_terminal: $(Format-Value $inCore)"
Write-Output "in_tui_pane: $(Format-Value $inTui)"
Write-Output "terminal_id: $(Format-Value $hcTerminal)"
Write-Output "pane_id: $(Format-Value $herdrPane)"
Write-Output "workspace_id: $(Format-Value $herdrWorkspace)"
Write-Output "tab_id: $(Format-Value $herdrTab)"
Write-Output "term_program: $(Format-Value $termProgram)"
Write-Output "term_program_version: $(Format-Value $termProgramVersion)"
Write-Output "wsl_detected: $(Format-Value $wslDetected)"
Write-Output "hc_available: $(Format-Value $hcAvailable)"
Write-Output "herdr_available: $(Format-Value $herdrAvailable)"
Write-Output "herdr_app_available: $(Format-Value $herdrAppAvailable)"
Write-Output "herdr_app_running: $(Format-Value $herdrAppRunning)"
if ($null -ne $hcVersion) { Write-Output "hc_version: $hcVersion" }
if ($null -ne $coreRunning) { Write-Output "core_running: $(Format-Value $coreRunning)" }
if ($null -ne $herdrVersion) { Write-Output "herdr_version: $herdrVersion" }
if ($null -ne $tuiServerRunning) { Write-Output "tui_server_running: $(Format-Value $tuiServerRunning)" }
if ($null -ne $herdrAppVersion) { Write-Output "herdr_app_version: $herdrAppVersion" }

if ($warnings.Count -eq 0) {
    Write-Output 'warnings: none'
} else {
    Write-Output 'warnings:'
    foreach ($w in $warnings) { Write-Output "  - $w" }
}
