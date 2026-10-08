---
title: 第53章 TCP Client
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - TCP
  - 网络通信
  - Socket
aliases:
  - TCP客户端
  - TCP Client
---

# 第53章 TCP Client

## 概述

TCP（Transmission Control Protocol，传输控制协议）是一种==面向连接的、可靠的==传输层协议。TCP Client（客户端）主动向服务器发起连接请求，建立连接后进行双向数据传输。

本章基于正点原子ESP32-S3开发板，使用ESP-IDF的BSD Socket API实现TCP Client功能。

## 核心知识点

### TCP协议特点

| 特性 | 说明 |
|------|------|
| ==面向连接== | 通信前需要通过三次握手建立连接 |
| ==可靠传输== | 通过确认、重传、校验和保证数据可靠到达 |
| ==字节流== | 数据以字节流形式传输，无报文边界 |
| ==全双工== | 支持双向同时传输数据 |
| ==流量控制== | 使用滑动窗口机制控制发送速率 |
| ==拥塞控制== | 自动调整发送速率避免网络拥塞 |

### TCP三次握手

```mermaid
graph LR
    A[TCP Client] -->|SYN| B[TCP Server]
    B -->|SYN+ACK| A
    A -->|ACK| B
    A ---|连接建立| B
```

1. Client发送SYN包给Server
2. Server回复SYN+ACK包
3. Client发送ACK包，连接建立

### TCP Client工作流程

```
socket() → connect() → send()/recv() → close()
```

1. **创建套接字**：`socket(AF_INET, SOCK_STREAM, 0)`
2. **连接服务器**：`connect()` 发起三次握手
3. **数据收发**：`send()` / `recv()` 双向通信
4. **关闭连接**：`close()` 断开连接（四次挥手）

### TCP粘包问题

> [!warning] TCP粘包
> TCP是面向字节流的协议，发送方多次调用 `send()` 发送的数据可能被合并为一次接收，或者一次 `send()` 的数据被拆分为多次接收。这就是==TCP粘包==问题。

**解决粘包的方法**：

1. ==消息定长==：每条消息固定长度，不足补齐
2. ==消息头标识长度==：消息头部包含消息体长度字段
3. ==特殊分隔符==：使用特殊字符（如 `\r\n`）作为消息边界
4. ==应用层协议==：使用HTTP、MQTT等应用层协议自带消息边界

## 关键API函数

### socket() - 创建TCP套接字

```c
/**
 * @brief 创建TCP套接字
 *
 * @param domain     地址族：AF_INET（IPv4）
 * @param type       套接字类型：SOCK_STREAM（字节流）
 * @param protocol   协议：0（自动选择TCP）
 * @return int       套接字描述符，-1表示失败
 */
int socket(int domain, int type, int protocol);
```

### connect() - 连接服务器

```c
/**
 * @brief 连接TCP服务器
 *
 * @param sockfd     套接字描述符
 * @param addr       服务器地址
 * @param addrlen    地址长度
 * @return int       0成功，-1失败
 */
int connect(int sockfd, const struct sockaddr *addr, socklen_t addrlen);
```

### send() / recv() - 收发数据

```c
/**
 * @brief 发送数据
 */
ssize_t send(int sockfd, const void *buf, size_t len, int flags);

/**
 * @brief 接收数据
 */
ssize_t recv(int sockfd, void *buf, size_t len, int flags);
```

### close() - 关闭连接

```c
/**
 * @brief 关闭套接字连接
 */
int close(int sockfd);
```

### fcntl() - 设置非阻塞模式

```c
#include <fcntl.h>

/**
 * @brief 设置套接字为非阻塞模式
 *
 * @param sockfd  套接字描述符
 * @param cmd     F_GETFL / F_SETFL
 * @param arg     O_NONBLOCK
 */
int fcntl(int sockfd, int cmd, int arg);

// 设置非阻塞模式示例：
int flags = fcntl(sock, F_GETFL, 0);
fcntl(sock, F_SETFL, flags | O_NONBLOCK);
```

## 代码示例

### TCP Client连接服务器并通信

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
#include "lwip/err.h"

static const char *TAG = "TCP_CLIENT";

#define SERVER_IP       "192.168.1.100"
#define SERVER_PORT     8080
#define TCP_BUFFER_SIZE 1024

/**
 * @brief TCP客户端任务
 */
