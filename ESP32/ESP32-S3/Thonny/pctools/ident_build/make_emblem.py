"""make_emblem.py — 把设计稿里的鹰徽转成 240x320 屏可用的分层点阵

思路：不重画，直接从原稿栅格化。屏上放不下原图细节，所以：
    1. 裁到鹰徽（bust，保留下半颈羽但不拖到底）
    2. 面积平均降到目标宽度，避免缩小后细节乱闪
    3. 按亮度分 4 层 + 金色瞳孔单独一层，每层压成「逐行连续段」

两个关键参数（改之前先读）：
    FLOOR  太低会把原稿里"融进背景"的暗阴影变成硬边深灰方块，72 是试出来的平衡点
    底边溶解 矩形裁切会在脖颈留一条硬切线，最后 9 行做 2x2 块状确定性抖动来淡出

用法：
    python pctools/ident_build/make_emblem.py                  # 竖版 110px
    python pctools/ident_build/make_emblem.py --width 144 --out <视频工程>/emblem_shape_wide.py
"""

import argparse
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(HERE))        # ESP32-S3/Thonny
BOARD_DIR = os.path.join(PROJECT, "demo5_ident")
SRC = os.path.join(HERE, "_src")
FFMPEG = "ffmpeg"
WORK = os.path.join(tempfile.gettempdir(), "mcu_ident_glyph")   # 中间文件不进项目

# 源图裁剪框（原图 1080x645，鹰徽主体 bbox 是 208,150 - 489,491）
# 下边界截在 400：保留胸羽尖，但不带出下方过长的尾羽，否则竖屏放不下。
CROP = (205, 148, 492, 400)
TARGET_W = 110

FLOOR = 72
MID = 118
LIGHT = 170
HOT = 222


def is_gold(r, g, b):
    return r > 105 and r - b > 48 and g > 55


def load_rgb(path):
    os.makedirs(WORK, exist_ok=True)
    raw = os.path.join(WORK, "eagle.raw")
    if not os.path.exists(raw) or os.path.getmtime(raw) < os.path.getmtime(path):
        subprocess.run([FFMPEG, "-v", "error", "-i", path,
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-y", raw],
                       check=True)
    data = open(raw, "rb").read()
    out = subprocess.run([FFMPEG.replace("ffmpeg", "ffprobe"), "-v", "error",
                          "-select_streams", "v:0", "-show_entries",
                          "stream=width,height", "-of", "csv=p=0", path],
                         capture_output=True, text=True, check=True)
    w, h = [int(v) for v in out.stdout.strip().split(",")[:2]]
    return data, w, h


def crop_and_scale(data, w, x0, y0, x1, y1, tw):
    bw = x1 - x0
    bh = y1 - y0
    th = max(1, round(bh * tw / bw))
    buf = [[(0, 0, 0)] * tw for _ in range(th)]
    for gy in range(th):
        sy0 = y0 + gy * bh // th
        sy1 = max(y0 + (gy + 1) * bh // th, sy0 + 1)
        for gx in range(tw):
            sx0 = x0 + gx * bw // tw
            sx1 = max(x0 + (gx + 1) * bw // tw, sx0 + 1)
            r = g = b = 0
            n = 0
            for yy in range(sy0, sy1):
                base = (yy * w) * 3
                for xx in range(sx0, sx1):
                    o = base + xx * 3
                    r += data[o]
                    g += data[o + 1]
                    b += data[o + 2]
                    n += 1
            buf[gy][gx] = (r // n, g // n, b // n)
    return buf, tw, th


def bottom_dissolve(x, y, th, band=9):
    """底边溶解：最后 band 行按递增概率丢像素（确定性图案，不是真随机）。

    原稿的脖子往下延伸，矩形裁剪会在底边留一条硬切线，看着像贴纸。
    这里把底边打成逐渐稀疏的点，落到深色背景上就像自然淡出。
    """
    if y < th - band:
        return True
    k = (y - (th - band)) / float(band)
    # 用 2x2 块做抖动：1px 的散点在这个尺寸下像脏点，聚成小块才像有意的纹理
    return (((x // 2) * 7 + (y // 2) * 13) % 16) / 16.0 >= k


def classify(pixels, tw, th):
    """-> 二维 layer 图；255 表示背景"""
    layers = []
    for y in range(th):
        row = []
        for x in range(tw):
            if not bottom_dissolve(x, y, th):
                row.append(255)
                continue
            r, g, b = pixels[y][x]
            if is_gold(r, g, b):
                row.append(4)
                continue
            lum = (r * 30 + g * 59 + b * 11) // 100
            if lum < FLOOR:
                row.append(255)
            elif lum < MID:
                row.append(0)
            elif lum < LIGHT:
                row.append(1)
            elif lum < HOT:
                row.append(2)
            else:
                row.append(3)
        layers.append(row)
    return layers


def to_runs(layers, tw, th):
    """按层输出 (layer, y, x0, x1)，层内逐行合并连续段"""
    out = []
    for layer in (0, 1, 2, 3, 4):
        for y in range(th):
            x = 0
            row = layers[y]
            while x < tw:
                if row[x] == layer:
                    start = x
                    while x < tw and row[x] == layer:
                        x += 1
                    out.append((layer, y, start, x))
                else:
                    x += 1
    return out


def main():
    global TARGET_W
    ap = argparse.ArgumentParser()
    ap.add_argument("--width", type=int, default=TARGET_W)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    TARGET_W = args.width
    out_path = args.out or os.path.join(BOARD_DIR, "emblem_shape.py")

    src = os.path.join(SRC, "eagle.jpg")
    if not os.path.exists(src):
        sys.exit("缺少源图 %s" % src)
    data, w, h = load_rgb(src)
    pixels, tw, th = crop_and_scale(data, w, *CROP, TARGET_W)
    layers = classify(pixels, tw, th)
    runs = to_runs(layers, tw, th)

    counts = {}
    for run in runs:
        counts[run[0]] = counts.get(run[0], 0) + 1

    lines = ["", '"""emblem_shape.py — 鹰徽分层点阵（由 pctools/ident_build/make_emblem.py 生成，勿手改）',
             "",
             "数据是 (layer, y, x0, x1) 四元组平铺，x1 为开区间。layer 0-3 由暗到亮，",
             "4 是金色眼睛。运行时按层取色，逐段 fill_rect。",
             '"""',
             "",
             "EMBLEM_W = %d" % tw,
             "EMBLEM_H = %d" % th,
             "EMBLEM_RUNS = ("]
    line = "   "
    for layer, y, a, b in runs:
        piece = " %d,%d,%d,%d," % (layer, y, a, b)
        if len(line) + len(piece) > 78:
            lines.append(line)
            line = "   "
        line += piece
    if line.strip():
        lines.append(line)
    lines.append(")")
    lines.append("")

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))
    print("鹰徽 %dx%d，共 %d 段；分层段数：%s"
          % (tw, th, len(runs), dict(sorted(counts.items()))))
    print("写入", out_path)


if __name__ == "__main__":
    main()
