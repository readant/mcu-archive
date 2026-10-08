---
title: 第54章 TCP Server
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - TCP
  - 网络通信
  - Socket
  - 服务器
aliases:
  - TCP服务器
  - TCP Server
---

# 第54章 TCP Server

## 概述

TCP Server（TCP服务器）在网络通信中扮演被动角色，等待客户端主动发起连接。服务器需要同时处理多个客户端的连接请求，ESP32-S3利用FreeRTOS多任务机制可以高效地实现并发服务器。

本章基于正点原子ESP32-S3开发板，实现多客户端TCP服务器。

## 核心知识点

### TCP Server工作流程

```
socket() → bind() → listen() → accept() → send()/recv() → close()
```

```mermaid
graph TD
    A[socket 创建套接字] --> B[bind 绑定IP和端口]
    B --> C[listen 开始监听]
    C --> D[accept 等待客户端连接]
    D --> E[创建新任务处理客户端]
    E --> F[send/recv 数据收发]
    F --> G[close 关闭客户端连接]
    G --> D
```

1. **创建套接字**：`socket(AF_INET, SOCK_STREAM, 0)`
2. **绑定地址**：`bind()` 将套接字绑定到指定IP和端口
3. **开始监听**：`listen()` 设置最大等待连接队列
4. **接受连接**：`accept()` 阻塞等待客户端连接（返回新的套接字描述符）
5. **数据收发**：使用accept返回的新套接字进行通信
6. **关闭连接**：`close()` 关闭客户端连接

### 多客户端处理

> [!important] 并发服务器设计
> TCP Server的核心挑战是如何同时处理多个客户端。ESP32-S3使用==FreeRTOS多任务==机制，为每个客户端创建独立的任务来处理通信：

- **主任务**：负责监听和接受新连接
- **客户端任务**：每个客户端连接创建一个独立任务，负责数据收发
- **资源管理**：需要限制最大客户端数量，防止资源耗尽

### accept()阻塞特性

`accept()` 是阻塞调用，当没有客户端连接时会一直等待。在ESP-IDF中，通常将其放在独立任务中运行，不会影响其他任务的执行。

## 关键API函数

### bind() - 绑定IP和端口

```c
/**
 * @brief 将套接字绑定到指定地址和端口
 *
 * @param sockfd    套接字描述符
 * @param addr      要绑定的地址
 * @param addrlen   地址长度
 * @return int      0成功，-1失败
 */
int bind(int sockfd, const struct sockaddr *addr, socklen_t addrlen);
```

### listen() - 开始监听

```c
/**
 * @brief 开始监听连接请求
 *
 * @param sockfd    套接字描述符
 * @param backlog   等待连接队列的最大长度
 * @return int      0成功，-1失败
 */
int listen(int sockfd, int backlog);
```

### accept() - 接受客户端连接

```c
/**
 * @brief 接受客户端连接（阻塞）
 *
 * @param sockfd       监听套接字描述符
 * @param addr         客户端地址（输出参数，可为NULL）
 * @param addrlen      地址长度（输入/输出参数，可为NULL）
 * @return int         新的套接字描述符（用于与该客户端通信），-1失败
 */
int accept(int sockfd, struct sockaddr *addr, socklen_t *addrlen);
```

### getaddrinfo() - 地址解析

```c
/**
 * @brief 解析主机名和服务名
 *
 * @param node       主机名或IP地址
 * @param service    端口号或服务名
 * @param hints      地址提示
 * @param res        结果链表
 * @return int       0成功，非0失败
 */
int getaddrinfo(const char *node, const char *service,
                const struct addrinfo *hints, struct addrinfo **res);

/* 释放结果链表 */
void freeaddrinfo(struct addrinfo *res);
```

## 代码示例

### 多客户端TCP服务器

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

static const char *TAG = "TCP_SERVER";

