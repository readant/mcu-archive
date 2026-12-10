# ESP32-D MQTT 温湿度传输案例

ESP32（MicroPython）采集 DHT11 温湿度，通过 MQTT 发布到公共 broker，
PC 端订阅并落盘 CSV。与 HTTP 案例是同一硬件、不同传输范式。

| 文件 | 运行环境 | 作用 |
| --- | --- | --- |
| `main.py` | ESP32，MicroPython | 连 WiFi → 读 DHT11 → MQTT 发布 |
| `subscriber.py` | PC，Python 3.11 | 订阅主题 → 打印 → 写 CSV |

## 一、为什么用 MQTT（对比 HTTP）

| 维度 | HTTP 案例 | MQTT 案例 |
| --- | --- | --- |
| 通信模式 | 设备主动 POST 到 PC 的 IP | 双方都连第三方 broker，PC 订阅 |
| 地址依赖 | 必须知道 PC 的局域网 IP | **不需要知道对方 IP**，只约定主题 |
| 防火墙 | PC 要放行入站端口（踩过坑） | 双方都是**出站连接**，通常无需放行 |
| 换网络 | IP 变了要改 HOST | broker 地址固定，换网络不用改 |
| 实时性 | PC 轮询网页 | 发布即推送，无轮询 |
| 依赖 | 局域网可达 | 需能访问公网 broker |

结论：MQTT 在"设备与主机不在同一网段""主机无公网/端口不便开放"的场景更省事；
HTTP 在"纯局域网、要自建网页看曲线"时更直接。两者互补。

## 二、环境与依赖

- ESP32：MicroPython 固件，自带 `umqtt.simple`（标准固件均有，无需额外安装）。
- PC：miniconda `main` 环境，已装 `paho-mqtt 2.2.0`。
  如需重建：`pip install paho-mqtt`。

## 三、关键概念

- **Broker**：消息中转服务器。本案例用 `broker.hivemq.com:1883`，免费、无需注册。
- **Topic（主题）**：消息的分类通道，本案例为 `esp32d/dht11`。发布方和订阅方
  必须用**同一个主题**才能通信。
- **Client ID**：每个连接的身份标识，同一 broker 上必须唯一。
  ESP32 用 `esp32d_dht11`，PC 用 `esp32d_monitor`，两者不同，避免互相顶掉。
- **QoS 0**：最多投递一次，适合丢一两帧也无妨的传感器数据。

## 四、运行步骤

### 1. PC 端启动订阅者（先启动，避免漏掉前几条）

```bash
conda activate main
cd E:\Projects0\Github\mcu-archive\ESP32D\MQTT
python subscriber.py
```

看到 `[INFO] MQTT: connected, subscribing topic=esp32d/dht11` 即为成功。

### 2. ESP32 端

`main.py` 的 `SYS_CONFIG` 中 `WIFI.SSID` / `WIFI.PASSWORD` 填当前热点（默认 `L君`）。
MQTT 的 broker、主题、client_id 保持默认即可，无需因换网络而改。

用 Thonny 上传到板子并运行。串口应看到：

```
[INFO] WiFi: connect success, ip=...
[INFO] MQTT: connected to broker.hivemq.com:1883
[INFO] System main loop enter
[INFO] sample data: temp=.. C, hum=.. %RH
[INFO] MQTT: publish ok -> esp32d/dht11 : {"temperature": .., "humidity": ..}
```

同时 PC 终端出现 `[RECV] topic=esp32d/dht11 t=.. h=.. ts=..`，并写入
`mqtt_sensor_data.csv`。看到 `[RECV]` 即链路打通。

## 五、怎么看数据（MQTT 没有自带界面）

MQTT 是发布/订阅协议，broker 只负责转发，不提供网页。看数据有三种方式：

1. **终端实时看**：`subscriber.py` 运行时打印 `[RECV] topic=... t=.. h=.. ts=..`。
   关掉程序就不再打印，适合实时观察。
2. **CSV 历史看**：数据落盘到本目录 `mqtt_sensor_data.csv`，每 5 秒一行，
   用 Excel / VS Code 打开即可，可拿去画曲线、做统计。
   （已修复：CSV 路径改为脚本所在目录，不再随 VS Code 工作目录漂移。）
3. **第三方客户端工具看**：用 MQTT Explorer（免费，Windows 可装）连接
   `broker.hivemq.com:1883`，订阅主题 `esp32d/dht11`，即可图形化看到消息。
   这种方式可以和 `subscriber.py` 同时订阅，两者都收得到（MQTT 支持多订阅者）。

## 六、验证记录

2026-12-03 于 `main` 环境：

- `broker.hivemq.com:1883` TCP 连接可达。
- 加载 `main.py` 中真实的 `MqttPublisher` 类，经真实公共 broker 发布，
  PC 订阅者收到 `[RECV] topic=esp32d/dht11 t=.. h=..`，并落盘 CSV
  `mqtt_sensor_data.csv`（案例目录内保留了验证数据：23/55、24/56、27/62）。
- 时间戳 `YYYY-MM-DD HH:MM:SS`，跨天可追溯。
- 注意 QoS 0 不保证投递：若发布早于订阅完成 SUBACK，前几条会丢失。
  因此**必须先启动 subscriber.py，再启动 ESP32**，就不会漏数据。

## 七、真机调试记录：extra keyword arguments given

首次在真实 ESP32 上运行时报 `TypeError: extra keyword arguments given`，追踪到两处
MicroPython 与 CPython 的差异（均已修复）：

1. **`print()` 不支持 `flush` 关键字**。官方文档明确说明：MicroPython 的 `print`
   只接受 `sep` / `end` / `file`，`flush` 是 CPython 特有。曾为"后台可见日志"给所有
   print 加了 `flush=True`，真机直接抛错。已全部移除。
2. **`umqtt.simple` 部分固件不接受关键字参数**。C 实现版本的
   `MQTTClient(...)` 与 `publish(...)` 需传位置参数。已改为：
   - `MQTTClient(client_id, server, port, user, password, keepalive)`
   - `publish(topic, msg, retain, qos)`

**通用规则：写给 MicroPython 固件的代码，内置函数和库方法优先用位置参数，
不要用 CPython 才有的关键字（如 print 的 flush）。** PC 端 mock 用的是 CPython，
无法暴露这类差异，必须用真机或严格 mock（拒绝关键字参数）验证。

## 八、已知限制与取舍

- 依赖公网：PC 和 ESP32 都要能访问 `broker.hivemq.com`。断网时双方都无法通信。
- 公共 broker 不保证隐私与持久化：数据会被任何订阅 `esp32d/dht11` 的人收到。
  真实项目应改用自建 broker（如 Mosquitto）并加认证。
- `umqtt.simple` 不自动重连：`main.py` 在发布异常时会 `disconnect()`，下一周期重建连接；
  PC 端 paho 的 `loop_forever` 内置自动重连。
- 无网页曲线：本案例聚焦"传输范式"，刻意不做前端，与 HTTP 案例的监控页形成对照。
