"""
t4_particles.py — 粒子动画（对应 Arduino 版 03-tft/TFT1）

和 Arduino 版一样是"每帧重画整幅画面"的精灵式双缓冲：
    1. 彩虹渐变铺底（随帧号缓慢流动）
    2. 60 个粒子按速度移动、碰边反弹
    3. 顶部 HUD 写标题和实时 FPS
    4. show() 整帧推送，不会有撕裂

区别只在实现层：Arduino 那边 sprite.pushSprite() 是 DMA 直连，
这边是 framebuf 内存 -> spi.write() 整帧。所以帧率会明显低一截，
脚本每秒往串口打一次 FPS，那个才是这台机器的真实数字。

Ctrl-C 停止。
"""

import random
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
from st7789 import BLACK, CYAN, WHITE, rgb

W = 240
H = 320
N = 60
HUD_H = 28


def main(max_frames=None):
    tft = tft_board.init(buffer=True)
    fb = tft.fb

    # 粒子状态。用列表而不是 array：60 个元素的量级，索引开销可以忽略
    px = [random.randint(20, 215) for _ in range(N)]
    py = [random.randint(HUD_H + 10, H - 10) for _ in range(N)]
    vx = [random.randint(-3, 3) for _ in range(N)]
    vy = [random.randint(-3, 3) for _ in range(N)]
    pc = [rgb(random.randint(0, 255), random.randint(50, 200),
              random.randint(100, 255)) for _ in range(N)]

    frame = 0
    frames = 0
    t_start = time.ticks_ms()
    t_last = t_start
    fps = 0.0
    print("开始动画，Ctrl-C 停止")

    try:
        while True:
            # 1. 彩虹渐变底：每 2 行一条，160 次 C 层 fill_rect
            phase = frame & 0xFF
            for y in range(0, H, 2):
                v = (y + phase) & 0xFF
                fb.fill_rect(0, y, W, 2, rgb(v, 128, 255 - v))

            # 2. 粒子：先移后画（底图每帧重画，不需要擦旧位置）
            for i in range(N):
                x = px[i] + vx[i]
                y = py[i] + vy[i]
                if x < 4 or x > W - 5:
                    vx[i] = -vx[i]
                    x = px[i] + vx[i]
                if y < HUD_H + 2 or y > H - 5:
                    vy[i] = -vy[i]
                    y = py[i] + vy[i]
                px[i] = x
                py[i] = y
                gfx.fill_circle(fb, x, y, 3, pc[i])

            # 3. 顶部 HUD
            fb.fill_rect(0, 0, W, HUD_H, BLACK)
            fb.text("PARTICLE", 8, 10, WHITE)
            fb.text("%4.1fFPS" % fps, 160, 10, CYAN)

            # 4. 整帧推送
            tft.show()

            # 5. 统计
            frame += 1
            frames += 1
            now = time.ticks_ms()
            elapsed = time.ticks_diff(now, t_last)
            if elapsed >= 1000:
                fps = frames * 1000.0 / elapsed
                print("FPS %.1f  particles %d  frame %d" % (fps, N, frame))
                frames = 0
                t_last = now

            if max_frames is not None and frame >= max_frames:
                break
    except KeyboardInterrupt:
        print("已停止，共 %d 帧，平均 %.1f fps"
              % (frame, frame * 1000.0 / max(1, time.ticks_diff(time.ticks_ms(), t_start))))


if __name__ == "__main__":
    main()
