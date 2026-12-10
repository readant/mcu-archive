import time
import dht
from machine import Pin
from hcsr04 import HCSR04

# ---------- 引脚 ----------
TRIG_PIN = 26
ECHO_PIN = 25
DHT_PIN  = 4
LED_PIN  = 2

# ---------- 靠近检测参数 ----------
ALERT_CM  = 10.0
HYST_CM   = 1.5

# ---------- DHT11 更新周期 ----------
DHT_INTERVAL_MS = 2000   # DHT11 至少间隔 1 秒，2 秒更稳妥
RANGE_INTERVAL_MS = 100  # 测距周期

# ---------- 初始化 ----------
sensor = HCSR04(trigger_pin=TRIG_PIN, echo_pin=ECHO_PIN)
dht_sensor = dht.DHT11(Pin(DHT_PIN))
led = Pin(LED_PIN, Pin.OUT)
led.value(0)

temperature_c = None
humidity = None
last_dht_ms = 0
is_near = False

print("=" * 52)
print("温补靠近检测系统已启动")
print("DHT11: GPIO{}  TRIG: GPIO{}  ECHO: GPIO{}  LED: GPIO{}".format(
    DHT_PIN, TRIG_PIN, ECHO_PIN, LED_PIN))
print("告警阈值: {} cm  迟滞: {} cm".format(ALERT_CM, HYST_CM))
print("=" * 52)

# main.py（只修改打印部分）

while True:
    now = time.ticks_ms()

    if time.ticks_diff(now, last_dht_ms) >= DHT_INTERVAL_MS:
        try:
            dht_sensor.measure()
            temperature_c = dht_sensor.temperature()
            humidity = dht_sensor.humidity()
        except OSError:
            pass
        last_dht_ms = now

    dist = sensor.measure_distance_cm(temperature_c=temperature_c)

    if dist is not None:
        if not is_near and dist <= ALERT_CM:
            is_near = True
            led.value(1)
        elif is_near and dist > (ALERT_CM + HYST_CM):
            is_near = False
            led.value(0)

        # 输出一行 CSV：距离, 温度, 湿度, 靠近状态(1/0)
        temp_str = "None" if temperature_c is None else str(temperature_c)
        hum_str = "None" if humidity is None else str(humidity)
        print("{:.2f},{},{},{}".format(dist, temp_str, hum_str, 1 if is_near else 0))

    time.sleep_ms(100)

    time.sleep_ms(RANGE_INTERVAL_MS)