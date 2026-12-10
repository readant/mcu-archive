import time
from machine import Pin
from hcsr04 import HCSR04

# ---------- 可调参数 ----------
TRIG_PIN   = 26
ECHO_PIN   = 25
LED_PIN    = 2        # ESP32 DevKit 板载 LED，多数为 GPIO2
ALERT_CM   = 10.0     # 进入告警的阈值（cm）
HYST_CM    = 1.5      # 迟滞宽度（cm），离开需超过 ALERT_CM + HYST_CM
INTERVAL_MS = 100     # 测量周期，必须 ≥ 60ms

# ---------- 初始化 ----------
sensor = HCSR04(trigger_pin=TRIG_PIN, echo_pin=ECHO_PIN)
led = Pin(LED_PIN, Pin.OUT)
led.value(0)

is_near = False       # 当前是否处于靠近状态

print("=" * 40)
print("靠近检测系统已启动")
print("告警阈值: {} cm  迟滞: {} cm".format(ALERT_CM, HYST_CM))
print("=" * 40)

# ---------- 主循环 ----------
while True:
    dist = sensor.measure_distance_cm()

    if dist is not None:
        # ---- 进入告警：距离 ≤ 阈值 ----
        if not is_near and dist <= ALERT_CM:
            is_near = True
            led.value(1)                 # 点亮板载 LED
            print("⚠ 有物体靠近！距离: {:.1f} cm".format(dist))

        # ---- 解除告警：距离 > 阈值 + 迟滞 ----
        elif is_near and dist > (ALERT_CM + HYST_CM):
            is_near = False
            led.value(0)                 # 熄灭板载 LED
            print("物体离开，当前距离: {:.1f} cm".format(dist))

        # 处于迟滞区间（10cm ~ 11.5cm）时：保持原状态，不做任何动作

    # dist 为 None：超时无回波，保持当前状态不动，避免误触发

    time.sleep_ms(INTERVAL_MS)