@echo off
chcp 65001 >nul
setlocal EnableExtensions
title CH340 Driver Diagnostic (Read-Only)

rem Switch to this BAT directory (it becomes system32 after UAC elevation)
cd /d "%~dp0"

rem ---------- Auto elevate to administrator ----------
net session >nul 2>&1
if %errorlevel% neq 0 (
    echo Requesting administrator privileges, please click "Yes" in the UAC prompt...
    powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

echo ============================================================
echo   CH340 Driver Diagnostic ^(read-only, no system changes^)
echo   Directory: %~dp0
echo ============================================================
echo.

rem ---------- Bypass execution policy and run the PS1 ----------
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0CH340_Diagnostic.ps1"

echo.
echo Done. Logs saved to: %~dp0logs
echo.
pause
endlocal