static void tcp_client_task(void *pvParameters)
{
    char rx_buffer[TCP_BUFFER_SIZE];
    char addr_str[128];

    while (1) {
        /* 1. 创建TCP套接字 */
        int sock = socket(AF_INET, SOCK_STREAM, 0);
        if (sock < 0) {
            ESP_LOGE(TAG, "创建套接字失败: errno=%d", errno);
            vTaskDelay(pdMS_TO_TICKS(5000));
            continue;
        }
        ESP_LOGI(TAG, "TCP套接字创建成功");

        /* 2. 设置服务器地址 */
        struct sockaddr_in server_addr;
        memset(&server_addr, 0, sizeof(server_addr));
        server_addr.sin_family = AF_INET;
        server_addr.sin_port = htons(SERVER_PORT);
        server_addr.sin_addr.s_addr = inet_addr(SERVER_IP);

        /* 将IP地址转换为可读字符串 */
        inet_ntop(AF_INET, &server_addr.sin_addr, addr_str, sizeof(addr_str));
        ESP_LOGI(TAG, "正在连接服务器 %s:%d ...", addr_str, SERVER_PORT);

        /* 3. 连接服务器 */
        int err = connect(sock, (struct sockaddr *)&server_addr, sizeof(server_addr));
        if (err != 0) {
            ESP_LOGE(TAG, "连接服务器失败: errno=%d", errno);
            close(sock);
            vTaskDelay(pdMS_TO_TICKS(5000));
            continue;
        }
        ESP_LOGI(TAG, "已连接到服务器 %s:%d", addr_str, SERVER_PORT);

        /* 4. 数据收发循环 */
        while (1) {
            /* 发送数据 */
            const char *send_data = "Hello from ESP32-S3 TCP Client!";
            int send_len = send(sock, send_data, strlen(send_data), 0);
            if (send_len < 0) {
                ESP_LOGE(TAG, "发送数据失败: errno=%d", errno);
                break;
            }
            ESP_LOGI(TAG, "已发送 %d 字节", send_len);

            /* 接收数据 */
            int len = recv(sock, rx_buffer, sizeof(rx_buffer) - 1, 0);
            if (len < 0) {
                ESP_LOGE(TAG, "接收数据失败: errno=%d", errno);
                break;
            } else if (len == 0) {
                ESP_LOGI(TAG, "服务器已关闭连接");
                break;
            }

            rx_buffer[len] = 0;  // 添加字符串结束符
            ESP_LOGI(TAG, "收到 %d 字节: %s", len, rx_buffer);

            /* 间隔3秒发送一次 */
            vTaskDelay(pdMS_TO_TICKS(3000));
        }

        /* 5. 关闭连接 */
        ESP_LOGI(TAG, "关闭TCP连接");
        shutdown(sock, SHUT_RDWR);
        close(sock);

        /* 等待5秒后重新连接 */
        vTaskDelay(pdMS_TO_TICKS(5000));
    }
}

/**
 * @brief 带消息头长度标识的TCP通信（解决粘包问题）
 */
static void tcp_client_with_length_prefix(void)
{
    int sock = socket(AF_INET, SOCK_STREAM, 0);
    // ... 连接服务器代码同上 ...

    /* 发送带长度前缀的消息 */
    const char *message = "This is a message with length prefix";
    uint32_t msg_len = htonl(strlen(message));  // 转为网络字节序

    /* 先发送4字节长度 */
    send(sock, &msg_len, sizeof(msg_len), 0);
    /* 再发送消息体 */
    send(sock, message, strlen(message), 0);

    /* 接收端处理：先读4字节长度，再按长度读取消息体 */
    uint32_t recv_len = 0;
    recv(sock, &recv_len, sizeof(recv_len), MSG_WAITALL);
    recv_len = ntohl(recv_len);  // 转为主机字节序

    char *recv_buf = malloc(recv_len + 1);
    recv(sock, recv_buf, recv_len, MSG_WAITALL);
    recv_buf[recv_len] = 0;
    ESP_LOGI(TAG, "收到消息: %s", recv_buf);
    free(recv_buf);

    close(sock);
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

    /* 创建TCP客户端任务 */
    xTaskCreate(tcp_client_task, "tcp_client", 4096, NULL, 5, NULL);
}
```

## 注意事项

> [!warning] 连接超时处理
> `connect()` 默认是阻塞调用，如果服务器不可达，可能会长时间阻塞。建议：
> 1. 使用 `fcntl()` 设置非阻塞模式，配合 `select()` 实现超时连接
> 2. 或使用FreeRTOS定时器监控连接状态

> [!important] 断线重连机制
> TCP连接可能因网络波动、服务器重启等原因断开。建议在应用层实现==断线重连机制==：
> 1. 检测 `send()` / `recv()` 返回值
> 2. 连接断开后自动重连
> 3. 设置合理的重连间隔（指数退避策略）

> [!tip] 心跳保活
> 长连接中建议实现心跳机制，定期发送心跳包检测连接是否正常：
> ```c
// TCP Keep-Alive选项
int keepalive = 1;
int keepidle = 30;   // 空闲30秒后开始发送keepalive探测
int keepintvl = 10;  // 探测间隔10秒
int keepcnt = 3;     // 最多探测3次
setsockopt(sock, SOL_SOCKET, SO_KEEPALIVE, &keepalive, sizeof(keepalive));
setsockopt(sock, IPPROTO_TCP, TCP_KEEPIDLE, &keepidle, sizeof(keepidle));
setsockopt(sock, IPPROTO_TCP, TCP_KEEPINTVL, &keepintvl, sizeof(keepintvl));
setsockopt(sock, IPPROTO_TCP, TCP_KEEPCNT, &keepcnt, sizeof(keepcnt));
> ```

> [!note] TCP四次挥手
> 关闭TCP连接时，双方需要通过四次挥手（FIN → ACK → FIN → ACK）来安全断开连接。调用 `close()` 后，套接字会进入TIME_WAIT状态，持续2MSL（最大报文段生存时间）后才完全释放。

## 相关笔记

- [[52-UDP通信]] - UDP无连接通信协议
- [[54-TCP-Server]] - TCP服务器实现

---

> 上一篇：[[52-UDP通信]] | 下一篇：[[54-TCP-Server]]
