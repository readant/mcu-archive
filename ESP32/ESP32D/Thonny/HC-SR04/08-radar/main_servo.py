"""08 舵机扫描固件（预留，尚未上板实测）。

数据协议与 05-serial-stream 完全一致，只是 angle 字段换成真实舵机角度，
所以 08-radar/radar.py 不用改就能画出扫描效果。

接线：SG90 信号线 → GPIO18；电源必须外接 5V，不要用 ESP32 的 3V3。
"""

import time
import dht
from machine import Pin
from hcsr04 import HCSR04, pulse_to_cm
from servo import Servo

TRIG_PIN = 26
ECHO_PIN = 25
DHT_PIN = 4
SERVO_PIN = 18

STEP_DEG = 10
SETTLE_MS = 200      # 舵机转到位后等一下再测，否则测到的是转动途中的回波
SAMPLES = 3
SAMPLE_GAP_MS = 60
DHT_INTERVAL_MS = 2000

ALERT_CM = 10.0
HYST_CM = 1.5

sensor = HCSR04(trigger_pin=TRIG_PIN, echo_pin=ECHO_PIN)
servo = Servo(SERVO_PIN)
dht_sensor = dht.DHT11(Pin(DHT_PIN))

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


def emit(angle):
    global temperature_c, humidity, last_dht_ms, is_near

    servo.write(angle)
    time.sleep_ms(SETTLE_MS)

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
        elif is_near and dist > (ALERT_CM + HYST_CM):
            is_near = False

    print("D,{},{},{},{},{},{}".format(
        now,
        angle,
        "None" if dist is None else "{:.2f}".format(dist),
        "None" if temperature_c is None else temperature_c,
        "None" if humidity is None else humidity,
        1 if is_near else 0))


print("=" * 52)
print("08 舵机扫描  SERVO=GPIO{}  步进 {}°  稳定 {} ms".format(
    SERVO_PIN, STEP_DEG, SETTLE_MS))
print("=" * 52)

servo.write(90)
time.sleep_ms(500)

while True:
    for angle in range(0, 181, STEP_DEG):
        emit(angle)
    for angle in range(180 - STEP_DEG, -1, -STEP_DEG):
        emit(angle)
