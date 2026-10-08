---
title: 第52章 UDP通信
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - UDP
  - 网络通信
  - Socket
aliases:
  - UDP协议
  - UDP通信
  - 用户数据报协议
---

# 第52章 UDP通信

## 概述

UDP（User Datagram Protocol，用户数据报协议）是一种无连接的传输层协议。与TCP不同，UDP不保证数据的可靠传输，但具有==低延迟、高效率==的特点，适用于对实时性要求高但对少量丢包不敏感的应用场景。

本章基于正点原子ESP32-S3开发板，使用ESP-IDF的BSD Socket API实现UDP通信。

## 核心知识点

### UDP协议特点

| 特性 | 说明 |
|------|------|
| ==无连接== | 发送数据前不需要建立连接 |
| ==不可靠== | 不保证数据到达、不保证顺序 |
| ==高效== | 头部仅8字节，开销小 |
| ==支持广播/组播== | 可以向多个接收者同时发送数据 |
| ==面向报文== | 保留应用层报文边界 |

### UDP vs TCP对比

| 对比项 | UDP | TCP |
|--------|-----|-----|
| 连接方式 | 无连接 | 面向连接 |
| 可靠性 | 不可靠 | 可靠传输 |
| 传输效率 | 高 | 较低 |
| 头部开销 | 8字节 | 20字节（最小） |
| 传输模式 | 报文传输 | 字节流传输 |
| 流量控制 | 无 | 有（滑动窗口） |
| 拥塞控制 | 无 | 有 |
| 适用场景 | 实时音视频、DNS、SNMP | 文件传输、HTTP、邮件 |

### 适用场景

- ==实时音视频==：视频会议、语音通话（允许少量丢包，但延迟敏感）
- ==DNS查询==：域名解析（请求/响应数据量小）
- ==SNMP==：网络管理协议
- ==NTP时间同步==：网络时间协议
- ==游戏通信==：多人在线游戏的状态同步
- ==IoT设备通信==：传感器数据上报

### 广播与组播

> [!tip] 广播（Broadcast）
> 广播地址为 `255.255.255.255`（受限广播）或子网广播地址（如 `192.168.1.255`）。广播数据会被发送到同一网络中的所有主机。使用广播需要通过 `setsockopt()` 设置 `SO_BROADCAST` 选项。

> [!note] 组播（Multicast）
> 组播使用D类IP地址（224.0.0.0 ~ 239.255.255.255），数据只发送到加入了特定组播组的接收者。组播比广播更高效，不会影响不相关的设备。

## 关键API函数

### socket() - 创建UDP套接字

```c
/**
 * @brief 创建UDP套接字
 *
 * @param domain     地址族：AF_INET（IPv4）
 * @param type       套接字类型：SOCK_DGRAM（数据报）
 * @param protocol   协议：0（自动选择UDP）
 * @return int       套接字描述符，-1表示失败
 */
int socket(int domain, int type, int protocol);
```

### sendto() - 发送数据报

```c
/**
 * @brief 发送UDP数据报
 *
 * @param sockfd     套接字描述符
 * @param buf        发送缓冲区
 * @param len        发送数据长度
 * @param flags      标志位（通常为0）
 * @param dest_addr  目标地址
 * @param addrlen    目标地址长度
 * @return ssize_t   发送字节数，-1表示失败
 */
ssize_t sendto(int sockfd, const void *buf, size_t len, int flags,
               const struct sockaddr *dest_addr, socklen_t addrlen);
```

### recvfrom() - 接收数据报

```c
/**
 * @brief 接收UDP数据报
 *
 * @param sockfd       套接字描述符
 * @param buf          接收缓冲区
 * @param len          缓冲区大小
 * @param flags        标志位（通常为0）
 * @param src_addr     发送方地址（输出参数）
 * @param addrlen      地址长度（输入/输出参数）
 * @return ssize_t     接收字节数，-1表示失败
 */
ssize_t recvfrom(int sockfd, void *buf, size_t len, int flags,
                 struct sockaddr *src_addr, socklen_t *addrlen);
```

