---
title: 第47章 lwIP轻量级TCP/IP协议栈
date: 2026-04-23
tags:
  - ESP32-S3
  - 正点原子
  - lwIP
  - TCP/IP
  - Socket
  - 网络编程
aliases:
  - lwIP协议栈
  - TCP/IP
  - Socket编程
  - lwIP
---

# 第47章 lwIP轻量级TCP/IP协议栈

## 概述

本章介绍 ==lwIP（Lightweight IP）== 轻量级TCP/IP协议栈，它是嵌入式系统中广泛使用的网络协议栈。ESP32-S3的Wi-Fi和以太网功能都基于lwIP实现。理解lwIP的工作原理和Socket编程接口，是进行ESP32-S3网络开发的基础。

## 核心知识点

### 1. lwIP介绍

lwIP（Lightweight IP）是瑞典SICS研究所开发的 ==轻量级TCP/IP协议栈==，专为嵌入式系统设计：

| 特性 | 说明 |
|------|------|
| 占用资源少 | RAM最小约40KB，ROM最小约几十KB |
| 功能完整 | 支持TCP、UDP、ICMP、IP、ARP、DHCP等 |
| API丰富 | 提供Raw API、Netconn API、Socket API |
| 开源免费 | BSD许可证 |
| 广泛使用 | 被众多嵌入式平台采用 |

> [!tip] ESP32-S3中的lwIP
> ESP-IDF集成了lwIP协议栈，通过 ==ESP-IDF的网络接口层== 与Wi-Fi/以太网硬件对接。开发者可以使用标准的 ==BSD Socket API== 进行网络编程。

### 2. TCP/IP协议族概述

TCP/IP协议族分为四层：

```
+------------------+
|   应用层         |  HTTP, FTP, MQTT, WebSocket...
+------------------+
|   传输层         |  TCP, UDP
+------------------+
|   网络层         |  IP, ICMP, ARP
+------------------+
|   链路层         |  Ethernet, Wi-Fi (802.11)
+------------------+
```

各层功能：

| 层次 | 协议 | 功能 |
|------|------|------|
| 应用层 | HTTP, MQTT, FTP | 面向用户的应用协议 |
| 传输层 | TCP, UDP | 端到端数据传输 |
| 网络层 | IP, ICMP, ARP | 路由寻址、数据包转发 |
| 链路层 | Ethernet, Wi-Fi | 物理帧传输 |

### 3. TCP vs UDP

| 特性 | TCP | UDP |
|------|-----|-----|
| 连接方式 | ==面向连接==（三次握手） | 无连接 |
| 可靠性 | 可靠传输（确认重传） | 不可靠传输 |
| 顺序保证 | 保证数据顺序 | 不保证顺序 |
| 速度 | 较慢 | ==较快== |
| 开销 | 较大（头部20字节+选项） | 较小（头部8字节） |
| 应用场景 | HTTP、FTP、MQTT | DNS、NTP、视频流 |

> [!important] 选择建议
> - 需要可靠传输的场景使用 ==TCP==（如文件传输、HTTP请求）
> - 对实时性要求高、允许少量丢包的场景使用 ==UDP==（如音频流、视频流）
> - ESP32-S3的MQTT通信使用TCP

### 4. IP地址与端口

- **IP地址**：网络中设备的唯一标识（如 `192.168.1.100`）
- **端口**：设备上应用程序的标识（0~65535）
  - 常用端口：HTTP(80), HTTPS(443), FTP(21), MQTT(1883), SSH(22)

```
IP地址 + 端口 = 套接字地址（Socket Address）

例如：192.168.1.100:8080 表示IP为192.168.1.100的设备上的8080端口
```

### 5. Socket编程概念

Socket（套接字）是网络编程的核心抽象：

```
Socket通信模型（TCP）：

Server端                    Client端
  |                           |
  | socket()                  | socket()
  | bind()                    |
  | listen()                  |
  | accept() <------ connect()
  | recv() <------- send()
  | send() -------> recv()
  | close()          close()
```

### 6. ESP32-S3中lwIP的集成方式

ESP-IDF对lwIP进行了深度集成：

