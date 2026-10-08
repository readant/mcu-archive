---
title: 第45章 Flash模拟U盘
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - USB
  - MSC
  - Flash
  - U盘
aliases:
  - Flash模拟U盘
  - USB MSC
  - Flash Mass Storage
---

# 第45章 Flash模拟U盘

## 概述

本章介绍如何将ESP32-S3的内部 ==Flash存储== 通过USB接口模拟为U盘（Mass Storage Class），使PC可以像使用普通U盘一样读写ESP32-S3的Flash分区。

## 核心知识点

### 1. USB MSC类

MSC（Mass Storage Class）是USB标准设备类之一，用于 ==大容量存储设备==：

| 设备类型 | USB类 |
|---------|-------|
| U盘 | MSC |
| 移动硬盘 | MSC |
| 读卡器 | MSC |
| 光驱 | MSC |

MSC类定义了主机与存储设备之间的通信协议：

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
|  FAT文件系统     |
|  驱动            |
+------------------+
|  Flash分区       |
|  (存储介质)      |
+------------------+
```

> [!important] SCSI命令
> USB MSC使用 ==SCSI（Small Computer System Interface）== 命令集与主机通信，常用的SCSI命令包括：
> - `INQUIRY` - 查询设备信息
> - `READ(10)` - 读取数据
> - `WRITE(10)` - 写入数据
> - `READ_CAPACITY` - 查询容量

### 2. Flash分区作为U盘存储

ESP32-S3的Flash被划分为多个分区，每个分区有特定用途：

```
Flash分区表示例：
+------------------+
| nvs              |  非易失性存储
+------------------+
| phy_init         |  PHY初始化数据
+------------------+
| otadata          |  OTA数据
+------------------+
| app0             |  应用程序
+------------------+
| app1             |  OTA备份
+------------------+
| spiffs           |  SPIFFS文件系统
+------------------+
| fatfs (U盘分区)  |  <-- 用于模拟U盘的分区
+------------------+
```

> [!warning] 分区表配置
> 模拟U盘需要在 ==分区表（partition table）== 中预留一个FATFS类型的分区。该分区的大小决定了U盘的可用容量。

### 3. FAT文件系统在USB上的使用

模拟U盘需要使用FAT文件系统：

- PC端通过USB MSC协议发送SCSI读写命令
- ESP32-S3端的TinyUSB MSC驱动将SCSI命令转换为 ==Flash读写操作==
- Flash上的数据以 ==FAT格式== 组织，PC可以识别并操作

```
PC端视角：
  插入USB -> 识别为可移动磁盘 -> 显示文件和文件夹

ESP32-S3端视角：
  接收SCSI命令 -> 解析FAT表 -> 读写Flash扇区 -> 返回数据
```

## 关键API函数

### TinyUSB MSC配置

```c
#include "tusb_msc.h"

/**
 * TinyUSB MSC配置结构体
 */
typedef struct {
    tinyusb_usbdev_t usb_dev;       /* USB设备号 */
    const char *lun_name;           /* 逻辑单元名称 */
    uint8_t lun;                    /* 逻辑单元号 */
    size_t capacity;                /* 容量（扇区数） */
    size_t block_size;              /* 扇区大小（通常512字节） */
    bool ro;                        /* 是否只读 */
} tinyusb_msc_config_t;

/**
 * @brief  初始化MSC设备
 * @param  cfg: MSC配置
 * @retval ESP_OK: 成功
 */
esp_err_t tusb_msc_init(const tinyusb_msc_config_t *cfg);
```

### 分区API

```c
#include "esp_partition.h"

/**
 * @brief  根据标签查找分区
 * @param  label: 分区标签
 * @param  type: 分区类型
 * @retval 分区句柄，NULL表示未找到
 */
const esp_partition_t *esp_partition_find_first(
    esp_partition_type_t type,
    esp_partition_subtype_t subtype,
    const char *label);

/**
 * @brief  读取分区数据
 */
esp_err_t esp_partition_read(const esp_partition_t *partition,
                              size_t src_offset,
                              void *dst,
                              size_t size);

/**
 * @brief  写入分区数据
 */
esp_err_t esp_partition_write(const esp_partition_t *partition,
                               size_t dst_offset,
                               const void *src,
                               size_t size);

/**
 * @brief  擦除分区
 */
esp_err_t esp_partition_erase_range(
    const esp_partition_t *partition,
    size_t offset,
    size_t size);
```

## 代码示例

### 配置Flash分区为U盘

```c
#include "esp_log.h"
#include "esp_partition.h"
#include "tinyusb.h"
#include "tusb_msc.h"

static const char *TAG = "USB_MSC";

/* 分区句柄 */
static const esp_partition_t *s_storage_partition = NULL;

/**
 * @brief  MSC读写回调 - 读取Flash数据
 */
