"""01 基础测距：打印原始回波脉冲宽度和按 20℃ 声速换算的距离。

要点：
  - TRIG 给 10μs 高电平触发，ECHO 随后输出一个高电平脉冲，宽度 = 声波往返时间
  - time_pulse_us() 负责量这个宽度；超时无回波时返回负数或抛 OSError
"""

import time
from hcsr04 import HCSR04, pulse_to_cm

TRIG_PIN = 26
ECHO_PIN = 25
INTERVAL_MS = 200  # HC-SR04 两次测量间隔建议 ≥ 60ms

sensor = HCSR04(trigger_pin=TRIG_PIN, echo_pin=ECHO_PIN)

print("=" * 46)
print("01 基础测距  TRIG=GPIO{}  ECHO=GPIO{}".format(TRIG_PIN, ECHO_PIN))
print("无回波时输出 --  按 Ctrl+C 停止")
print("=" * 46)
print("pulse_us,distance_cm")

while True:
    pulse_us = sensor.measure_pulse_us()

    if pulse_us is None:
        print("--,--")
    else:
        print("{},{:.2f}".format(pulse_us, pulse_to_cm(pulse_us)))

    time.sleep_ms(INTERVAL_MS)
