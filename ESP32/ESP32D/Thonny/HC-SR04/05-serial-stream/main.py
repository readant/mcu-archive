"""05 标准数据源：测距 + 温补 + 中值滤波 + 靠近告警，按固定协议从串口输出。

数据行格式（首字段 D 用来和启动横幅区分，上位机只解析 D 开头的行）：
    D,<ticks_ms>,<angle_deg>,<dist_cm>,<temp_c>,<hum_pct>,<near>

    dist_cm  无回波时为 None
    temp_c   尚未读到 DHT11 时为 None
    hum_pct  同上
    near     1 = 靠近告警中，0 = 正常
    angle    没有舵机时固定 90

06-pc-dashboard/dashboard.py 和 08-radar/radar.py 都按这个协议解析。
"""

import time
import dht
from machine import Pin
from hcsr04 import HCSR04, pulse_to_cm

TRIG_PIN = 26
ECHO_PIN = 25
DHT_PIN = 4
LED_PIN = 2

SAMPLES = 3           # 中值滤波样本数
SAMPLE_GAP_MS = 60
INTERVAL_MS = 200
DHT_INTERVAL_MS = 2000
ANGLE_DEG = 90        # 没有舵机，固定正前方

ALERT_CM = 10.0
HYST_CM = 1.5

sensor = HCSR04(trigger_pin=TRIG_PIN, echo_pin=ECHO_PIN)
dht_sensor = dht.DHT11(Pin(DHT_PIN))
led = Pin(LED_PIN, Pin.OUT)
led.value(0)

temperature_c = None
humidity = None
last_dht_ms = 0
is_near = False


def read_distance():
    """采 SAMPLES 次取中值；全部无回波返回 None。"""
    values = []
    for _ in range(SAMPLES):
        pulse_us = sensor.measure_pulse_us()
        if pulse_us is not None:
            values.append(pulse_to_cm(pulse_us, temperature_c))
        time.sleep_ms(SAMPLE_GAP_MS)

    if not values:
        return None

    values.sort()
    return values[len(values) // 2]


print("=" * 52)
print("05 标准数据源  TRIG=GPIO{} ECHO=GPIO{} DHT11=GPIO{} LED=GPIO{}".format(
    TRIG_PIN, ECHO_PIN, DHT_PIN, LED_PIN))
print("阈值 {} cm  迟滞 {} cm  样本数 {}".format(ALERT_CM, HYST_CM, SAMPLES))
print("=" * 52)

while True:
    now = time.ticks_ms()

    if time.ticks_diff(now, last_dht_ms) >= DHT_INTERVAL_MS:
        last_dht_ms = now
        try:
            dht_sensor.measure()
            temperature_c = dht_sensor.temperature()
            humidity = dht_sensor.humidity()
        except OSError:
            pass

    dist = read_distance()

    if dist is not None:
        if not is_near and dist <= ALERT_CM:
            is_near = True
            led.value(1)
        elif is_near and dist > (ALERT_CM + HYST_CM):
            is_near = False
            led.value(0)

    print("D,{},{},{},{},{},{}".format(
        now,
        ANGLE_DEG,
        "None" if dist is None else "{:.2f}".format(dist),
        "None" if temperature_c is None else temperature_c,
        "None" if humidity is None else humidity,
        1 if is_near else 0))

    time.sleep_ms(INTERVAL_MS)
