"""07 网页看板：ESP32 自己开热点，手机 / 电脑连上后用浏览器看实时数据。

AP 模式下没有外网，所以页面里的 JS / CSS 全部内联，不依赖任何 CDN。

用法：烧录后串口会打印热点名和访问地址；浏览器打开 http://192.168.4.1
"""

import json
import network
import socket
import time
import dht
from machine import Pin
from hcsr04 import HCSR04, pulse_to_cm

# ---------- 配置 ----------
AP_SSID = "HC-SR04-Web"
AP_PASS = "12345678"   # 示例值，仓库公开可见，请自行修改

TRIG_PIN = 26
ECHO_PIN = 25
DHT_PIN = 4

SAMPLES = 3
SAMPLE_GAP_MS = 60
DHT_INTERVAL_MS = 2000
LOOP_MS = 50

ALERT_CM = 10.0
HYST_CM = 1.5

# ---------- 传感器 ----------
sensor = HCSR04(trigger_pin=TRIG_PIN, echo_pin=ECHO_PIN)
dht_sensor = dht.DHT11(Pin(DHT_PIN))

state = {"dist": None, "temp": None, "hum": None, "near": False}
last_dht_ms = 0


def read_distance():
    """采 SAMPLES 次取中值；全部无回波返回 None。"""
    values = []
    for _ in range(SAMPLES):
        pulse_us = sensor.measure_pulse_us()
        if pulse_us is not None:
            values.append(pulse_to_cm(pulse_us, state["temp"]))
        time.sleep_ms(SAMPLE_GAP_MS)

    if not values:
        return None

    values.sort()
    return values[len(values) // 2]


def update_sensors():
    global last_dht_ms

    now = time.ticks_ms()
    if time.ticks_diff(now, last_dht_ms) >= DHT_INTERVAL_MS:
        last_dht_ms = now
        try:
            dht_sensor.measure()
            state["temp"] = dht_sensor.temperature()
            state["hum"] = dht_sensor.humidity()
        except OSError:
            pass

    dist = read_distance()
    state["dist"] = dist

    if dist is not None:
        if not state["near"] and dist <= ALERT_CM:
            state["near"] = True
        elif state["near"] and dist > (ALERT_CM + HYST_CM):
            state["near"] = False


# ---------- 网页 ----------
HTML = """<!DOCTYPE html>
<html lang="zh"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>HC-SR04 看板</title>
<style>
body{margin:0;background:#101418;color:#e6edf3;font-family:Consolas,monospace}
header{padding:12px 16px;color:#8a94a0;font-size:14px}
main{display:flex;flex-wrap:wrap;gap:12px;padding:0 16px 16px}
.card{background:#161b22;border-radius:8px;padding:12px 16px;min-width:130px}
.cap{color:#8a94a0;font-size:12px}
.val{font-size:26px;font-weight:bold;color:#00e5ff}
#dist{font-size:46px}
.alert .val{color:#ff5252}
canvas{background:#0b0e11;border-radius:8px;flex:1;min-width:280px;height:260px}
</style></head>
<body>
<header id="status">连接中...</header>
<main>
<div class="card"><div class="cap">距离 (cm)</div><div class="val" id="dist">--.-</div></div>
<div class="card"><div class="cap">温度</div><div class="val" id="temp">--</div></div>
<div class="card"><div class="cap">湿度</div><div class="val" id="hum">--</div></div>
<div class="card" id="nearcard"><div class="cap">状态</div><div class="val" id="near">--</div></div>
<canvas id="chart"></canvas>
</main>
<script>
var MAX_CM = 100, N = 200, hist = [];
var c = document.getElementById('chart'), g = c.getContext('2d');

function resize() { c.width = c.clientWidth; c.height = c.clientHeight; draw(); }
window.addEventListener('resize', resize);

function draw() {
  var w = c.width, h = c.height, pl = 36, pr = 12, py = 16;
  g.clearRect(0, 0, w, h);
  g.strokeStyle = '#1f2a33'; g.fillStyle = '#5c6873'; g.font = '10px Consolas';
  for (var i = 0; i < 5; i++) {
    var y = py + (h - 2 * py) * i / 4;
    g.beginPath(); g.moveTo(pl, y); g.lineTo(w - pr, y); g.stroke();
    g.fillText(Math.round(MAX_CM * (4 - i) / 4), 4, y + 3);
  }
  g.strokeStyle = '#00e5ff'; g.lineWidth = 2; g.beginPath();
  var started = false;
  for (var j = 0; j < hist.length; j++) {
    var d = hist[j];
    if (d === null) { continue; }
    var px = pl + (w - pl - pr) * j / (N - 1);
    var ppy = py + (h - 2 * py) * (1 - Math.min(d, MAX_CM) / MAX_CM);
    if (started) { g.lineTo(px, ppy); } else { g.moveTo(px, ppy); started = true; }
  }
  g.stroke();
}

function tick() {
  fetch('/api/data').then(function (r) { return r.json(); }).then(function (d) {
    hist.push(d.dist);
    if (hist.length > N) { hist.shift(); }
    document.getElementById('dist').textContent = d.dist === null ? '--.-' : d.dist.toFixed(1);
    document.getElementById('temp').textContent = d.temp === null ? '--' : d.temp + ' C';
    document.getElementById('hum').textContent = d.hum === null ? '--' : d.hum + ' %';
    document.getElementById('near').textContent = d.near ? '告警' : '正常';
    document.getElementById('nearcard').className = d.near ? 'card alert' : 'card';
    document.getElementById('status').textContent = '已连接 | 已收 ' + hist.length + ' 帧';
    draw();
  }).catch(function () {
    document.getElementById('status').textContent = '连接中断，重试中...';
  });
}

resize();
setInterval(tick, 300);
tick();
</script></body></html>
"""


def send_all(conn, data):
    while data:
        sent = conn.send(data)
        data = data[sent:]


def handle(conn):
    conn.settimeout(0.5)
    request = conn.recv(1024)
    path = request.split(b" ")[1] if b" " in request else b"/"

    if path.startswith(b"/api/data"):
        body = json.dumps(state)
        content_type = "application/json"
    else:
        body = HTML
        content_type = "text/html; charset=utf-8"

    payload = body.encode("utf-8")
    header = ("HTTP/1.1 200 OK\r\n"
              "Content-Type: {}\r\n"
              "Content-Length: {}\r\n"
              "Cache-Control: no-store\r\n"
              "Connection: close\r\n\r\n").format(content_type, len(payload))
    send_all(conn, header.encode("utf-8") + payload)


# ---------- 热点与监听 ----------
ap = network.WLAN(network.AP_IF)
ap.active(True)
ap.config(essid=AP_SSID, password=AP_PASS, authmode=network.AUTH_WPA_WPA2_PSK)
while not ap.active():
    time.sleep_ms(200)

print("=" * 52)
print("07 网页看板")
print("热点 {}  密码 {}".format(AP_SSID, AP_PASS))
print("浏览器访问 http://{}".format(ap.ifconfig()[0]))
print("=" * 52)

server = socket.socket()
server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
server.bind(socket.getaddrinfo("0.0.0.0", 80)[0][-1])
server.listen(4)
server.settimeout(0)  # accept 不阻塞，没有连接时立刻抛 OSError

while True:
    update_sensors()

    try:
        conn, addr = server.accept()
    except OSError:
        conn = None

    if conn:
        try:
            handle(conn)
        except Exception as e:
            print("请求处理失败:", e)
        finally:
            conn.close()

    time.sleep_ms(LOOP_MS)
