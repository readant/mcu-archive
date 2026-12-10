import network
import urequests
import dht
from machine import Pin
import time
import json

# ========================== 系统配置（唯一需要修改区域）==========================
SYS_CONFIG = {
    "WIFI": {
        "SSID": "L君",
        "PASSWORD": "12345678",
        "WIFI_MAX_RETRY": 10,
        "WIFI_RETRY_DELAY_MS": 800
    },
    "SERVER": {
        "HOST": "10.27.5.10",    # PC 在 L君 热点下的 IPv4（换网络后需重新 ipconfig 确认）
        "PORT": 8000,
        "UPLOAD_PATH": "/api/sensor/upload",
        "HTTP_TIMEOUT": 8,
        "HTTP_MAX_RETRY": 2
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
    """WiFi代理：状态机管理连接、重连、状态查询"""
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
            ip_info = self.wlan.ifconfig()
            print("[INFO] WiFi: connect success, ip=%s" % ip_info[0])
            return True
        print("[ERROR] WiFi: connect failed, max retry reached")
        return False

    def reset(self):
        self.wlan.disconnect()
        time.sleep_ms(600)
        return self.connect()


class SensorDHT11:
    """DHT11传感器抽象层，数据有效性校验，隔离硬件异常"""
    def __init__(self, pin_num, temp_lim, hum_lim):
        self.pin = Pin(pin_num)
        self.dev = dht.DHT11(self.pin)
        self.temp_min, self.temp_max = temp_lim
        self.hum_min, self.hum_max = hum_lim

    def acquire(self):
        """返回 (temp,hum) | None 代表采样失败或数值非法"""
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


class HttpSensorClient:
    """HTTP上传客户端，带重试、超时兼容，强制释放response对象"""
    def __init__(self, cfg):
        self.url = "http://{}:{}{}".format(cfg["HOST"], cfg["PORT"], cfg["UPLOAD_PATH"])
        self.timeout = cfg["HTTP_TIMEOUT"]
        self.max_retry = cfg["HTTP_MAX_RETRY"]

    def _post(self, payload):
        """发送一次JSON请求。

        两处固件兼容要点：
        1) 必须显式声明 Content-Type: application/json。urequests 的 data=
           不会自动设置该头，FastAPI 的 Pydantic 模型因此返回 422。
        2) 标准 urequests 不接受 timeout 关键字，仅部分固件支持。
           先尝试带 timeout，若抛 TypeError 则降级为不带 timeout 重发。
        """
        body = json.dumps(payload)
        headers = {"Content-Type": "application/json"}
        try:
            return urequests.post(self.url, data=body, headers=headers, timeout=self.timeout)
        except TypeError:
            return urequests.post(self.url, data=body, headers=headers)

    def upload(self, temp, hum):
        payload = {"temperature": temp, "humidity": hum}
        last_exception = None
        for attempt in range(self.max_retry):
            resp = None
            try:
                resp = self._post(payload)
                status = resp.status_code
                if 200 <= status < 300:
                    return True
                print("[WARN] HTTP: status={}, attempt={}".format(status, attempt + 1))
            except Exception as e:
                last_exception = e
                print("[WARN] HTTP: request exception attempt={}, err={}".format(attempt + 1, str(e)))
            finally:
                if resp is not None:
                    resp.close()
            time.sleep_ms(300)
        print("[ERROR] HTTP: all retry failed, last_err={}".format(str(last_exception)))
        return False


def main():
    wifi_agent = WiFiAgent(SYS_CONFIG["WIFI"])
    sensor = SensorDHT11(
        SYS_CONFIG["SENSOR"]["DHT_PIN"],
        SYS_CONFIG["SENSOR"]["TEMP_RANGE"],
        SYS_CONFIG["SENSOR"]["HUM_RANGE"]
    )
    http_client = HttpSensorClient(SYS_CONFIG["SERVER"])
    sample_interval = SYS_CONFIG["SENSOR"]["SAMPLE_PERIOD_MS"]

    wifi_agent.connect()
    print("[INFO] System main loop enter")
    while True:
        if not wifi_agent.is_connected():
            print("[WARN] WiFi loss, trigger reset")
            wifi_agent.reset()
            time.sleep_ms(1000)
            continue

        sample_result = sensor.acquire()
        if sample_result is not None:
            t_val, h_val = sample_result
            print("[INFO] sample data: temp={} ℃ , hum={} %RH".format(t_val, h_val))
            ok_flag = http_client.upload(t_val, h_val)
            if ok_flag:
                print("[INFO] upload success")
        time.sleep_ms(sample_interval)


if __name__ == "__main__":
    main()
