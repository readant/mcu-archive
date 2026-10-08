---
title: 第23章 RTC实时时钟
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - RTC
  - SNTP
  - 时间同步
aliases:
  - RTC实时时钟
  - NTP时间同步
  - 第23章
---

# 第23章 RTC实时时钟

## 概述

本章介绍 ESP32-S3 的 RTC（Real-Time Clock，实时时钟）子系统，以及如何通过 SNTP（Simple Network Time Protocol）实现网络时间同步。RTC 是嵌入式系统中非常重要的功能模块，广泛用于时间戳记录、定时任务调度、深度睡眠唤醒等场景。

> [!note] 前置知识
> 本章涉及网络时间同步，需要 ESP32-S3 连接 Wi-Fi。显示部分可以结合 [[22-SPI-LCD]] 中介绍的 LCD 驱动来实现时间的可视化。

---

## 一、ESP32-S3的RTC子系统

### 1.1 RTC简介

ESP32-S3 内置一个 ==RTC（Real-Time Clock）== 子系统，即使芯片处于深度睡眠模式，RTC 仍然可以继续运行。RTC 子系统包含：

| 模块 | 说明 |
|------|------|
| RTC 定时器 | 64位递增计数器，微秒精度 |
| RTC 寄存器 | 慢速和快速寄存器，深度睡眠时不丢失 |
| RTC 看门狗 | 独立的看门狗定时器 |
| RTC GPIO | 深度睡眠唤醒引脚 |
| RTC 校准 | 内置校准机制 |

### 1.2 RTC的用途

- ==深度睡眠唤醒==：设置定时唤醒时间
- ==时间戳记录==：记录事件发生的精确时间
- ==系统时钟维护==：在低功耗模式下保持时间
- ==定时任务==：基于绝对时间的任务调度

### 1.3 内部RTC vs 外部RTC芯片

| 特性 | ESP32-S3内部RTC | 外部RTC（如DS1302） |
|------|----------------|-------------------|
| 精度 | 依赖外部晶振（通常较差） | 高精度（带温度补偿） |
| 掉电保持 | ==不支持==（断电丢失） | ==支持==（电池供电） |
| 时间同步 | 需要NTP等外部源 | 自行维护 |
| 成本 | 无额外成本 | 需要额外芯片和电池 |
| 适用场景 | 有网络的场景 | 无网络的离线场景 |

> [!important] RTC断电问题
> ESP32-S3 的内部 RTC 在断电后时间会丢失。每次上电后需要重新设置时间。如果应用场景需要断电保持时间，应使用外部 RTC 芯片（如 DS1302、DS3231）或将时间保存到 [[20-IIC-EEPROM]] 中。

---

## 二、时间获取与设置

### 2.1 系统运行时间

ESP-IDF 提供了获取系统启动后运行时间的 API：

```c
#include <esp_timer.h>

/* 获取系统运行时间（微秒） */
int64_t uptime_us = esp_timer_get_time();

/* 转换为秒 */
float uptime_s = (float)uptime_us / 1000000.0f;
printf("System uptime: %.2f seconds\r\n", uptime_s);
```

> [!note] esp_timer_get_time() 的特点
> - 返回从系统启动到当前的微秒数
> - 精度较高（微秒级）
> - ==断电后归零==
> - 不会受到 NTP 时间调整的影响

### 2.2 Unix时间戳

Unix 时间戳是从 ==1970年1月1日 00:00:00 UTC== 到当前时刻的秒数。

```c
#include <time.h>

/* 获取当前Unix时间戳 */
time_t now;
time(&now);
printf("Unix timestamp: %ld\r\n", now);
```

### 2.3 时间结构体

`struct tm` 是 C 标准库定义的时间结构体：

```c
struct tm {
    int tm_sec;    /* 秒（0~59） */
    int tm_min;    /* 分（0~59） */
    int tm_hour;   /* 时（0~23） */
    int tm_mday;   /* 日（1~31） */
    int tm_mon;    /* 月（0~11，注意：0=1月） */
    int tm_year;   /* 年（从1900开始的年数） */
    int tm_wday;   /* 星期（0~6，0=周日） */
    int tm_yday;   /* 一年中第几天（0~365） */
    int tm_isdst;  /* 夏令时标志 */
};
```

