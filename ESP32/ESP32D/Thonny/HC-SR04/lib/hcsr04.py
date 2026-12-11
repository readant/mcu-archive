"""HC-SR04 超声波测距库（带温度补偿）。

用法：
    from hcsr04 import HCSR04, pulse_to_cm

    sensor = HCSR04(trigger_pin=26, echo_pin=25)
    pulse_us = sensor.measure_pulse_us()        # 原始回波时间
    cm = pulse_to_cm(pulse_us)                  # 按 20℃ 声速换算
    cm = pulse_to_cm(pulse_us, temperature_c=26)  # 按实测温度换算
"""

from machine import Pin, time_pulse_us
import time

# 声速随温度变化：v ≈ 331.4 + 0.607·T（m/s，T 为摄氏温度）
# 20℃ 时约 343.5 m/s，即 0.03435 cm/μs
DEFAULT_TEMPERATURE_C = 20.0


def speed_of_sound_cm_per_us(temperature_c):
    """温度（℃）→ 声速（cm/μs）。"""
    return (331.4 + 0.607 * temperature_c) / 10000.0


def pulse_to_cm(pulse_us, temperature_c=None):
    """回波脉冲宽度（μs）→ 距离（cm）。temperature_c 为 None 时按 20℃ 计算。"""
    if temperature_c is None:
        temperature_c = DEFAULT_TEMPERATURE_C
    # 声波往返一次，所以除以 2
    return pulse_us * speed_of_sound_cm_per_us(temperature_c) / 2


class HCSR04:
    def __init__(self, trigger_pin, echo_pin, timeout_us=30000):
        self.trigger = Pin(trigger_pin, Pin.OUT)
        self.echo = Pin(echo_pin, Pin.IN)
        self.timeout_us = timeout_us
        self.trigger.value(0)
        time.sleep_us(10)

    def measure_pulse_us(self):
        """触发一次测量，返回 ECHO 高电平持续时间（μs）；超时无回波返回 None。"""
        self.trigger.value(1)
        time.sleep_us(10)
        self.trigger.value(0)

        try:
            pulse_us = time_pulse_us(self.echo, 1, self.timeout_us)
        except OSError:
            return None  # ESP32 固件超时会抛 OSError

        if pulse_us < 0:
            return None  # 其他固件超时返回 -1 / -2

        return pulse_us

    def measure_distance_cm(self, temperature_c=None):
        """测一次距离（cm），无回波返回 None。"""
        pulse_us = self.measure_pulse_us()
        if pulse_us is None:
            return None
        return pulse_to_cm(pulse_us, temperature_c)