#define SERVER_PORT         8080
#define TCP_BUFFER_SIZE     1024
#define MAX_CLIENTS         5       // 最大客户端数量
#define CLIENT_TASK_STACK   4096    // 客户端任务栈大小
#define CLIENT_TASK_PRIORITY 5

/* 客户端连接信息结构体 */
typedef struct {
    int sock;                   // 客户端套接字
    struct sockaddr_in addr;    // 客户端地址
    char addr_str[128];         // 地址字符串
} client_info_t;

static int current_clients = 0;  // 当前连接的客户端数量

/**
 * @brief 客户端通信任务
 *
 * 每个客户端连接后创建此任务，负责与该客户端的数据收发
 */
static void tcp_client_task(void *pvParameters)
{
    client_info_t *client = (client_info_t *)pvParameters;
    char rx_buffer[TCP_BUFFER_SIZE];

    ESP_LOGI(TAG, "新客户端连接: %s:%d (当前连接数: %d)",
             client->addr_str, ntohs(client->addr.sin_port), current_clients);

    /* 发送欢迎消息 */
    const char *welcome = "Welcome to ESP32-S3 TCP Server!\r\n";
    send(client->sock, welcome, strlen(welcome), 0);

    /* 数据收发循环 */
    while (1) {
        int len = recv(client->sock, rx_buffer, sizeof(rx_buffer) - 1, 0);

        if (len < 0) {
            ESP_LOGE(TAG, "接收数据失败: errno=%d (%s)",
                     errno, strerror(errno));
            break;
        } else if (len == 0) {
            ESP_LOGI(TAG, "客户端 %s 断开连接", client->addr_str);
            break;
        }

        rx_buffer[len] = 0;  // 添加字符串结束符
        ESP_LOGI(TAG, "来自 %s 的数据 (%d字节): %s",
                 client->addr_str, len, rx_buffer);

        /* Echo回显：将收到的数据原样返回 */
        int send_len = send(client->sock, rx_buffer, len, 0);
        if (send_len < 0) {
            ESP_LOGE(TAG, "发送数据失败: errno=%d", errno);
            break;
        }
    }

    /* 关闭客户端连接并释放资源 */
    ESP_LOGI(TAG, "关闭客户端 %s 的连接", client->addr_str);
    shutdown(client->sock, SHUT_RDWR);
    close(client->sock);
    current_clients--;
    free(client);
    vTaskDelete(NULL);  // 删除自身任务
}

/**
 * @brief TCP服务器主任务
 *
 * 负责监听端口并接受客户端连接
 */