int32_t msc_read_cb(uint8_t lun, uint32_t lba,
                    uint32_t offset, uint8_t *buffer,
                    uint32_t bufsize)
{
    ESP_LOGD(TAG, "MSC Read: LBA=%lu, offset=%lu, size=%lu",
             lba, offset, bufsize);

    /* 从Flash分区读取数据 */
    esp_err_t err = esp_partition_read(
        s_storage_partition,
        lba * 512 + offset,
        buffer,
        bufsize);

    return (err == ESP_OK) ? bufsize : -1;
}

/**
 * @brief  MSC读写回调 - 写入Flash数据
 */
int32_t msc_write_cb(uint8_t lun, uint32_t lba,
                     uint32_t offset, uint8_t *buffer,
                     uint32_t bufsize)
{
    ESP_LOGD(TAG, "MSC Write: LBA=%lu, offset=%lu, size=%lu",
             lba, offset, bufsize);

    /* Flash写入前需要先擦除 */
    uint32_t addr = lba * 512 + offset;
    uint32_t sector_start = addr & ~(4096 - 1);  /* 4KB对齐 */
    uint32_t sector_end = (addr + bufsize + 4095) & ~(4096 - 1);

    esp_partition_erase_range(s_storage_partition,
                               sector_start,
                               sector_end - sector_start);

    /* 写入数据 */
    esp_err_t err = esp_partition_write(
        s_storage_partition,
        addr,
        buffer,
        bufsize);

    return (err == ESP_OK) ? bufsize : -1;
}

/**
 * @brief  初始化Flash模拟U盘
 */
void flash_udisk_init(void)
{
    /* 查找存储分区 */
    s_storage_partition = esp_partition_find_first(
        ESP_PARTITION_TYPE_DATA,
        ESP_PARTITION_SUBTYPE_DATA_FAT,
        "storage");

    if (s_storage_partition == NULL)
    {
        ESP_LOGE(TAG, "未找到storage分区!");
        return;
    }

    ESP_LOGI(TAG, "找到分区: %s, 大小: %lu KB",
             s_storage_partition->label,
             s_storage_partition->size / 1024);

    /* 初始化TinyUSB */
    tinyusb_config_t tusb_cfg = {
        .external_phy = false,
    };
    ESP_ERROR_CHECK(tinyusb_driver_install(&tusb_cfg));

    /* 配置MSC */
    tinyusb_msc_config_t msc_cfg = {
        .usb_dev = TINYUSB_USBDEV_0,
        .lun_name = "ESP32-S3 Storage",
        .lun = 0,
        .capacity = s_storage_partition->size / 512,
        .block_size = 512,
        .ro = false,  /* 可读写 */
    };

    /* 注册读写回调 */
    tusb_msc_register_callback(
        TINYUSB_MSC_EVENT_READ, msc_read_cb);
    tusb_msc_register_callback(
        TINYUSB_MSC_EVENT_WRITE, msc_write_cb);

    /* 初始化MSC */
    ESP_ERROR_CHECK(tusb_msc_init(&msc_cfg));

    ESP_LOGI(TAG, "Flash模拟U盘初始化完成");
}

void app_main(void)
{
    flash_udisk_init();
}
```

## 注意事项

> [!warning] 分区不能同时被程序读写
> ==模拟U盘时，Flash分区不能同时被ESP32-S3程序读写==。原因如下：
> - PC通过USB MSC直接操作Flash分区
> - 如果ESP32-S3程序同时访问同一分区，会导致 ==数据冲突==
> - 建议使用独立的分区作为U盘存储，不要与SPIFFS等共用

> [!warning] Flash擦除特性
> - Flash的 ==最小擦除单位是4KB（扇区）==
> - 写入数据前必须先擦除，擦除会将数据全部置为0xFF
> - 频繁擦写会影响Flash寿命（约10万次擦写周期）
> - ==不适合频繁写入的场景==

> [!tip] 分区表修改
> - 需要在 `partitions.csv` 中添加storage分区：
> ```csv
> # Name,   Type, SubType,  Offset,  Size
> storage,  data, fat,      ,        1M
> ```
> - 分区大小根据实际需求设置，建议至少 ==512KB==

> [!note] 首次使用格式化
> - 新的Flash分区需要先 ==格式化为FAT文件系统== 才能被PC识别
> - 可以在代码中调用 `f_mkfs()` 进行格式化
> - 也可以使用PC端格式化（插入USB后右键格式化）

> [!important] 性能限制
> - Flash的写入速度远低于SD卡
- USB Full-Speed理论速度12Mbps，实际受Flash写入速度限制
- 大文件传输时速度可能较慢

## 相关链接

- [[44-USB虚拟串口]] - USB虚拟串口（上一章）
- [[46-SD卡模拟U盘]] - SD卡模拟U盘（下一章）

---

> 上一篇：[[44-USB虚拟串口]] | 下一篇：[[46-SD卡模拟U盘]]
