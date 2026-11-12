@echo off
rem Intentionally NOT calling "chcp 65001" here.
rem With UTF-8 code page, Windows returns ENGLISH device names
rem ("Generic USB Hub", "USB Root Hub (USB 3.0)"), which reads worse in a
rem Chinese report. The system default code page keeps names localized, and
rem PowerShell 5.1 still prints Chinese correctly.
rem If Chinese ever shows as garbage on your machine, uncomment the next line:
rem chcp 65001 >nul
setlocal EnableExtensions
title CH340 Driver Diagnostic (Read-Only)

rem All output is deliberately English: this file is meant to be zipped and sent
rem to someone else, and non-ASCII text in a .bat breaks under mismatched code pages.

rem ---------- Switch to this BAT's own directory ----------
rem Note: Start-Process inherits the parent's working directory, it does NOT
rem reset to system32. This cd is for %CD%-dependent tools, and every path below
rem still uses %~dp0 so the location is unambiguous either way.
cd /d "%~dp0"

rem ---------- Admin check ----------
rem fltmc is preferred over "net session": the latter misfires when the Server
rem service is disabled.
set "ISADMIN=0"
fltmc >nul 2>&1
if not errorlevel 1 set "ISADMIN=1"
if "%ISADMIN%"=="0" (
    net session >nul 2>&1
    if not errorlevel 1 set "ISADMIN=1"
)

if "%ISADMIN%"=="0" (
    echo Requesting administrator privileges, please click "Yes" in the UAC prompt...
    powershell -NoProfile -Command "try { Start-Process -FilePath '%~f0' -Verb RunAs -Wait; exit 0 } catch { exit 1 }"
    if errorlevel 1 (
        echo.
        echo [X] Elevation was denied or failed.
        echo     The diagnostic can still run without admin rights -
        echo     two checks ^(test-signing mode, and some driver metadata^) will be skipped.
        echo.
        echo     Run it directly:
        echo       powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0CH340_Diagnostic.ps1"
        echo.
        pause
    )
    exit /b
)

echo ============================================================
echo   CH340 Driver Diagnostic ^(read-only, no system changes^)
echo   Directory: %~dp0
echo ============================================================
echo.

rem ---------- Run the PS1 ----------
rem -NoPause is REQUIRED here: without it the user has to press Enter twice
rem (once inside the script, once for this BAT's own pause).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0CH340_Diagnostic.ps1" -NoPause
set "RC=%errorlevel%"

echo.
echo Exit code: %RC%   ^(0=no problem, 1=warnings, 2=blocking problem, 3=script error^)
echo Logs saved to: %~dp0logs
echo.
pause
endlocal
