# Full regression entry point (ASCII only for Windows PowerShell 5.1)
#
# Runs in order and stops at the first failure:
#   1. backend pytest (with coverage from pytest.ini)
#   2. frontend typecheck (vue-tsc)
#   3. frontend unit tests (vitest)
#   4. production build (vite build)
#   5. UI smoke (Playwright, starts/stops backend + frontend itself)
#
# Usage:
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\verify_all.ps1
#   ... -SkipE2E
#   ... -SkipBuild

param(
    [switch]$SkipE2E,
    [switch]$SkipBuild
)

$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
$logs = Join-Path $root "logs"
$python = Join-Path $root ".venv310\Scripts\python.exe"
$frontend = Join-Path $root "frontend"
New-Item -ItemType Directory -Force -Path $logs | Out-Null

$results = @()
$overall = 0

function Invoke-Step {
    param(
        [string]$Name,
        [scriptblock]$Action,
        [string]$LogFile
    )

    Write-Host ""
    Write-Host "===== $Name =====" -ForegroundColor Cyan
    $started = Get-Date

    # Native tools write warnings to stderr; do not turn them into terminating errors,
    # rely on $LASTEXITCODE for pass/fail.
    $previousPreference = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        & $Action 2>&1 | Tee-Object -FilePath $LogFile | Out-Host
        $code = $LASTEXITCODE
    }
    finally {
        $ErrorActionPreference = $previousPreference
    }
    $elapsed = [math]::Round(((Get-Date) - $started).TotalSeconds, 1)

    $script:results += [pscustomobject]@{
        Step     = $Name
        ExitCode = $code
        Seconds  = $elapsed
        Log      = $LogFile
    }

    if ($code -ne 0) {
        Write-Host "[verify] FAILED: $Name (exit $code), see $LogFile" -ForegroundColor Red
        return $false
    }

    Write-Host "[verify] OK: $Name (${elapsed}s)" -ForegroundColor Green
    return $true
}

try {
    if (-not (Test-Path $python)) {
        throw "Python interpreter not found: $python"
    }

    $ok = Invoke-Step -Name "backend pytest" -LogFile (Join-Path $logs "verify_pytest.log") -Action {
        & $python -m pytest -q
    }
    if (-not $ok) { $overall = 1; throw "pytest failed" }

    Push-Location $frontend
    try {
        $ok = Invoke-Step -Name "frontend typecheck" -LogFile (Join-Path $logs "verify_typecheck.log") -Action {
            npm run typecheck
        }
        if (-not $ok) { $overall = 1; throw "typecheck failed" }

        $ok = Invoke-Step -Name "frontend unit tests" -LogFile (Join-Path $logs "verify_vitest.log") -Action {
            npm run test
        }
        if (-not $ok) { $overall = 1; throw "vitest failed" }

        if (-not $SkipBuild) {
            $ok = Invoke-Step -Name "frontend build" -LogFile (Join-Path $logs "verify_build.log") -Action {
                npm run build
            }
            if (-not $ok) { $overall = 1; throw "build failed" }
        }
    }
    finally {
        Pop-Location
    }

    if (-not $SkipE2E) {
        $ok = Invoke-Step -Name "ui smoke (e2e)" -LogFile (Join-Path $logs "verify_ui_smoke.log") -Action {
            & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $root "tools\e2e\run_ui_smoke.ps1")
        }
        if (-not $ok) { $overall = 1; throw "ui smoke failed" }
    }
}
catch {
    Write-Host "[verify] stopped: $_" -ForegroundColor Red
    if ($overall -eq 0) { $overall = 1 }
}
finally {
    Write-Host ""
    Write-Host "===== summary =====" -ForegroundColor Cyan
    $results | Format-Table -AutoSize | Out-String | Write-Host
    if ($overall -eq 0) {
        Write-Host "[verify] ALL PASSED" -ForegroundColor Green
    } else {
        Write-Host "[verify] FAILED" -ForegroundColor Red
    }
    $results | ConvertTo-Json -Depth 3 | Set-Content -Path (Join-Path $logs "verify_summary.json") -Encoding UTF8
}

exit $overall