> [!warning] 月份和年份的偏移
> `struct tm` 中的月份 `tm_mon` 范围是 0~11（0代表1月），年份 `tm_year` 是从 1900 年开始的偏移量。例如 2026 年，`tm_year = 126`。使用时务必注意这些偏移！

### 2.4 时间转换函数

```c
#include <time.h>

time_t now;
time(&now);

/* 转换为本地时间 */
struct tm *local = localtime(&now);
printf("Local: %04d-%02d-%02d %02d:%02d:%02d\r\n",
       local->tm_year + 1900, local->tm_mon + 1, local->tm_mday,
       local->tm_hour, local->tm_min, local->tm_sec);

/* 转换为UTC时间 */
struct tm *gmt = gmtime(&now);
printf("UTC:   %04d-%02d-%02d %02d:%02d:%02d\r\n",
       gmt->tm_year + 1900, gmt->tm_mon + 1, gmt->tm_mday,
       gmt->tm_hour, gmt->tm_min, gmt->tm_sec);
```

### 2.5 时间格式化

```c
#include <time.h>

time_t now;
time(&now);
struct tm *local = localtime(&now);

char time_str[64];

/* 格式化为字符串 */
strftime(time_str, sizeof(time_str), "%Y-%m-%d %H:%M:%S", local);
printf("Time: %s\r\n", time_str);

/* 其他常用格式 */
strftime(time_str, sizeof(time_str), "%A, %B %d, %Y", local);
/* 输出: Thursday, April 23, 2026 */

strftime(time_str, sizeof(time_str), "%H:%M:%S", local);
/* 输出: 14:30:00 */
```

常用格式说明符：

| 格式符 | 说明 | 示例 |
|--------|------|------|
| `%Y` | 四位年份 | 2026 |
| `%m` | 两位月份 | 04 |
| `%d` | 两位日期 | 23 |
| `%H` | 24小时制小时 | 14 |
| `%M` | 分钟 | 30 |
| `%S` | 秒 | 00 |
| `%A` | 星期全名 | Thursday |
| `%B` | 月份全名 | April |

---

## 三、SNTP网络时间同步

### 3.1 SNTP简介

SNTP（Simple Network Time Protocol）是 NTP（Network Time Protocol）的简化版本，用于通过网络同步系统时间。ESP-IDF 内置了 SNTP 客户端支持。

### 3.2 常用NTP服务器

| 服务器地址 | 说明 |
|-----------|------|
| `pool.ntp.org` | 全球NTP服务器池（推荐） |
| `cn.pool.ntp.org` | 中国区NTP服务器池 |
| `time.windows.com` | 微软NTP服务器 |
| `ntp.aliyun.com` | 阿里云NTP服务器 |

### 3.3 SNTP配置步骤

```c
#include "esp_sntp.h"
#include "esp_wifi.h"
#include "esp_event.h"

/**
 * @brief  初始化SNTP时间同步
 */
void sntp_time_sync_init(void)
{
    printf("Initializing SNTP...\r\n");

    /* 1. 设置SNTP操作模式 */
    sntp_setoperatingmode(SNTP_OPMODE_POLL);

    /* 2. 设置NTP服务器（可设置多个） */
    sntp_setservername(0, "cn.pool.ntp.org");
    sntp_setservername(1, "ntp.aliyun.com");
    sntp_setservername(2, "time.windows.com");

    /* 3. 设置时区为东八区（北京时间） */
    setenv("TZ", "CST-8", 1);
    tzset();

    /* 4. 初始化并启动SNTP */
    sntp_init();

    printf("SNTP initialized, waiting for sync...\r\n");
}
```

### 3.4 SNTP时间同步状态通知

