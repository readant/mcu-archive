---
title: 第8章 menuconfig菜单配置
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - menuconfig
aliases:
  - menuconfig菜单配置
  - Kconfig配置
---

# 第8章 menuconfig菜单配置

> [!tip] 本章导读
> 本章介绍 ESP-IDF 的 menuconfig 图形化配置系统，包括常用配置项、sdkconfig 文件说明以及配置的保存与恢复技巧。menuconfig 是定制 ESP32-S3 行为的重要工具。

## 1. menuconfig 是什么

menuconfig 是 ESP-IDF 基于 ==Kconfig== 系统的图形化配置界面，允许开发者通过交互式菜单来配置 SDK 和组件的各种参数，而无需手动编辑配置文件。

### 1.1 Kconfig 简介

Kconfig 是 Linux 内核使用的配置系统，被 ESP-IDF 采用。其特点：
- 提供终端图形化配置界面
- 支持配置项的依赖关系和条件显示
- 自动生成 `sdkconfig` 配置文件
- 支持默认值和范围限制

### 1.2 运行 menuconfig

```bash
# 进入工程目录
cd ~/esp/my_project

# 打开 menuconfig 配置界面
idf.py menuconfig
```

打开后显示如下界面：

```
    *** ESP-IDF Configuration ***
    ┌──────────────────────────────────────────────────────────────────┐
    │  Top Level →                                                     │
    │    Flash size (4 MB)  --->                                       │
    │    Flash base address (0x0)  --->                                │
    │    Flash SPI mode (DIO)  --->                                    │
    │    ...                                                           │
    │                                                                  │
    │    <Select>    <Exit>    <Help>                                  │
    └──────────────────────────────────────────────────────────────────┘
```

> [!note] 操作说明
> - 上下方向键：移动选择
> - Enter / 右方向键：进入子菜单
> - Esc / 左方向键：返回上级菜单
> - 空格 / Y：选中/取消选中
> - `/`：搜索配置项
> - `?`：查看帮助信息
> - 按 `Q` 或选择 `<Save>` 保存并退出

## 2. 常用配置项

### 2.1 Serial flasher config（Flash 配置）

路径：`Top → Serial flasher config`

| 配置项 | 说明 | 推荐值 |
|--------|------|--------|
| Flash size | SPI Flash 大小 | 根据开发板选择（通常 4MB 或 8MB） |
| Flash base address | Flash 基地址 | 0x0（默认） |
| Flash SPI mode | SPI 模式 | DIO（默认） |
| Flash SPI speed | SPI 速度 | 40 MHz 或 80 MHz |
| Flasher config | 烧录器配置 | 默认 |

> [!warning] Flash 大小必须匹配
> ==Flash size 必须与开发板实际 Flash 芯片大小一致==，否则可能导致烧录失败或运行异常。正点原子 ESP32-S3 开发板通常使用 8MB 或 16MB Flash。

### 2.2 Partition Table（分区表配置）

路径：`Top → Partition Table`

| 配置项 | 说明 |
|--------|------|
| Partition Table | 选择分区表类型（Single/OTA/Custom） |
| Custom partition table CSV file | 自定义分区表文件路径 |

详见 [[07-分区表]]。

### 2.3 Component config（组件配置）

路径：`Top → Component config`

这是最常用的配置区域，包含大量子选项：

#### ESP32-S3 Specific

```
Component config → ESP32-S3 specific
    ├── Maximum SPI speed for flash & PSRAM  (80 MHz)
    ├── SPI Flash & PSRAM →
    │   ├── SPI Flash mode (DIO)
    │   ├── PSRAM →
    │   │   ├── Enable PSRAM
    │   │   ├── PSRAM clock & cs (80M, cs=0)
    │   │   └── PSRAM size (8MB)
    │   └── ...
    └── ...
```

#### Log output（日志配置）

```
Component config → Log output
    ├── Default log verbosity (Info)     # 默认日志级别
    ├── Maximum log verbosity (Verbose)  # 最大日志级别
    └── Log timestamps (Enable time in logs)
```

#### FreeRTOS

```
Component config → FreeRTOS
    ├── Kernel →
    │   ├── FreeRTOS tick rate (1000 Hz)
    │   ├── Number of priority levels (32)
    │   └── ...
    └── Hook functions →
        ├── Enable FreeRTOS to collect run-time stats
        └── ...
```

#### Wi-Fi

```
Component config → Wi-Fi
    ├── WiFi band (2.4 GHz)
    ├── WiFi TX buffer number (16)
    ├── WiFi RX buffer number (32)
    └── WiFi enable WiFi TX queue
```

