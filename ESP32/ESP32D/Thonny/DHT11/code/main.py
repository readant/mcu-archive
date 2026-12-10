import dht
from machine import Pin
import time

dht_sensor = dht.DHT11(Pin(4))

while True:
    try:
        dht_sensor.measure()
        temp = dht_sensor.temperature()
        hum = dht_sensor.humidity()
        print(f"T:{temp} H:{hum}")   # 重点！改成这个格式
    except OSError:
        print("读取失败！检查接线/供电")
    time.sleep(2)
