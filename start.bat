@echo off
chcp 65001 > nul
echo ========================================
echo   Open-AutoGLM Web UI
echo ========================================
echo.
powershell -ExecutionPolicy Bypass -File "%~dp0start.ps1"
pause
