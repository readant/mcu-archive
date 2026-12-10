from machine import Pin, time_pulse_us
import time

class HCSR04:
    def __init__(self, trigger_pin, echo_pin, timeout_us=30000):
        self.trigger = Pin(trigger_pin, Pin.OUT)
        self.echo = Pin(echo_pin, Pin.IN)
        self.timeout_us = timeout_us
        self.trigger.value(0)  # 初始拉低
        time.sleep_us(10)

    def measure_distance_cm(self):
        # 1. 发送 10us 的高电平触发脉冲
        self.trigger.value(1)
        time.sleep_us(10)
        self.trigger.value(0)

        # 2. 测量 ECHO 高电平持续时间（单位：微秒）
        try:
            pulse_us = time_pulse_us(self.echo, 1, self.timeout_us)
        except OSError:
            return None  # 超时，无回波

        if pulse_us < 0:
            return None

        # 3. 计算距离：声速 340 m/s = 0.034 cm/us，除以2是因为往返
        distance_cm = (pulse_us * 0.034) / 2
        return distance_cm