"""⚠️ 仅宿主端使用：本文件故意与固件内建模块同名（machine），用于在 PC 上替身。
绝不拷贝到板子上 —— 否则会遮蔽真正的 machine 模块。

宿主端 machine 替身：Pin / SPI / freq，SPI 的写入被解码成 ST7789 显示内容。
这里不是在"假装成功"：write() 收到的字节流会被按 ST7789 的语义逐字节解析，
最后还原成一张 240x320 的图。窗口坐标算错、颜色字节序反了，出来的图就是错的。
"""

import machine_panel

_DC_PIN = None
_CUR_DC = 1


def set_dc_pin(num):
    global _DC_PIN
    _DC_PIN = num


class Pin:
    IN = 0
    OUT = 1
    PULL_UP = 2
    PULL_DOWN = 3
    OPEN_DRAIN = 4

    def __init__(self, id, mode=-1, pull=None, value=-1):
        self.id = id
        self.mode = mode
        if value >= 0:
            self.value(value)

    def value(self, v=None):
        global _CUR_DC
        if v is None:
            return 1
        if self.id == _DC_PIN:
            _CUR_DC = v
        return v

    def __call__(self, v=None):
        return self.value(v)


class SPI:
    def __init__(self, id=1, baudrate=1_000_000, polarity=0, phase=0,
                 sck=None, mosi=None, miso=None):
        self.id = id
        self.baudrate = baudrate
        self.bytes_written = 0
        self.transactions = 0

    def init(self, **kw):
        pass

    def write(self, data):
        self.bytes_written += len(data)
        self.transactions += 1
        machine_panel.PANEL.feed(bytes(data), _CUR_DC == 1)


def freq(*args):
    return 240_000_000


def reset():
    pass


def soft_reset():
    pass
