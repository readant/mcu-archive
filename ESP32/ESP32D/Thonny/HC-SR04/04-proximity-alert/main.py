"""04 靠近告警：物体进入阈值点亮板载 LED，带迟滞防止临界抖动。

为什么需要迟滞：物体正好停在阈值附近时，读数会在阈值上下跳，
LED 会跟着闪。做法是「进入用 ALERT_CM，退出用 ALERT_CM + HYST_CM」，
中间的迟滞区间保持原状态不动。

无回波时同样保持原状态，避免误解除告警。
"""

import time
from machine import Pin
from hcsr04 import HCSR04

TRIG_PIN = 26
ECHO_PIN = 25
LED_PIN = 2          # ESP32 DevKit 板载 LED
ALERT_CM = 10.0      # 进入告警的阈值
HYST_CM = 1.5        # 迟滞宽度，离开需超过 ALERT_CM + HYST_CM
INTERVAL_MS = 100

sensor = HCSR04(trigger_pin=TRIG_PIN, echo_pin=ECHO_PIN)
led = Pin(LED_PIN, Pin.OUT)
led.value(0)

is_near = False

print("=" * 46)
print("04 靠近告警  阈值 {} cm  迟滞 {} cm".format(ALERT_CM, HYST_CM))
print("=" * 46)

while True:
    dist = sensor.measure_distance_cm()

    if dist is not None:
        if not is_near and dist <= ALERT_CM:
            is_near = True
            led.value(1)
            print("⚠ 有物体靠近！距离 {:.1f} cm".format(dist))

        elif is_near and dist > (ALERT_CM + HYST_CM):
            is_near = False
            led.value(0)
            print("物体离开，当前距离 {:.1f} cm".format(dist))

    time.sleep_ms(INTERVAL_MS)
