"""
main.py — 【L君 / READANT】频道介绍动画（240x320 ST7789，12.4 秒）

视觉：暗色科技光轨 + 鹰徽。徽标取自 L君 自己的设计稿（tools/_src/eagle.jpg），
由 tools/make_emblem.py 栅格化成分层点阵，风格与原稿一致：白色主体、灰蓝阴影、金瞳。

全部图元只用 fill_rect / hline / vline，不依赖 framebuf 的可选方法，
任何 MicroPython 构建上表现一致（circle/ellipse 这类 API 各版本并不齐）。

时间轴（毫秒）：
      0 -  600  黑场，网格与天光淡入
    600 - 2600  鹰徽自上而下扫描成型，扫描线随之下移，金瞳随露出点亮
   2600 - 3200  一道竖直高光横扫徽标
   3200 -      金瞳持续脉冲（呼吸）
   4200 - 5000  readant 从左到右擦出
   5000 - 5700  readant 掠光横穿
   5700 - 6300  L君 自下上升入位 + 亮度爬升
   6300 - 6800  金色细线自中心向两侧展开
   6900 - 7500  副标「硬件 · 固件 · 笔记」淡入
   7500 -10600  定版：HUD 四角 + 进度条
  10600 -11600  扫描线自上而下掠过一次
  11600 -12300  整体淡出到黑

内存策略：优先整帧缓冲（150 KB）；分配失败时自动降到 160 行 / 80 行横带模式，
后者只要 38 KB，代价是每帧把绘制循环多跑两遍/四遍。

板子上运行：上传 st7789.py / tft_board.py / ident_glyphs.py / emblem_shape.py / 本文件，F5。
"""

import time

# 整包上传兼容：整个文件夹传到板子上时，文件会落在子目录里，
# 而 MicroPython 的 sys.path 只认根目录。把这两个可能的位置补进去，
# 这样「传文件夹」和「传文件到根目录」两种方式都能 import 到模块。
import sys
for _p in ("/demo4_TFT", "/demo5_ident"):
    if _p not in sys.path:
        sys.path.append(_p)

import emblem_shape as E
import ident_glyphs as G

# ---------------------------------------------------------------------------
# 颜色（与 st7789.py 相同的约定：返回已按屏幕字节序预交换的值）
# ---------------------------------------------------------------------------

W = 240
H = 320
DURATION = 12400

BLACK = (0, 0, 0)
BG = (4, 6, 10)
GRID = (10, 16, 26)
BEAM = (12, 26, 46)
DIM = (0, 52, 78)
CYAN = (0, 210, 255)
ICE = (150, 226, 255)
WHITE = (235, 250, 255)
GOLD = (255, 186, 72)
DEEP = (0, 34, 56)
TITLE_TOP = (216, 245, 255)
TITLE_MID = (92, 220, 255)
TITLE_BOT = (0, 152, 226)

# 徽标分层颜色：暗部 -> 中间调 -> 亮部 -> 高光 -> 金瞳
EMBLEM_COLORS = ((64, 78, 100), (140, 158, 184), (196, 212, 232),
                 (232, 242, 252), (255, 186, 64))

_BRI = 1.0          # 全局亮度，用于淡入淡出


def col(c):
    """(r,g,b) -> 屏幕值；同时应用全局亮度"""
    r = int(c[0] * _BRI)
    g = int(c[1] * _BRI)
    b = int(c[2] * _BRI)
    v = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
    return ((v & 0xFF) << 8) | (v >> 8)


def lerp(a, b, t):
    if t <= 0:
        return a
    if t >= 1:
        return b
    return (int(a[0] + (b[0] - a[0]) * t),
            int(a[1] + (b[1] - a[1]) * t),
            int(a[2] + (b[2] - a[2]) * t))


def ramp(ms, start, end):
    if ms <= start:
        return 0.0
    if ms >= end:
        return 1.0
    return (ms - start) / (end - start)


def ease_out(t):
    return 1.0 - (1.0 - t) * (1.0 - t)


# ---------------------------------------------------------------------------
# 图元
# ---------------------------------------------------------------------------

