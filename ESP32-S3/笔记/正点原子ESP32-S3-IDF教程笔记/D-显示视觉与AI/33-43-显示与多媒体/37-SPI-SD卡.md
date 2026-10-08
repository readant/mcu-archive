---
title: 第37章 SPI接口驱动SD卡
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - SD卡
  - SPI
  - FAT32
  - 文件系统
aliases:
  - SPI-SD卡
  - SD卡驱动
  - FAT文件系统
---

# 第37章 SPI接口驱动SD卡

## 概述

SD卡（Secure Digital Card）是嵌入式系统中最常用的==大容量存储设备==。本章介绍如何通过==SPI接口==驱动SD卡，并使用==FAT32文件系统==进行文件读写操作。

## 核心知识点

### 1. SD卡SPI模式

SD卡支持两种通信模式：

| 模式 | 接口 | 速度 | 引脚数 | 适用场景 |
|------|------|------|--------|----------|
| ==SD模式== | SDIO | 快 | 4/8位 | 高速数据传输 |
| ==SPI模式== | SPI | 较慢 | 4线 | 引脚资源有限 |

> [!important] SPI模式特点
> ESP32-S3通过SPI模式驱动SD卡，虽然速度不如SDIO模式，但==引脚占用少==（MOSI/MISO/SCK/CS共4根），适合资源受限的场景。

### 2. SD卡容量与速度等级

#### 容量标准

| 类型 | 容量范围 | 文件系统 |
|------|----------|----------|
| SDSC | ≤2GB | FAT16 |
| ==SDHC== | 4GB~32GB | ==FAT32== |
| SDXC | 64GB~2TB | exFAT |

> [!tip] 推荐使用SDHC卡
> 推荐使用==4GB~32GB的SDHC卡==，使用FAT32文件系统，兼容性最好。

#### 速度等级

| 等级 | 最低写入速度 |
|------|-------------|
| Class 4 | 4 MB/s |
| Class 10 | 10 MB/s |
| UHS-I U1 | 10 MB/s |
| UHS-I U3 | 30 MB/s |

### 3. FAT32文件系统

FAT32（File Allocation Table 32）是广泛使用的文件系统：

| 特性 | 说明 |
|------|------|
| 最大文件大小 | ==4GB== |
| 最大卷大小 | 32GB（推荐） |
| 目录结构 | ==支持多级目录== |
| 跨平台 | Windows/Linux/macOS通用 |

### 4. SPI总线复用

ESP32-S3的SPI总线可以==挂载多个设备==：

```
SPI总线（MOSI/MISO/SCK）
├── CS0 → SD卡
├── CS1 → Flash芯片
└── CS2 → 其他SPI设备
```

> [!warning] 总线共享
> SPI总线上多个设备==共享MOSI/MISO/SCK信号==，通过不同的CS（片选）信号选择设备。同一时刻只能与一个设备通信。

## 关键API函数

### esp_vfs_fat_sdcard_mount()

以SPI模式挂载SD卡。

```c
esp_err_t esp_vfs_fat_sdcard_mount(const char *mount_point,
                                    spi_host_device_t host_slot,
                                    const sdspi_device_config_t *slot_config,
                                    const esp_vfs_fat_mount_config_t *mount_config,
                                    sdmmc_card_t **out_card);
```

**参数说明**：

| 参数 | 说明 |
|------|------|
| `mount_point` | 挂载点路径（如"/sdcard"） |
| `host_slot` | SPI主机号（SPI2_HOST/SPI3_HOST） |
| `slot_config` | SD卡SPI设备配置 |
| `mount_config` | 文件系统挂载配置 |
| `out_card` | 输出SD卡信息结构体 |

### sdspi_device_config_t 结构体

```c
typedef struct {
    gpio_num_t gpio_cs;       // CS片选引脚
    gpio_num_t gpio_cd;       // 卡检测引脚（-1表示不使用）
    gpio_num_t gpio_wp;       // 写保护引脚（-1表示不使用）
    gpio_num_t gpio_int;      // 中断引脚（-1表示不使用）
    int host_id;              // SPI主机号
} sdspi_device_config_t;
```

### esp_vfs_fat_mount_config_t 结构体

```c
typedef struct {
    bool format_if_mount_failed;   // 挂载失败时是否格式化
    int max_files;                 // 最大同时打开文件数
    size_t allocation_unit_size;   // 分配单元大小
} esp_vfs_fat_mount_config_t;
```

