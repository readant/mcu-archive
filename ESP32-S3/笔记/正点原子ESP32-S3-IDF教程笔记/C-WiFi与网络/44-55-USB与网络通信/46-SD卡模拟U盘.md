---
title: 第46章 SD卡模拟U盘
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - USB
  - MSC
  - SD卡
  - 读卡器
aliases:
  - SD卡模拟U盘
  - SD卡读卡器
  - USB Card Reader
---

# 第46章 SD卡模拟U盘/读卡器

## 概述

本章介绍如何将ESP32-S3连接的 ==SD卡== 通过USB接口暴露为U盘/读卡器，使PC可以直接读写SD卡中的文件。与Flash模拟U盘不同，SD卡模拟U盘使用的是 ==外部SD卡== 作为存储介质，具有更大的容量和更好的读写性能。

## 核心知识点

### 1. SD卡通过USB作为读卡器使用

SD卡模拟U盘的工作原理：

```
PC（USB Host）
    |
    v  USB总线
+------------------+
|  ESP32-S3        |
|  (USB Device)    |
+------------------+
|  TinyUSB MSC     |
|  Class Driver    |
+------------------+
|  FATFS           |
|  文件系统        |
+------------------+
|  SD卡驱动        |
|  (SPI/SDMMC)     |
+------------------+
    |
    v
+----------+
|   SD卡    |
| (存储介质)|
+----------+
```

### 2. USB Device模式

在本章中，ESP32-S3作为 ==USB Device== 工作：

- ESP32-S3通过USB接口连接到PC
- PC作为USB Host，识别ESP32-S3为一个存储设备
- PC可以像使用普通读卡器一样操作SD卡

> [!important] 与USB Host模式的区别
> - ==USB Device模式==（本章）：ESP32-S3作为从设备，PC作为主设备
> - ==USB Host模式==：ESP32-S3作为主设备，可以连接U盘等设备
> - 两种模式使用不同的硬件引脚和软件配置

### 3. FAT文件系统共享

SD卡模拟U盘涉及一个关键问题：==FAT文件系统的共享访问==。

| 场景 | 说明 |
|------|------|
| 仅USB访问 | PC通过USB读写SD卡，ESP32-S3不访问 |
| 仅本地访问 | ESP32-S3通过FATFS读写SD卡，USB断开 |
| 同时访问 | ==不允许==，会导致文件系统损坏 |

> [!warning] 文件系统安全
> FAT文件系统 ==不支持并发访问==。当PC通过USB访问SD卡时，ESP32-S3程序必须停止对SD卡的所有文件操作，否则会导致数据损坏。

### 4. SD卡接口方式

ESP32-S3支持两种SD卡接口：

| 接口 | 速度 | 引脚数 | 说明 |
|------|------|--------|------|
| SPI模式 | 较慢（~25MHz） | 4（CS/CLK/MISO/MOSI） | 兼容性好，引脚灵活 |
| SDMMC模式 | 快（1/4/8位） | 6+（CMD/CLK/D0~D7） | 推荐方式，速度更快 |

> [!tip] 推荐使用SDMMC
> 正点原子开发板使用 ==SDMMC 1位模式== 连接SD卡，速度比SPI模式快很多，适合USB MSC应用。

## 关键API函数

### USB MSC配置

```c
#include "tusb_msc.h"

/* MSC配置结构体 */
typedef struct {
    tinyusb_usbdev_t usb_dev;
    const char *lun_name;
    uint8_t lun;
    size_t capacity;      /* 扇区数量 */
    size_t block_size;    /* 扇区大小 */
    bool ro;              /* 是否只读 */
} tinyusb_msc_config_t;

/* 初始化MSC */
esp_err_t tusb_msc_init(const tinyusb_msc_config_t *cfg);
```

### SD卡API

```c
#include "sdmmc_cmd.h"
#include "driver/sdmmc_host.h"

/**
 * @brief  初始化SD卡（SDMMC模式）
 * @param  host: SDMMC主机配置
 * @param  slot: SDMMC槽位配置
 * @retval ESP_OK: 成功
 */
esp_err_t sdmmc_card_init(const sdmmc_host_t *host,
                           sdmmc_card_t *card);

/**
 * @brief  读取SD卡扇区
 * @param  card: SD卡句柄
 * @param  sector: 起始扇区号
 * @param  dst: 目标缓冲区
 * @param  count: 扇区数量
 */
esp_err_t sdmmc_read_sectors(sdmmc_card_t *card,
                              size_t sector,
                              void *dst,
                              size_t count);

/**
 * @brief  写入SD卡扇区
 * @param  card: SD卡句柄
 * @param  sector: 起始扇区号
 * @param  src: 源数据缓冲区
 * @param  count: 扇区数量
 */
esp_err_t sdmmc_write_sectors(sdmmc_card_t *card,
                               size_t sector,
                               const void *src,
                               size_t count);

/**
 * @brief  获取SD卡容量（字节数）
 */
size_t sdmmc_card_get_capacity(sdmmc_card_t *card);
```

## 代码示例

### SD卡通过USB暴露为U盘

