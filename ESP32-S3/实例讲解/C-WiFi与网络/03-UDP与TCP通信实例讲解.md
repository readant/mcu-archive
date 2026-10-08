# C-03 UDP / TCP 通信 · 实例讲解

> 对照源码：
> - UDP `WiFi/05_WiFi_UDP/main/APP/lwip_demo.c`
> - TCP Client `WiFi/06_WiFi_TCPClient/main/APP/lwip_demo.c`
> 这是 ESP32 联网后"真正干活"的一步——把数据发到网络上的另一台机器。

## 一、现象

- **UDP（05）**：ESP32 绑定本地端口，周期性 `sendto` 往目标 IP:端口发数据报；同时 `recvfrom` 收来自对方的包。UDP 像寄明信片——发出去就不管对方收没收到，快但不可靠。
- **TCP Client（06）**：ESP32 作为客户端 `connect` 到服务器（如 `192.168.1.100:3333`），连上后反复 `recv` 收数据、用独立任务 `send` 发数据。TCP 像打电话——先建立连接、保证顺序和重传，慢但可靠。

## 二、最小可运行代码（ESP-IDF + lwIP 原生 socket）

```c
// —— UDP 发送端 ——
#include <sys/socket.h>
#include <netinet/in.h>
#include <arpa/inet.h>

void udp_demo(void) {
    struct sockaddr_in dest_addr = {0};
    dest_addr.sin_family      = AF_INET;                 // IPv4
    dest_addr.sin_port        = htons(3333);             // 目标端口
    dest_addr.sin_addr.s_addr = inet_addr("192.168.1.100");  // 目标 IP

    struct sockaddr_in local = {0};
    local.sin_family = AF_INET;
    local.sin_port   = htons(8080);                     // 本地监听端口

    int sock = socket(AF_INET, SOCK_DGRAM, 0);          // SOCK_DGRAM = UDP
    bind(sock, (struct sockaddr*)&local, sizeof(local)); // 绑定本地端口

    char *msg = "hello from ESP32";
    while (1) {
        sendto(sock, msg, strlen(msg), 0,
               (struct sockaddr*)&dest_addr, sizeof(dest_addr));  // 一发就走
        vTaskDelay(pdMS_TO_TICKS(1000));
    }
}

// —— TCP 客户端 ——
void tcp_client_demo(void) {
    struct sockaddr_in srv = {0};
    srv.sin_family = AF_INET;
    srv.sin_port   = htons(3333);
    inet_pton(AF_INET, "192.168.1.100", &srv.sin_addr);  // 推荐用 inet_pton 替代 inet_addr

    int sock = socket(AF_INET, SOCK_STREAM, IPPROTO_IP); // SOCK_STREAM = TCP
    connect(sock, (struct sockaddr*)&srv, sizeof(srv));  // 三次握手，阻塞直到连上
    ESP_LOGI("TAG", "connected");

    char rxbuf[128];
    while (1) {
        int len = recv(sock, rxbuf, sizeof(rxbuf) - 1, 0); // 收服务器数据，阻塞
        if (len > 0) {
            rxbuf[len] = 0;
            ESP_LOGI("TAG", "recv: %s", rxbuf);
        } else if (len == 0) {
            break;   // 服务器关闭连接
        }
    }
    close(sock);
}
```

## 三、原理

1. **UDP vs TCP 选哪个**：要实时（音视频、传感器广播）且能容忍丢包 → UDP；要可靠（下发控制指令、文件、HTTP）→ TCP。ESP32 跑 MQTT/HTTP 本质上都是 TCP。
2. **`socket()` 的第二个参数决定协议**：`SOCK_DGRAM` 是无连接的 UDP，`SOCK_STREAM` 是面向连接的 TCP——这是 POSIX socket 标准，和电脑上写网络程序一模一样（因为 ESP32 用的是 lwIP 这个轻量 TCP/IP 协议栈）。
3. **bind 的意义**：UDP 想"收"就必须 `bind` 一个本地端口，告诉内核"发到这个端口的包给我"。TCP 客户端通常不用 bind（系统自动分配临时端口）。
4. **recv 阻塞与多任务**：`recv` 会一直阻塞到收到数据，所以它必须放在**独立任务**里（例程里 `lwip_send_thread` 就是单独任务），否则卡住整个 app_main。
5. **`inet_addr` vs `inet_pton`**：新代码推荐 `inet_pton`（能检测非法 IP），老例程常见 `inet_addr`（失败返回 `INADDR_NONE` 不易察觉）。

## 四、改动实验

1. **UDP 收端补全**：在发送循环里加 `recvfrom(sock, buf, ..., &from, &fromlen)`，用网络调试助手往 ESP32 的 8080 端口发，看是否收到——打通双向。
2. **TCP 服务器（07 例程）**：反过来，ESP32 用 `listen()` + `accept()` 当服务器，电脑客户端连它。理解"谁主动连谁"的角色区别。
3. **加上 C-02 的 WiFi**：UDP/TCP 代码必须等 `IP_EVENT_STA_GOT_IP` 之后才能跑，用 B-04 事件组在拿到 IP 后才启动 socket 任务。
4. **心跳与重连**：TCP `recv` 返回 0 / 负值时 `close` 并 `connect` 重连，模拟服务器重启后自愈。

## 五、API 速查

| 操作 | 函数 | 说明 |
|---|---|---|
| 建 UDP socket | `socket(AF_INET, SOCK_DGRAM, 0)` | 无连接 |
| 建 TCP socket | `socket(AF_INET, SOCK_STREAM, IPPROTO_IP)` | 面向连接 |
| 绑定端口 | `bind(sock, &local, len)` | UDP 收包必备 |
| UDP 发 | `sendto(sock, buf, n, 0, &dest, len)` | 指定目标地址 |
| UDP 收 | `recvfrom(sock, buf, n, 0, &from, &fromlen)` | 取出发送方地址 |
| TCP 连 | `connect(sock, &srv, len)` | 三次握手 |
| TCP 收 | `recv(sock, buf, n, 0)` | 返回 0=对端关闭 |
| 关 | `close(sock)` | 释放 |

> 坑①：防火墙！电脑收不到 ESP32 的 UDP，先关电脑防火墙或换同一网段直连。
> 坑②：`recv` 阻塞会卡任务，记得放独立任务 + 设 `SO_RCVTIMEO` 超时避免永久卡死。
> 坑③：WiFi 没连上就 socket，会 `errno=-1`（ENETDOWN）。务必等 GOT_IP。
