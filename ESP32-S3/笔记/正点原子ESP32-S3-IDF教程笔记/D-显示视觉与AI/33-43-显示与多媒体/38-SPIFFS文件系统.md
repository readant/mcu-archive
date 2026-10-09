---
title: 第38章 SPIFFS文件系统
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - SPIFFS
  - 文件系统
  - Flash存储
aliases:
  - SPIFFS
  - SPI Flash文件系统
  - Flash文件系统
---

# 第38章 SPIFFS文件系统

## 概述

SPIFFS（SPI Flash File System）是一个专为==SPI Flash芯片==设计的轻量级文件系统。它适合存储==小文件==，如配置文件、网页资源、证书等。本章介绍如何在ESP32-S3上使用SPIFFS进行文件读写操作。

## 核心知识点

### 1. SPIFFS特点

| 特性 | 说明 |
|------|------|
| 存储介质 | ==SPI Flash==（内部Flash） |
| 文件系统类型 | ==扁平文件系统==（无目录层级） |
| 适合文件大小 | 小文件（几KB~几百KB） |
| 磨损均衡 | ==支持==（自动管理） |
| 掉电安全 | 支持一致性检查 |
| 跨平台 | 需要专用工具烧录 |

> [!important] 扁平文件系统
> SPIFFS是==扁平文件系统==，==不支持目录结构==。所有文件存储在根目录下，但文件名可以包含"/"字符来模拟路径（仅作为命名约定，不创建真实目录）。

### 2. SPIFFS vs FAT文件系统

| 特性 | SPIFFS | FAT32（SD卡） |
|------|--------|--------------|
| 存储介质 | 内部Flash | 外部SD卡 |
| 容量 | 几百KB~几MB | GB级 |
| 目录结构 | ==不支持== | 支持 |
| 磨损均衡 | ==支持== | 不支持 |
| 大文件 | ==不适合== | 适合 |
| 频繁写入 | ==不适合== | 适合 |
| 掉电安全 | 支持 | 需要安全弹出 |
| 速度 | 较快 | 取决于SD卡速度 |

> [!warning] SPIFFS局限性
> SPIFFS存在以下局限：
> - ==不支持目录结构==
> - ==不适合频繁写入大文件==（Flash有擦写次数限制，通常10万次）
> - 文件名长度限制（通常32字符）
> - 不支持文件追加写入的高效实现

### 3. 磨损均衡

SPI Flash的每个扇区有==擦写次数限制==（约10万次）。SPIFFS通过==动态磨损均衡==算法，将写入均匀分布到不同扇区，延长Flash寿命。

```
写入请求 → 磨损均衡算法 → 选择擦写次数最少的块 → 执行写入
```

### 4. SPIFFS分区配置

在 `partitions.csv` 中定义SPIFFS分区：

```csv
# Name,   Type, SubType,  Offset,  Size,   Flags
nvs,      data, nvs,      0x9000,  0x6000,
phy_init, data, phy,      0xf000,  0x1000,
factory,  app,  factory,  0x10000, 1M,
spiffs,   data, spiffs,   ,        1M,
```

> [!tip] 分区大小
> SPIFFS分区大小应根据实际需求设置。==过大会浪费Flash空间==，过小则无法存储所需文件。建议预留20%的余量。

### 5. 文件烧录

使用 `esp-idf` 提供的工具将文件烧录到SPIFFS分区：

```bash
# 使用mkspiffs工具创建SPIFFS镜像
mkspiffs -c ./data -b 4096 -p 256 -s 1048576 spiffs.bin

# 烧录到Flash
esptool.py --port COM3 write_flash 0x110000 spiffs.bin
```

## 关键API函数

### esp_vfs_spiffs_register()

注册/挂载SPIFFS文件系统。

```c
esp_err_t esp_vfs_spiffs_register(const esp_vfs_spiffs_conf_t *conf);
```

**esp_vfs_spiffs_conf_t 结构体**：

| 成员 | 说明 |
|------|------|
| `base_path` | 挂载点路径（如"/spiffs"） |
| `partition_label` | 分区标签（如"spiffs"） |
| `max_files` | 最大同时打开文件数 |
| `format_if_mount_failed` | 挂载失败时是否格式化 |

### esp_spiffs_check()

检查SPIFFS一致性。

```c
esp_err_t esp_spiffs_check(const char *partition_label);
```

> [!note] 一致性检查
> 如果系统异常断电，可能导致SPIFFS数据不一致。启动时调用 `esp_spiffs_check()` 可以检测并修复问题。

### esp_spiffs_info()

