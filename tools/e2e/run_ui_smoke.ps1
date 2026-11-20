# Frontend UI smoke runner (ASCII only for Windows PowerShell 5.1 compatibility)
#
# Starts backend (8000) and frontend (5173), waits until ready, runs ui_smoke.py,
# then stops only the processes it started. Existing services are reused.
#
# Usage:
#   powershell -NoProfile -ExecutionPolicy Bypass -File tools\e2e\run_ui_smoke.ps1
#   powershell -NoProfile -ExecutionPolicy Bypass -File tools\e2e\run_ui_smoke.ps1 -SkipServers
#   powershell -NoProfile -ExecutionPolicy Bypass -File tools\e2e\run_ui_smoke.ps1 -Out screenshots-smoke

param(
    [string]$BaseUrl = "http://127.0.0.1:5173",
    [string]$ApiBase = "http://127.0.0.1:8000",
    [switch]$SkipServers,
    [string]$Out = "screenshots"
)

$ErrorActionPreference = "Stop"
$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$python = Join-Path $root ".venv310\Scripts\python.exe"
$logs = Join-Path $root "logs"
New-Item -ItemType Directory -Force -Path $logs | Out-Null

function Test-Url([string]$url) {
    # Always use curl.exe to avoid PowerShell alias prompts
    $code = curl.exe -s -o NUL -w "%{http_code}" --max-time 5 $url
    return $code -eq "200"
}

function Get-PortOwner([int]$port) {
    $conn = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($conn) { return $conn.OwningProcess }
    return $null
}

$startedBackend = $null
$startedFrontend = $null
$exitCode = 1

try {
    if (-not (Test-Path $python)) {
        throw "Python interpreter not found: $python"
    }

    if (-not $SkipServers) {
        if (-not (Test-Url "$ApiBase/health")) {
            Write-Host "[e2e] starting backend $ApiBase"
            $startedBackend = Start-Process -FilePath $python -ArgumentList "-m", "uvicorn", "api.main:app", "--host", "127.0.0.1", "--port", "8000" -WorkingDirectory $root -PassThru -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logs "e2e_backend.out.log") -RedirectStandardError (Join-Path $logs "e2e_backend.err.log")
        } else {
            Write-Host "[e2e] backend already running, reuse"
        }

        if (-not (Test-Url "$BaseUrl/")) {
            Write-Host "[e2e] starting frontend $BaseUrl"
            $startedFrontend = Start-Process -FilePath "npm.cmd" -ArgumentList "run", "dev" -WorkingDirectory (Join-Path $root "frontend") -PassThru -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logs "e2e_frontend.out.log") -RedirectStandardError (Join-Path $logs "e2e_frontend.err.log")
        } else {
            Write-Host "[e2e] frontend already running, reuse"
        }

        $deadline = (Get-Date).AddSeconds(120)
        while ((Get-Date) -lt $deadline) {
            $backendReady = Test-Url "$ApiBase/health"
            $frontendReady = Test-Url "$BaseUrl/"
            if ($backendReady -and $frontendReady) { break }
            Start-Sleep -Seconds 2
        }
        if (-not (Test-Url "$ApiBase/health")) { throw "backend not ready in 120s, see logs/e2e_backend.err.log" }
        if (-not (Test-Url "$BaseUrl/")) { throw "frontend not ready in 120s, see logs/e2e_frontend.err.log" }
    }

    & $python (Join-Path $PSScriptRoot "ui_smoke.py") --base-url $BaseUrl --api-base $ApiBase --out $Out
    $exitCode = $LASTEXITCODE
}
catch {
    Write-Host "[e2e] failed: $_" -ForegroundColor Red
    $exitCode = 1
}
finally {
    # Stop only processes started by this script (resolve real listener by port)
    if ($startedFrontend) {
        $owner = Get-PortOwner 5173
        if ($owner) { Stop-Process -Id $owner -Force -ErrorAction SilentlyContinue }
    }
    if ($startedBackend) {
        $owner = Get-PortOwner 8000
        if ($owner) { Stop-Process -Id $owner -Force -ErrorAction SilentlyContinue }
    }
}

exit $exitCode
