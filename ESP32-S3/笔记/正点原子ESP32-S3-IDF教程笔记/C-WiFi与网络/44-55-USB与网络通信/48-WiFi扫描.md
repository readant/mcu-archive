---
title: 第48章 WiFi扫描实验
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - WiFi
  - 扫描
  - STA模式
  - 重要章节
aliases:
  - WiFi扫描
  - WiFi Scan
  - WiFi Station
  - WiFi STA
---

# 第48章 WiFi扫描实验

## 概述

本章是ESP32-S3 Wi-Fi开发的 ==入门章节==，介绍如何初始化Wi-Fi模块并扫描周围的无线网络热点。通过本章的学习，可以掌握ESP32-S3 Wi-Fi的基本使用流程，为后续的网络通信开发打下基础。

> [!important] 重要章节
> 本章是Wi-Fi系列章节的基础，后续的WiFi连接、热点创建、网络通信等章节都依赖本章的知识。请务必认真理解Wi-Fi的 ==初始化流程== 和 ==事件处理机制==。

## 核心知识点

### 1. ESP32-S3 Wi-Fi特性

ESP32-S3集成了 ==Wi-Fi 4（802.11 b/g/n）== 模块：

| 特性 | 参数 |
|------|------|
| 协议标准 | IEEE 802.11 b/g/n |
| 频段 | ==2.4GHz== |
| 最大速率 | 150 Mbps（802.11n） |
| 安全支持 | WPA2/WPA3, WEP, Open |
| 工作模式 | STA, AP, AP+STA |
| 天线 | 外部天线或PCB天线 |

> [!note] 仅支持2.4GHz
> ESP32-S3的Wi-Fi ==仅支持2.4GHz频段==，不支持5GHz。这是ESP32系列芯片的硬件限制。

### 2. Wi-Fi工作模式

| 模式 | 全称 | 说明 | 应用场景 |
|------|------|------|---------|
| ==STA== | Station（站点） | 连接到路由器，作为客户端 | IoT设备联网 |
| ==AP== | Access Point（热点） | 创建WiFi热点，供其他设备连接 | 设备配网、局域网控制 |
| ==AP+STA== | 同时工作 | 同时作为客户端和热点 | WiFi中继/路由 |

```
STA模式：                    AP模式：
+--------+    WiFi    +--------+    WiFi    +--------+
|ESP32-S3| <=======> | 路由器  | <=======> | 互联网  |
| (STA)  |           +--------+           +--------+
+--------+

AP模式：
+--------+    WiFi    +--------+
|ESP32-S3| <=======> | 手机/PC |
| (AP)   |           +--------+
+--------+
```

### 3. Wi-Fi初始化流程

Wi-Fi的初始化和使用遵循 ==固定的流程==：

```
1. esp_netif_init()              初始化网络接口层
         |
2. esp_event_loop_create_default()  创建默认事件循环
         |
3. esp_netif_create_default_wifi_sta()  创建默认STA网络接口
         |
4. wifi_init_config_t + esp_wifi_init()  初始化Wi-Fi驱动
         |
5. esp_wifi_set_mode(WIFI_MODE_STA)  设置Wi-Fi模式
         |
6. esp_event_handler_register()  注册事件处理函数
         |
7. esp_wifi_start()              启动Wi-Fi
         |
8. esp_wifi_scan_start()         开始扫描
         |
9. esp_wifi_scan_get_ap_records()  获取扫描结果
```

> [!tip] 初始化顺序
> 以上步骤的 ==顺序不能随意更改==。特别是 `esp_netif_init()` 必须在 `esp_wifi_init()` 之前调用，否则会报错。

### 4. Netif网络接口

`esp_netif`（Network Interface）是ESP-IDF的网络接口抽象层：

- 每个Wi-Fi模式（STA/AP）需要一个对应的 `esp_netif`
- `esp_netif_create_default_wifi_sta()` 创建STA接口
- `esp_netif_create_default_wifi_ap()` 创建AP接口
- 网络接口负责将Wi-Fi驱动与lwIP协议栈连接起来