```c
/**
 * @brief  SNTP同步回调函数
 */
void sntp_sync_time_cb(struct timeval *tv)
{
    time_t now = tv->tv_sec;
    struct tm *local = localtime(&now);

    printf("Time synchronized: %04d-%02d-%02d %02d:%02d:%02d\r\n",
           local->tm_year + 1900, local->tm_mon + 1, local->tm_mday,
           local->tm_hour, local->tm_min, local->tm_sec);
}

/* 在初始化时注册回调 */
sntp_set_time_sync_notification_cb(sntp_sync_time_cb);
```

### 3.5 检查同步状态

```c
/**
 * @brief  检查SNTP是否已同步
 */
bool is_time_synced(void)
{
    return sntp_get_sync_status() == SNTP_SYNC_STATUS_COMPLETED;
}
```

---

## 四、关键API函数汇总

| API函数 | 头文件 | 说明 |
|---------|--------|------|
| `esp_timer_get_time()` | `esp_timer.h` | 获取系统运行时间（微秒） |
| `time()` | `<time.h>` | 获取/设置Unix时间戳 |
| `localtime()` | `<time.h>` | 转换为本地时间 |
| `gmtime()` | `<time.h>` | 转换为UTC时间 |
| `strftime()` | `<time.h>` | 格式化时间字符串 |
| `mktime()` | `<time.h>` | 从tm结构体生成时间戳 |
| `sntp_init()` | `esp_sntp.h` | 初始化并启动SNTP |
| `sntp_setoperatingmode()` | `esp_sntp.h` | 设置SNTP操作模式 |
| `sntp_setservername()` | `esp_sntp.h` | 设置NTP服务器 |
| `sntp_get_sync_status()` | `esp_sntp.h` | 获取同步状态 |

---

## 五、代码示例：RTC时间获取与格式化显示

```c
#include <stdio.h>
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_log.h"
#include "esp_sntp.h"
#include "esp_wifi.h"
#include "nvs_flash.h"
#include "esp_netif.h"
#include "esp_event.h"
#include "time.h"

static const char *TAG = "RTC_EXAMPLE";

/* Wi-Fi配置 */
#define WIFI_SSID     "your_wifi_ssid"
#define WIFI_PASSWORD "your_wifi_password"

/**
 * @brief  Wi-Fi事件处理
 */
static void wifi_event_handler(void *arg, esp_event_base_t event_base,
                                int32_t event_id, void *event_data)
{
    if (event_base == WIFI_EVENT && event_id == WIFI_EVENT_STA_START) {
        esp_wifi_connect();
    } else if (event_base == WIFI_EVENT &&
               event_id == WIFI_EVENT_STA_DISCONNECTED) {
        esp_wifi_connect();
    } else if (event_base == IP_EVENT &&
               event_id == IP_EVENT_STA_GOT_IP) {
        ESP_LOGI(TAG, "Wi-Fi connected, got IP");
        /* Wi-Fi连接成功后初始化SNTP */
        sntp_time_sync_init();
    }
}

/**
 * @brief  初始化Wi-Fi
 */
void wifi_init(void)
{
    ESP_ERROR_CHECK(nvs_flash_init());
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    esp_netif_create_default_wifi_sta();

    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));

    esp_event_handler_instance_t instance_any_id;
    esp_event_handler_instance_t instance_got_ip;
    esp_event_handler_instance_register(WIFI_EVENT, ESP_EVENT_ANY_ID,
                                        wifi_event_handler, NULL, &instance_any_id);
    esp_event_handler_instance_register(IP_EVENT, IP_EVENT_STA_GOT_IP,
                                        wifi_event_handler, NULL, &instance_got_ip);

    wifi_config_t wifi_config = {
        .sta = {
            .ssid = WIFI_SSID,
            .password = WIFI_PASSWORD,
        },
    };
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_STA, &wifi_config));
    ESP_ERROR_CHECK(esp_wifi_start());
}

/**
 * @brief  SNTP同步回调
 */
void sntp_sync_time_cb(struct timeval *tv)
{
    ESP_LOGI(TAG, "Time synchronized!");
}

/**
 * @brief  初始化SNTP
 */
void sntp_time_sync_init(void)
{
    sntp_setoperatingmode(SNTP_OPMODE_POLL);
    sntp_setservername(0, "cn.pool.ntp.org");
    sntp_setservername(1, "ntp.aliyun.com");

    /* 设置时区：东八区（北京时间） */
    setenv("TZ", "CST-8", 1);
    tzset();

    sntp_set_time_sync_notification_cb(sntp_sync_time_cb);
    sntp_init();

    ESP_LOGI(TAG, "SNTP initialized, waiting for sync...");
}

/**
 * @brief  获取并打印当前时间
 */
void print_current_time(void)
{
    time_t now;
    struct tm timeinfo;
    char strftime_buf[64];

    time(&now);
    localtime_r(&now, &timeinfo);

    /* 检查时间是否有效（1970年后） */
    if (timeinfo.tm_year < (2026 - 1900)) {
        ESP_LOGI(TAG, "Time not synchronized yet");
        return;
    }

    strftime(strftime_buf, sizeof(strftime_buf),
             "%Y-%m-%d %H:%M:%S", &timeinfo);
    ESP_LOGI(TAG, "Current time: %s", strftime_buf);

    /* 显示星期 */
    strftime(strftime_buf, sizeof(strftime_buf),
             "%A", &timeinfo);
    ESP_LOGI(TAG, "Day of week: %s", strftime_buf);

    /* 显示系统运行时间 */
    int64_t uptime_us = esp_timer_get_time();
    ESP_LOGI(TAG, "System uptime: %.2f seconds",
             (double)uptime_us / 1000000.0);
}

void app_main(void)
{
    /* 1. 初始化Wi-Fi（连接后自动启动SNTP） */
    wifi_init();

    /* 2. 定时打印时间 */
    while (1) {
        print_current_time();
        vTaskDelay(pdMS_TO_TICKS(2000));
    }
}
```