### 标准文件操作API

```c
// 打开文件
FILE *fopen(const char *path, const char *mode);

// 写入数据
size_t fwrite(const void *ptr, size_t size, size_t count, FILE *stream);

// 读取数据
size_t fread(void *ptr, size_t size, size_t count, FILE *stream);

// 关闭文件
int fclose(FILE *stream);

// 获取文件信息
int fstat(int fd, struct stat *st);

// 文件指针定位
int fseek(FILE *stream, long offset, int whence);

// 刷新缓冲区
int fflush(FILE *stream);

// 删除文件
int remove(const char *path);

// 重命名文件
int rename(const char *old, const char *new);

// 创建目录
int mkdir(const char *path, mode_t mode);
```

### esp_vfs_fat_sdcard_unmount()

卸载SD卡。

```c
esp_err_t esp_vfs_fat_sdcard_unmount(const char *mount_point,
                                      sdmmc_card_t *card);
```

## 代码示例

### SD卡初始化、创建文件、写入数据、读取验证

```c
#include "esp_vfs_fat_sdmmc.h"
#include "driver/sdspi_host.h"
#include "driver/spi_common.h"
#include "sdmmc_cmd.h"
#include "esp_log.h"
#include <stdio.h>
#include <string.h>

static const char *TAG = "SD_CARD";

#define MOUNT_POINT     "/sdcard"
#define SPI_HOST        SPI2_HOST

// SPI引脚定义
#define PIN_MOSI        35
#define PIN_MISO        37
#define PIN_SCK         36
#define PIN_CS          34

static sdmmc_card_t *card = NULL;

/**
 * @brief 初始化SPI总线
 */
esp_err_t spi_bus_init(void)
{
    spi_bus_config_t bus_cfg = {
        .mosi_io_num = PIN_MOSI,
        .miso_io_num = PIN_MISO,
        .sclk_io_num = PIN_SCK,
        .quadwp_io_num = -1,
        .quadhd_io_num = -1,
        .max_transfer_sz = 4096,
    };

    return spi_bus_initialize(SPI_HOST, &bus_cfg, SPI_DMA_CH_AUTO);
}

/**
 * @brief 挂载SD卡
 */
esp_err_t sd_card_mount(void)
{
    // 1. 初始化SPI总线
    ESP_ERROR_CHECK(spi_bus_init());

    // 2. 配置SD卡SPI设备
    sdspi_device_config_t slot_config = SDSPI_DEVICE_CONFIG_DEFAULT();
    slot_config.gpio_cs = PIN_CS;
    slot_config.host_id = SPI_HOST;

    // 3. 配置挂载参数
    esp_vfs_fat_mount_config_t mount_config = {
        .format_if_mount_failed = false,  // 不自动格式化
        .max_files = 5,                   // 最多同时打开5个文件
        .allocation_unit_size = 16 * 1024 // 16KB分配单元
    };

    // 4. 挂载SD卡
    esp_err_t ret = esp_vfs_fat_sdcard_mount(MOUNT_POINT, SPI_HOST,
                                              &slot_config, &mount_config,
                                              &card);
    if (ret != ESP_OK) {
        if (ret == ESP_FAIL) {
            ESP_LOGE(TAG, "挂载失败，可能需要格式化SD卡");
        } else {
            ESP_LOGE(TAG, "SD卡初始化失败: %s", esp_err_to_name(ret));
        }
        return ret;
    }

    // 5. 打印SD卡信息
    sdmmc_card_print_info(stdout, card);
    ESP_LOGI(TAG, "SD卡挂载成功，挂载点: %s", MOUNT_POINT);

    return ESP_OK;
}

/**
 * @brief 写入测试数据到SD卡
 */
esp_err_t sd_card_write_test(void)
{
    const char *filename = MOUNT_POINT "/test.txt";
    const char *test_data = "Hello ESP32-S3 SD Card!\n"
                            "正点原子 ESP32-S3 开发板\n"
                            "SPI SD卡读写测试\n";

    // 1. 写入数据
    ESP_LOGI(TAG, "写入数据到: %s", filename);
    FILE *file = fopen(filename, "w");
    if (file == NULL) {
        ESP_LOGE(TAG, "无法创建文件");
        return ESP_FAIL;
    }

    size_t written = fwrite(test_data, 1, strlen(test_data), file);
    fclose(file);

    if (written != strlen(test_data)) {
        ESP_LOGE(TAG, "写入不完整");
        return ESP_FAIL;
    }
    ESP_LOGI(TAG, "写入完成: %d 字节", written);

    // 2. 读取验证
    ESP_LOGI(TAG, "读取数据从: %s", filename);
    file = fopen(filename, "r");
    if (file == NULL) {
        ESP_LOGE(TAG, "无法打开文件");
        return ESP_FAIL;
    }

    char read_buf[256];
    size_t total_read = 0;
    size_t bytes_read;

    while ((bytes_read = fread(read_buf + total_read, 1,
                                sizeof(read_buf) - total_read, file)) > 0) {
        total_read += bytes_read;
    }
    fclose(file);

    read_buf[total_read] = '\0';
    ESP_LOGI(TAG, "读取完成: %d 字节", total_read);
    ESP_LOGI(TAG, "内容:\n%s", read_buf);

    // 3. 验证数据一致性
    if (total_read == strlen(test_data) &&
        memcmp(read_buf, test_data, total_read) == 0) {
        ESP_LOGI(TAG, "数据验证通过！");
        return ESP_OK;
    } else {
        ESP_LOGE(TAG, "数据验证失败！");
        return ESP_FAIL;
    }
}

/**
 * @brief 获取SD卡存储信息
 */
void sd_card_info(void)
{
    FATFS *fs;
    size_t free_clust;

    // 获取文件系统信息
    f_getfree("0:", &free_clust, &fs);

    size_t total_sectors = (fs->n_fatent - 2) * fs->csize;
    size_t free_sectors = free_clust * fs->csize;
    size_t sector_size = fs->ssize;

    ESP_LOGI(TAG, "=== SD卡存储信息 ===");
    ESP_LOGI(TAG, "总容量: %.2f MB",
             (float)total_sectors * sector_size / (1024 * 1024));
    ESP_LOGI(TAG, "可用空间: %.2f MB",
             (float)free_sectors * sector_size / (1024 * 1024));
    ESP_LOGI(TAG, "使用率: %.1f%%",
             (float)(total_sectors - free_sectors) / total_sectors * 100);
}

/**
 * @brief 卸载SD卡
 */
void sd_card_unmount(void)
{
    if (card != NULL) {
        esp_vfs_fat_sdcard_unmount(MOUNT_POINT, card);
        spi_bus_free(SPI_HOST);
        card = NULL;
        ESP_LOGI(TAG, "SD卡已卸载");
    }
}

void app_main(void)
{
    // 挂载SD卡
    if (sd_card_mount() != ESP_OK) {
        ESP_LOGE(TAG, "SD卡挂载失败");
        return;
    }

    // 显示存储信息
    sd_card_info();

    // 读写测试
    sd_card_write_test();

    // 卸载SD卡
    sd_card_unmount();
}
```

