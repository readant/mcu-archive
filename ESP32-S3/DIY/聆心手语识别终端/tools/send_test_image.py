"""
向 ESP32-S3 发送 240x320 测试图，用于验证 P0 链路。

这张图专门设计成"能看出问题"的样子：
  - 四角不同颜色      -> 验证显示方向是否正确（旋转/镜像会立刻暴露）
  - 20px 网格 + 边框  -> 验证图像是否完整、有无裁切或错位
  - 中心十字 + 文字   -> 验证内存不足导致的解码中断（图会被截断）

用法：
    python send_test_image.py --ip 192.168.137.134
    python send_test_image.py --ip 192.168.137.134 --save out.jpg
    python send_test_image.py --ip 192.168.137.134 --repeat 30    # 压测吞吐
"""

import argparse
import io
import sys
import time

import requests
from PIL import Image, ImageDraw, ImageFont

W, H = 240, 320


def make_test_image():
    img = Image.new("RGB", (W, H), (18, 18, 26))
    d = ImageDraw.Draw(img)

    # 20px 网格
    for x in range(0, W, 20):
        d.line([(x, 0), (x, H)], fill=(46, 46, 66), width=1)
    for y in range(0, H, 20):
        d.line([(0, y), (W, y)], fill=(46, 46, 66), width=1)

    # 四角颜色标记 —— 方向判据
    m = 26
    d.rectangle([0, 0, m, m], fill=(255, 0, 0))            # 左上 红
    d.rectangle([W - m, 0, W, m], fill=(0, 255, 0))        # 右上 绿
    d.rectangle([0, H - m, m, H], fill=(0, 0, 255))        # 左下 蓝
    d.rectangle([W - m, H - m, W, H], fill=(255, 255, 0))  # 右下 黄

    # 中心十字
    cx, cy = W // 2, H // 2
    d.line([(cx, cy - 34), (cx, cy + 34)], fill=(255, 255, 255), width=2)
    d.line([(cx - 34, cy), (cx + 34, cy)], fill=(255, 255, 255), width=2)

    # 文字（中文用微软雅黑，缺失则退回默认字体）
    try:
        f_big = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 18)
        f_sm = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 13)
    except Exception:
        f_big = f_sm = ImageFont.load_default()

    d.text((cx, cy - 74), "ESP32-S3", fill=(255, 255, 255), font=f_big, anchor="mm")
    d.text((cx, cy + 62), "240 x 320", fill=(190, 190, 190), font=f_sm, anchor="mm")
    d.text((cx, cy + 84), "P0 链路测试", fill=(0, 200, 255), font=f_sm, anchor="mm")

    # 外边框
    d.rectangle([0, 0, W - 1, H - 1], outline=(255, 255, 255), width=2)
    return img


def main():
    ap = argparse.ArgumentParser(description="向 ESP32-S3 发送 240x320 测试图")
    ap.add_argument("--ip", default="192.168.137.134", help="ESP32-S3 的 IP")
    ap.add_argument("--quality", type=int, default=85, help="JPEG 质量（默认 85）")
    ap.add_argument("--save", default="", help="同时把测试图存到本地")
    ap.add_argument("--repeat", type=int, default=1, help="重复发送帧数（压测用）")
    a = ap.parse_args()

    t_gen = time.time()
    img = make_test_image()
    if a.save:
        img.save(a.save, quality=a.quality)

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=a.quality)
    data = buf.getvalue()
    print(
        f"测试图: {W}x{H}, JPEG {len(data)} 字节 (质量 {a.quality}), "
        f"生成耗时 {(time.time() - t_gen) * 1000:.0f} ms"
    )

    url = f"http://{a.ip}/frame"
    ok = 0
    last_status = None
    t0 = time.time()
    for i in range(a.repeat):
        try:
            r = requests.post(
                url, files={"upload": ("test.jpg", data, "image/jpeg")}, timeout=8
            )
            last_status = r.status_code
            if r.status_code == 200:
                ok += 1
        except Exception as e:
            print(f"第 {i + 1} 帧失败: {e}")
    dt = time.time() - t0

    if a.repeat == 1:
        print(f"HTTP {last_status}")
        print("完成，看屏幕")
    else:
        print(f"发送 {a.repeat} 帧，成功 {ok}，总耗时 {dt:.2f}s")
        if ok:
            print(f"PC 侧吞吐: {ok / dt:.1f} FPS  |  平均单帧 {dt / ok * 1000:.0f} ms")
        print("注：这是 PC 侧 HTTP 往返耗时，已包含 ESP32 解码+刷屏的时间")

    if ok == 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