```
应用层
    |
    v
+------------------+
|  BSD Socket API  |  标准Socket接口
+------------------+
|  Netconn API     |  lwIP高级API
+------------------+
|  Raw API         |  lwIP底层API（回调方式）
+------------------+
|  lwIP Core       |  TCP/IP协议栈核心
+------------------+
|  ESP-IDF Netif   |  网络接口抽象层
+------------------+
|  Wi-Fi Driver    |  Wi-Fi驱动
+------------------+
```

> [!note] API选择
> - 推荐使用 ==BSD Socket API==，与标准网络编程一致，代码可移植性好
> - Netconn API是lwIP特有的，使用邮箱（mailbox）机制
> - Raw API效率最高但编程复杂，一般不推荐

## 关键API函数

### Socket API

```c
#include <sys/socket.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <unistd.h>

/**
 * @brief  创建套接字
 * @param  domain: 地址族 (AF_INET for IPv4)
 * @param  type: 套接字类型 (SOCK_STREAM for TCP, SOCK_DGRAM for UDP)
 * @param  protocol: 协议 (0 for default)
 * @retval 套接字描述符，-1表示失败
 */
int socket(int domain, int type, int protocol);

/**
 * @brief  绑定地址和端口
 * @param  sockfd: 套接字描述符
 * @param  addr: 地址结构体
 * @param  addrlen: 地址结构体大小
 */
int bind(int sockfd, const struct sockaddr *addr,
         socklen_t addrlen);

/**
 * @brief  监听连接（TCP服务器）
 * @param  sockfd: 套接字描述符
 * @param  backlog: 等待队列长度
 */
int listen(int sockfd, int backlog);

/**
 * @brief  接受连接（TCP服务器）
 * @param  sockfd: 套接字描述符
 * @param  addr: 客户端地址（输出）
 * @param  addrlen: 地址大小（输入/输出）
 * @retval 新的套接字描述符
 */
int accept(int sockfd, struct sockaddr *addr,
           socklen_t *addrlen);

/**
 * @brief  发起连接（TCP客户端）
 * @param  sockfd: 套接字描述符
 * @param  addr: 服务器地址
 * @param  addrlen: 地址大小
 */
int connect(int sockfd, const struct sockaddr *addr,
            socklen_t addrlen);

/**
 * @brief  发送数据（TCP）
 */
ssize_t send(int sockfd, const void *buf,
             size_t len, int flags);

/**
 * @brief  接收数据（TCP）
 */
ssize_t recv(int sockfd, void *buf,
             size_t len, int flags);

/**
 * @brief  发送数据（UDP）
 */
ssize_t sendto(int sockfd, const void *buf,
               size_t len, int flags,
               const struct sockaddr *dest_addr,
               socklen_t addrlen);

/**
 * @brief  接收数据（UDP）
 */
ssize_t recvfrom(int sockfd, void *buf,
                 size_t len, int flags,
                 struct sockaddr *src_addr,
                 socklen_t *addrlen);

/**
 * @brief  关闭套接字
 */
int close(int sockfd);
```

### 地址转换API

```c
#include <arpa/inet.h>

/**
 * @brief  将IP地址字符串转换为网络字节序整数
 * @param  cp: IP地址字符串（如"192.168.1.100"）
 * @retval 网络字节序的IP地址
 */
in_addr_t inet_addr(const char *cp);

/**
 * @brief  将主机字节序转换为网络字节序（16位）
 */
uint16_t htons(uint16_t hostshort);

/**
 * @brief  将网络字节序转换为主机字节序（16位）
 */
uint16_t ntohs(uint16_t netshort);

/**
 * @brief  将主机字节序转换为网络字节序（32位）
 */
uint32_t htonl(uint32_t hostlong);
```

## 代码示例

### TCP服务器简要流程