```
+------------------+
|  应用程序         |
+------------------+
|  lwIP协议栈      |
+------------------+
|  esp_netif       |  <-- 网络接口抽象层
+------------------+
|  Wi-Fi驱动       |
+------------------+
|  Wi-Fi硬件       |
+------------------+
```

### 5. Wi-Fi事件系统

ESP-IDF使用 ==事件驱动== 模型处理Wi-Fi状态变化：

| 事件 | 说明 |
|------|------|
| `WIFI_EVENT_WIFI_READY` | Wi-Fi驱动就绪 |
| `WIFI_EVENT_SCAN_START` | 扫描开始 |
| `WIFI_EVENT_SCAN_DONE` | 扫描完成 |
| `WIFI_EVENT_STA_START` | STA模式启动 |
| `WIFI_EVENT_STA_CONNECTED` | 已连接到AP |
| `WIFI_EVENT_STA_DISCONNECTED` | 与AP断开连接 |
| `IP_EVENT_STA_GOT_IP` | 获取到IP地址 |

> [!important] 事件处理
> 所有Wi-Fi事件通过 ==FreeRTOS事件循环== 分发。使用 `esp_event_handler_register()` 注册事件处理函数，在事件发生时执行相应的处理逻辑。

## 关键API函数

### 网络接口初始化

```c
#include "esp_netif.h"

/**
 * @brief  初始化网络接口层
 * @retval ESP_OK: 成功
 */
esp_err_t esp_netif_init(void);

/**
 * @brief  创建默认事件循环
 * @retval ESP_OK: 成功
 */
esp_err_t esp_event_loop_create_default(void);

/**
 * @brief  创建默认STA网络接口
 * @retval 网络接口句柄
 */
esp_netif_t *esp_netif_create_default_wifi_sta(void);
```

### Wi-Fi初始化与配置

```c
#include "esp_wifi.h"

/**
 * @brief  获取默认Wi-Fi初始化配置
 * @retval Wi-Fi初始化配置结构体
 */
wifi_init_config_t wifi_init_config_default(void);

/**
 * @brief  初始化Wi-Fi驱动
 * @param  config: Wi-Fi初始化配置
 * @retval ESP_OK: 成功
 */
esp_err_t esp_wifi_init(const wifi_init_config_t *config);

/**
 * @brief  设置Wi-Fi模式
 * @param  mode: Wi-Fi模式
 *   - WIFI_MODE_NULL: 空模式
 *   - WIFI_MODE_STA: STA模式
 *   - WIFI_MODE_AP: AP模式
 *   - WIFI_MODE_APSTA: AP+STA模式
 * @retval ESP_OK: 成功
 */
esp_err_t esp_wifi_set_mode(wifi_mode_t mode);

/**
 * @brief  启动Wi-Fi
 * @retval ESP_OK: 成功
 */
esp_err_t esp_wifi_start(void);

/**
 * @brief  停止Wi-Fi
 * @retval ESP_OK: 成功
 */
esp_err_t esp_wifi_stop(void);
```

### Wi-Fi扫描

```c
/**
 * @brief  开始扫描
 * @param  scan: 扫描配置（NULL表示全信道阻塞扫描）
 * @param  block: 是否阻塞等待扫描完成
 * @retval ESP_OK: 成功
 */
esp_err_t esp_wifi_scan_start(
    const wifi_scan_config_t *scan, bool block);

/**
 * @brief  获取扫描到的AP记录
 * @param  number: AP数量（输入/输出）
 * @param  ap_records: AP记录数组（输出）
 * @retval ESP_OK: 成功
 */
esp_err_t esp_wifi_scan_get_ap_records(
    uint16_t *number, wifi_ap_record_t *ap_records);

/**
 * @brief  获取扫描到的AP数量
 * @param  number: AP数量（输出）
 * @retval ESP_OK: 成功
 */
esp_err_t esp_wifi_scan_get_ap_num(uint16_t *number);
```

