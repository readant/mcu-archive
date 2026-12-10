"""
st7789.py — ST7789 (240x320) SPI 彩屏驱动，纯 MicroPython 实现

两个必须先读懂的约定
--------------------
1) 颜色是「预交换」的 16 位值
   请一律用 rgb(r, g, b) 或本模块的颜色常量构造颜色，不要自己写 0xF800 这种
   原始 RGB565。原因：framebuf 的 RGB565 缓冲区按 uint16 小端存放，直接整帧
   spi.write() 到屏幕会高低字节颠倒（红变蓝、白变黑）。在构造颜色时预交换一次，
   就能让 150 KB 的缓冲区原样丢给 SPI，省掉每帧 15 万次 Python 级字节交换
   —— 那一步足以把帧率从 20 fps 打到 3 fps 以下。

2) 缓冲区是整帧的，需要 PSRAM
   240 * 320 * 2 = 150 KB。板上 N16R8 有 8 MB OPI PSRAM，但必须刷
   ESP32_GENERIC_S3-SPIRAM_OCT 固件才有可用堆；否则构造时会 MemoryError。
   不带缓冲也能用：fill_rect() 是流式写，t1_color_bars.py 就靠它做点亮测试。

硬件接线见 tft_board.py。
"""

import time

import framebuf

# gfx.py 是「补充图元」，只有调用 circle / fill_circle / ellipse 时才需要。
# 做成可选依赖，这样只画矩形/文字的 demo 不必带上它。
try:
    import gfx
except ImportError:
    gfx = None

# --------------------------------------------------------------------------
# 颜色
# --------------------------------------------------------------------------


def rgb(r, g, b):
    """0-255 三通道 -> 驱动可用颜色（已按屏幕字节序预交换）"""
    c = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
    return ((c & 0xFF) << 8) | (c >> 8)


def raw(c):
    """把原始 RGB565（如 0xF800）转成驱动可用颜色，迁移老代码时用"""
    return ((c & 0xFF) << 8) | (c >> 8)


BLACK = 0x0000
WHITE = 0xFFFF
RED = rgb(255, 0, 0)
GREEN = rgb(0, 255, 0)
BLUE = rgb(0, 0, 255)
CYAN = rgb(0, 255, 255)
MAGENTA = rgb(255, 0, 255)
YELLOW = rgb(255, 255, 0)
ORANGE = rgb(255, 128, 0)
GRAY = rgb(128, 128, 128)
DARK = rgb(16, 16, 24)

# --------------------------------------------------------------------------
# 初始化序列
# --------------------------------------------------------------------------

# MADCTL：bit7 MY / bit6 MX / bit5 MV / bit3 RGB
_MADCTL = (0x00, 0x60, 0xC0, 0xA0)

_GAMMA_P = b"\xD0\x04\x0D\x11\x13\x2B\x3F\x54\x4C\x18\x0D\x0B\x1F\x23"
_GAMMA_N = b"\xD0\x04\x0C\x11\x13\x2C\x3F\x44\x51\x2F\x1F\x1F\x20\x23"

_INIT = (
    (0x3A, b"\x55"),                        # COLMOD：16 bit/像素
    (0xB2, b"\x0C\x0C\x00\x33\x33"),        # PORCTRL 前后肩
    (0xB7, b"\x35"),                        # GCTRL 栅极电压
    (0xBB, b"\x28"),                        # VCOMS
    (0xC0, b"\x2C"),                        # LCMCTRL
    (0xC2, b"\x01"),                        # VDVVRHEN
    (0xC3, b"\x12"),                        # VRHS
    (0xC4, b"\x20"),                        # VDVS
    (0xC6, b"\x0F"),                        # FRCTRL2：60 Hz
    (0xD0, b"\xA4\xA1"),                    # PWCTRL1
    (0xE0, _GAMMA_P),                       # 正极性伽马
    (0xE1, _GAMMA_N),                       # 负极性伽马
)