### setsockopt() - 设置套接字选项

```c
/**
 * @brief 设置套接字选项
 *
 * @param sockfd    套接字描述符
 * @param level     选项级别：SOL_SOCKET
 * @param optname   选项名：SO_BROADCAST（允许广播）
 * @param optval    选项值
 * @param optlen    选项值长度
 * @return int      0成功，-1失败
 */
int setsockopt(int sockfd, int level, int optname,
               const void *optval, socklen_t optlen);
```

### 辅助函数

```c
/* 将IP地址字符串转换为网络字节序整数 */
in_addr_t inet_addr(const char *cp);

/* 将主机字节序转换为网络字节序（16位） */
uint16_t htons(uint16_t hostshort);

/* 将IP地址字符串转换为网络地址结构 */
const char *inet_pton(int af, const char *src, void *dst);

/* 将网络地址结构转换为IP地址字符串 */
const char *inet_ntop(int af, const void *src, char *dst, socklen_t size);
```

## 代码示例

### UDP回显服务器（Echo Server）

```c
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_system.h"
#include "esp_wifi.h"
#include "esp_event.h"
#include "esp_log.h"
#include "nvs_flash.h"
#include "lwip/sockets.h"
#include "lwip/netdb.h"

static const char *TAG = "UDP_ECHO";

#define UDP_PORT         8888
#define UDP_BUFFER_SIZE  1024

/**
 * @brief UDP回显服务器任务
 *
 * 接收客户端发送的数据，并将数据原样返回
 */
static void udp_echo_server_task(void *pvParameters)
{
    char rx_buffer[UDP_BUFFER_SIZE];
    char addr_str[128];

    while (1) {
        /* 1. 创建UDP套接字 */
        int sock = socket(AF_INET, SOCK_DGRAM, 0);
        if (sock < 0) {
            ESP_LOGE(TAG, "创建套接字失败: errno=%d", errno);
            vTaskDelay(pdMS_TO_TICKS(1000));
            continue;
        }
        ESP_LOGI(TAG, "UDP套接字创建成功");

        /* 2. 设置套接字选项（允许地址复用） */
        int opt = 1;
        setsockopt(sock, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt));

        /* 3. 绑定IP和端口 */
        struct sockaddr_in dest_addr;
        memset(&dest_addr, 0, sizeof(dest_addr));
        dest_addr.sin_family = AF_INET;
        dest_addr.sin_port = htons(UDP_PORT);
        dest_addr.sin_addr.s_addr = htonl(INADDR_ANY);  // 监听所有网络接口

        int err = bind(sock, (struct sockaddr *)&dest_addr, sizeof(dest_addr));
        if (err < 0) {
            ESP_LOGE(TAG, "绑定失败: errno=%d", errno);
            close(sock);
            vTaskDelay(pdMS_TO_TICKS(1000));
            continue;
        }
        ESP_LOGI(TAG, "UDP服务器已启动，监听端口: %d", UDP_PORT);

        /* 4. 循环接收和发送数据 */
        while (1) {
            struct sockaddr_in source_addr;
            socklen_t socklen = sizeof(source_addr);
            int len = recvfrom(sock, rx_buffer, sizeof(rx_buffer) - 1, 0,
                              (struct sockaddr *)&source_addr, &socklen);

            if (len < 0) {
                ESP_LOGE(TAG, "接收数据失败: errno=%d", errno);
                break;
            }

            /* 获取发送方IP地址 */
            inet_ntop(AF_INET, &source_addr.sin_addr, addr_str, sizeof(addr_str));
            rx_buffer[len] = 0;  // 添加字符串结束符

            ESP_LOGI(TAG, "收到来自 %s:%d 的数据 (%d字节): %s",
                     addr_str, ntohs(source_addr.sin_port), len, rx_buffer);

            /* 5. 将数据原样返回（Echo） */
            int send_len = sendto(sock, rx_buffer, len, 0,
                                  (struct sockaddr *)&source_addr, sizeof(source_addr));
            if (send_len < 0) {
                ESP_LOGE(TAG, "发送数据失败: errno=%d", errno);
            }
        }

        close(sock);
    }
}

/**
 * @brief UDP广播发送示例
 */
static void udp_broadcast_send_task(void *pvParameters)
{
    char tx_buffer[] = "Hello from ESP32-S3 (Broadcast)!";

    while (1) {
        /* 创建UDP套接字 */
        int sock = socket(AF_INET, SOCK_DGRAM, 0);
        if (sock < 0) {
            ESP_LOGE(TAG, "创建套接字失败: errno=%d", errno);
            vTaskDelay(pdMS_TO_TICKS(5000));
            continue;
        }

        /* 设置广播选项 */
        int broadcast = 1;
        setsockopt(sock, SOL_SOCKET, SO_BROADCAST, &broadcast, sizeof(broadcast));

        /* 设置广播目标地址 */
        struct sockaddr_in broadcast_addr;
        memset(&broadcast_addr, 0, sizeof(broadcast_addr));
        broadcast_addr.sin_family = AF_INET;
        broadcast_addr.sin_port = htons(UDP_PORT);
        broadcast_addr.sin_addr.s_addr = inet_addr("192.168.1.255");  // 子网广播地址

        /* 发送广播数据 */
        int err = sendto(sock, tx_buffer, strlen(tx_buffer), 0,
                        (struct sockaddr *)&broadcast_addr, sizeof(broadcast_addr));
        if (err < 0) {
            ESP_LOGE(TAG, "广播发送失败: errno=%d", errno);
        } else {
            ESP_LOGI(TAG, "广播发送成功: %s", tx_buffer);
        }

        close(sock);
        vTaskDelay(pdMS_TO_TICKS(5000));  // 每5秒发送一次
    }
}

void app_main(void)
{
    /* 初始化NVS */
    esp_err_t ret = nvs_flash_init();
    if (ret == ESP_ERR_NVS_NO_FREE_PAGES || ret == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        ret = nvs_flash_init();
    }
    ESP_ERROR_CHECK(ret);

    /* 初始化WiFi（STA模式） */
    wifi_init_sta();  // 参见WiFi初始化代码

    /* 创建UDP回显服务器任务 */
    xTaskCreate(udp_echo_server_task, "udp_echo_server", 4096, NULL, 5, NULL);

    /* 创建UDP广播发送任务 */
    xTaskCreate(udp_broadcast_send_task, "udp_broadcast", 4096, NULL, 5, NULL);
}
```

## 注意事项

> [!warning] UDP数据报大小限制
> UDP数据报的理论最大长度为65507字节（65535 - 20字节IP头 - 8字节UDP头）。但实际应用中建议==不超过1472字节==（以太网MTU 1500 - 20字节IP头 - 8字节UDP头），避免IP层分片导致丢包率增加。

> [!important] UDP不保证可靠传输
> UDP没有确认和重传机制，数据报可能丢失、重复或乱序到达。如果应用需要可靠传输，请使用[[53-TCP-Client]]或在应用层实现可靠性机制。

> [!tip] 提高UDP可靠性的方法
> 1. 应用层添加序列号和确认机制
> 2. 适当控制发送速率，避免网络拥塞
> 3. 使用前向纠错（FEC）编码
> 4. 设置合理的超时重传策略

> [!note] 端口复用
> 使用 `SO_REUSEADDR` 选项可以允许多个套接字绑定到同一地址和端口，这在服务器重启时特别有用，可以避免"Address already in use"错误。

## 相关笔记

- [[51-WiFi一键配网]] - WiFi配网，获取网络连接
- [[53-TCP-Client]] - TCP客户端通信

---

> 上一篇：[[51-WiFi一键配网]] | 下一篇：[[53-TCP-Client]]
