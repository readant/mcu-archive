"""08 雷达图：按数据里的角度画极坐标雷达。

没有舵机时，05 发出的角度固定 90°，目标点只会出现在正上方；
接上舵机跑 main_servo.py 之后，扫描线和目标点跟着真实角度走。

依赖：pip install pyserial
"""

import math
import sys
import time
import tkinter as tk

try:
    import serial
except ImportError:
    print("缺少 pyserial，请先运行: pip install pyserial")
    sys.exit(1)

# ========== 配置 ==========
SERIAL_PORT = "COM15"   # 改成你的 ESP32 串口
BAUD_RATE = 115200
MAX_CM = 40.0           # 雷达量程
TRAIL_SECONDS = 3.0     # 目标轨迹保留时长

try:
    ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=0)
except Exception as e:
    print("无法打开串口 {}: {}".format(SERIAL_PORT, e))
    sys.exit(1)

buffer = b""
trail = []    # (收到时刻, 角度, 距离)
current = None


def parse_line(line):
    """解析 D 开头的数据行，返回 (angle, dist, temp, near)；非数据行返回 None。"""
    if not line.startswith("D,"):
        return None

    parts = line.split(",")
    if len(parts) != 7:
        return None

    try:
        angle = float(parts[2])
        dist = None if parts[3] == "None" else float(parts[3])
        temp = None if parts[4] == "None" else float(parts[4])
    except ValueError:
        return None

    return angle, dist, temp, parts[6] == "1"


# ========== 界面 ==========
BG = "#0b0e11"
GRID = "#1f3d2b"
GRID_TEXT = "#3f6b52"

root = tk.Tk()
root.title("HC-SR04 超声波雷达")
root.geometry("760x520")
root.configure(bg=BG)

status_var = tk.StringVar(value="等待数据...")
tk.Label(root, textvariable=status_var, font=("Consolas", 13),
         bg=BG, fg="#8a94a0", anchor="w", padx=12, pady=6).pack(fill=tk.X)

canvas = tk.Canvas(root, bg=BG, highlightthickness=0)
canvas.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0, 12))


def polar(cx, cy, radius, angle_deg):
    """极坐标 → 画布坐标。角度 0° 朝右、90° 朝上、180° 朝左（舵机行程）。"""
    rad = math.radians(angle_deg)
    return cx + radius * math.cos(rad), cy - radius * math.sin(rad)


def draw():
    w = canvas.winfo_width()
    h = canvas.winfo_height()
    canvas.delete("all")
    if w < 60 or h < 60:
        return

    cx = w / 2
    cy = h - 36
    radius = min(cx - 40, cy - 30)
    if radius < 20:
        return

    for i in range(1, 5):
        r = radius * i / 4
        canvas.create_arc(cx - r, cy - r, cx + r, cy + r,
                          start=0, extent=180, style=tk.ARC, outline=GRID)
        canvas.create_text(cx + 6, cy - r, text="{:.0f}cm".format(MAX_CM * i / 4),
                           fill=GRID_TEXT, anchor="w", font=("Consolas", 8))

    for deg in range(0, 181, 30):
        x, y = polar(cx, cy, radius, deg)
        canvas.create_line(cx, cy, x, y, fill=GRID)
        tx, ty = polar(cx, cy, radius + 18, deg)
        canvas.create_text(tx, ty, text="{}°".format(deg),
                           fill=GRID_TEXT, font=("Consolas", 8))

    now = time.time()
    for received, angle, dist in trail:
        age = now - received
        if age > TRAIL_SECONDS or dist is None or dist > MAX_CM:
            continue
        x, y = polar(cx, cy, radius * dist / MAX_CM, angle)
        green = int(60 + 195 * (1 - age / TRAIL_SECONDS))
        canvas.create_oval(x - 3, y - 3, x + 3, y + 3,
                           fill="#00{:02x}00".format(green), outline="")

    if current:
        angle, dist, temp, near = current
        x, y = polar(cx, cy, radius, angle)
        canvas.create_line(cx, cy, x, y, fill="#00ff66", width=2)

        if dist is not None and dist <= MAX_CM:
            bx, by = polar(cx, cy, radius * dist / MAX_CM, angle)
            canvas.create_oval(bx - 6, by - 6, bx + 6, by + 6,
                               fill="#ff5252" if near else "#00e5ff",
                               outline="#ffffff")


def update_ui(data):
    global current
    angle, dist, temp, near = data
    current = data

    now = time.time()
    trail.append((now, angle, dist))
    while trail and now - trail[0][0] > TRAIL_SECONDS:
        trail.pop(0)

    dist_text = "无回波" if dist is None else "{:.1f} cm".format(dist)
    temp_text = "--" if temp is None else "{:.0f}℃".format(temp)
    status_var.set("角度 {:>3.0f}°  |  距离 {}  |  温度 {}  |  {}".format(
        angle, dist_text, temp_text, "⚠ 靠近" if near else "正常"))
    draw()


def poll():
    global buffer
    chunk = ser.read(ser.in_waiting)
    if chunk:
        buffer += chunk
        latest = None
        while b"\n" in buffer:
            raw, buffer = buffer.split(b"\n", 1)
            data = parse_line(raw.decode("utf-8", errors="ignore").strip())
            if data:
                latest = data
        if latest:
            update_ui(latest)

    root.after(50, poll)


def on_close():
    try:
        ser.close()
    except Exception:
        pass
    root.destroy()


root.protocol("WM_DELETE_WINDOW", on_close)
root.after(100, poll)
root.mainloop()