### 事件处理

```c
#include "esp_event.h"

/**
 * @brief  注册事件处理函数
 * @param  event_base: 事件基（如WIFI_EVENT, IP_EVENT）
 * @param  event_id: 事件ID
 * @param  event_handler: 事件处理函数
 * @param  event_handler_arg: 用户参数
 */
esp_err_t esp_event_handler_register(
    esp_event_base_t event_base,
    int32_t event_id,
    esp_event_handler_t event_handler,
    void *event_handler_arg);
```

### 扫描结果结构体

```c
/**
 * Wi-Fi AP记录结构体
 */
typedef struct {
    uint8_t bssid[6];           /* AP的MAC地址 */
    uint8_t ssid[33];           /* SSID名称 */
    uint8_t primary;            /* 主信道 */
    wifi_second_chan_t second;  /* 辅助信道 */
    int8_t rssi;                /* 信号强度 (dBm) */
    wifi_auth_mode_t authmode;  /* 认证模式 */
    wifi_cipher_type_t pairwise_cipher;   /* 成对加密方式 */
    wifi_cipher_type_t group_cipher;      /* 组加密方式 */
    uint32_t phy_11b : 1;       /* 是否支持802.11b */
    uint32_t phy_11g : 1;       /* 是否支持802.11g */
    uint32_t phy_11n : 1;       /* 是否支持802.11n */
    uint32_t phy_lr : 1;        /* 是否支持LR模式 */
    wifi_country_t country;     /* 国家代码 */
} wifi_ap_record_t;
```

## 代码示例

### 扫描周围WiFi热点并打印信息

