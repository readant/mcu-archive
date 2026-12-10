import network
import time

print("正在启动 WiFi 扫描...")
# 初始化 WiFi 为 STA（客户端）模式
wlan = network.WLAN(network.STA_IF)
wlan.active(True)

# 扫描周围网络
networks = wlan.scan()

print(f"共发现 {len(networks)} 个 WiFi 网络：")
for net in networks:
    # 打印 SSID（名称）、信号强度（RSSI）、信道
    print(f"名称: {net[0].decode('utf-8'):<20} 信号: {net[3]} dBm  信道: {net[2]}")

print("扫描结束！")