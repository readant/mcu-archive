from machine import Pin, UART
import dht
import bluetooth
import struct
import time

# ===================== 配置区 =====================
DHT_PIN = 4          # DHT11数据引脚
UART_BAUD = 9600     # 串口速率9600
DEVICE_NAME = "L君的ESP32-DHT11"
# BLE UUID 串口服务特征值
SERVICE_UUID = bluetooth.UUID("6E400001-B5A3-F537-9944-873704260A08")
TX_CHAR_UUID = bluetooth.UUID("6E400002-B5A3-F537-9944-873704260A08")
RX_CHAR_UUID = bluetooth.UUID("6E400003-B5A3-F537-9944-873704260A08")

# ==================================================

# 初始化DHT11
sensor = dht.DHT11(Pin(DHT_PIN))
# 初始化硬件串口（可选，ESP32 UART2）
uart = UART(2, baudrate=UART_BAUD, tx=17, rx=16)

# BLE 回调与初始化
class BLESerial:
    def __init__(self):
        self.ble = bluetooth.BLE()
        self.ble.active(True)
        self.ble.irq(self.ble_irq)
        self.conn_handle = None
        self.register()
        self.advertise()

    def ble_irq(self, event, data):
        if event == 1:  # 连接
            self.conn_handle, _, _ = data
            print("手机蓝牙已连接！")
        elif event == 2: # 断开
            self.conn_handle = None
            print("手机蓝牙已断开，重新广播...")
            self.advertise()

    def register(self):
        self.service = (SERVICE_UUID, ((TX_CHAR_UUID, bluetooth.FLAG_NOTIFY), (RX_CHAR_UUID, bluetooth.FLAG_WRITE),))
        ((self.tx_char, self.rx_char),) = self.ble.gatts_register_services((self.service,))

    def advertise(self):
        adv_data = b'\x02\x01\x06' + bytes([len(DEVICE_NAME)+1, 0x09]) + DEVICE_NAME.encode()
        self.ble.gap_advertise(100, adv_data)

    def send(self, msg):
        if self.conn_handle is not None:
            self.ble.gatts_notify(self.conn_handle, self.tx_char, msg.encode())

ble = BLESerial()

print("系统启动，波特率9600，等待蓝牙连接...")

while True:
    try:
        sensor.measure()
        temp = sensor.temperature()
        hum = sensor.humidity()
        data_str = f"Temp:{temp}°C | Hum:{hum}%\r\n"
        
        # 串口输出（9600）
        uart.write(data_str)
        print(data_str, end="")
        # BLE蓝牙发送到手机
        ble.send(data_str)

    except OSError:
        err_msg = "DHT11 read error!\r\n"
        uart.write(err_msg)
        ble.send(err_msg)
    
    time.sleep(2)  # DHT11最小采样间隔1s，这里2s稳定一点