def strip(fb, runs, x0, y0, color, limit=None):
    """画一条字形条带。limit 给定时只画到该 x（从左到右的擦除揭示）。"""
    for i in range(0, len(runs), 3):
        y = runs[i]
        a = x0 + runs[i + 1]
        b = x0 + runs[i + 2]
        if limit is not None:
            if a >= limit:
                continue
            if b > limit:
                b = limit
        if b > a:
            fb.fill_rect(a, y0 + y, b - a, 1, color)


def art_title(fb, x0, y0, limit=None, sweep_x=None):
    """艺术字：竖向三段渐变 + 2px 暗色投影 + 掠光提亮。

    数据是逐行横向连续段，所以竖向渐变只要按 y 取色，几乎零成本；
    掠光在扫描带边界把连续段切开（最多切三段），仍然只用 fill_rect。
    """
    runs = G.TITLE_RUNS
    span = G.TITLE_H - 1 if G.TITLE_H > 1 else 1

    shadow = col(lerp(BG, DEEP, 0.95))
    for i in range(0, len(runs), 3):
        y = runs[i]
        a = x0 + runs[i + 1] + 2
        b = x0 + runs[i + 2] + 2
        if limit is not None:
            if a >= limit:
                continue
            if b > limit:
                b = limit
        if b > a:
            fb.fill_rect(a, y0 + y + 2, b - a, 1, shadow)

    band0 = band1 = -1
    if sweep_x is not None:
        band0 = sweep_x
        band1 = sweep_x + 26

    for i in range(0, len(runs), 3):
        y = runs[i]
        a = x0 + runs[i + 1]
        b = x0 + runs[i + 2]
        if limit is not None:
            if a >= limit:
                continue
            if b > limit:
                b = limit
        if b <= a:
            continue
        t = y / span
        if t < 0.55:
            c = lerp(TITLE_TOP, TITLE_MID, t / 0.55)
        else:
            c = lerp(TITLE_MID, TITLE_BOT, (t - 0.55) / 0.45)
        if sweep_x is None or b <= band0 or a >= band1:
            fb.fill_rect(a, y0 + y, b - a, 1, col(c))
            continue
        if a < band0:
            fb.fill_rect(a, y0 + y, band0 - a, 1, col(c))
        s0 = a if a > band0 else band0
        s1 = b if b < band1 else band1
        if s1 > s0:
            fb.fill_rect(s0, y0 + y, s1 - s0, 1, col(lerp(c, WHITE, 0.9)))
        if b > band1:
            fb.fill_rect(band1, y0 + y, b - band1, 1, col(c))


def draw_emblem(fb, ms, k):
    """鹰徽：按 k 从 0 到 1 自上而下扫描成型；金瞳脉冲；可选掠光。"""
    runs = E.EMBLEM_RUNS
    limit = E.EMBLEM_H + 1 if k >= 1.0 else int(E.EMBLEM_H * k) + 1

    sweep = -999
    if ms >= 2600:
        sweep = int(-16 + ramp(ms, 2600, 3200) * (E.EMBLEM_W + 32))

    pulse = 0.0
    if ms >= 3200:
        pulse = 1.0 - abs(1.0 - 2.0 * ((ms % 1800) / 1800.0))

    for i in range(0, len(runs), 4):
        y = runs[i + 1]
        if y > limit:
            continue
        layer = runs[i]
        a = EMBLEM_X + runs[i + 2]
        b = EMBLEM_X + runs[i + 3]
        if layer == 4:
            c = lerp(EMBLEM_COLORS[4], WHITE, 0.2 + 0.55 * pulse)
        else:
            c = EMBLEM_COLORS[layer]
            if a < sweep + 16 and b > sweep:
                c = lerp(c, WHITE, 0.5)
        fb.fill_rect(a, EMBLEM_Y + y, b - a, 1, col(c))

    if k < 1.0:
        fb.fill_rect(EMBLEM_X, EMBLEM_Y + limit, E.EMBLEM_W, 1, col(CYAN))


def streak(fb, x_head, y, length, head_color, tail_color):
    for i in range(length):
        x = x_head - i
        if 0 <= x < W:
            fb.fill_rect(x, y, 1, 1, col(lerp(head_color, tail_color, i / length)))


