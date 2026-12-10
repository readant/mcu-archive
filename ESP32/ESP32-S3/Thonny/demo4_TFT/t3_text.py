"""
t3_text.py — 字库与文字排版测试

framebuf 自带的是 8x8 点阵 ASCII（32~126），没有中文字形。
这个脚本把 95 个可见字符全画一遍，用来确认：
    - 字形没缺、没串位（画出来是"跳字/乱码"就说明字库或字节序有问题）
    - 文字没有越界
    - 反色（黑底白字 / 白底黑字）表现正常

最后演示一个实用技巧：把 8x8 字模按最近邻放大 2 倍，得到 16x16 的"大字"，
不用另外装字库。中文要显示得装点阵字库，见 README 的"局限"一节。
"""

import framebuf
import gc
import os
import time

# 整包上传兼容：整个文件夹传到板子上时，文件会落在子目录里，
# 而 MicroPython 的 sys.path 只认根目录。把这两个可能的位置补进去，
# 这样「传文件夹」和「传文件到根目录」两种方式都能 import 到模块。
import sys
for _p in ("/demo4_TFT", "/demo5_ident"):
    if _p not in sys.path:
        sys.path.append(_p)

try:
    import tft_board
except ImportError as _err:
    print("导入失败：", _err)
    print("（真正缺的是上面这个模块，别被文件名误导）")
    print("Thonny 按 F5 只把编辑器里当前这个文件发到 REPL，import 查的是板子文件系统。")
    try:
        import os
        print("板子上现有的文件：", os.listdir())
    except Exception:
        pass
    print("要把 st7789.py、tft_board.py、gfx.py 三个上传到 / ，而不是上传正在运行的脚本。")
    raise SystemExit

from st7789 import BLACK, BLUE, CYAN, GREEN, MAGENTA, RED, WHITE, YELLOW

W = 240
H = 320


def big_text(fb, s, x, y, color, scale=2):
    """把 8x8 内置字模最近邻放大后画到帧缓冲上。"""
    cell = bytearray(8 * 8 * 2)
    tmp = framebuf.FrameBuffer(cell, 8, 8, framebuf.RGB565)
    for i, ch in enumerate(s):
        tmp.fill(BLACK)
        tmp.text(ch, 0, 0, color)
        ox = x + i * 8 * scale
        for ty in range(8):
            for tx in range(8):
                if tmp.pixel(tx, ty):
                    fb.fill_rect(ox + tx * scale, y + ty * scale,
                                 scale, scale, color)


def main():
    tft = tft_board.init(buffer=True)
    fb = tft.fb
    fb.fill(BLACK)

    fb.text("ST7789 / TEXT TEST", 8, 4, WHITE)
    fb.text("built-in 8x8 ASCII 32-126", 8, 20, CYAN)

    # 1. 全字符表：16 列 x 6 行
    ch = 32
    for row in range(6):
        for col in range(16):
            if ch > 126:
                break
            fb.text(chr(ch), 6 + col * 14, 40 + row * 14, GREEN)
            ch += 1

    # 2. 反色：白底黑字
    fb.fill_rect(0, 128, W, 16, WHITE)
    fb.text("INVERTED: BLACK ON WHITE", 4, 132, BLACK)

    # 3. 多色文本
    fb.text("RED", 8, 152, RED)
    fb.text("GREEN", 48, 152, GREEN)
    fb.text("BLUE", 104, 152, BLUE)
    fb.text("MAGENTA", 152, 152, MAGENTA)

    # 4. 运行信息
    # 用下标取值：uname() 在部分构建里返回普通元组，没有 .release 属性
    info = os.uname()
    fw = info[2]
    mcu = info[4]
    fb.text("PANEL %dx%d" % (tft.width, tft.height), 8, 176, YELLOW)
    fb.text("ROT   %d" % tft_board.ROTATION, 8, 192, YELLOW)
    fb.text("FW    %s" % fw, 8, 208, YELLOW)
    fb.text("FREE  %d KB" % (gc.mem_free() // 1024), 8, 224, YELLOW)
    fb.text("MCU   %s" % mcu, 8, 240, YELLOW)

    # 5. 放大 2 倍的大字
    fb.text("SCALED x2:", 8, 258, CYAN)
    big_text(fb, "ST7789", 8, 274, WHITE, 2)
    big_text(fb, "240x320", 8, 296, MAGENTA, 1)

    # 底边一条彩色线，验证最后一行像素能画出来（有些偏移问题只在最后一行露馅）
    for i in range(W):
        fb.pixel(i, H - 1, WHITE if i % 2 else CYAN)

    tft.show()
    print("t3 完成。若字符是乱码/缺字，先怀疑 SPI 频率过高或模组排线接触")


if __name__ == "__main__":
    main()
