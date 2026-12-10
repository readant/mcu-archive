"""ST7789 显示内容还原：解析命令流，产出 240x320 的 RGB565 图。

这不是"假装成功"：SPI 收到的字节流会被按 ST7789 的语义逐字节解析
（0x2A 列地址、0x2B 行地址、0x2C 开始写显存、之后是 RGB565 大端像素），
还原成一张 240x320 的图。窗口坐标算错、颜色字节序反了，出来的图就是错的。
"""


class Panel:
    def __init__(self, width=240, height=320):
        self.w = width
        self.h = height
        self.img = [0] * (width * height)
        self.cmd = None
        self.x0 = self.x1 = self.y0 = self.y1 = 0
        self.cx = self.cy = 0
        self.cmds = []
        self.out_of_window = 0

    def feed(self, data, is_data):
        if not is_data:
            self.cmd = data[0]
            self.cmds.append(self.cmd)
            return

        cmd = self.cmd
        if cmd == 0x2A:
            self.x0 = (data[0] << 8) | data[1]
            self.x1 = (data[2] << 8) | data[3]
            self.cx = self.x0
        elif cmd == 0x2B:
            self.y0 = (data[0] << 8) | data[1]
            self.y1 = (data[2] << 8) | data[3]
            self.cy = self.y0
        elif cmd == 0x2C:
            self._pixels(data)
        # 其余命令（初始化参数）不影响几何，忽略

    def _pixels(self, data):
        w, h = self.w, self.h
        cx, cy = self.cx, self.cy
        x0, x1, y0, y1 = self.x0, self.x1, self.y0, self.y1
        img = self.img
        n = len(data) - (len(data) % 2)
        i = 0
        while i < n:
            v = (data[i] << 8) | data[i + 1]
            if 0 <= cx < w and 0 <= cy < h:
                img[cy * w + cx] = v
            else:
                self.out_of_window += 1
            i += 2
            cx += 1
            if cx > x1:
                cx = x0
                cy += 1
                if cy > y1:
                    cy = y0
        self.cx, self.cy = cx, cy

    def rgb_at(self, x, y):
        v = self.img[y * self.w + x]
        return (((v >> 11) & 0x1F) * 255 // 31,
                ((v >> 5) & 0x3F) * 255 // 63,
                (v & 0x1F) * 255 // 31)


PANEL = Panel()
