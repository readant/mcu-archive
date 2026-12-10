import math
import sys
import tkinter as tk

try:
    import serial
except ImportError:
    print("缺少 pyserial 库，请先在终端运行: pip install pyserial")
    sys.exit(1)

# ========== 配置 ==========
SERIAL_PORT = "COM14"     # 改成你的 ESP32 串口
BAUD_RATE   = 115200
ALERT_CM    = 10.0        # 靠近阈值 (cm)
MAX_RADAR_CM = 40.0       # 雷达屏幕最大量程 (cm)

# 尝试连接串口
try:
    ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=0.1)
except Exception as e:
    print(f"无法打开串口 {SERIAL_PORT}: {e}")
    sys.exit(1)

# ========== 全局状态 ==========
current_dist = MAX_RADAR_CM
current_temp = None
is_near = False
radar_angle = 0  # 扫描线角度

# ========== Tkinter 窗口 ==========
root = tk.Tk()
root.title("ESP32 超声波雷达")
root.geometry("800x600")
root.configure(bg="#000000") # 黑色背景

# 顶部状态栏
status_var = tk.StringVar(value="等待数据...")
status_label = tk.Label(root, textvariable=status_var, font=("Consolas", 18, "bold"),
                        bg="#000000", fg="#00ff00", pady=10)
status_label.pack(fill=tk.X)

# 雷达画布
canvas_size = 500
canvas = tk.Canvas(root, width=canvas_size, height=canvas_size, 
                   bg="#000000", highlightthickness=0)
canvas.pack(pady=10)

# 雷达中心点坐标
CX, CY = canvas_size / 2, canvas_size / 2
# 雷达半径 (像素)
MAX_R_PX = 220 

# 预先生成雷达背景 (同心圆 + 十字线)
def draw_radar_background():
    # 画同心圆
    for i in range(1, 5):
        r = MAX_R_PX * (i / 4)
        canvas.create_oval(CX - r, CY - r, CX + r, CY + r, outline="#004400", width=2)
        # 标注距离
        val = MAX_RADAR_CM * (i / 4)
        canvas.create_text(CX + 10, CY - r, text=f"{int(val)}cm", fill="#00ff00", anchor="w", font=("Consolas", 10))

    # 画十字线
    canvas.create_line(CX, CY - MAX_R_PX, CX, CY + MAX_R_PX, fill="#004400", width=2)
    canvas.create_line(CX - MAX_R_PX, CY, CX + MAX_R_PX, CY, fill="#004400", width=2)

draw_radar_background()

# 扫描线对象
scan_line = canvas.create_line(CX, CY, CX, CY - MAX_R_PX, fill="#00ff00", width=3)

# 目标点对象 (初始隐藏)
target_dot = canvas.create_oval(0, 0, 0, 0, fill="red", outline="white", width=2, state="hidden")

# ========== 动画与数据更新 ==========

def animate_radar():
    """雷达扫描线动画"""
    global radar_angle
    radar_angle = (radar_angle + 5) % 360
    
    # 计算扫描线终点
    rad = math.radians(radar_angle)
    x = CX + MAX_R_PX * math.cos(rad)
    y = CY + MAX_R_PX * math.sin(rad)
    
    canvas.coords(scan_line, CX, CY, x, y)
    
    # 每 30ms 转一次
    root.after(30, animate_radar)


def update_data():
    """读取串口并更新雷达目标点"""
    global current_dist, current_temp, is_near
    latest_data = None

    while ser.in_waiting > 0:
        try:
            line = ser.readline().decode("utf-8", errors="ignore").strip()
        except Exception:
            break
        parts = line.split(",")
        if len(parts) == 4:
            try:
                d = float(parts[0])
                t = None if parts[1] == "None" else float(parts[1])
                is_near_val = int(parts[3])
                latest_data = (d, t, is_near_val)
            except ValueError:
                pass

    if latest_data:
        current_dist, current_temp, is_near = latest_data
        
        # 更新顶部文字
        temp_str = f"{current_temp:.0f}°C" if current_temp else "--"
        if is_near:
            status_var.set(f"⚠ 警告：物体靠近！ 距离: {current_dist:.1f} cm | 温度: {temp_str}")
            status_label.config(fg="#ff3333")
        else:
            status_var.set(f"扫描中... 距离: {current_dist:.1f} cm | 温度: {temp_str}")
            status_label.config(fg="#00ff00")

        # 更新雷达目标点
        if current_dist <= MAX_RADAR_CM and current_dist > 0:
            # 计算目标点半径位置
            r_px = (current_dist / MAX_RADAR_CM) * MAX_R_PX
            # 固定在正上方 (相当于舵机 90 度方向)
            # 真实雷达是记录角度，这里因为我们没舵机，就固定在上方
            dot_x = CX 
            dot_y = CY - r_px
            
            # 绘制圆点 (大小 8 像素)
            dot_r = 8
            canvas.coords(target_dot, dot_x - dot_r, dot_y - dot_r, dot_x + dot_r, dot_y + dot_r)
            
            # 根据靠近状态改变颜色
            if is_near:
                canvas.itemconfig(target_dot, fill="#ff0000", outline="#ffffff") # 红色
            else:
                canvas.itemconfig(target_dot, fill="#00ffff", outline="#ffffff") # 青色
                
            canvas.itemconfig(target_dot, state="normal")
        else:
            # 超出量程或无回波，隐藏目标点
            canvas.itemconfig(target_dot, state="hidden")

    # 每 100ms 读取一次数据
    root.after(100, update_data)


def on_close():
    try:
        ser.close()
    except:
        pass
    root.destroy()

root.protocol("WM_DELETE_WINDOW", on_close)
# 启动动画和数据读取
root.after(100, animate_radar)
root.after(500, update_data)
root.mainloop()