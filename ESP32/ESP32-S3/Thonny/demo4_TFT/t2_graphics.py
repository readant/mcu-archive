"""
t2_graphics.py — 绘图能力 + 刷新率实测（需要 150 KB 显存，即带 PSRAM 的固件）

这一版把 Arduino TFT1 里 TFT_eSprite 双缓冲的那套搬到 MicroPython：
所有图形先画在 framebuf 缓冲区里，最后 show() 一次性推给屏幕。
好处是不会有撕裂，代价是要 150 KB 连续内存。

脚本末尾会打印实测的「整帧推送耗时」和「理论上限帧率」，
这个数字是这块屏在纯 Python 下能达到的天花板，比任何"应该挺流畅"都可靠。
"""

import gc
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

import gfx
from st7789 import (BLACK, BLUE, CYAN, GREEN, MAGENTA, ORANGE, RED, WHITE,
                    YELLOW, DARK, rgb)

W = 240
H = 320


def draw_card(tft):
    fb = tft.fb
    fb.fill(BLACK)

    # 20 像素网格：用来确认没有缩放/偏移
    for x in range(0, W, 20):
        fb.vline(x, 0, H, DARK)
    for y in range(0, H, 20):
        fb.hline(0, y, W, DARK)

    # 中轴十字
    fb.hline(0, H // 2, W, rgb(0, 80, 0))
    fb.vline(W // 2, 0, H, rgb(0, 80, 0))

    # 描边矩形
    fb.rect(16, 40, 70, 50, RED)
    fb.fill_rect(100, 40, 70, 50, GREEN)
    fb.text("RECT", 24, 96, RED)
    fb.text("FILL", 108, 96, GREEN)

    # 圆 / 实心圆
    gfx.circle(fb, 56, 170, 36, CYAN)
    gfx.fill_circle(fb, 180, 170, 30, ORANGE)
    fb.text("CIRCLE", 26, 214, CYAN)

    # 椭圆
    gfx.ellipse(fb, 120, 250, 90, 22, MAGENTA, True)
    fb.text("ELLIPSE", 84, 274, MAGENTA)

    # 多边形（实心三角形）
    gfx.poly(fb, 40, 292, [0, 26, 13, 0, 26, 26], YELLOW, True)
    fb.text("POLY", 72, 300, YELLOW)

    # 斜线：Bresenham 走线，检查有没有断点
    fb.line(0, 0, W - 1, H - 1, rgb(40, 40, 60))
    fb.line(W - 1, 0, 0, H - 1, rgb(40, 40, 60))

    # 标题（白字黑底，避免和网格叠在一起看清）
    fb.fill_rect(0, 0, W, 16, BLACK)
    fb.text("GRAPHICS 240x320", 8, 4, WHITE)
    tft.show()


def measure(tft, rounds=5):
    """整帧填充 + 推送的耗时，给出帧率上限"""
    total = 0
    for i in range(rounds):
        color = (RED, GREEN, BLUE)[i % 3]
        t0 = time.ticks_ms()
        tft.fb.fill(color)
        tft.show()
        total += time.ticks_diff(time.ticks_ms(), t0)
    ms = total / rounds
    pixels = tft.width * tft.height
    kb = pixels * 2 / 1024
    print("  整帧 %dx%d = %.0f KB" % (tft.width, tft.height, kb))
    print("  单帧耗时 %.1f ms  ->  上限 %.1f fps" % (ms, 1000.0 / ms))
    print("  折算 SPI 吞吐 %.1f MB/s（40 MHz 理论 5.0 MB/s）"
          % (kb / 1024.0 / (ms / 1000.0)))


def main():
    print("初始化... gc.mem_free =", gc.mem_free())
    tft = tft_board.init(buffer=True)
    print("显存已分配，绘制测试卡")
    draw_card(tft)
    time.sleep_ms(2500)

    print("测量刷新率")
    measure(tft)

    print("恢复测试卡")
    draw_card(tft)
    print("t2 完成")


if __name__ == "__main__":
    main()
