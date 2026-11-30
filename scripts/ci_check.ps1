<#
.SYNOPSIS
    Local CI check for Windows PowerShell.

.DESCRIPTION
    Runs backend pytest (45% coverage gate), frontend vitest and frontend build.
    Stops at the first failing step and writes full output to logs\ci_check_<timestamp>.log.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\ci_check.ps1
#>
# NOTE: keep Continue here. On Windows PowerShell 5, native commands (npm/node)
# write warnings to stderr; with ErrorActionPreference=Stop those records would
# abort the script even when the command succeeded. Exit codes are checked below.
$ErrorActionPreference = "Continue"

$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv310\Scripts\python.exe"
$frontend = Join-Path $root "frontend"
$logDir = Join-Path $root "logs"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$log = Join-Path $logDir ("ci_check_" + (Get-Date -Format "yyyyMMdd_HHmmss") + ".log")

if (-not (Test-Path $python)) {
    Write-Host "Python interpreter not found: $python" -ForegroundColor Red
    exit 1
}

function Invoke-Step {
    param(
        [string]$Name,
        [string]$WorkDir,
        [scriptblock]$Action
    )

    Write-Host "==> $Name" -ForegroundColor Cyan
    Push-Location $WorkDir
    try {
        & $Action 2>&1 | Tee-Object -FilePath $log -Append
        $exitCode = $LASTEXITCODE
    }
    finally {
        Pop-Location
    }

    if ($exitCode -ne 0) {
        Write-Host "Step failed: $Name (exit code $exitCode, log: $log)" -ForegroundColor Red
        exit $exitCode
    }
}

Invoke-Step "Backend pytest" $root {
    & $python -m pytest tests -q --log-cli-level=WARNING
}

Invoke-Step "Frontend vitest" $frontend {
    npm run test -- --reporter=dot --pool=forks --poolOptions.forks.singleFork=true
}

Invoke-Step "Frontend build" $frontend {
    npm run build
}

Write-Host "CI check passed. Log: $log" -ForegroundColor Green
