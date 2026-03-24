# Open-AutoGLM Web UI One-Click Startup Script
$ErrorActionPreference = "Stop"

$ProjectRoot = $PSScriptRoot
$VENV_DIR = Join-Path $ProjectRoot "venv"
$WEB_APP = Join-Path $ProjectRoot "web_app.py"

function Get-PythonCommand {
    $commands = @("python", "python3", "py")
    foreach ($cmd in $commands) {
        try {
            $version = & $cmd --version 2>&1
            if ($LASTEXITCODE -eq 0 -and $version -match "Python (\d+)\.(\d+)") {
                $major = [int]$matches[1]
                $minor = [int]$matches[2]
                if ($major -gt 3 -or ($major -eq 3 -and $minor -ge 10)) {
                    return $cmd
                }
            }
        } catch { continue }
    }
    return $null
}

function Test-VenvExists {
    return Test-Path (Join-Path $VENV_DIR "Scripts\python.exe")
}

function Create-Venv {
    Write-Host "[INFO] Creating virtual environment..." -ForegroundColor Cyan
    $python = Get-PythonCommand
    if (-not $python) {
        Write-Host "[ERROR] Python 3.10+ not found" -ForegroundColor Red
        return $false
    }
    & $python -m venv $VENV_DIR
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERROR] Failed to create virtual environment" -ForegroundColor Red
        return $false
    }
    Write-Host "[OK] Virtual environment created" -ForegroundColor Green
    return $true
}

function Install-Deps {
    Write-Host "[INFO] Installing dependencies..." -ForegroundColor Cyan
    $python = Join-Path $VENV_DIR "Scripts\python.exe"
    & $python -m pip install --upgrade pip -q
    & $python -m pip install flask -q
    if (Test-Path (Join-Path $ProjectRoot "requirements.txt")) {
        & $python -m pip install -r (Join-Path $ProjectRoot "requirements.txt") -q
    }
    Write-Host "[OK] Dependencies installed" -ForegroundColor Green
}

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Open-AutoGLM Web UI" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

if (-not (Test-VenvExists)) {
    if (-not (Create-Venv)) { exit 1 }
    Install-Deps
} else {
    Write-Host "[INFO] Using existing virtual environment" -ForegroundColor Yellow
    Install-Deps
}

Write-Host ""
Write-Host "Starting..." -ForegroundColor Green
Write-Host ""

$python = Join-Path $VENV_DIR "Scripts\python.exe"
& $python $WEB_APP
