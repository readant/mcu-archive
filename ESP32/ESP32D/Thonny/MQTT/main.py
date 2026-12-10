import network
import time
import json
from machine import Pin
import dht
from umqtt.simple import MQTTClient

# ========================== 系统配置（唯一需要修改区域）==========================
SYS_CONFIG = {
    "WIFI": {
        "SSID": "L君",
        "PASSWORD": "12345678",
        "WIFI_MAX_RETRY": 10,
        "WIFI_RETRY_DELAY_MS": 800
    },
    "MQTT": {
        "BROKER": "broker.hivemq.com",   # 公共 broker，无需注册；换网络不用改
        "PORT": 1883,
        "CLIENT_ID": "esp32d_dht11",     # 同一 broker 上需唯一，重名会被顶掉
        "TOPIC": b"esp32d/dht11",
        "QOS": 0,
        "KEEPALIVE": 30,
        "PUB_MAX_RETRY": 3
    },
    "SENSOR": {
        "DHT_PIN": 4,
        "SAMPLE_PERIOD_MS": 5000,
        "TEMP_RANGE": (0, 50),
        "HUM_RANGE": (0, 100)
    }
}
# ================================================================================


class WiFiAgent:
    """WiFi 状态机：连接、重连、状态查询"""
    def __init__(self, cfg):
        self.ssid = cfg["SSID"]
        self.pwd = cfg["PASSWORD"]
        self.max_retry = cfg["WIFI_MAX_RETRY"]
        self.retry_delay = cfg["WIFI_RETRY_DELAY_MS"]
        self.wlan = network.WLAN(network.STA_IF)

    def is_connected(self):
        return self.wlan.isconnected()

    def connect(self):
        self.wlan.active(True)
        if self.is_connected():
            return True
        print("[INFO] WiFi: start connect ssid=%s" % self.ssid)
        self.wlan.connect(self.ssid, self.pwd)
        retry_cnt = 0
        while not self.is_connected() and retry_cnt < self.max_retry:
            retry_cnt += 1
            time.sleep_ms(self.retry_delay)
        if self.is_connected():
            print("[INFO] WiFi: connect success, ip=%s" % self.wlan.ifconfig()[0])
            return True
        print("[ERROR] WiFi: connect failed, max retry reached")
        return False

    def reset(self):
        self.wlan.disconnect()
        time.sleep_ms(600)
        return self.connect()


class SensorDHT11:
    """DHT11 抽象层，校验数值范围，隔离硬件异常"""
    def __init__(self, pin_num, temp_lim, hum_lim):
        self.dev = dht.DHT11(Pin(pin_num))
        self.temp_min, self.temp_max = temp_lim
        self.hum_min, self.hum_max = hum_lim

    def acquire(self):
        """返回 (temp, hum)，失败或非法返回 None"""
        try:
            self.dev.measure()
            t = self.dev.temperature()
            h = self.dev.humidity()
            if not (self.temp_min <= t <= self.temp_max):
                print("[WARN] DHT11: temperature out of bound t=%d" % t)
                return None
            if not (self.hum_min <= h <= self.hum_max):
                print("[WARN] DHT11: humidity out of bound h=%d" % h)
                return None
            return (t, h)
        except OSError:
            print("[ERROR] DHT11: hardware read error")
            return None


class MqttPublisher:
    """MQTT 发布客户端：带重连、发布重试，异常不影响主循环"""
    def __init__(self, cfg):
        self.broker = cfg["BROKER"]
        self.port = cfg["PORT"]
        self.client_id = cfg["CLIENT_ID"]
        self.topic = cfg["TOPIC"]
        self.qos = cfg["QOS"]
        self.keepalive = cfg["KEEPALIVE"]
        self.max_retry = cfg["PUB_MAX_RETRY"]
        self.client = None

    def connect(self):
        """建立到 broker 的连接；umqtt 的 MQTTClient 本身不自动重连，失败置 None"""
        try:
            # 用位置参数：部分固件的 umqtt.simple 不接受 port/keepalive 关键字
            # 签名 MQTTClient(client_id, server, port, user, password, keepalive, ...)
            self.client = MQTTClient(
                self.client_id, self.broker, self.port, None, None, self.keepalive
            )
            self.client.connect()
            print("[INFO] MQTT: connected to %s:%d" % (self.broker, self.port))
            return True
        except Exception as e:
            print("[WARN] MQTT: connect failed, err=%s" % str(e))
            self.client = None
            return False

    def disconnect(self):
        if self.client is not None:
            try:
                self.client.disconnect()
            except Exception:
                pass
            self.client = None

    def publish(self, temp, hum):
        """带重试的发布；连接异常时重连一次再试，始终返回 True/False"""
        payload = json.dumps({"temperature": temp, "humidity": hum})
        for attempt in range(self.max_retry):
            if self.client is None and not self.connect():
                time.sleep_ms(500)
                continue
            try:
                # 同样用位置参数：publish(topic, msg, retain=False, qos=0)
                self.client.publish(self.topic, payload, False, self.qos)
                print("[INFO] MQTT: publish ok -> %s : %s" % (self.topic.decode(), payload))
                return True
            except Exception as e:
                print("[WARN] MQTT: publish failed attempt=%d, err=%s" % (attempt + 1, str(e)))
                self.disconnect()   # 连接已不可靠，下次循环重建
                time.sleep_ms(500)
        print("[ERROR] MQTT: all publish retry failed")
        return False


def main():
    wifi = WiFiAgent(SYS_CONFIG["WIFI"])
    sensor = SensorDHT11(
        SYS_CONFIG["SENSOR"]["DHT_PIN"],
        SYS_CONFIG["SENSOR"]["TEMP_RANGE"],
        SYS_CONFIG["SENSOR"]["HUM_RANGE"]
    )
    mqtt = MqttPublisher(SYS_CONFIG["MQTT"])
    interval = SYS_CONFIG["SENSOR"]["SAMPLE_PERIOD_MS"]

    wifi.connect()
    mqtt.connect()
    print("[INFO] System main loop enter")

    while True:
        if not wifi.is_connected():
            print("[WARN] WiFi loss, trigger reset")
            wifi.reset()
            mqtt.disconnect()
            mqtt.connect()
            time.sleep_ms(1000)
            continue

        sample = sensor.acquire()
        if sample is not None:
            t_val, h_val = sample
            print("[INFO] sample data: temp=%d C, hum=%d %%RH" % (t_val, h_val))
            mqtt.publish(t_val, h_val)

        time.sleep_ms(interval)


if __name__ == "__main__":
    main()