#### Bluetooth

```
Component config → Bluetooth
    ├── Bluetooth →
    │   ├── Bluetooth Host (NimBLE - BLE only)
    │   ├── Bluetooth Controller (BLE)
    │   └── ...
    └── Bluedroid Enable →
        └── ...
```

### 2.4 Bootloader config（Bootloader 配置）

路径：`Top → Bootloader config`

| 配置项 | 说明 |
|--------|------|
| Bootloader log level | Bootloader 日志级别 |
| Bootloader VDD_SPI voltage | VDD_SPI 电压（1.8V / 3.3V） |
| Secure boot | 安全启动配置 |
| Flash encryption | Flash 加密配置 |

> [!important] 安全启动和 Flash 加密
> ==安全启动（Secure Boot）== 和 ==Flash 加密（Flash Encryption）== 是 ESP32-S3 的重要安全特性。一旦启用，无法轻易关闭。开发阶段不建议启用，产品发布时再配置。

## 3. sdkconfig 文件说明

### 3.1 文件格式

`sdkconfig` 是 menuconfig 生成的配置文件，格式为 `CONFIG_XXX=Y/N/值`：

```ini
# sdkconfig（节选）
CONFIG_IDF_TARGET="esp32s3"
CONFIG_IDF_TARGET_ESP32S3=y

CONFIG_ESPTOOLPY_FLASHSIZE_4MB=y
CONFIG_ESPTOOLPY_AFTER_FLASH="hard_reset"
CONFIG_ESPTOOLPY_BEFORE="default_reset"

CONFIG_PARTITION_TABLE_SINGLE_APP=y
CONFIG_PARTITION_TABLE_CUSTOM_FILENAME="partitions.csv"

CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ_240=y
CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ=240

CONFIG_LOG_DEFAULT_LEVEL_INFO=y
CONFIG_LOG_MAXIMUM_LEVEL_DEBUG=y

CONFIG_FREERTOS_HZ=1000
CONFIG_FREERTOS_TASK_STACK_DEPTH=3584
```

### 3.2 sdkconfig 的层级

```
sdkconfig.defaults          # 最低优先级（版本控制用）
sdkconfig.defaults.debug    # 环境特定默认值
sdkconfig.old               # 上一次配置备份
sdkconfig                   # 当前配置（最高优先级）
```

> [!warning] 不要手动编辑 sdkconfig
> 虽然 `sdkconfig` 是纯文本文件，但==不建议手动编辑==。应通过 `idf.py menuconfig` 修改配置，确保配置的一致性和正确性。

## 4. 配置的保存与恢复

### 4.1 保存配置

在 menuconfig 中按 `Q` 或选择 `<Save>` 即可保存。配置会写入工程目录下的 `sdkconfig` 文件。

### 4.2 恢复默认配置

```bash
# 删除 sdkconfig，恢复默认
rm sdkconfig sdkconfig.old
idf.py reconfigure

# 或使用 menuconfig 中的 <Load> → Minimal config
```

### 4.3 使用 sdkconfig.defaults

将公共配置放入 `sdkconfig.defaults`，提交到版本控制：

```ini
# sdkconfig.defaults
CONFIG_ESPTOOLPY_FLASHSIZE_8MB=y
CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ_240=y
CONFIG_LOG_DEFAULT_LEVEL_INFO=y
CONFIG_PARTITION_TABLE_SINGLE_APP=y
```

其他开发者克隆项目后，执行 `idf.py reconfigure` 即可应用这些默认配置。

### 4.4 配置差异对比

```bash
# 查看当前配置与默认配置的差异
idf.py menuconfig  # 在界面中按 / 搜索 diff
```

### 4.5 导出配置为头文件

menuconfig 会自动生成 `build/config/sdkconfig.h`，可以在代码中使用配置值：

```c
#include "sdkconfig.h"

void app_main(void)
{
    printf("CPU Frequency: %d MHz\n", CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ);
    printf("Flash Size: %s\n", CONFIG_ESPTOOLPY_FLASHSIZE_4MB ? "4MB" : "Other");
}
```

## 5. 常用配置技巧

### 5.1 搜索功能

在 menuconfig 中按 `/` 可以搜索配置项：

```
Search Configuration Parameter
  Search: PSRAM
  ┌───────────────────────────────────────────────────────────┐
  │ Symbol: CONFIG_SPIRAM                                     │
  │ Prompt: Enable PSRAM                                      │
  │ Defined at: /components/esp_hw_support/Kconfig:xxx        │
  │ Location:                                                 │
  │   → Component config                                      │
  │     → ESP32-S3 specific                                   │
  │       → SPI Flash & PSRAM                                 │
  │         → PSRAM                                           │
  │           → Enable PSRAM                                  │
  └───────────────────────────────────────────────────────────┘
```