```c
#include <sys/socket.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <unistd.h>
#include "esp_log.h"

static const char *TAG = "TCP_SERVER";

#define PORT 8080

/**
 * @brief  TCP服务器任务
 */
void tcp_server_task(void *pvParameters)
{
    int server_sock, client_sock;
    struct sockaddr_in server_addr, client_addr;
    socklen_t client_len;
    char rx_buf[128];

    /* 1. 创建TCP套接字 */
    server_sock = socket(AF_INET, SOCK_STREAM, 0);
    if (server_sock < 0)
    {
        ESP_LOGE(TAG, "创建套接字失败");
        return;
    }

    /* 2. 绑定地址和端口 */
    server_addr.sin_family = AF_INET;
    server_addr.sin_addr.s_addr = htonl(INADDR_ANY);
    server_addr.sin_port = htons(PORT);

    if (bind(server_sock,
             (struct sockaddr *)&server_addr,
             sizeof(server_addr)) < 0)
    {
        ESP_LOGE(TAG, "绑定失败");
        close(server_sock);
        return;
    }

    /* 3. 开始监听 */
    if (listen(server_sock, 5) < 0)
    {
        ESP_LOGE(TAG, "监听失败");
        close(server_sock);
        return;
    }

    ESP_LOGI(TAG, "TCP服务器启动，端口: %d", PORT);

    /* 4. 等待并接受客户端连接 */
    while (1)
    {
        client_len = sizeof(client_addr);
        client_sock = accept(server_sock,
                             (struct sockaddr *)&client_addr,
                             &client_len);

        if (client_sock < 0)
        {
            ESP_LOGE(TAG, "接受连接失败");
            continue;
        }

        ESP_LOGI(TAG, "客户端连接: %s:%d",
                 inet_ntoa(client_addr.sin_addr),
                 ntohs(client_addr.sin_port));

        /* 5. 收发数据 */
        int len = recv(client_sock, rx_buf,
                       sizeof(rx_buf) - 1, 0);
        if (len > 0)
        {
            rx_buf[len] = '\0';
            ESP_LOGI(TAG, "收到: %s", rx_buf);

            /* 回显 */
            send(client_sock, rx_buf, len, 0);
        }

        /* 6. 关闭客户端连接 */
        close(client_sock);
    }

    close(server_sock);
}
```

### TCP客户端简要流程

```c
/**
 * @brief  TCP客户端连接示例
 */
void tcp_client_example(void)
{
    int sock;
    struct sockaddr_in server_addr;

    /* 创建套接字 */
    sock = socket(AF_INET, SOCK_STREAM, 0);

    /* 设置服务器地址 */
    server_addr.sin_family = AF_INET;
    server_addr.sin_addr.s_addr = inet_addr("192.168.1.1");
    server_addr.sin_port = htons(8080);

    /* 连接服务器 */
    if (connect(sock,
                (struct sockaddr *)&server_addr,
                sizeof(server_addr)) == 0)
    {
        /* 发送数据 */
        const char *msg = "Hello from ESP32-S3!";
        send(sock, msg, strlen(msg), 0);

        /* 接收响应 */
        char buf[128];
        int len = recv(sock, buf, sizeof(buf) - 1, 0);
        if (len > 0)
        {
            buf[len] = '\0';
            ESP_LOGI(TAG, "服务器响应: %s", buf);
        }
    }

    close(sock);
}
```

## 注意事项

> [!warning] 阻塞与非阻塞
> - 默认情况下Socket是 ==阻塞模式==，`recv()`和`accept()`会一直等待
> - 可以使用 `fcntl()` 设置为非阻塞模式，或使用 `select()`/`poll()` 进行多路复用
> - 在FreeRTOS中，建议使用 ==独立任务== 处理网络通信，避免阻塞主任务

> [!warning] 内存管理
> - lwIP的内存池大小在 `menuconfig` 中配置
> - 如果网络通信频繁或数据量大，需要 ==增大lwIP的内存配置==
> - 路径：`Component config` -> `LWIP` -> `Memory settings`

> [!tip] 错误处理
> - 网络编程中必须做好 ==错误处理==，网络随时可能断开
> - `send()` 和 `recv()` 的返回值需要检查，处理部分发送/接收的情况
> - 使用 `errno` 获取具体错误码

> [!note] 字节序
> - 网络传输使用 ==大端序（网络字节序）==
> - x86架构使用小端序，需要进行转换
> - ESP32-S3也是小端序，使用 `htons()`/`htonl()` 进行转换

> [!important] 前置条件
> 使用lwIP进行网络编程前，必须先完成 ==Wi-Fi连接==（STA模式）或 ==创建热点==（AP模式）。参见 [[48-WiFi扫描]] 和 [[50-WiFi热点]]。

## 相关链接

- [[46-SD卡模拟U盘]] - SD卡模拟U盘（上一章）
- [[48-WiFi扫描]] - WiFi扫描实验（下一章）

---

> 上一篇：[[46-SD卡模拟U盘]] | 下一篇：[[48-WiFi扫描]]
