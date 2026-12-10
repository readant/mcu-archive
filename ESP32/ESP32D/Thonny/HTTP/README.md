# ESP32-D HTTP 温湿度上传案例

ESP32（MicroPython）采集 DHT11 温湿度，通过 HTTP POST 上报到 PC 端 FastAPI 服务，
网页实时显示曲线并落盘 CSV。目录内两个文件分别在**两块硬件**上运行：

| 文件 | 运行环境 | 作用 |
| --- | --- | --- |
| `main.py` | ESP32，MicroPython 固件 | 连 WiFi → 读 DHT11 → POST 上传 |
| `server.py` | PC，Python 3.11 | 接收数据 → 内存缓存 + CSV → 网页展示 |

## 一、PC 端（服务端）

### 1. 环境与依赖

使用 miniconda 的 `main` 环境（Python 3.11），依赖已就绪：

```
fastapi 0.165.0 / uvicorn 0.55.0 / pydantic 2.14.4
```

如需在其他环境重建：

```bash
pip install fastapi uvicorn
```

### 2. 启动

```bash
conda activate main
cd E:\Projects0\Github\mcu-archive\ESP32D\HTTP
python server.py
```

看到 `Uvicorn running on http://0.0.0.0:8000` 即为成功。
浏览器访问 `http://127.0.0.1:8000` 应显示监控页面。

### 3. 查 PC 的局域网 IPv4

ESP32 要访问 PC，必须填 PC 在**同一个 WiFi/热点**下的 IP，不能用 `127.0.0.1`。

```bash
ipconfig
```

找到当前联网网卡的 `IPv4 地址`（形如 `192.168.x.x` 或 `10.x.x.x`），
填入 `main.py` 的 `SERVER.HOST`。

**必须先确认 PC 与 ESP32 连的是同一个 WiFi**。判断方法：在 PC 上 `ping <ESP32串口打印的ip>`，
能通才继续；若 100% 丢包，说明两者不在同一网段，此时无论 HOST 填什么都会
`[Errno 116] ETIMEDOUT`。当前配置：PC 连热点 `L君`，IP `10.27.5.10`；
ESP32 同为 `L君`，IP `10.27.5.147`（换网络后两者 IP 都会变，需重新确认）。

切换 WiFi 后若服务端进程退出，需重新执行 `python server.py`，否则 `curl` 返回 000。

**端口只能有一个服务端**。若启动 VS Code 里报 `WinError 10048: 通常每个套接字地址只允许使用一次`，
说明 8000 端口已被另一个 `server.py` 进程占用（比如此前用命令行/后台启动的实例）。处理方法：

```bash
# 查出占用者
netstat -ano | findstr :8000
# 结束该 PID（确认是自己的 server.py 后）
taskkill /PID <进程号> /F
```

若终端里已是 `WinError 10048` 但随后出现 `Started server process` 且 `Application startup complete`，
那是启动失败重试的历史日志，端口现已空闲，直接重新运行即可，无需处理。

## 二、ESP32 端（客户端）

### 1. 配置 `main.py`

只需改 `SYS_CONFIG`：

- `WIFI.SSID` / `WIFI.PASSWORD`：ESP32 要连的 WiFi（须与 PC 同一网段）。
- `SERVER.HOST`：上面查到的 PC IPv4。
- `SERVER.PORT` / `UPLOAD_PATH`：默认 `8000` 与 `/api/sensor/upload`，与服务端保持一致。
- `SENSOR.DHT_PIN`：DHT11 数据脚，默认 GPIO4。

### 2. 烧录与运行

用 Thonny 或 `ampy`/`mpremote` 把 `main.py` 传到 ESP32 并重跑。
串口应看到：

```
[INFO] WiFi: connect success, ip=...
[INFO] System main loop enter
[INFO] sample data: temp=.. ℃ , hum=.. %RH
[INFO] upload success
```

`upload success` 出现即链路打通；若报 `all retry failed`，先核对 HOST 是否与 PC 同网段、
服务端是否在运行。