static void tcp_server_task(void *pvParameters)
{
    char addr_str[128];

    while (1) {
        /* 1. 创建TCP套接字 */
        int listen_sock = socket(AF_INET, SOCK_STREAM, 0);
        if (listen_sock < 0) {
            ESP_LOGE(TAG, "创建套接字失败: errno=%d", errno);
            vTaskDelay(pdMS_TO_TICKS(5000));
            continue;
        }

        /* 2. 设置套接字选项 */
        int opt = 1;
        setsockopt(listen_sock, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt));

        /* 3. 绑定地址和端口 */
        struct sockaddr_in server_addr;
        memset(&server_addr, 0, sizeof(server_addr));
        server_addr.sin_family = AF_INET;
        server_addr.sin_port = htons(SERVER_PORT);
        server_addr.sin_addr.s_addr = htonl(INADDR_ANY);

        if (bind(listen_sock, (struct sockaddr *)&server_addr, sizeof(server_addr)) < 0) {
            ESP_LOGE(TAG, "绑定失败: errno=%d", errno);
            close(listen_sock);
            vTaskDelay(pdMS_TO_TICKS(5000));
            continue;
        }

        /* 4. 开始监听 */
        if (listen(listen_sock, MAX_CLIENTS) < 0) {
            ESP_LOGE(TAG, "监听失败: errno=%d", errno);
            close(listen_sock);
            vTaskDelay(pdMS_TO_TICKS(5000));
            continue;
        }

        ESP_LOGI(TAG, "TCP服务器已启动，监听端口: %d", SERVER_PORT);

        /* 5. 循环接受客户端连接 */
        while (1) {
            struct sockaddr_in client_addr;
            socklen_t client_addr_len = sizeof(client_addr);

            ESP_LOGI(TAG, "等待客户端连接... (当前连接数: %d/%d)",
                     current_clients, MAX_CLIENTS);

            /* accept阻塞等待客户端连接 */
            int client_sock = accept(listen_sock,
                                     (struct sockaddr *)&client_addr,
                                     &client_addr_len);

            if (client_sock < 0) {
                ESP_LOGE(TAG, "接受连接失败: errno=%d", errno);
                break;
            }

            /* 检查客户端数量限制 */
            if (current_clients >= MAX_CLIENTS) {
                ESP_LOGW(TAG, "客户端数量已达上限 (%d)，拒绝新连接", MAX_CLIENTS);
                const char *msg = "Server busy, try again later.\r\n";
                send(client_sock, msg, strlen(msg), 0);
                close(client_sock);
                continue;
            }

            /* 获取客户端地址信息 */
            inet_ntop(AF_INET, &client_addr.sin_addr, addr_str, sizeof(addr_str));
            ESP_LOGI(TAG, "接受来自 %s:%d 的连接",
                     addr_str, ntohs(client_addr.sin_port));

            /* 6. 创建客户端信息并启动通信任务 */
            client_info_t *client = malloc(sizeof(client_info_t));
            if (client == NULL) {
                ESP_LOGE(TAG, "内存分配失败");
                close(client_sock);
                continue;
            }

            client->sock = client_sock;
            client->addr = client_addr;
            strncpy(client->addr_str, addr_str, sizeof(client->addr_str) - 1);
            current_clients++;

            /* 为每个客户端创建独立任务 */
            char task_name[32];
            snprintf(task_name, sizeof(task_name), "tcp_client_%d", client_sock);
            xTaskCreate(tcp_client_task, task_name,
                       CLIENT_TASK_STACK, client,
                       CLIENT_TASK_PRIORITY, NULL);
        }

        close(listen_sock);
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

    /* 创建TCP服务器任务 */
    xTaskCreate(tcp_server_task, "tcp_server", 8192, NULL, 5, NULL);
}
```

## 注意事项

> [!warning] 客户端数量限制
> ESP32-S3的内存有限，每个客户端任务需要约4KB以上的栈空间。建议==限制最大客户端数量==（通常5~10个），并在达到上限时拒绝新连接。

> [!important] 资源泄漏防范
> 当客户端异常断开时，必须确保：
> 1. 关闭套接字：`close(client_sock)`
> 2. 释放内存：`free(client)`
> 3. 删除任务：`vTaskDelete(NULL)`
> 否则会导致内存泄漏和任务堆积。

> [!tip] select/poll多路复用
> 如果需要更高效地管理多个连接（而不是为每个客户端创建任务），可以使用 `select()` 或 `poll()` 实现I/O多路复用：
> ```c
> fd_set read_fds;
> FD_ZERO(&read_fds);
> FD_SET(listen_sock, &read_fds);
> int max_fd = listen_sock;
>
> // 添加所有客户端套接字
> // ...
>
> int activity = select(max_fd + 1, &read_fds, NULL, NULL, &timeout);
> ```

> [!note] INADDR_ANY说明
> `INADDR_ANY` 表示绑定到所有可用的网络接口。如果ESP32-S3同时连接了WiFi和以太网，服务器将在所有接口上监听。如果只想在特定接口上监听，可以指定具体的IP地址。

## 相关笔记

- [[53-TCP-Client]] - TCP客户端实现
- [[55-MQTT连接阿里云]] - 基于TCP的MQTT协议通信

---

> 上一篇：[[53-TCP-Client]] | 下一篇：[[55-MQTT连接阿里云]]
