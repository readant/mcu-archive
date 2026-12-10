"""make_glyphs.py — 生成字形条带数据（供上板动画与视频使用）

为什么需要：MicroPython 的 framebuf 只带 8x8 ASCII 点阵，没有中文字形；
8px 直渲染实测糊成一团，做品牌标识不可用。

做法：
    1. ffmpeg drawtext 按 4 倍尺寸渲染整条字符串（或逐字渲染后按底边对齐拼装，做字距）
    2. 裁到笔画外接框，面积平均降到目标高度
    3. 阈值化后压成「逐行横向连续段」写进 Python 模块

为什么不存点阵位图：运行时逐像素判断太慢（每帧 4000+ 次），连续段可以直接
fill_rect，每帧只有几百次 C 调用。

用法（在任意目录下均可运行）：
    python pctools/ident_build/make_glyphs.py           # 竖版 -> demo5_ident/ident_glyphs.py
    python pctools/ident_build/make_glyphs.py --wide    # 横版 -> 视频工程
"""

import argparse
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(HERE))        # ESP32-S3/Thonny
BOARD_DIR = os.path.join(PROJECT, "demo5_ident")        # 上板项目
VIDEO_DIR = r"E:\Users\lu\Videos\readant-ident"         # 视频工程（横版数据）
WORK = os.path.join(tempfile.gettempdir(), "mcu_ident_glyph")

FONT = r"C:\Windows\Fonts\simhei.ttf"
FFMPEG = "ffmpeg"

# (键名, 文本, 目标高度px, 阈值, 额外字距px)
TARGETS = (
    ("TITLE", "readant", 32, 0.38, 4),
    ("NAME", "L君", 38, 0.38, 0),
    ("TAG", "雄心工作室", 20, 0.38, 2),
)

# 横版给 16:9 手机视频用（画布 480x270，导出 4x = 1920x1080），字号整体大一档
TARGETS_WIDE = (
    ("TITLE", "readant", 40, 0.38, 5),
    ("NAME", "L君", 46, 0.38, 0),
    ("TAG", "雄心工作室", 22, 0.38, 3),
)


def render_gray(text, font_px, canvas_w, canvas_h):
    os.makedirs(WORK, exist_ok=True)
    with open(os.path.join(WORK, "glyph.txt"), "wb") as f:
        f.write(text.encode("utf-8"))
    font_local = "_font.ttf"
    with open(FONT, "rb") as src, open(os.path.join(WORK, font_local), "wb") as dst:
        dst.write(src.read())

    vf = ("drawtext=fontfile=%s:textfile=glyph.txt:fontsize=%d"
          ":fontcolor=white:x=0:y=0" % (font_local, font_px))
    subprocess.run([FFMPEG, "-v", "error", "-f", "lavfi",
                    "-i", "color=c=black:s=%dx%d:d=1" % (canvas_w, canvas_h),
                    "-vf", vf, "-frames:v", "1", "-y", "glyph.png"],
                   check=True, cwd=WORK)
    subprocess.run([FFMPEG, "-v", "error", "-i", "glyph.png",
                    "-f", "rawvideo", "-pix_fmt", "gray", "-y", "glyph.raw"],
                   check=True, cwd=WORK)
    data = open(os.path.join(WORK, "glyph.raw"), "rb").read()
    return [list(data[y * canvas_w:(y + 1) * canvas_w]) for y in range(canvas_h)]


def trim(rows):
    """裁到非黑外接框"""
    h = len(rows)
    w = len(rows[0])
    xs = [x for y in range(h) for x in range(w) if rows[y][x] > 20]
    ys = [y for y in range(h) for x in range(w) if rows[y][x] > 20]
    if not xs:
        return None
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    return [row[x0:x1 + 1] for row in rows[y0:y1 + 1]]


