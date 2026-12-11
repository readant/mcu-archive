# HC-SR04 超声波测距（ESP32-D · MicroPython · Thonny）

从裸测距到雷达图的完整学习路径。所有例程共用 `lib/` 下的库，
板子端跑 `main.py`，电脑端跑 `dashboard.py` / `radar.py`。

## 一、学习路线

| 目录 | 板子端 | 电脑端 | 学什么 |
| --- | --- | --- | --- |
| `01-basic-distance` | `main.py` | — | TRIG 触发、ECHO 脉冲宽度、距离换算 |
| `02-temp-compensated` | `main.py` | — | DHT11 温度修正声速，同一次脉冲对比补偿前后 |
| `03-filter-calibrate` | `main.py` | — | 中值滤波压跳变、零点偏移校准 |
| `04-proximity-alert` | `main.py` | — | 阈值告警 + 迟滞防抖 |
| `05-serial-stream` | `main.py` | — | 把上面几件事合成一个标准数据源 |
| `06-pc-dashboard` | 用 05 | `dashboard.py` | tkinter 仪表盘：读数 + 距离曲线 |
| `07-web-dashboard` | `main.py` | 浏览器 | 板子开热点，网页看板 |
| `08-radar` | `main_servo.py`（预留） | `radar.py` | 极坐标雷达图 |

`06` 和 `08` 都不需要单独烧固件，直接用 `05` 的板子端即可。

## 二、硬件与接线

| 模块 | 引脚 | 备注 |
| --- | --- | --- |
| HC-SR04 TRIG | GPIO26 | 3.3V 高电平一般能被识别 |
| HC-SR04 ECHO | GPIO25 | **见下方电压警告** |
| DHT11 DATA | GPIO4 | 两次读取至少间隔 1 秒 |
| 板载 LED | GPIO2 | 告警指示 |
| SG90 信号线 | GPIO18 | 仅 `08` 舵机版用，**预留未实测** |

> ⚠️ **ECHO 是 5V 信号，ESP32 的 GPIO 不耐 5V。**
> HC-SR04 用 5V 供电时，ECHO 会输出 5V 高电平，直接接 GPIO 有损坏风险。
> 两种处理办法：
> 1. ECHO 串分压电阻：1 kΩ 接 ECHO→GPIO，2 kΩ 接 GPIO→GND，分压后约 3.3 V；
> 2. 整个 HC-SR04 用 3.3 V 供电（能工作，但量程会缩短）。

传感器特性：盲区约 2 cm，量程约 400 cm，精度约 ±3 mm；
软质材料（布料、泡沫）和大角度斜面会吸收或反射走声波，读数会偏大或无回波。

## 三、库

### `lib/hcsr04.py`

```python
from hcsr04 import HCSR04, pulse_to_cm

sensor = HCSR04(trigger_pin=26, echo_pin=25)

pulse_us = sensor.measure_pulse_us()          # 原始回波时间，无回波返回 None
cm = pulse_to_cm(pulse_us)                    # 按 20℃ 声速换算
cm = pulse_to_cm(pulse_us, temperature_c=26)  # 按实测温度换算
cm = sensor.measure_distance_cm(temperature_c=26)  # 触发 + 换算一步到位
```

声速随温度变化：`v ≈ 331.4 + 0.607 × T`（m/s）。
温度每升高 1 ℃，距离读数约偏大 **0.18%**——100 cm 处约 0.18 cm，
冬天和夏天差 20 ℃ 时能差出 3 cm 以上，这就是温补的意义。

`measure_pulse_us` 和 `pulse_to_cm` 拆开是有意的：`02` 需要用**同一次脉冲**
同时算出补偿前后的两个距离做对比，如果库只提供「触发并换算」，就必须测两次，
两次之间目标稍微动一下，对比就不成立了。

### `lib/servo.py`

SG90 封装（50 Hz，0° ≈ 0.5 ms、180° ≈ 2.5 ms）。**尚未上板实测**，
等舵机到位后按 `08-radar/main_servo.py` 的注释接线验证。

## 四、烧录方法（Thonny）

1. `lib/hcsr04.py` → 文件 → 另存为 → MicroPython 设备 → 存成 `/lib/hcsr04.py`
   （MicroPython 会自动把 `/lib` 加进模块搜索路径，只需要传一次）。
   用到 `08` 舵机版时，把 `lib/servo.py` 也传成 `/lib/servo.py`。
2. 某个例程的 `main.py` → 另存为 → MicroPython 设备 → 存成 `main.py`（覆盖板子上原有的）。
3. 运行 → 停止/重新运行。

板子上同时只有一个 `main.py`，所以切换例程就是覆盖它。

## 五、数据协议（05 起）

板子每帧输出一行，以 `D` 开头，方便和启动横幅区分：

```
D,<ticks_ms>,<angle_deg>,<dist_cm>,<temp_c>,<hum_pct>,<near>
```

| 字段 | 说明 |
| --- | --- |
| `ticks_ms` | 板子开机后的毫秒数 |
| `angle_deg` | 测量角度；没有舵机时固定 90 |
| `dist_cm` | 距离，无回波时为 `None` |
| `temp_c` / `hum_pct` | DHT11 读数，还没读到时为 `None` |
| `near` | `1` = 靠近告警中，`0` = 正常 |

`06-pc-dashboard/dashboard.py`、`08-radar/radar.py` 都按这个协议解析；
`08-radar/main_servo.py` 只是把 `angle` 换成真实舵机角度，其余完全一致。

## 六、上位机运行

```bash
pip install pyserial
python 06-pc-dashboard/dashboard.py
python 08-radar/radar.py
```

脚本顶部的 `SERIAL_PORT` 改成设备管理器里看到的串口号（板子是 CH340）。
**注意：Thonny 占用串口时上位机打不开**，先在 Thonny 里点「停止」。

## 七、已知限制

- `08-radar/main_servo.py` 与 `lib/servo.py` **尚未上板实测**，参数（步进 10°、稳定 200 ms、
  脉宽 0.5~2.5 ms）是按 SG90 手册写的，实测后可能需要微调。
- 没有舵机时，`05` 发出的角度恒为 90°，雷达图的目标点只会出现在正上方，
  扫描线不会转——这是数据本身如此，不是脚本故障。
- `07-web-dashboard` 的热点密码 `12345678` 是示例值，仓库公开可见，请自行修改。
- 网页看板用的是 AP 模式（板子自己开热点），不需要连家里的 WiFi，
  所以也不涉及真实 WiFi 凭据入库的问题。

## 八、排错

| 现象 | 先查 |
| --- | --- |
| 一直输出 `无回波` / `--` | ECHO 是否接反、HC-SR04 是否上电、超时是否够 |
| 读数偏大 3 cm 以上 | 温度没补偿（对照 `02` 的两个读数）、目标面是斜的 |
| 读数跳来跳去 | 用 `03` 的中值滤波；`SAMPLE_GAP_MS` 不要小于 60 |
| DHT11 偶尔读取失败 | 正常，读取失败时保留上一次的值；间隔不要小于 1 秒 |
| 上位机收不到数据 | 串口号、波特率 115200、Thonny 是否还占着串口、板子上跑的是不是 `05` |
| 网页打不开 | 手机是否连上了 `HC-SR04-Web` 热点，地址是不是 `http://192.168.4.1` |
