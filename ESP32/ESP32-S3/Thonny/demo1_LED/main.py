from machine import Pin
import time

# 根据你的板子，通常蓝色LED接在 GPIO 2 上
led = Pin(2, Pin.OUT)

print("开始闪烁！")
for i in range(5):  # 循环闪烁5次
    led.value(1)    # 亮起
    time.sleep(0.5) # 等待 0.5 秒
    led.value(0)    # 熄灭
    time.sleep(0.5) # 等待 0.5 秒
    
print("测试结束")