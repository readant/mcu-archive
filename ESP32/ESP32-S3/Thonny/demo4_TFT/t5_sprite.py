"""
t5_sprite.py — 图块合成（blit + 透明色）

Arduino 版这块是 TFT_eSPI 的 pushImage / TJpg_Decoder。MicroPython 里对应的
基础动作是 framebuf.blit()：把一个小帧缓冲按指定坐标贴到大缓冲上，
给第 4 个参数传"透明色"，就能做出精灵图去背的效果。

这里用一个 16x16 的飞船字模 + 星空背景，验证：
    - 小缓冲区能正常创建和 blit
    - 透明色生效（飞船周围的背景能透出来）
    - 每帧重贴的坐标计算正确

Ctrl-C 停止。
"""

import random
import time

import framebuf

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

from st7789 import BLACK, CYAN, WHITE, rgb

W = 240
H = 320
HUD_H = 20
KEY = rgb(1, 0, 1)          # 透明键：一个不会在飞船里用到的颜色

SHIP = (
    "................",
    ".......##.......",
    "......####......",
    "......####......",
    ".....######.....",
    ".....######.....",
    "....########....",
    "....##.##.##....",
    "...##########...",
    "...##.####.##...",
    "..############..",
    "..##.######.##..",
    ".####..##..####.",
    ".###...##...###.",
    "......####......",
    "......####......",
)


def make_ship(scale=1):
    """把字符串字模转成 framebuf，背景填透明键。"""
    side = 16 * scale
    buf = bytearray(side * side * 2)
    fb = framebuf.FrameBuffer(buf, side, side, framebuf.RGB565)
    fb.fill(KEY)
    body = rgb(200, 200, 255)
    accent = rgb(255, 90, 90)
    for y, row in enumerate(SHIP):
        for x, ch in enumerate(row):
            if ch == "#":
                color = accent if y > 11 else body
                fb.fill_rect(x * scale, y * scale, scale, scale, color)
    return fb


def main(max_frames=None, scale=2):
    tft = tft_board.init(buffer=True)
    fb = tft.fb
    ship = make_ship(scale)
    side = 16 * scale

    stars = [[random.randint(0, W - 1), random.randint(HUD_H, H - 1),
              random.randint(1, 3)] for _ in range(70)]

    x = W // 2 - side // 2
    vx = 3
    frame = 0

    try:
        while True:
            fb.fill(BLACK)

            # 星空：向下滚，出底了回到顶部
            for s in stars:
                s[1] += s[2]
                if s[1] >= H:
                    s[1] = HUD_H
                    s[0] = random.randint(0, W - 1)
                fb.pixel(s[0], s[1], rgb(90, 90, 110) if s[2] == 1 else WHITE)

            # 飞船左右往返
            x += vx
            if x <= 0 or x + side >= W:
                vx = -vx
                x = max(0, min(W - side, x))
            fb.blit(ship, x, H - side - 12, KEY)

            # HUD
            fb.fill_rect(0, 0, W, HUD_H, BLACK)
            fb.text("SPRITE BLIT x%d" % scale, 6, 6, CYAN)

            tft.show()

            frame += 1
            time.sleep_ms(16)
            if max_frames is not None and frame >= max_frames:
                break
    except KeyboardInterrupt:
        print("已停止，共 %d 帧" % frame)


if __name__ == "__main__":
    main()
