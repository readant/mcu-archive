"""⚠️ 仅宿主端使用：本文件故意与固件内建模块同名（framebuf），用于在 PC 上替身。
绝不拷贝到板子上 —— 否则会遮蔽真正的 framebuf 模块。

严格性原则：这里**只实现 MicroPython 内置 framebuf 真实存在的 API**。
曾经因为多实现了 circle / fill_circle（那是 adafruit_framebuf 的），导致 PC 上全绿、
真机 AttributeError。替身必须比真机更严格，否则验证就是自欺欺人。

已知差异：text() 没有内置 8x8 点阵字模（拿不到 micropython 的 font_petme128_8x8.h），
这里用 8x8 占位框代替，字宽与位置与真机一致，只有字形不还原。
"""

import math  # noqa: F401
import struct

MONO_VLSB = 0
RGB565 = 1
GS4_HMSB = 2
MONO_HLSB = 3
MONO_HMSB = 4
GS2_HMSB = 5
GS8 = 6


class FrameBuffer:
    def __init__(self, buf, width, height, format=0, stride=None):
        self.buf = buf
        self.width = width
        self.height = height
        self.format = format
        self.stride = stride if stride is not None else width * 2

    # -- 像素 -------------------------------------------------------------

    def _pack(self, x, y, c):
        struct.pack_into("<H", self.buf, y * self.stride + x * 2, c & 0xFFFF)

    def _unpack(self, x, y):
        return struct.unpack_from("<H", self.buf, y * self.stride + x * 2)[0]

    def pixel(self, x, y, c=None):
        if not (0 <= x < self.width and 0 <= y < self.height):
            return None
        if c is None:
            return self._unpack(x, y)
        self._pack(x, y, c)

    # -- 填充 -------------------------------------------------------------

    def fill(self, c):
        self.buf[:] = (c & 0xFFFF).to_bytes(2, "little") * (self.stride // 2 * self.height)

    def fill_rect(self, x, y, w, h, c):
        x0, y0 = max(x, 0), max(y, 0)
        x1, y1 = min(x + w, self.width), min(y + h, self.height)
        if x1 <= x0 or y1 <= y0:
            return
        row = (c & 0xFFFF).to_bytes(2, "little") * (x1 - x0)
        for yy in range(y0, y1):
            o = yy * self.stride + x0 * 2
            self.buf[o:o + len(row)] = row

    # -- 线 ---------------------------------------------------------------

    def hline(self, x, y, w, c):
        self.fill_rect(x, y, w, 1, c)

    def vline(self, x, y, h, c):
        self.fill_rect(x, y, 1, h, c)

    def line(self, x0, y0, x1, y1, c):
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            self.pixel(x0, y0, c)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def rect(self, x, y, w, h, c):
        self.hline(x, y, w, c)
        self.hline(x, y + h - 1, w, c)
        self.vline(x, y, h, c)
        self.vline(x + w - 1, y, h, c)

    # -- 文字（占位框）----------------------------------------------------

    def text(self, s, x, y, c, bg=None):
        for i, _ch in enumerate(s):
            ox = x + i * 8
            if bg is not None:
                self.fill_rect(ox, y, 8, 8, bg)
            self.rect(ox + 1, y + 1, 6, 6, c)

    # -- 贴图 -------------------------------------------------------------

    def blit(self, src, x, y, key=-1):
        for sy in range(src.height):
            dy = y + sy
            if not (0 <= dy < self.height):
                continue
            for sx in range(src.width):
                dx = x + sx
                if not (0 <= dx < self.width):
                    continue
                v = src._unpack(sx, sy)
                if v != key:
                    self._pack(dx, dy, v)

    def scroll(self, xstep, ystep):
        pass
