"""
tft_board.py — 正点原子 DNESP32S3 + 2.0 寸 ST7789 (240x320) 接线与初始化

接线（与 Arduino 版 03-tft/TFT1 完全一致，换了固件不用重新插线）
    SCL/SCK  -> GPIO18
    SDA/MOSI -> GPIO16
    CS       -> GPIO10
    DC/RS    -> GPIO7
    RST      -> 悬空（模块内部上拉，靠软件复位）
    BL       -> 3V3（背光常亮，没有可编程控制脚）
    VCC/GND  -> VOUT1 排针 3V3 / GND

注意：GPIO10 在官方 IO 分配表里同时是板载 ES8388 的 I2S_SDIN（喇叭数据）。
只跑屏幕没问题；一旦要同时放音，把 CS 挪到 GPIO21 再改这里的 PIN_CS。
"""

from machine import Pin, SPI

import st7789

PIN_SCLK = 18
PIN_MOSI = 16
PIN_CS = 10
PIN_DC = 7
PIN_RST = None

SPI_ID = 1              # ESP32-S3 上 MicroPython 的 SPI(1) = FSPI，SPI(2) = HSPI
BAUDRATE = 40_000_000
PANEL_W = 240
PANEL_H = 320
ROTATION = 0            # 0/2 竖屏 240x320，1/3 横屏 320x240


def make_spi():
    """SPI 主机号在不同固件上映射不完全一致，逐个试，别让用户猜。"""
    tried = []
    for sid in (SPI_ID, 2, 1):
        if sid in tried:
            continue
        tried.append(sid)
        try:
            return SPI(sid, baudrate=BAUDRATE, polarity=0, phase=0,
                       sck=Pin(PIN_SCLK), mosi=Pin(PIN_MOSI))
        except (ValueError, OSError):
            continue
    raise RuntimeError("SPI 初始化失败，试过的主机号: %s" % tried)


def init(buffer=True, rotation=ROTATION, buffer_h=None):
    """返回已点亮的 ST7789 对象。

    buffer=False 时不申请显存（流式填充）；
    buffer_h 给 160 / 80 时进入横带模式，只分配对应行数的显存。
    """
    spi = make_spi()
    dc = Pin(PIN_DC, Pin.OUT, value=1)
    cs = Pin(PIN_CS, Pin.OUT, value=1)
    rst = Pin(PIN_RST, Pin.OUT, value=1) if PIN_RST is not None else None
    return st7789.ST7789(spi, dc, cs, rst,
                         width=PANEL_W, height=PANEL_H,
                         rotation=rotation,
                         allocate_buffer=buffer,
                         buffer_h=buffer_h)
