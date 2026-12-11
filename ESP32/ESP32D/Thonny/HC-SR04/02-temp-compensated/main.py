"""02 温度补偿测距：用 DHT11 实测温度修正声速。

同一次脉冲算出两个距离做对比：
  - 固定按 20℃ 声速（不补偿）
  - 按 DHT11 实测温度（补偿）

温度每升高 1℃，声速约 +0.607 m/s，距离读数约偏大 0.18%。
"""

import time
import dht
from machine import Pin
from hcsr04 import HCSR04, pulse_to_cm

TRIG_PIN = 26
ECHO_PIN = 25
DHT_PIN = 4
INTERVAL_MS = 200
DHT_INTERVAL_MS = 2000  # DHT11 两次读取至少间隔 1 秒

sensor = HCSR04(trigger_pin=TRIG_PIN, echo_pin=ECHO_PIN)
dht_sensor = dht.DHT11(Pin(DHT_PIN))

temperature_c = None
humidity = None
last_dht_ms = 0

print("=" * 52)
print("02 温度补偿测距  TRIG=GPIO{}  ECHO=GPIO{}  DHT11=GPIO{}".format(
    TRIG_PIN, ECHO_PIN, DHT_PIN))
print("=" * 52)

while True:
    now = time.ticks_ms()

    # DHT11 单独慢采样，不阻塞测距节奏；读取失败保留上一次的值
    if time.ticks_diff(now, last_dht_ms) >= DHT_INTERVAL_MS:
        last_dht_ms = now
        try:
            dht_sensor.measure()
            temperature_c = dht_sensor.temperature()
            humidity = dht_sensor.humidity()
        except OSError:
            pass

    pulse_us = sensor.measure_pulse_us()

    if pulse_us is None:
        print("无回波")
    else:
        cm_20c = pulse_to_cm(pulse_us)
        if temperature_c is None:
            print("20℃基准 {:.2f} cm（等待 DHT11 首次读数）".format(cm_20c))
        else:
            cm_comp = pulse_to_cm(pulse_us, temperature_c)
            print("20℃基准 {:.2f} cm | 实测 {}℃ 补偿后 {:.2f} cm | 差 {:+.2f} cm | 湿度 {}%".format(
                cm_20c, temperature_c, cm_comp, cm_comp - cm_20c, humidity))

    time.sleep_ms(INTERVAL_MS)