---

## 六、注意事项

> [!warning] 时区设置
> 使用 `setenv("TZ", ...)` 设置时区。中国标准时间（北京时间）为 ==CST-8==（东八区，UTC+8）。如果不设置时区，`localtime()` 返回的将是 UTC 时间。

> [!warning] SNTP同步延迟
> SNTP 首次同步可能需要几秒到几十秒不等，取决于网络状况。在同步完成前，系统时间可能是无效的（接近 1970 年）。应检查同步状态后再使用时间数据。

> [!important] 深度睡眠与RTC
> ESP32-S3 进入深度睡眠时，RTC 定时器可以继续运行。可以通过 `esp_sleep_enable_timer_wakeup()` 设置基于 RTC 的定时唤醒。但注意，==深度睡眠时 Wi-Fi 会断开==，醒来后需要重新连接。

> [!tip] 时间精度
> ESP32-S3 内部 RTC 的精度取决于外部晶振。通常使用 32.768kHz 晶振可以获得较好的精度。如果对时间精度要求很高，建议使用外部 RTC 芯片（如 DS3231，精度约 +-2ppm）。

> [!note] timeval结构体
> `struct timeval` 包含秒和微秒两个字段，提供比 `time_t` 更高精度的时间表示：

```c
struct timeval {
    time_t      tv_sec;   /* 秒 */
    suseconds_t tv_usec;  /* 微秒 */
};

/* 获取高精度时间 */
struct timeval tv;
gettimeofday(&tv, NULL);
printf("Time: %ld.%06ld\r\n", tv.tv_sec, tv.tv_usec);
```

---

## 七、总结

| 项目 | 内容 |
|------|------|
| RTC类型 | 内部RTC（断电丢失） |
| 时间精度 | 微秒级（esp_timer） |
| 时间同步 | SNTP（需Wi-Fi） |
| 时区设置 | `setenv("TZ", "CST-8", 1)` |
| 关键API | `time()`, `localtime()`, `strftime()`, `sntp_init()` |
| 注意事项 | 断电丢失、时区设置、同步延迟 |

---

**导航**

上一篇：[[22-SPI-LCD]] | 下一篇：[[24-ADC模数转换]]
