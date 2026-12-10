import csv
import json
import os
from datetime import datetime

import paho.mqtt.client as mqtt

# ========================== 系统配置 ==========================
CONFIG = {
    "BROKER": "broker.hivemq.com",   # 与 main.py 保持一致
    "PORT": 1883,
    "TOPIC": "esp32d/dht11",
    "CLIENT_ID": "esp32d_monitor",   # 与 ESP32 的 client_id 不同，避免互踢
    "CSV_FILE": "mqtt_sensor_data.csv",
}
# =============================================================

# 用脚本所在目录作为基准，避免工作目录不同导致 CSV 散落到仓库根目录
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
csv_file = os.path.join(BASE_DIR, CONFIG["CSV_FILE"])
header_written = os.path.exists(csv_file)


def ensure_header():
    """首次写入时补 CSV 表头"""
    global header_written
    if not header_written:
        with open(csv_file, "a", encoding="utf-8", newline="") as f:
            csv.DictWriter(f, fieldnames=["temperature", "humidity", "timestamp"]).writeheader()
        header_written = True


def on_connect(client, userdata, flags, reason_code, properties=None):
    if reason_code == 0:
        print("[INFO] MQTT: connected, subscribing topic=%s" % CONFIG["TOPIC"], flush=True)
        client.subscribe(CONFIG["TOPIC"], qos=0)
    else:
        print("[ERROR] MQTT: connect failed, reason=%s" % reason_code, flush=True)


def on_message(client, userdata, msg):
    try:
        data = json.loads(msg.payload.decode("utf-8"))
        temp = float(data["temperature"])
        hum = float(data["humidity"])
    except Exception as e:
        print("[WARN] MQTT: bad payload, err=%s raw=%s" % (e, msg.payload))
        return

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print("[RECV] topic=%s t=%s h=%s ts=%s" % (msg.topic, temp, hum, now_str), flush=True)
    ensure_header()
    with open(csv_file, "a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["temperature", "humidity", "timestamp"])
        writer.writerow({
            "temperature": temp,
            "humidity": hum,
            "timestamp": now_str,
        })


def on_disconnect(client, userdata, flags, reason_code, properties=None):
    print("[WARN] MQTT: disconnected, reason=%s (loop will auto-reconnect)" % reason_code, flush=True)


def main():
    # paho-mqtt 2.x 需要用 CallbackAPIVersion.VERSION2
    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id=CONFIG["CLIENT_ID"],
        clean_session=True,
    )
    client.on_connect = on_connect
    client.on_message = on_message
    client.on_disconnect = on_disconnect

    print("[INFO] connecting to %s:%d" % (CONFIG["BROKER"], CONFIG["PORT"]))
    client.connect(CONFIG["BROKER"], CONFIG["PORT"], keepalive=60)
    # loop_forever 内置自动重连：网络闪断后会持续尝试恢复
    client.loop_forever(retry_first_connection=True)


if __name__ == "__main__":
    main()
