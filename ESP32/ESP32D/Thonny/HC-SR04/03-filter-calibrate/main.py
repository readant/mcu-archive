"""03 滤波与校准：中值滤波压掉跳变，零点偏移校准修正系统性偏差。

为什么用中值而不是平均：HC-SR04 偶尔会读到一个离群值（桌沿、窗帘、斜面），
平均会把这个离群值摊进结果，中值则直接丢弃它。

校准方法：把传感器正对已知距离的墙（例如卷尺量出 100 cm），
读数若为 101.2 cm，就把 OFFSET_CM 填成 1.2，输出即修正为 100.0 cm。
"""

import time
from hcsr04 import HCSR04

TRIG_PIN = 26
ECHO_PIN = 25
SAMPLES = 5          # 每次取 5 个样本
SAMPLE_GAP_MS = 60   # 样本间隔，HC-SR04 建议 ≥ 60ms
INTERVAL_MS = 500    # 两组测量之间的停顿
OFFSET_CM = 0.0      # 读数比真实距离大多少（cm），标定后填写

sensor = HCSR04(trigger_pin=TRIG_PIN, echo_pin=ECHO_PIN)


def measure_median():
    """返回 (中值, 全部有效样本)；全部无回波时返回 (None, [])。"""
    values = []
    for _ in range(SAMPLES):
        dist = sensor.measure_distance_cm()
        if dist is not None:
            values.append(dist)
        time.sleep_ms(SAMPLE_GAP_MS)

    if not values:
        return None, []

    values.sort()
    return values[len(values) // 2], values


print("=" * 52)
print("03 滤波与校准  样本数 {}  偏移 {} cm".format(SAMPLES, OFFSET_CM))
print("=" * 52)

while True:
    median, values = measure_median()

    if median is None:
        print("无回波")
    else:
        spread = values[-1] - values[0]
        calibrated = median - OFFSET_CM
        print("样本 {} | 中值 {:.2f} cm | 极差 {:.2f} cm | 校准后 {:.2f} cm".format(
            ["{:.1f}".format(v) for v in values], median, spread, calibrated))

    time.sleep_ms(INTERVAL_MS)