def hud_corners(fb, color, arm=14, inset=12):
    for cx, cy, sx, sy in ((inset, inset, 1, 1),
                           (W - inset - 1, inset, -1, 1),
                           (inset, H - inset - 1, 1, -1),
                           (W - inset - 1, H - inset - 1, -1, -1)):
        fb.fill_rect(min(cx, cx + sx * arm), cy, arm, 1, color)
        fb.fill_rect(cx, min(cy, cy + sy * arm), 1, arm, color)


# ---------------------------------------------------------------------------
# 布局
# ---------------------------------------------------------------------------

EMBLEM_X = (W - E.EMBLEM_W) // 2
EMBLEM_Y = 26
TITLE_Y = 136
NAME_Y = 176
LINE_Y = 222
TAG_Y = 232
TITLE_X = (W - G.TITLE_W) // 2
NAME_X = (W - G.NAME_W) // 2
TAG_X = (W - G.TAG_W) // 2


def draw(fb, ms):
    global _BRI
    _BRI = 1.0 - ramp(ms, 11600, 12300)

    fb.fill(col(BG))

    # --- 网格 ---
    gk = ramp(ms, 0, 900)
    if gk > 0:
        pulse = 0.85 + 0.15 * ((ms // 40) % 2)
        gc = col(lerp(BG, GRID, gk * pulse))
        x = 0
        while x < W:
            fb.fill_rect(x, 0, 1, H, gc)
            x += 24
        y = 0
        while y < H:
            fb.fill_rect(0, y, W, 1, gc)
            y += 24

    # --- 天光：三束极暗竖直光柱（呼应设计稿的顶光）---
    bk = ramp(ms, 100, 1500)
    if bk > 0:
        # 顶部柔光：用横条叠出竖直方向的渐变，比画"光柱"安静得多
        for i in range(12):
            k = (1.0 - i / 12.0) ** 1.6
            fb.fill_rect(0, i * 5, W, 5, col(lerp(BG, BEAM, bk * k * 0.9)))

    # --- 鹰徽 ---
    if ms >= 560:
        draw_emblem(fb, ms, ramp(ms, 600, 2600))

    # --- 标题：艺术字，擦出后被掠光扫过 ---
    tk = ramp(ms, 4200, 5000)
    if tk > 0:
        limit = int(TITLE_X + G.TITLE_W * ease_out(tk) + 1)
        sweep_x = None
        if ms >= 5000:
            sweep_x = int(-30 + ramp(ms, 5000, 5700) * (W + 60))
        art_title(fb, TITLE_X, TITLE_Y, limit if tk < 1.0 else None, sweep_x)
        if 0 < tk < 1:
            fb.fill_rect(limit - 1, TITLE_Y - 4, 2, G.TITLE_H + 8, col(WHITE))

    # --- 名字：上升 + 亮度爬升 ---
    nk = ramp(ms, 5700, 6300)
    if nk > 0:
        rise = int((1.0 - ease_out(nk)) * 16)
        ny = NAME_Y + rise
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            strip(fb, G.NAME_RUNS, NAME_X + dx, ny + dy, col(lerp(BG, DIM, nk)))
        strip(fb, G.NAME_RUNS, NAME_X, ny, col(lerp(BG, WHITE, ease_out(nk))))

    # --- 金色细线 ---
    lk = ramp(ms, 6300, 6800)
    if lk > 0:
        half = int((W // 2 - 22) * ease_out(lk))
        fb.fill_rect(W // 2 - half, LINE_Y, half * 2, 1, col(GOLD))

    # --- 副标 ---
    k = ramp(ms, 6900, 7500)
    if k > 0:
        strip(fb, G.TAG_RUNS, TAG_X, TAG_Y, col(lerp(BG, CYAN, ease_out(k))))

    # --- HUD 四角 ---
    hk = ramp(ms, 7500, 8100)
    if hk > 0:
        hud_corners(fb, col(lerp(BG, DIM, hk * 1.6)))

    # --- 定版期：两条细光轨缓慢漂移 ---
    if 7500 <= ms <= 11000:
        ph = (ms - 7500) / 3500
        y1 = 24 + int(26 * (1 - abs(2 * ph - 1)))
        streak(fb, int(ph * (W + 60)) - 30, y1, 26, DIM, BG)
        streak(fb, int((1 - ph) * (W + 60)) - 30, 300 - int(16 * ph), 22, DIM, BG)

    # --- 扫描线 ---
    if 10600 <= ms <= 11500:
        sy = int(ramp(ms, 10600, 11500) * (H + 20)) - 10
        for i in range(8):
            yy = sy - i * 2
            if 0 <= yy < H:
                fb.fill_rect(0, yy, W, 2, col(lerp(ICE, BG, i / 8.0)))
        fb.fill_rect(0, sy, W, 2, col(WHITE))

    # --- 底部进度条 ---
    pw = int((W - 40) * min(1.0, ms / DURATION))
    fb.fill_rect(20, H - 14, W - 40, 1, col(DIM))
    if pw:
        fb.fill_rect(20, H - 14, pw, 1, col(CYAN))


# ---------------------------------------------------------------------------
# 板子上运行
# ---------------------------------------------------------------------------

class Band:
    """把整屏坐标映射到一条横带缓冲区，只保留与本带相交的部分。

    draw() 里所有绘制只有 fill / fill_rect 两种调用，所以这个薄包装就够 ——
    动画代码一行都不用改，只是从"画满屏"变成"画 1/N 屏"。
    """

    def __init__(self, fb, y0, h):
        self.fb = fb
        self.y0 = y0
        self.h = h

    def fill(self, c):
        self.fb.fill(c)

    def fill_rect(self, x, y, w, h, c):
        # 这段每帧被调用上千次，保持最短路径：两个边界比较 + 一次裁剪
        top = self.y0
        if y < top:
            h -= top - y
            y = top
        bot = top + self.h
        if y + h > bot:
            h = bot - y
        if h > 0 and w > 0:
            self.fb.fill_rect(x, y - top, w, h, c)


def open_display(board):
    """按可用内存从大到小试缓冲高度：320(整帧) -> 160 -> 80。

    为什么需要这个：这块板子没刷 PSRAM 固件时堆只有约 200 KB，而本脚本还要装
    ident_glyphs / emblem_shape 两套数据和自己的字节码，一次性要 150 KB 连续内存
    会失败（t2 能过、这里过不了，就是这个原因）。横带模式把需求降到 38 KB。

    board 参数是 tft_board 模块：它在 main() 里 import（为了 PC 端也能 import 本文件），
    属于局部名，所以这里必须显式传参，不能直接引用。
    """
    last = None
    for bh in (H, H // 2, H // 4):
        try:
            tft = board.init(buffer=True, buffer_h=bh)
            print("显存：%d 行缓冲 = %d KB" % (bh, W * bh * 2 // 1024))
            return tft
        except RuntimeError as err:
            last = err
            print("  %d 行缓冲分配失败，降一档" % bh)
    raise SystemExit("显存不足：%s" % last)

def main(loop=True):
    # 只在真要上屏时才 import 板级模块：这样 draw() 可以纯宿主端复用（渲染 MP4）
    try:
        import tft_board
    except ImportError as _err:
        print("导入失败：", _err)
        print("（真正缺的是上面这个模块；本项目要的是 st7789 / tft_board / ident_glyphs / emblem_shape）")
        print("Thonny 按 F5 只把编辑器里当前这个文件发到 REPL，import 查的是板子文件系统。")
        try:
            import os
            print("板子上现有的文件：", os.listdir())
        except Exception:
            pass
        print("要把 st7789.py、tft_board.py、ident_glyphs.py、emblem_shape.py 上传到 / 。")
        raise SystemExit

    tft = open_display(tft_board)   # 显式传模块：main 里 import 到的是局部名
    bh = tft.buf_h
    print("频道介绍动画开始，Ctrl-C 停止")
    try:
        while True:
            t0 = time.ticks_ms()
            ms = 0
            while ms <= DURATION:
                if bh >= H:
                    draw(tft.fb, ms)
                    tft.show()
                else:
                    # 横带模式：整帧画 N 遍，每遍只落到一条带上。
                    # 320 能被 160 / 80 整除，所以每带都是满高。
                    for y0 in range(0, H, bh):
                        draw(Band(tft.fb, y0, bh), ms)
                        tft.show_at(y0)
                ms = time.ticks_diff(time.ticks_ms(), t0)
                # 不额外 sleep：本帧绘制 + 推送就是节拍，sleep 只会让时长变长
            if not loop:
                break
    except KeyboardInterrupt:
        print("已停止")


if __name__ == "__main__":
    main()