### 5.2 常用配置项速查

| 搜索关键词 | 配置项 | 说明 |
|------------|--------|------|
| PSRAM | `CONFIG_SPIRAM` | 启用外部 PSRAM |
| CPU_FREQ | `CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ` | CPU 频率 |
| LOG_LEVEL | `CONFIG_LOG_DEFAULT_LEVEL` | 默认日志级别 |
| WIFI_SSID | `CONFIG_WIFI_SSID` | Wi-Fi SSID（自定义） |
| BLE | `CONFIG_BT_ENABLED` | 启用蓝牙 |
| OTA | `CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE` | 启用 OTA 回滚 |
| MONITOR_BAUD | `CONFIG_ESP_CONSOLE_UART_BAUDRATE` | 控制台串口波特率 |
| HEAP_POISONING | `CONFIG_HEAP_POISONING_COMPREHENSIVE` | 堆内存检测 |

### 5.3 PSRAM 配置

如果开发板带有 PSRAM（如正点原子 ESP32-S3 开发板），需要启用 PSRAM：

```
Top → Component config → ESP32-S3 specific → SPI Flash & PSRAM
    → PSRAM → Enable PSRAM → y
    → PSRAM clock & cs → 80M, cs=0（根据开发板选择）
    → PSRAM size → 8MB（根据实际芯片选择）
```

> [!important] PSRAM 使用注意事项
> - 启用 PSRAM 后，可以使用 `CONFIG_SPIRAM` 宏判断是否启用
> - PSRAM 中的数据访问速度比内部 SRAM ==慢==
> - DMA 操作==不能直接访问 PSRAM==，需要先拷贝到内部 SRAM
> - 大量使用 PSRAM 的数据结构（如大数组、图像缓冲区）应使用 `malloc_caps()` 分配

### 5.4 调试配置

开发阶段推荐的调试配置：

```ini
# sdkconfig.defaults.debug
CONFIG_LOG_DEFAULT_LEVEL_DEBUG=y
CONFIG_LOG_MAXIMUM_LEVEL_VERBOSE=y
CONFIG_HEAP_POISONING_COMPREHENSIVE=y
CONFIG_FREERTOS_CHECK_STACKOVERFLOW_CANARY=y
CONFIG_ESP_COREDUMP_ENABLE_TO_FLASH=y
CONFIG_ESP_COREDUMP_DATA_FORMAT_ELF=y
CONFIG_ESP_SYSTEM_PANIC_PRINT_REBOOT=y
```

> [!tip] 生产环境配置
> 发布版本应使用以下配置：
> - 日志级别设为 `INFO` 或 `WARNING`
> - 关闭堆内存检测（`HEAP_POISONING_NONE`）
> - 启用安全启动和 Flash 加密
> - 设置 `CONFIG_ESP_SYSTEM_PANIC_HOLD`（死机时保持，便于排查）

## 6. 自定义 Kconfig 选项

### 6.1 在组件中添加 Kconfig

在组件目录下创建 `Kconfig` 文件：

```kconfig
# components/my_sensor/Kconfig
menu "My Sensor Configuration"

    config MY_SENSOR_I2C_ADDR
        hex "I2C Address"
        default 0x48
        range 0x40 0x4F
        help
            I2C address of the sensor.

    config MY_SENSOR_SAMPLE_RATE
        int "Sample Rate (Hz)"
        default 10
        range 1 1000
        help
            Sampling rate in Hz.

    config MY_SENSOR_ENABLE_FILTER
        bool "Enable Data Filter"
        default y
        help
            Enable software data filtering.

endmenu
```

### 6.2 在代码中使用自定义配置

```c
#include "sdkconfig.h"
#include "esp_log.h"

static const char *TAG = "SENSOR";

void sensor_init(void)
{
    ESP_LOGI(TAG, "I2C Address: 0x%02x", CONFIG_MY_SENSOR_I2C_ADDR);
    ESP_LOGI(TAG, "Sample Rate: %d Hz", CONFIG_MY_SENSOR_SAMPLE_RATE);

#if CONFIG_MY_SENSOR_ENABLE_FILTER
    ESP_LOGI(TAG, "Data filter enabled");
#else
    ESP_LOGI(TAG, "Data filter disabled");
#endif
}
```

---

## 导航

- 上一篇：[[07-分区表]]
- 下一篇：[[09-IDF组件注册表]]
