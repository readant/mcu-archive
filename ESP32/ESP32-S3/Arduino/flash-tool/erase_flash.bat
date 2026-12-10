@echo off
chcp 65001 >nul
setlocal

:: ========== 修改串口号 ==========
set "PORT=COM7"
:: =================================

echo ======================================
echo ESP32-S3 Flash 全擦除
echo 端口: %PORT%
echo 操作提示：按住BOOT，短按RST，松开RST，保持BOOT直到脚本运行
echo ======================================
echo.

esptool.py --chip esp32s3 --port %PORT% erase_flash

echo.
echo 擦除完成！按RST复位开发板
pause