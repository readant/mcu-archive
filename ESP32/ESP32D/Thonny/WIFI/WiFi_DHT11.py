import network
import socket
import time
from dht import DHT11
from machine import Pin

# -------------------------- 配置区 --------------------------
AP_SSID = "L君的ESP32_DHT11"
AP_PASS = "12345678"
DHT_PIN = 4
# -----------------------------------------------------------

dht = DHT11(Pin(DHT_PIN))

ap = network.WLAN(network.AP_IF)
ap.active(True)
ap.config(essid=AP_SSID, password=AP_PASS, authmode=network.AUTH_WPA_WPA2_PSK)

while not ap.active():
    time.sleep(0.2)

ip_info = ap.ifconfig()
esp_ip = ip_info[0]
print("ESP32热点IP：", esp_ip)

addr = socket.getaddrinfo("0.0.0.0", 80)[0][-1]
s = socket.socket()
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
s.bind(addr)
s.listen(1)
print("网页服务启动，手机连接WiFi后访问：http://", esp_ip)

def web_page(temp, hum):
    html = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>ESP32 温湿度监控系统</title>
<style>
*{margin:0;padding:0;box-sizing:border-box;font-family:"Microsoft Yahei",sans-serif;}
body{
    background: linear-gradient(135deg,#2c3e50,#34495e);
    min-height:100vh;
    padding:30px 15px;
}
.container{
    max-width:420px;
    margin:0 auto;
}
.title{
    text-align:center;
    color:#fff;
    font-size:26px;
    margin-bottom:30px;
    letter-spacing:2px;
}
.card-wrap{
    display:grid;
    grid-template-columns:1fr 1fr;
    gap:16px;
}
.card{
    background:rgba(255,255,255,0.08);
    backdrop-filter:blur(10px);
    border-radius:18px;
    padding:30px 15px;
    text-align:center;
    border:1px solid rgba(255,255,255,0.15);
}
.card-temp{
    box-shadow:0 0 20px rgba(255,99,71,0.25);
}
.card-hum{
    box-shadow:0 0 20px rgba(66,170,255,0.25);
}
.label{
    color:#cccccc;
    font-size:16px;
    margin-bottom:12px;
}
.value{
    font-size:40px;
    font-weight:bold;
}
.temp-val{
    color:#ff7b63;
}
.hum-val{
    color:#63b8ff;
}
.unit{
    font-size:20px;
    margin-left:4px;
}
.status{
    margin-top:24px;
    background:rgba(255,255,255,0.07);
    border-radius:14px;
    padding:16px;
    text-align:center;
    color:#eee;
}
.info{
    margin-top:20px;
    text-align:center;
    color:#aaa;
    font-size:14px;
}
</style>
</head>
<body>
<div class="container">
    <div class="title">🌡️ 温湿度监控系统</div>
    <div class="card-wrap">
        <div class="card card-temp">
            <div class="label">温度</div>
            <div class="value temp-val">%s<span class="unit">℃</span></div>
        </div>
        <div class="card card-hum">
            <div class="label">相对湿度</div>
            <div class="value hum-val">%s<span class="unit">%%RH</span></div>
        </div>
    </div>
    <div class="status">
        系统状态：正常采集 · 数据每 2s 更新
    </div>
    <div class="info">
        ESP32-D 采集终端 | DHT11
    </div>
</div>
<script>
setTimeout(()=>location.reload(),2000);
</script>
</body>
</html>
""" % (temp, hum)
    return html

while True:
    try:
        conn, addr = s.accept()
        request = conn.recv(1024)
        dht.measure()
        temp = dht.temperature()
        hum = dht.humidity()
        res = web_page(temp, hum)
        conn.send("HTTP/1.1 200 OK\r\nContent-Type: text/html\r\n\r\n")
        conn.send(res)
        conn.close()
    except Exception as e:
        print("读取异常：", e)
        try:
            conn.close()
        except:
            pass