```c
#include "esp_log.h"
#include "driver/sdmmc_host.h"
#include "driver/sdmmc_defs.h"
#include "sdmmc_cmd.h"
#include "tinyusb.h"
#include "tusb_msc.h"

static const char *TAG = "SD_UDISK";
static sdmmc_card_t *s_card = NULL;

/**
 * @brief  MSC读取回调 - 从SD卡读取数据
 */
int32_t msc_sd_read_cb(uint8_t lun, uint32_t lba,
                       uint32_t offset, uint8_t *buffer,
                       uint32_t bufsize)
{
    ESP_LOGD(TAG, "MSC SD Read: LBA=%lu, size=%lu",
             lba, bufsize);

    esp_err_t err = sdmmc_read_sectors(
        s_card, lba + offset / 512,
        buffer, bufsize / 512);

    return (err == ESP_OK) ? bufsize : -1;
}

/**
 * @brief  MSC写入回调 - 向SD卡写入数据
 */
int32_t msc_sd_write_cb(uint8_t lun, uint32_t lba,
                        uint32_t offset, uint8_t *buffer,
                        uint32_t bufsize)
{
    ESP_LOGD(TAG, "MSC SD Write: LBA=%lu, size=%lu",
             lba, bufsize);

    esp_err_t err = sdmmc_write_sectors(
        s_card, lba + offset / 512,
        buffer, bufsize / 512);

    return (err == ESP_OK) ? bufsize : -1;
}

/**
 * @brief  初始化SD卡模拟U盘
 */
void sd_udisk_init(void)
{
    /* 配置SDMMC主机 */
    sdmmc_host_t host = SDMMC_HOST_DEFAULT();

    /* 配置SDMMC槽位（1位模式） */
    sdmmc_slot_config_t slot_config = SDMMC_SLOT_CONFIG_DEFAULT();
    slot_config.width = 1;
    slot_config.clk = GPIO_NUM_14;
    slot_config.cmd = GPIO_NUM_15;
    slot_config.dat0 = GPIO_NUM_2;

    /* 初始化SD卡 */
    s_card = (sdmmc_card_t *)malloc(sizeof(sdmmc_card_t));
    esp_err_t err = sdmmc_card_init(&host, s_card);
    if (err != ESP_OK)
    {
        ESP_LOGE(TAG, "SD卡初始化失败: %s",
                 esp_err_to_name(err));
        return;
    }

    /* 打印SD卡信息 */
    sdmmc_card_print_info(stdout, s_card);

    /* 初始化TinyUSB */
    tinyusb_config_t tusb_cfg = {
        .external_phy = false,
    };
    ESP_ERROR_CHECK(tinyusb_driver_install(&tusb_cfg));

    /* 配置MSC */
    uint64_t total_sectors = s_card->csd.capacity;
    tinyusb_msc_config_t msc_cfg = {
        .usb_dev = TINYUSB_USBDEV_0,
        .lun_name = "ESP32-S3 SD Card",
        .lun = 0,
        .capacity = (size_t)total_sectors,
        .block_size = 512,
        .ro = false,
    };

    /* 注册MSC回调 */
    tusb_msc_register_callback(
        TINYUSB_MSC_EVENT_READ, msc_sd_read_cb);
    tusb_msc_register_callback(
        TINYUSB_MSC_EVENT_WRITE, msc_sd_write_cb);

    /* 初始化MSC */
    ESP_ERROR_CHECK(tusb_msc_init(&msc_cfg));

    ESP_LOGI(TAG, "SD卡模拟U盘初始化完成");
    ESP_LOGI(TAG, "容量: %llu MB",
             total_sectors * 512 / (1024 * 1024));
}

void app_main(void)
{
    sd_udisk_init();
}
```

## 注意事项

> [!warning] 文件系统一致性
> - 当PC通过USB访问SD卡时，==ESP32-S3程序不能同时通过FATFS访问SD卡==
> - 如果需要切换访问方，必须先 ==卸载（unmount）== 文件系统
> - 切换流程：`f_mount(NULL, ...)` -> USB连接 -> `f_mount(&fs, ...)`

> [!warning] SD卡速度
> - USB Full-Speed最大速度 ==12Mbps==，实际传输速度约 ==1MB/s==
> - SD卡本身的读写速度远超USB限制，因此 ==瓶颈在USB接口==
> - 如果需要更高速度，需要使用USB High-Speed（需要外部PHY芯片）

> [!tip] SD卡格式
> - SD卡必须格式化为 ==FAT32== 或 ==exFAT== 格式
> - Windows和macOS通常默认格式化为FAT32或exFAT
> - ESP-IDF的FATFS支持FAT16/FAT32/exFAT

> [!note] 热插拔
> - USB支持 ==热插拔==，可以在运行时连接/断开USB
> - 但SD卡不支持热插拔，必须在 ==系统启动前== 插入SD卡
> - 如果需要支持SD卡热插拔，需要额外的硬件检测电路

> [!important] 与Flash模拟U盘的对比
> | 特性 | Flash模拟U盘 | SD卡模拟U盘 |
> |------|-------------|-------------|
> | 容量 | 受Flash分区限制（通常<4MB） | 取决于SD卡（GB级别） |
> | 读写速度 | 较慢（Flash擦写慢） | 较快（SD卡擦写快） |
> | 擦写寿命 | 约10万次 | 更高 |
> | 额外硬件 | 无 | 需要SD卡槽 |

## 相关链接

- [[45-Flash模拟U盘]] - Flash模拟U盘（上一章）
- [[47-lwIP协议栈]] - lwIP协议栈（下一章）

---

> 上一篇：[[45-Flash模拟U盘]] | 下一篇：[[47-lwIP协议栈]]