获取SPIFFS使用信息。

```c
esp_err_t esp_spiffs_info(const char *partition_label,
                           size_t *total_bytes, size_t *used_bytes);
```

### esp_vfs_spiffs_unregister()

卸载SPIFFS文件系统。

```c
esp_err_t esp_vfs_spiffs_unregister(const char *partition_label);
```

### 标准文件操作API

SPIFFS挂载后，可以使用==标准POSIX文件操作API==：

```c
FILE *fopen(const char *path, const char *mode);
size_t fread(void *ptr, size_t size, size_t count, FILE *stream);
size_t fwrite(const void *ptr, size_t size, size_t count, FILE *stream);
int fclose(FILE *stream);
int fseek(FILE *stream, long offset, int whence);
long ftell(FILE *stream);
int fflush(FILE *stream);
int remove(const char *path);
int rename(const char *old, const char *new);
int stat(const char *path, struct stat *st);

// POSIX风格API
int open(const char *path, int flags, mode_t mode);
ssize_t write(int fd, const void *buf, size_t count);
ssize_t read(int fd, void *buf, size_t count);
int close(int fd);
```

## 代码示例

### SPIFFS读写操作

```c
#include "esp_spiffs.h"
#include "esp_log.h"
#include <stdio.h>
#include <string.h>

static const char *TAG = "SPIFFS";

#define SPIFFS_MOUNT_POINT  "/spiffs"

/**
 * @brief 初始化并挂载SPIFFS
 */
esp_err_t spiffs_init(void)
{
    esp_vfs_spiffs_conf_t conf = {
        .base_path = SPIFFS_MOUNT_POINT,
        .partition_label = NULL,  // 使用默认分区标签
        .max_files = 5,           // 最多同时打开5个文件
        .format_if_mount_failed = true,  // 挂载失败时格式化
    };

    esp_err_t ret = esp_vfs_spiffs_register(&conf);

    if (ret == ESP_FAIL) {
        ESP_LOGE(TAG, "挂载失败，尝试格式化...");
        esp_spiffs_format(NULL);
        ret = esp_vfs_spiffs_register(&conf);
    }

    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "SPIFFS挂载失败: %s", esp_err_to_name(ret));
        return ret;
    }

    // 检查一致性
    esp_spiffs_check(NULL);

    // 获取使用信息
    size_t total = 0, used = 0;
    esp_spiffs_info(NULL, &total, &used);
    ESP_LOGI(TAG, "SPIFFS: 总计 %d KB, 已用 %d KB (%.1f%%)",
             total / 1024, used / 1024, (float)used / total * 100);

    return ESP_OK;
}

/**
 * @brief 写入字符串到SPIFFS文件
 */
esp_err_t spiffs_write_string(const char *filename, const char *data)
{
    char filepath[64];
    snprintf(filepath, sizeof(filepath), "%s/%s", SPIFFS_MOUNT_POINT, filename);

    FILE *file = fopen(filepath, "w");
    if (file == NULL) {
        ESP_LOGE(TAG, "无法创建文件: %s", filepath);
        return ESP_FAIL;
    }

    size_t written = fwrite(data, 1, strlen(data), file);
    fclose(file);

    ESP_LOGI(TAG, "写入 %s: %d 字节", filename, written);
    return ESP_OK;
}

/**
 * @brief 从SPIFFS文件读取字符串
 */
esp_err_t spiffs_read_string(const char *filename, char *buf, size_t buf_size)
{
    char filepath[64];
    snprintf(filepath, sizeof(filepath), "%s/%s", SPIFFS_MOUNT_POINT, filename);

    FILE *file = fopen(filepath, "r");
    if (file == NULL) {
        ESP_LOGE(TAG, "无法打开文件: %s", filepath);
        return ESP_FAIL;
    }

    size_t bytes_read = fread(buf, 1, buf_size - 1, file);
    fclose(file);

    buf[bytes_read] = '\0';
    ESP_LOGI(TAG, "读取 %s: %d 字节", filename, bytes_read);
    return ESP_OK;
}

/**
 * @brief 读写JSON配置文件示例
 *
 * 注：下文 JSON 中的 wifi_ssid / wifi_password 均为**示例值**，不是真实凭据，
 *     实际使用时请替换为自己的配置。
 */
void config_file_example(void)
{
    const char *config_file = "config.json";
    const char *config_data = "{\n"
                              "  \"wifi_ssid\": \"MyWiFi\",\n"
                              "  \"wifi_password\": \"12345678\",\n"
                              "  \"device_name\": \"ESP32-S3\",\n"
                              "  \"brightness\": 80\n"
                              "}\n";

    // 1. 写入配置文件
    ESP_LOGI(TAG, "=== 写入配置文件 ===");
    spiffs_write_string(config_file, config_data);

    // 2. 读取配置文件
    ESP_LOGI(TAG, "=== 读取配置文件 ===");
    char read_buf[512];
    if (spiffs_read_string(config_file, read_buf, sizeof(read_buf)) == ESP_OK) {
        ESP_LOGI(TAG, "配置内容:\n%s", read_buf);
    }

    // 3. 追加写入（需要先读取全部内容再重写）
    ESP_LOGI(TAG, "=== 更新配置文件 ===");
    const char *updated_config = "{\n"
                                  "  \"wifi_ssid\": \"MyWiFi\",\n"
                                  "  \"wifi_password\": \"12345678\",\n"
                                  "  \"device_name\": \"ESP32-S3-Updated\",\n"
                                  "  \"brightness\": 100\n"
                                  "}\n";
    spiffs_write_string(config_file, updated_config);
}

/**
 * @brief 列出SPIFFS中的所有文件
 */
void spiffs_list_files(void)
{
    ESP_LOGI(TAG, "=== SPIFFS文件列表 ===");

    char filepath[64];
    snprintf(filepath, sizeof(filepath), "%s/", SPIFFS_MOUNT_POINT);

    DIR *dir = opendir(filepath);
    if (dir == NULL) {
        ESP_LOGW(TAG, "无法打开目录");
        return;
    }

    struct dirent *entry;
    while ((entry = readdir(dir)) != NULL) {
        // 获取文件信息
        char fullpath[128];
        snprintf(fullpath, sizeof(fullpath), "%s/%s", SPIFFS_MOUNT_POINT,
                 entry->d_name);

        struct stat st;
        if (stat(fullpath, &st) == 0) {
            ESP_LOGI(TAG, "  %s (%d 字节)", entry->d_name, st.st_size);
        }
    }

    closedir(dir);
}

/**
 * @brief 卸载SPIFFS
 */
void spiffs_unmount(void)
{
    esp_vfs_spiffs_unregister(NULL);
    ESP_LOGI(TAG, "SPIFFS已卸载");
}

void app_main(void)
{
    // 初始化SPIFFS
    if (spiffs_init() != ESP_OK) {
        ESP_LOGE(TAG, "SPIFFS初始化失败");
        return;
    }

    // 列出文件
    spiffs_list_files();

    // 配置文件读写示例
    config_file_example();

    // 再次列出文件
    spiffs_list_files();

    // 卸载SPIFFS
    spiffs_unmount();
}
```