```c
#include "esp_log.h"
#include "esp_wifi.h"
#include "esp_event.h"
#include "esp_netif.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include <string.h>

static const char *TAG = "WiFi_SCAN";

/* Wi-Fi事件处理函数 */
static void wifi_event_handler(void *arg,
                                esp_event_base_t event_base,
                                int32_t event_id,
                                void *event_data)
{
    if (event_base == WIFI_EVENT)
    {
        switch (event_id)
        {
        case WIFI_EVENT_SCAN_DONE:
            ESP_LOGI(TAG, "WiFi扫描完成");
            xTaskNotifyGive(scan_task_handle);
            break;

        case WIFI_EVENT_STA_START:
            ESP_LOGI(TAG, "WiFi STA模式已启动");
            break;

        default:
            break;
        }
    }
}

/**
 * @brief  执行WiFi扫描并打印结果
 */
void wifi_scan_and_print(void)
{
    uint16_t ap_count = 0;
    wifi_ap_record_t *ap_records;

    /* 1. 获取扫描到的AP数量 */
    esp_wifi_scan_get_ap_num(&ap_count);
    ESP_LOGI(TAG, "共扫描到 %d 个WiFi热点", ap_count);

    if (ap_count == 0) return;

    /* 2. 分配存储空间 */
    ap_records = (wifi_ap_record_t *)malloc(
        sizeof(wifi_ap_record_t) * ap_count);

    /* 3. 获取AP记录 */
    esp_wifi_scan_get_ap_records(&ap_count, ap_records);

    /* 4. 打印扫描结果 */
    ESP_LOGI(TAG, "%-4s %-32s %-4s %-6s %-8s",
             "序号", "SSID", "信道", "RSSI", "加密方式");

    for (int i = 0; i < ap_count; i++)
    {
        /* 认证模式转字符串 */
        const char *auth_str;
        switch (ap_records[i].authmode)
        {
        case WIFI_AUTH_OPEN:        auth_str = "OPEN";  break;
        case WIFI_AUTH_WEP:         auth_str = "WEP";   break;
        case WIFI_AUTH_WPA_PSK:     auth_str = "WPA";   break;
        case WIFI_AUTH_WPA2_PSK:    auth_str = "WPA2";  break;
        case WIFI_AUTH_WPA_WPA2_PSK:auth_str = "WPA2";  break;
        case WIFI_AUTH_WPA3_PSK:    auth_str = "WPA3";  break;
        default:                    auth_str = "OTHER"; break;
        }

        ESP_LOGI(TAG, "%-4d %-32s %-4d %-6d %-8s",
                 i + 1,
                 ap_records[i].ssid,
                 ap_records[i].primary,
                 ap_records[i].rssi,
                 auth_str);
    }

    free(ap_records);
}

/**
 * @brief  WiFi初始化并扫描
 */
void wifi_scan_init(void)
{
    /* 1. 初始化网络接口 */
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());

    /* 2. 创建默认STA接口 */
    esp_netif_create_default_wifi_sta();

    /* 3. 初始化Wi-Fi驱动 */
    wifi_init_config_t cfg = wifi_init_config_default();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));

    /* 4. 注册事件处理 */
    esp_event_handler_register(WIFI_EVENT,
                                ESP_EVENT_ANY_ID,
                                wifi_event_handler,
                                NULL);

    /* 5. 设置STA模式 */
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));

    /* 6. 启动Wi-Fi */
    ESP_ERROR_CHECK(esp_wifi_start());

    ESP_LOGI(TAG, "WiFi初始化完成，开始扫描...");

    /* 7. 开始扫描（阻塞模式） */
    wifi_scan_config_t scan_config = {
        .ssid = NULL,        /* 扫描所有SSID */
        .bssid = NULL,       /* 扫描所有BSSID */
        .channel = 0,        /* 扫描所有信道 */
        .show_hidden = true, /* 显示隐藏SSID */
    };

    esp_wifi_scan_start(&scan_config, true);

    /* 8. 打印扫描结果 */
    wifi_scan_and_print();
}

void app_main(void)
{
    /* 初始化NVS（Wi-Fi需要NVS存储配置） */
    esp_err_t ret = nvs_flash_init();
    if (ret == ESP_ERR_NVS_NO_FREE_PAGES ||
        ret == ESP_ERR_NVS_NEW_VERSION_FOUND)
    {
        ESP_ERROR_CHECK(nvs_flash_erase());
        ret = nvs_flash_init();
    }
    ESP_ERROR_CHECK(ret);

    wifi_scan_init();
}
```

## 注意事项

> [!warning] NVS初始化
> Wi-Fi功能 ==依赖NVS（Non-Volatile Storage）== 来存储配置信息。在使用Wi-Fi之前，必须先调用 `nvs_flash_init()` 初始化NVS。如果NVS空间不足或版本不匹配，需要先擦除再重新初始化。

> [!warning] 扫描时间
> - 全信道扫描需要扫描所有13个信道，==耗时约500ms~2s==
> - 可以通过指定信道号来减少扫描时间
> - 阻塞模式（`block=true`）会等待扫描完成后才返回

> [!tip] 信号强度（RSSI）
> - RSSI（Received Signal Strength Indicator）单位为 ==dBm==
> - 典型值范围：-30dBm（极强）~ -90dBm（极弱）
> - 一般认为 RSSI > -70dBm 信号良好，< -85dBm 信号较差

> [!note] 隐藏SSID
> - 设置 `show_hidden = true` 可以扫描 ==隐藏SSID== 的热点
> - 隐藏热点的SSID字段为空，但BSSID仍然可见

> [!important] menuconfig配置
> 使用Wi-Fi功能前，确保在 `idf.py menuconfig` 中：
> - `Component config` -> `Wi-Fi` -> 启用Wi-Fi功能
> - 设置正确的Wi-Fi频段和国家代码

## 相关链接

- [[47-lwIP协议栈]] - lwIP协议栈（上一章）
- [[49-WiFi路由]] - WiFi路由/中继（下一章）

---

> 上一篇：[[47-lwIP协议栈]] | 下一篇：[[49-WiFi路由]]
