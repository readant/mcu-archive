@echo off
chcp 65001 >nul
setlocal

:: ========== 配置区 ==========
set "PORT=COM7"
set "BAUD=460800"
set "BIN=ESP32_GENERIC_S3-20260824-v1.29.0.bin"
set "OFFSET=0x0"
:: ===========================

echo ======================================
echo ESP32-S3 固件烧录工具
echo PORT: %PORT%
echo BAUD: %BAUD%
echo FILE: %BIN% @ %OFFSET%
echo ======================================
echo.

if not exist "%BIN%" (
    echo [ERROR] 固件 %BIN% 不在当前目录！
    pause
    exit /b 1
)

esptool.py --chip esp32s3 --port %PORT% --baud %BAUD% write_flash -z %OFFSET% %BIN%

echo.
echo 烧录完成！按RST重启
pause