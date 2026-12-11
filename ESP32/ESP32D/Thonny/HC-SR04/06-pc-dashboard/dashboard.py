"""06 PC 端仪表盘：读 05 的串口数据流，显示距离 / 温湿度 / 告警 + 距离曲线。

依赖：pip install pyserial
用法：先烧 05-serial-stream/main.py，再在本机运行本脚本。
"""

import sys
import tkinter as tk

try:
    import serial
except ImportError:
    print("缺少 pyserial，请先运行: pip install pyserial")
    sys.exit(1)

# ========== 配置 ==========
SERIAL_PORT = "COM15"   # 改成你的 ESP32 串口
BAUD_RATE = 115200
MAX_CM = 100.0          # 曲线纵轴上限
HISTORY = 200           # 曲线保留的点数

try:
    ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=0)
except Exception as e:
    print("无法打开串口 {}: {}".format(SERIAL_PORT, e))
    sys.exit(1)

buffer = b""
history = []  # 距离历史，None 表示无回波


def parse_line(line):
    """解析 D 开头的数据行，返回 (angle, dist, temp, hum, near)；非数据行返回 None。"""
    if not line.startswith("D,"):
        return None

    parts = line.split(",")
    if len(parts) != 7:
        return None

    try:
        angle = float(parts[2])
        dist = None if parts[3] == "None" else float(parts[3])
        temp = None if parts[4] == "None" else float(parts[4])
        hum = None if parts[5] == "None" else float(parts[5])
    except ValueError:
        return None

    return angle, dist, temp, hum, parts[6] == "1"


# ========== 界面 ==========
BG = "#101418"
FG_DIM = "#8a94a0"

root = tk.Tk()
root.title("HC-SR04 超声波仪表盘")
root.geometry("900x520")
root.configure(bg=BG)

status_var = tk.StringVar(value="等待数据...")
tk.Label(root, textvariable=status_var, font=("Consolas", 12),
         bg=BG, fg=FG_DIM, anchor="w", padx=12, pady=6).pack(fill=tk.X)

body = tk.Frame(root, bg=BG)
body.pack(fill=tk.BOTH, expand=True, padx=12, pady=8)

left = tk.Frame(body, bg=BG, width=240)
left.pack(side=tk.LEFT, fill=tk.Y)
left.pack_propagate(False)


def make_readout(parent, caption):
    tk.Label(parent, text=caption, font=("Consolas", 11),
             bg=BG, fg=FG_DIM, anchor="w").pack(fill=tk.X, pady=(10, 0))
    var = tk.StringVar(value="--")
    label = tk.Label(parent, textvariable=var, font=("Consolas", 20, "bold"),
                     bg=BG, fg="#00e5ff", anchor="w")
    label.pack(fill=tk.X)
    return var, label


dist_var, dist_label = make_readout(left, "距离 (cm)")
dist_label.config(font=("Consolas", 40, "bold"))
temp_var, _ = make_readout(left, "温度")
hum_var, _ = make_readout(left, "湿度")
near_var, near_label = make_readout(left, "状态")

chart = tk.Canvas(body, bg="#0b0e11", highlightthickness=0)
chart.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(12, 0))


def draw_chart():
    w = chart.winfo_width()
    h = chart.winfo_height()
    chart.delete("all")
    if w < 20 or h < 20:
        return

    pad_left, pad_right, pad_y = 36, 12, 16
    plot_w = w - pad_left - pad_right
    plot_h = h - 2 * pad_y

    for i in range(5):
        y = pad_y + plot_h * i / 4
        chart.create_line(pad_left, y, pad_left + plot_w, y, fill="#1f2a33")
        chart.create_text(4, y, text="{:.0f}".format(MAX_CM * (4 - i) / 4),
                          fill="#5c6873", anchor="w", font=("Consolas", 8))

    points = []
    for i, dist in enumerate(history):
        if dist is None:
            continue
        x = pad_left + plot_w * i / max(HISTORY - 1, 1)
        y = pad_y + plot_h * (1 - min(dist, MAX_CM) / MAX_CM)
        points.extend([x, y])

    if len(points) >= 4:
        chart.create_line(points, fill="#00e5ff", width=2)


def update_ui(data):
    angle, dist, temp, hum, near = data

    history.append(dist)
    if len(history) > HISTORY:
        history.pop(0)

    dist_var.set("--.-" if dist is None else "{:.1f}".format(dist))
    temp_var.set("--" if temp is None else "{:.1f} ℃".format(temp))
    hum_var.set("--" if hum is None else "{:.0f} %".format(hum))
    near_var.set("告警" if near else "正常")
    near_label.config(fg="#ff5252" if near else "#4caf50")
    dist_label.config(fg="#ff5252" if near else "#00e5ff")

    status_var.set("角度 {:.0f}°  |  已收 {} 帧".format(angle, len(history)))
    draw_chart()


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