## 注意事项

> [!warning] 格式化风险
> `format_if_mount_failed = true` 会在挂载失败时==自动格式化SD卡==，这会==删除所有数据==。开发阶段建议设为 `false`，手动格式化SD卡。

> [!important] SPI速度
> SPI模式下SD卡的最大通信速度为==25MHz（SDHC卡）==。实际速度还受SPI总线配置和线缆长度影响。

> [!note] 最大同时打开文件数
> `max_files` 参数决定了==同时打开的文件数量==。每个打开的文件都会占用一定内存，应根据实际需求设置。

> [!warning] DMA对齐
> SPI DMA传输要求==数据缓冲区对齐到4字节边界==。使用 `malloc()` 分配的缓冲区通常已对齐，但栈上分配的数组可能不对齐。

> [!tip] 分配单元大小
> `allocation_unit_size` 影响文件分配粒度。较大的值可以==提高大文件读写性能==，但会浪费小文件的存储空间。推荐16KB或32KB。

> [!note] 热插拔
> FAT文件系统==不支持热插拔==。在拔出SD卡前，应先调用 `esp_vfs_fat_sdcard_unmount()` 卸载文件系统，否则可能导致数据损坏。

## 相关链接

- [[36-照相机实验]] — 上一章：照相机实验（拍照保存到SD卡）
- [[38-SPIFFS文件系统]] — 下一章：SPIFFS文件系统

---

> 上一篇：[[36-照相机实验]] | 下一篇：[[38-SPIFFS文件系统]]
