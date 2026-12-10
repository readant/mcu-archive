# ESP32-S3 flash-tool

路径：`ESP32-S3/Arduino/flash-tool`
用途：esptool 一键擦除、烧录 bin 固件，适用于 Arduino 导出 bin / MicroPython 固件烧录。

## 依赖

- Python + esptool：`pip install esptool`
- 串口驱动：CH340 / CH9102
- 数据线：必须支持数据传输，纯充电线无效

## 文件说明

| 文件 | 作用 |
|---|---|
| `erase_flash.bat` | 全片擦除 Flash（解决 filesystem corrupted / PSRAM 配置残留） |
| `flash_bin.bat` | 把当前目录下 `app.bin` 烧到 `0x0` |
| `list_com.ps1` | 列出电脑当前可用的 COM 口 |
| `readme.md` | 本说明 |

## 使用流程

1. 跑 `list_com.ps1`（右键 → 使用 PowerShell 运行），确认板子的 COM 口号。
2. 打开两个 `.bat` 文件，把里面的 `COM5` 改成你自己的口号。
3. **擦除**：按住 BOOT → 短按 RST → 松开 RST → 保持 BOOT 直到脚本开始输出，然后松开 BOOT。运行 `erase_flash.bat`。
4. **烧录**：把要烧的 bin 重命名为 `app.bin` 放在本目录，运行 `flash_bin.bat`。
5. 烧完按 RST 复位，打开 Thonny / Arduino IDE 连接。

## 常见场景

- **MicroPython 刷机**：从 micropython.org 下载对应 ESP32-S3 固件（不带 PSRAM 的板子选 no-PSRAM 版本），重命名为 `app.bin` 放进来直接刷。
- **Arduino 导出 bin**：Arduino IDE → 项目 → 导出已编译的二进制文件，把生成的 `.bin` 改名 `app.bin` 刷入。

## 注意

- 同一只 COM 口不要被 Thonny / 串口助手 / Arduino IDE 同时占用，烧录前关掉它们。
- `flash_bin.bat` 默认单段烧 `0x0`。如果是 bootloader + partition + app 三段式烧录，需要单独加 `write_flash` 命令（Bootloader 一般 `0x0`、分区表 `0x8000`、应用 `0x10000`，具体看 Arduino 编译输出日志）。
- 板子不带 PSRAM 却报 `PSRAM chip is not connected`，说明刷了带 PSRAM 的固件，换 no-PSRAM 版本即可。