"""
t1_color_bars.py — 点亮测试（不申请显存，任何固件都能跑）

跑这个脚本的目的只有一个：证明「接线对、颜色对、坐标没偏」。
它只用 fill_rect() 流式写屏，不碰 framebuf，所以在没有 PSRAM 的固件上
也能完整跑完。任何一步不对，先修这里，再去看后面的脚本。

预期现象（按顺序）：
    1. 红 -> 绿 -> 蓝 -> 白 四屏全色闪一下
    2. 八条竖色条：红绿蓝青洋红黄白黑
    3. 黑底白框，四角各 20x20 色块：左上红、右上绿、左下蓝、右下黄
    4. 16 级灰阶横条
    5. 红到蓝的竖向渐变
"""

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

from st7789 import BLACK, BLUE, CYAN, GREEN, MAGENTA, RED, WHITE, YELLOW, rgb

W = 240
H = 320


def main():
    print("初始化（无缓冲模式）...")
    tft = tft_board.init(buffer=False)
    print("屏幕尺寸 %dx%d" % (tft.width, tft.height))

    # 1. 单色全屏：确认背光、SPI 通、三个颜色通道都没接错
    for name, color in (("红", RED), ("绿", GREEN), ("蓝", BLUE), ("白", WHITE)):
        print("  单色 " + name)
        tft.fill_rect(0, 0, W, H, color)
        time.sleep_ms(500)

    # 2. 八色竖条：颜色顺序不对 = rgb() 的高低位搞反了
    print("  八色竖条")
    bars = (RED, GREEN, BLUE, CYAN, MAGENTA, YELLOW, WHITE, BLACK)
    bw = W // 8
    for i, color in enumerate(bars):
        tft.fill_rect(i * bw, 0, bw, H, color)
    time.sleep_ms(1200)

    # 3. 边框 + 四角标记：判断有没有整体偏移、镜像、旋转错误
    print("  边框与四角")
    tft.fill_rect(0, 0, W, H, BLACK)
    tft.fill_rect(0, 0, W, 1, WHITE)
    tft.fill_rect(0, H - 1, W, 1, WHITE)
    tft.fill_rect(0, 0, 1, H, WHITE)
    tft.fill_rect(W - 1, 0, 1, H, WHITE)
    tft.fill_rect(2, 2, 20, 20, RED)            # 左上
    tft.fill_rect(W - 22, 2, 20, 20, GREEN)     # 右上
    tft.fill_rect(2, H - 22, 20, 20, BLUE)      # 左下
    tft.fill_rect(W - 22, H - 22, 20, 20, YELLOW)  # 右下
    time.sleep_ms(2000)

    # 4. 灰阶阶梯：色阶断了说明 COLMOD 不是 16bit，或者伽马被写坏
    print("  灰阶 16 级")
    step = W // 16
    for i in range(16):
        v = i * 17
        tft.fill_rect(i * step, 0, step, 200, rgb(v, v, v))
    # 上面这 16 块应该能分清每一级，最后一块接近纯白
    time.sleep_ms(1200)

    # 5. 竖向渐变：检查 16bit 色深下有没有明显色带
    print("  渐变")
    for y in range(H):
        v = y * 255 // (H - 1)
        tft.fill_rect(0, y, W, 1, rgb(v, 0, 255 - v))

    print("t1 完成。屏幕停在红蓝渐变；接下来跑 t2_graphics.py（需要 PSRAM）")


if __name__ == "__main__":
    main()