## 三、接口一览

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/` | 监控网页（Chart.js 曲线） |
| POST | `/api/sensor/upload` | 上传 `{"temperature": x, "humidity": y}` |
| GET | `/api/sensor/cache` | 最近 50 条缓存 |
| GET | `/api/download/csv` | 下载 `sensor_data.csv` |

上传的 `Content-Type` 必须是 `application/json`；`main.py` 已显式设置该请求头。

## 四、验证记录

2026-12-03 于 `main` 环境实测：

- `GET /` → 200，`Content-Type: text/html`，返回完整 HTML（不再被 JSON 包装）。
- `POST`（带 JSON 头）→ 200，`{"msg":"ok", ...}`；缓存与 CSV 均写入。
- 时间戳格式：`YYYY-MM-DD HH:MM:SS`，跨天数据可按日期追溯；图表标签只取 `HH:MM:SS`。
- 真实网络端到端：从 `10.27.5.10:8000` POST → 200，缓存读到同一条记录，闭环通过。

### 故障排查记录：ETIMEDOUT

首次烧录后串口持续报 `[Errno 116] ETIMEDOUT`，网页始终 `--`。分层排查结果：

1. 服务端正常监听 `0.0.0.0:8000`，接口本身无故障。
2. PC 连 `HIST-Student`（`10.102.235.148`），ESP32 连 `L君`（`10.27.5.147`）——
   **不同网段**，PC ping ESP32 100% 丢包。这是超时的直接原因。
3. 处理：PC 切换到 `L君` 热点，IP 变为 `10.27.5.10`，ping ESP32 3/3 通；
   将 `HOST` 改为该 IP；重启切换 WiFi 后退出的服务端进程。
4. 复测：`127.0.0.1` 与 `10.27.5.10` 均返回 200，真实网络上传闭环通过。

### 故障排查记录（续）：同网段后仍 ETIMEDOUT —— 防火墙

切到同一网段、HOST 正确、服务端在监听、ping 通，但板子仍持续报 `[Errno 116] ETIMEDOUT`。
根因是 **Windows 防火墙未放行服务端解释器**：

- 防火墙入站规则里有很多 python.exe 的放行条目，但**唯独没有**
  `D:\app\miniconda3\envs\main\python.exe`（本案例用的解释器）。
- PC 自己访问 `10.27.5.10:8000` 返回 200 是**假象**——本机回环请求不走入站过滤；
  来自 ESP32（`10.27.5.147`）的入站 TCP 才是被拦截的对象。

处理：以管理员身份运行 PowerShell，添加入站放行规则（一次执行，永久生效）：

```powershell
$p = "D:\app\miniconda3\envs\main\python.exe"
New-NetFirewallRule -DisplayName "ESP32D-HTTP-main-python" -Direction Inbound -Action Allow -Program $p -Profile Any
```

结果：规则 `Action=Allow`、`Enabled=True` 后，板子下一个 5 秒周期即上传成功。
最终验证（服务端 `/api/sensor/cache`）：缓存 17 条，最新记录
`24℃ / 31%RH / 2026-12-03 11:15:15`，时间戳持续递增，链路完全打通。

**关键教训**：`curl` 本机 IP 返回 200 不能证明局域网可达；必须看服务端日志里的
`[UPLOAD] from=10.27.5.147`（设备侧真实请求）才能确认链路。换 Python 解释器/环境后，
要检查防火墙是否放行该 exe 的入站连接。

结论：界面无数据是网络层问题，不是代码缺陷。排查顺序建议为
`ping ESP32 → 核对 HOST → 检查服务端进程 → 实测 POST`。

### 关键：改完 main.py 必须重新烧录到板子

编辑器里改了 HOST 不等于板子上生效。Thonny 打开的文件只是本地副本，
MicroPython 板子运行的是已烧录的版本。若烧录后仍 ETIMEDOUT，用来源 IP 日志判定：

- `server.py` 的 upload 端点会打印 `[UPLOAD] from=<IP> t=.. h=..`。
- 看到 `from=10.27.5.147`（ESP32 的 IP）→ 板子程序已生效、链路打通。
- 只看到 `from=10.27.5.10`（PC 自己）或没有任何日志 → 板子仍在用旧 HOST，需重新烧录。

烧录方法（Thonny）：`文件 → 另存为 → MicroPython 设备 → main.py`，然后 `运行 → 停止/重新运行`。
烧录后重启板子，等一个采样周期（5 秒），再看服务端日志和网页。

## 五、已知限制

- 网页图表使用 Chart.js 的 CDN，PC 断网时曲线不显示，但数据仍正常上传与落盘。
- `urequests` 的 `timeout` 参数非所有 MicroPython 固件都支持；`main.py` 已做
  `TypeError` 降级兼容（先带 timeout 请求，失败则不带 timeout 重试）。
