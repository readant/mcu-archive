"""SG90 舵机封装（预留，尚未上板实测）。

SG90 周期 20ms（50Hz）：0° ≈ 0.5ms 高电平，180° ≈ 2.5ms。
ESP32 MicroPython 的 PWM.duty() 范围是 0~1023，对应一个周期。

⚠️ SG90 必须外接 5V 电源，不要从 ESP32 的 3V3 引脚取电。
"""

from machine import PWM, Pin


class Servo:
    def __init__(self, pin, min_us=500, max_us=2500, freq=50):
        self.pwm = PWM(Pin(pin), freq=freq)
        self.min_us = min_us
        self.max_us = max_us
        self.period_us = 1000000 // freq
        self.angle = None

    def _duty(self, angle):
        pulse_us = self.min_us + (self.max_us - self.min_us) * angle / 180
        return int(pulse_us * 1023 / self.period_us)

    def write(self, angle):
        angle = max(0, min(180, int(angle)))
        self.pwm.duty(self._duty(angle))
        self.angle = angle

    def deinit(self):
        self.pwm.deinit()