class ST7789:
    def __init__(self, spi, dc, cs, rst=None, width=240, height=320,
                 rotation=0, inversion=True, allocate_buffer=True,
                 buffer_h=None):
        self.spi = spi
        self.dc = dc
        self.cs = cs
        self.rst = rst
        self._panel_w = width
        self._panel_h = height
        self._rot = rotation & 3
        self._mirror = self._rot in (1, 3)
        self.buf = None
        self.fb = None
        # buffer_h < 面板高度时进入「横带模式」：只分配这么多行的显存，
        # 一帧分几次画、几次推。堆不够大时靠它续命，代价是绘制循环多跑几遍。
        self._want_h = buffer_h
        self._buf_h = height          # 未分配缓冲区时也给个安全值

        self._reset()
        self._cmd(0x11)                     # SLPOUT
        time.sleep_ms(120)
        self._cmd(0x36, bytes((_MADCTL[self._rot],)))
        for cmd, data in _INIT:
            self._cmd(cmd, data)
        if inversion:
            self._cmd(0x21)                 # INVON：这块屏是常亮反相的
        self._cmd(0x13)                     # NORON
        self._cmd(0x29)                     # DISPON
        time.sleep_ms(20)

        if allocate_buffer:
            self._alloc_buffer()

    # -- 面板尺寸 / 缓冲区 ------------------------------------------------

    @property
    def width(self):
        return self._panel_h if self._mirror else self._panel_w

    @property
    def height(self):
        return self._panel_w if self._mirror else self._panel_h

    @property
    def buf_h(self):
        return self._buf_h

    def _alloc_buffer(self):
        self._buf_h = self._want_h or self.height
        n = self.width * self._buf_h * 2
        self.buf = None
        self.fb = None
        try:
            self.buf = bytearray(n)
        except MemoryError:
            raise RuntimeError(
                "分配显存失败：需要 %d 字节（%d KB）。\n"
                "  N16R8 板子请刷 ESP32_GENERIC_S3-SPIRAM_OCT 固件；\n"
                "  或者传 buffer_h=160 / 80 进横带模式（本模块支持）；\n"
                "  先 import gc; print(gc.mem_free()) 看剩多少。"
                % (n, n // 1024)
            )
        self.fb = framebuf.FrameBuffer(self.buf, self.width, self._buf_h,
                                       framebuf.RGB565)
        self.fb.fill(BLACK)

    # -- 底层 -------------------------------------------------------------

    def _reset(self):
        if self.rst is not None:
            self.rst.value(0)
            time.sleep_ms(20)
            self.rst.value(1)
            time.sleep_ms(120)
        else:
            # 板上 RST 悬空，只能软件复位
            self._cmd(0x01)
            time.sleep_ms(150)

    def _write(self, data, is_data):
        self.dc.value(1 if is_data else 0)
        self.cs.value(0)
        self.spi.write(data)
        self.cs.value(1)

    def _cmd(self, cmd, data=None):
        self._write(bytes((cmd,)), False)
        if data:
            self._write(data, True)

    def _set_window(self, x, y, w, h):
        x1 = x + w - 1
        y1 = y + h - 1
        self._cmd(0x2A, bytes((x >> 8, x & 0xFF, x1 >> 8, x1 & 0xFF)))
        self._cmd(0x2B, bytes((y >> 8, y & 0xFF, y1 >> 8, y1 & 0xFF)))
        self._cmd(0x2C)

    def _clip(self, x, y, w, h):
        x0 = 0 if x > 0 else -x
        y0 = 0 if y > 0 else -y
        x = max(x, 0)
        y = max(y, 0)
        w = min(w - x0, self.width - x)
        h = min(h - y0, self.height - y)
        return x, y, max(w, 0), max(h, 0)

    # -- 旋转 -------------------------------------------------------------

    def set_rotation(self, rotation):
        self._rot = rotation & 3
        self._mirror = self._rot in (1, 3)
        self._cmd(0x36, bytes((_MADCTL[self._rot],)))
        if self.buf is not None:
            self.buf = None
            self.fb = None
            self._alloc_buffer()

    # -- 流式填充：不需要缓冲区 -------------------------------------------

    def fill_rect(self, x, y, w, h, color):
        """直接写屏，绕过缓冲区。慢一点，但零显存占用。"""
        if w <= 0 or h <= 0:
            return
        x, y, w, h = self._clip(x, y, w, h)
        if w <= 0 or h <= 0:
            return
        self._set_window(x, y, w, h)
        row = bytes((color & 0xFF, (color >> 8) & 0xFF)) * w
        # 单次写入限在 2 KB 以内：纯色区域可以合并成一次 SPI 事务，
        # 但不能为了合并而在没有 PSRAM 的固件上申请 150 KB 临时缓冲。
        chunk_rows = max(1, 2048 // len(row))
        block = row * chunk_rows
        self.dc.value(1)
        self.cs.value(0)
        left = h
        while left >= chunk_rows:
            self.spi.write(block)
            left -= chunk_rows
        if left:
            self.spi.write(row * left)
        self.cs.value(1)

    def fill(self, color):
        self.fill_rect(0, 0, self.width, self.height, color)

    # -- 整帧推送 ---------------------------------------------------------

    def show_at(self, y):
        """把缓冲区推到屏幕的第 y 行起（横带模式用）"""
        if self.buf is None:
            raise RuntimeError("未分配缓冲区")
        self._set_window(0, y, self.width, self._buf_h)
        self.dc.value(1)
        self.cs.value(0)
        self.spi.write(self.buf)
        self.cs.value(1)

    def show(self):
        if self.buf is None:
            raise RuntimeError("未分配缓冲区，无法 show()；请用 fill_rect() 或传入 allocate_buffer=True")
        if self._buf_h != self.height:
            raise RuntimeError("横带模式（buf_h=%d）下 show() 无意义，请用 show_at(y)"
                               % self._buf_h)
        self._set_window(0, 0, self.width, self.height)
        self.dc.value(1)
        self.cs.value(0)
        self.spi.write(self.buf)
        self.cs.value(1)

    def clear(self, color=BLACK):
        if self.fb is None:
            self.fill(color)
        elif self._buf_h >= self.height:
            self.fb.fill(color)
            self.show()
        else:
            # 横带模式：整屏要清就得逐带清并推送
            y = 0
            while y < self.height:
                self.fb.fill(color)
                self.show_at(y)
                y += self._buf_h

    # -- 便利转发（等同于 tft.fb.xxx）-------------------------------------

    def pixel(self, x, y, color):
        self.fb.pixel(x, y, color)

    def line(self, x0, y0, x1, y1, color):
        self.fb.line(x0, y0, x1, y1, color)

    def rect(self, x, y, w, h, color):
        self.fb.rect(x, y, w, h, color)

    def fill_rect_buf(self, x, y, w, h, color):
        self.fb.fill_rect(x, y, w, h, color)

    # 注意：framebuf 内置没有 circle / fill_circle，这几个走 gfx.py
    def _need_gfx(self):
        if gfx is None:
            raise RuntimeError("缺少 gfx.py：circle / fill_circle / ellipse 需要它，"
                               "把它上传到板子上即可（画矩形和文字不需要）")

    def circle(self, x, y, r, color):
        self._need_gfx()
        gfx.circle(self.fb, x, y, r, color)

    def fill_circle(self, x, y, r, color):
        self._need_gfx()
        gfx.fill_circle(self.fb, x, y, r, color)

    def ellipse(self, x, y, xr, yr, color, fill=False):
        self._need_gfx()
        gfx.ellipse(self.fb, x, y, xr, yr, color, fill)

    def text(self, s, x, y, color, bg=None):
        self.fb.text(s, x, y, color, bg)