def compose(text, font_px, gap_hi):
    """逐字渲染 + 按底边对齐拼装，返回灰度行；gap_hi=0 时整条渲染交给字体

    注意：底边对齐只在「文本没有下伸部」时等于基线对齐（readant 满足）。
    换成含 g/y/p 的文案要改成真正的基线对齐，否则字母会漂。
    """
    if gap_hi <= 0:
        return trim(render_gray(text, font_px, font_px * (len(text) + 2),
                                font_px + font_px // 2))

    parts = []
    for ch in text:
        if ch == " ":
            parts.append(None)
            continue
        bit = trim(render_gray(ch, font_px, font_px * 2, font_px + font_px // 2))
        if bit is None:
            sys.exit("字符 %r 渲染为空：字体里可能没有这个字" % ch)
        parts.append(bit)

    space_w = font_px // 2
    width = 0
    for p in parts:
        width += space_w if p is None else len(p[0])
    width += gap_hi * (len(parts) - 1)

    max_h = max((len(p) for p in parts if p), default=1)
    canvas = [[0] * width for _ in range(max_h)]

    x = 0
    for p in parts:
        if p is None:
            x += space_w + gap_hi
            continue
        ph = len(p)
        pw = len(p[0])
        y0 = max_h - ph                  # 底边对齐
        for yy in range(ph):
            canvas[y0 + yy][x:x + pw] = p[yy]
        x += pw + gap_hi
    return canvas


def downsample(rows, target_h, threshold):
    """等比缩到 target_h 高，面积平均后阈值化"""
    h = len(rows)
    w = len(rows[0])
    tw = max(1, round(w * target_h / h))
    bits = []
    for gy in range(target_h):
        ay0 = gy * h // target_h
        ay1 = max((gy + 1) * h // target_h, ay0 + 1)
        row = []
        for gx in range(tw):
            ax0 = gx * w // tw
            ax1 = max((gx + 1) * w // tw, ax0 + 1)
            total = 0
            count = 0
            for yy in range(ay0, ay1):
                for xx in range(ax0, ax1):
                    total += rows[yy][xx]
                    count += 1
            row.append(1 if count and total / count >= threshold * 255 else 0)
        bits.append(row)
    return bits, tw


def to_runs(bits):
    """压成 (y, x0, x1)，x1 为开区间"""
    runs = []
    for y, row in enumerate(bits):
        x = 0
        n = len(row)
        while x < n:
            if row[x]:
                start = x
                while x < n and row[x]:
                    x += 1
                runs.append((y, start, x))
            else:
                x += 1
    return runs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wide", action="store_true", help="生成 16:9 横版那一套")
    ap.add_argument("--out", default=None, help="输出路径")
    args = ap.parse_args()

    targets = TARGETS_WIDE if args.wide else TARGETS
    if args.out:
        path = args.out
    elif args.wide:
        path = os.path.join(VIDEO_DIR, "ident_glyphs_wide.py")
    else:
        path = os.path.join(BOARD_DIR, "ident_glyphs.py")

    out = ["",
           '"""字形条带数据（由 pctools/ident_build/make_glyphs.py 生成，勿手改）',
           "",
           "每个条带给出宽高，连续段平铺成 (y, x0, x1) 三元组，x1 为开区间。",
           "用「行内连续段」而不是点阵，是为了运行时直接 fill_rect，避免逐像素判断。",
           '"""',
           ""]

    for key, text, th, thr, gap in targets:
        hi = th * 4
        rows = compose(text, hi, gap * 4)
        bits, w = downsample(rows, th, thr)
        runs = to_runs(bits)
        out.append("%s_W = %d" % (key, w))
        out.append("%s_H = %d" % (key, th))
        out.append("%s_RUNS = (" % key)
        line = "   "
        for y, a, b in runs:
            piece = " %d,%d,%d," % (y, a, b)
            if len(line) + len(piece) > 78:
                out.append(line)
                line = "   "
            line += piece
        if line.strip():
            out.append(line)
        out.append(")")
        out.append("")
        print("%-6s %-20s %dx%d, 字距 %d, %d 段" % (key, text, w, th, gap, len(runs)))

    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out))
    print("写入", path)


if __name__ == "__main__":
    main()