## 注意事项

> [!warning] 不适合频繁写入大文件
> SPIFFS基于Flash存储，Flash有==擦写次数限制==（约10万次）。频繁写入大文件会加速Flash磨损。==推荐使用LittleFS替代==，LittleFS具有更好的磨损均衡和掉电安全性。

> [!important] LittleFS替代方案
> ESP-IDF从V5.0开始推荐使用==LittleFS==替代SPIFFS。LittleFS具有以下优势：
> - 支持目录结构
> - 更好的磨损均衡
> - 更好的掉电安全性
> - 更高的写入性能
> - 动态磨损均衡

> [!note] 挂载失败处理
> 首次使用SPIFFS时，Flash可能未格式化，导致挂载失败。设置 `format_if_mount_failed = true` 可以自动格式化，但==会清除所有已有数据==。

> [!warning] 文件操作缓冲
> SPIFFS的写入操作可能==不会立即写入Flash==。调用 `fclose()` 或 `fflush()` 确保数据写入。异常断电前务必关闭所有文件。

> [!tip] 文件命名
> SPIFFS文件名长度有限制（通常==32字符==）。虽然可以使用"/"模拟路径，但实际只是文件名的一部分，不是真正的目录。

> [!note] SPIFFS vs SD卡选择
> | 场景 | 推荐 |
> |------|------|
> | 存储配置文件、网页等小文件 | ==SPIFFS / LittleFS== |
> | 存储大量照片、日志等大文件 | ==SD卡（FAT32）== |
> | 需要频繁读写 | ==SD卡== |
> | 需要掉电安全 | ==LittleFS== |

## 相关链接

- [[37-SPI-SD卡]] — 上一章：SPI接口驱动SD卡
- [[39-汉字显示]] — 下一章内容

---

> 上一篇：[[37-SPI-SD卡]] | 下一篇：[[39-汉字显示]]
