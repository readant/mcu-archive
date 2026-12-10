"""宿主端预演：把 demo4_TFT 的脚本在 PC 上跑一遍，输出屏幕应该长什么样。

用法（在 demo4_TFT 目录下）：python tools/preview.py
产物：tools/preview/t1.bmp ... main.bmp + 控制台断言表

它替身了 framebuf / machine / micropython，SPI 写入被解码成真实显存内容，
所以能验证：窗口坐标、颜色字节序、越界写、绘制调用是否报错。
不能验证：真机时序、SPI 电气质量、实际帧率。

本项目自包含，不依赖其它 demo 目录。
"""

import collections
import importlib
import os
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(HERE))   # ESP32-S3/Thonny
DEMO = os.path.join(PROJECT, "demo4_TFT")          # 被预演的上板项目
HOSTSIM = os.path.join(HERE, "hostsim")
OUT = os.path.join(HERE, "preview")

sys.path.insert(0, DEMO)
sys.path.insert(0, HOSTSIM)

# ---- time 补丁：让 sleep 变空转，让 ticks 单调前进 ---------------------
_clock = [0]


def _tick(step=7):
    _clock[0] += step
    return _clock[0]


time.sleep_ms = lambda ms: None
time.sleep_us = lambda us: None
time.sleep = lambda s: None
time.ticks_ms = lambda: _tick()
time.ticks_us = lambda: _tick(1000)
time.ticks_diff = lambda a, b: a - b
time.ticks_add = lambda a, b: a + b
time.ticks_cpu = lambda: _tick()

import gc  # noqa: E402

gc.mem_free = lambda: 168_000
gc.mem_alloc = lambda: 32_000
gc.collect = lambda: None

import machine  # noqa: E402  (hostsim)
import machine_panel  # noqa: E402

# 真机上 os.uname() 返回 namedtuple：既能下标也能 .release，替身保持同样语义
_Uname = collections.namedtuple("uname_result",
                                "sysname nodename release version machine")
os.uname = lambda: _Uname("esp32", "sim", "1.29.0(sim)", "sim",
                          "ESP32S3 with ESP32-S3")

import tft_board  # noqa: E402

machine.set_dc_pin(tft_board.PIN_DC)


def save_bmp(path, panel):
    w, h = panel.w, panel.h
    row = (w * 3 + 3) & ~3
    size = 54 + row * h
    with open(path, "wb") as f:
        f.write(b"BM" + struct.pack("<IHHI", size, 0, 0, 54))
        f.write(struct.pack("<IiiHHIIiiII", 40, w, -h, 1, 24, 0, row * h,
                            2835, 2835, 0, 0))
        for y in range(h):
            line = bytearray()
            for x in range(w):
                r, g, b = panel.rgb_at(x, y)
                line += bytes((b, g, r))
            line += b"\x00" * (row - len(line))
            f.write(line)


def run(modname, bmp, **kw):
    machine_panel.PANEL.__init__()
    mod = importlib.import_module(modname)
    mod.main(**kw)
    p = machine_panel.PANEL
    save_bmp(os.path.join(OUT, bmp), p)
    print("  %-16s 命令 %3d 条, 越界像素 %d" % (modname, len(p.cmds), p.out_of_window))
    return p


def q565(c):
    """把期望颜色过一遍 RGB565 量化，再和屏幕值比"""
    r, g, b = c
    v = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)
    return (((v >> 11) & 0x1F) * 255 // 31, ((v >> 5) & 0x3F) * 255 // 63,
            (v & 0x1F) * 255 // 31)


def check(name, got, want, tol=4):
    want = q565(want)
    ok = all(abs(a - b) <= tol for a, b in zip(got, want))
    print("  [%s] %-34s got %-18s want %s" %
          ("PASS" if ok else "FAIL", name, str(got), str(want)))
    return ok


def main():
    os.makedirs(OUT, exist_ok=True)
    results = []

    print("t1 点亮测试（无缓冲，流式写屏）")
    p1 = run("t1_color_bars", "t1.bmp")
    results.append(check("渐变顶部=蓝(0,0,255)", p1.rgb_at(120, 0), (0, 0, 255)))
    results.append(check("渐变底部=红(255,0,0)", p1.rgb_at(120, 319), (255, 0, 0)))

    print("t2 图形与刷新率")
    p2 = run("t2_graphics", "t2.bmp")
    results.append(check("实心绿块(100,40)", p2.rgb_at(120, 60), (0, 255, 0)))
    results.append(check("描边矩形左边缘(16,60)", p2.rgb_at(16, 60), (255, 0, 0)))
    results.append(check("实心圆(180,170)=橙", p2.rgb_at(180, 170), (255, 128, 0)))
    results.append(check("三角形顶点(53,296)=黄", p2.rgb_at(53, 296), (255, 255, 0)))
    results.append(check("三角形未溢出左边界(5,303)=黑", p2.rgb_at(5, 303), (0, 0, 0)))

    print("t3 字库与版式")
    p3 = run("t3_text", "t3.bmp")
    results.append(check("反色区背景(230,130)=白", p3.rgb_at(230, 130), (255, 255, 255)))
    results.append(check("底边彩线(0,319)=青", p3.rgb_at(0, 319), (0, 255, 255)))
    results.append(check("底边彩线(1,319)=白", p3.rgb_at(1, 319), (255, 255, 255)))

    print("t4 粒子动画（取第 3 帧）")
    p4 = run("t4_particles", "t4.bmp", max_frames=3)
    results.append(check("HUD 底部左(2,26)=黑", p4.rgb_at(2, 26), (0, 0, 0)))

    print("t5 图块合成（取第 2 帧）")
    p5 = run("t5_sprite", "t5.bmp", max_frames=2)
    results.append(check("左上角(0,0)=黑", p5.rgb_at(0, 0), (0, 0, 0)))

    print("main 上电自检（交付入口，跑完应停在信息页）")
    p6 = run("main", "main.bmp")
    results.append(check("信息页底部色条(20,310)=红", p6.rgb_at(20, 310), (255, 0, 0)))
    results.append(check("信息页底部色条(220,310)=品红", p6.rgb_at(220, 310), (255, 0, 255)))
    results.append(check("信息页背景(120,200)=黑", p6.rgb_at(120, 200), (0, 0, 0)))

    bad = results.count(False)
    print("\n合计 %d 项，失败 %d 项" % (len(results), bad))
    print("图片输出到 %s" % OUT)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
