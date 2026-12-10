import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog
import ctypes
import ctypes.wintypes
from datetime import datetime
import math
from ctypes import wintypes
WORD = wintypes.WORD
DWORD = wintypes.DWORD
# ===================== Windows串口底层API =====================
kernel32 = ctypes.windll.kernel32
GENERIC_READ = 0x80000000
OPEN_EXISTING = 3

class DCB(ctypes.Structure):
    _fields_ = [
        ("DCBlength", DWORD),
        ("BaudRate", DWORD),
        ("fBitFields", DWORD),
        ("wReserved", WORD),
        ("XonLim", WORD),
        ("XoffLim", WORD),
        ("ByteSize", ctypes.c_char),
        ("Parity", ctypes.c_char),
        ("StopBits", ctypes.c_char),
        ("XonChar", ctypes.c_char),
        ("XoffChar", ctypes.c_char),
        ("ErrorChar", ctypes.c_char),
        ("EofChar", ctypes.c_char),
        ("EvtChar", ctypes.c_char),
        ("wReserved1", WORD),
    ]

class COMMTIMEOUTS(ctypes.Structure):
    _fields_ = [
        ("ReadIntervalTimeout", ctypes.wintypes.DWORD),
        ("ReadTotalTimeoutMultiplier", ctypes.wintypes.DWORD),
        ("ReadTotalTimeoutConstant", ctypes.wintypes.DWORD),
        ("WriteTotalTimeoutMultiplier", ctypes.wintypes.DWORD),
        ("WriteTotalTimeoutConstant", ctypes.wintypes.DWORD),
    ]

def scan_all_com():
    ports = []
    for num in range(1, 256):
        port = f"COM{num}"
        h = kernel32.CreateFileA(
            f"\\\\.\\{port}".encode(),
            GENERIC_READ, 0, None, OPEN_EXISTING, 0, None
        )
        if h != ctypes.wintypes.HANDLE(-1).value:
            kernel32.CloseHandle(h)
            ports.append(port)
    return ports

def open_serial(port_name, baud=115200):
    hcom = kernel32.CreateFileA(
        f"\\\\.\\{port_name}".encode(),
        GENERIC_READ, 0, None, OPEN_EXISTING, 0, None
    )
    if hcom == ctypes.wintypes.HANDLE(-1).value:
        return None
    dcb = DCB()
    dcb.DCBlength = ctypes.sizeof(DCB)
    kernel32.GetCommState(hcom, ctypes.byref(dcb))
    dcb.BaudRate = baud
    dcb.ByteSize = 8
    dcb.Parity = 0
    dcb.StopBits = 0
    kernel32.SetCommState(hcom, ctypes.byref(dcb))
    tout = COMMTIMEOUTS()
    tout.ReadIntervalTimeout = 10
    tout.ReadTotalTimeoutConstant = 10
    kernel32.SetCommTimeouts(hcom, ctypes.byref(tout))
    return hcom

def read_data(hcom, buf_len=256):
    buf = ctypes.create_string_buffer(buf_len)
    read_cnt = ctypes.wintypes.DWORD()
    try:
        ok = kernel32.ReadFile(hcom, buf, buf_len - 1, ctypes.byref(read_cnt), None)
        if ok and read_cnt.value > 0:
            return buf.raw[:read_cnt.value].decode("utf-8", errors="ignore")
    except Exception:
        pass
    return ""

# ===================== 气象计算公式：露点温度计算 =====================
def calc_dew_point(T, RH):
    # Tetens公式
    if RH <= 0 or RH >=100:
        return None
    a = 17.27
    b = 237.3
    gamma = math.log(RH / 100) + (a * T) / (b + T)
    Td = (b * gamma) / (a - gamma)
    return round(Td, 2)

# ===================== 全局常量 =====================
TEMP_MIN, TEMP_MAX = 0, 50
HUM_MIN, HUM_MAX = 0, 90
HISTORY_MAX = 60
HIST_BIN_COUNT = 10

# ===================== 主程序 =====================
class MonitorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("ESP32 DHT11 温湿度监测系统")
        self.root.geometry("1100x820")
        self.root.minsize(1000,720)
        # 亮色专业配色，和你截图保持一致
        self.bg = "#f5f7fa"
        self.card = "#ffffff"
        self.border = "#c9cdd4"
        self.blue = "#2f7df6"
        self.red = "#e04545"
        self.green = "#22a06b"
        self.orange = "#e67e22"
        self.text = "#1f2937"
        self.text_gray = "#6b7280"
        root.configure(bg=self.bg)

        self.hcom = None
        self.port = ""
        self.baud = 115200

        self.temp = 25.0
        self.hum = 50.0
        self.temp_min = None
        self.temp_max = None
        self.hum_min = None
        self.hum_max = None
        self.temp_history = []
        self.hum_history = []
        self.temp_hist = [0]*HIST_BIN_COUNT

        self.recv_count = 0
        self.error_count = 0
        self.last_recv_time = None
        self.last_temp = None
        self.last_hum = None

        self.temp_alarm_enable = tk.BooleanVar(value=False)
        self.temp_high = tk.StringVar(value="30")
        self.temp_low = tk.StringVar(value="10")
        self.hum_alarm_enable = tk.BooleanVar(value=False)
        self.hum_high = tk.StringVar(value="70")
        self.hum_low = tk.StringVar(value="30")

        self.build_ui()
        self.refresh_port()
        self.update_loop()

    def build_ui(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("TFrame", background=self.bg)
        style.configure("Card.TFrame", background=self.card, relief="solid", borderwidth=1)
        style.configure("TLabel", background=self.bg, foreground=self.text)
        style.configure("Card.TLabel", background=self.card, foreground=self.text)
        style.configure("Title.TLabel", background=self.card, foreground=self.text, font=("Microsoft YaHei", 11, "bold"))
        style.configure("Value.TLabel", background=self.card, foreground=self.blue, font=("Consolas", 22, "bold"))
        style.configure("Sub.TLabel", background=self.card, foreground=self.text_gray, font=("Microsoft YaHei", 9))
        style.configure("TButton", font=("Microsoft YaHei", 9))
        style.configure("TCombobox", fieldbackground="white")
        style.configure("TEntry", fieldbackground="white")

        # ========== 顶部标题栏 ==========
        title_frame = ttk.Frame(self.root, padding=(12,6))
        title_frame.pack(fill="x")
        ttk.Label(title_frame, text="ESP32 DHT11 温湿度监测系统",
                  font=("Microsoft YaHei",14,"bold"), foreground=self.blue).pack(side="left")
        self.label_conn_status = ttk.Label(title_frame, text="未连接", foreground=self.red, font=("Microsoft YaHei",10,"bold"))
        self.label_conn_status.pack(side="right")

        # ========== 串口控制栏 ==========
        ctrl_frame = ttk.Frame(self.root, padding=(12,2))
        ctrl_frame.pack(fill="x")
        card_ctrl = ttk.Frame(ctrl_frame, style="Card.TFrame", padding=10)
        card_ctrl.pack(fill="x")
        ttk.Label(card_ctrl, text="串口：", style="Card.TLabel").grid(row=0, column=0, padx=4)
        self.combo_com = ttk.Combobox(card_ctrl, width=10)
        self.combo_com.grid(row=0, column=1, padx=4)
        ttk.Label(card_ctrl, text="波特率：", style="Card.TLabel").grid(row=0, column=2, padx=4)
        self.combo_baud = ttk.Combobox(card_ctrl, values=["9600","19200","38400","57600","115200"], width=8)
        self.combo_baud.set("115200")
        self.combo_baud.grid(row=0, column=3, padx=4)
        ttk.Button(card_ctrl, text="扫描端口", command=self.refresh_port).grid(row=0, column=4, padx=4)
        self.btn_conn = ttk.Button(card_ctrl, text="连接", command=self.toggle_conn)
        self.btn_conn.grid(row=0, column=5, padx=4)
        ttk.Button(card_ctrl, text="清空日志", command=self.clear_log).grid(row=0, column=6, padx=4)
        ttk.Button(card_ctrl, text="导出数据", command=self.export_data).grid(row=0, column=7, padx=4)
        self.label_port_info = ttk.Label(card_ctrl, text="空闲", style="Card.TLabel", foreground=self.text_gray)
        self.label_port_info.grid(row=0, column=8, padx=10)

        # ========== 第一行：实时卡片 + 半圆仪表盘 ==========
        row1 = ttk.Frame(self.root, padding=(12,6))
        row1.pack(fill="x")
        # 温度卡片
        temp_card = ttk.Frame(row1, style="Card.TFrame", padding=12)
        temp_card.grid(row=0, column=0, sticky="nsew", padx=4)
        ttk.Label(temp_card, text="温度", style="Title.TLabel").pack(anchor="w")
        self.label_temp_value = ttk.Label(temp_card, text="25.0 ℃", style="Value.TLabel")
        self.label_temp_value.pack(anchor="w")
        self.label_temp_minmax = ttk.Label(temp_card, text="最高：--   最低：--", style="Sub.TLabel")
        self.label_temp_minmax.pack(anchor="w")
        # 湿度卡片
        hum_card = ttk.Frame(row1, style="Card.TFrame", padding=12)
        hum_card.grid(row=0, column=1, sticky="nsew", padx=4)
        ttk.Label(hum_card, text="湿度", style="Title.TLabel").pack(anchor="w")
        self.label_hum_value = ttk.Label(hum_card, text="50.0 %", style="Value.TLabel")
        self.label_hum_value.pack(anchor="w")
        self.label_hum_minmax = ttk.Label(hum_card, text="最高：--   最低：--", style="Sub.TLabel")
        self.label_hum_minmax.pack(anchor="w")
        # 仪表盘容器
        gauge_card = ttk.Frame(row1, style="Card.TFrame", padding=10)
        gauge_card.grid(row=0, column=2, sticky="nsew", padx=4)
        ttk.Label(gauge_card, text="实时量表", style="Title.TLabel").pack(anchor="w")
        self.gauge_canvas = tk.Canvas(gauge_card, height=140, bg="white", highlightthickness=0)
        self.gauge_canvas.pack(fill="x")
        row1.columnconfigure(0, weight=1)
        row1.columnconfigure(1, weight=1)
        row1.columnconfigure(2, weight=2)

        # ========== 第二行：时序折线图 | 阈值柱状对比图 ==========
        row2 = ttk.Frame(self.root, padding=(12,6))
        row2.pack(fill="both", expand=True)
        # 时序趋势
        chart1_card = ttk.Frame(row2, style="Card.TFrame", padding=10)
        chart1_card.grid(row=0, column=0, sticky="nsew", padx=4)
        ttk.Label(chart1_card, text="温湿度时序趋势", style="Title.TLabel").pack(anchor="w")
        self.chart_time_canvas = tk.Canvas(chart1_card, height=160, bg="white", highlightthickness=0)
        self.chart_time_canvas.pack(fill="both", expand=True)
        # 阈值柱状对比
        chart2_card = ttk.Frame(row2, style="Card.TFrame", padding=10)
        chart2_card.grid(row=0, column=1, sticky="nsew", padx=4)
        ttk.Label(chart2_card, text="阈值对比柱状图", style="Title.TLabel").pack(anchor="w")
        self.chart_bar_canvas = tk.Canvas(chart2_card, height=160, bg="white", highlightthickness=0)
        self.chart_bar_canvas.pack(fill="both", expand=True)
        row2.columnconfigure(0, weight=1)
        row2.columnconfigure(1, weight=1)

        # ========== 第三行：温度直方图 | 衍生统计面板 ==========
        row3 = ttk.Frame(self.root, padding=(12,6))
        row3.pack(fill="x")
        hist_card = ttk.Frame(row3, style="Card.TFrame", padding=10)
        hist_card.grid(row=0, column=0, sticky="nsew", padx=4)
        ttk.Label(hist_card, text="温度分布直方图", style="Title.TLabel").pack(anchor="w")
        self.chart_hist_canvas = tk.Canvas(hist_card, height=140, bg="white", highlightthickness=0)
        self.chart_hist_canvas.pack(fill="both", expand=True)
        stat_card = ttk.Frame(row3, style="Card.TFrame", padding=10)
        stat_card.grid(row=0, column=1, sticky="nsew", padx=4)
        ttk.Label(stat_card, text="衍生指标统计", style="Title.TLabel").pack(anchor="w")
        self.label_dew = ttk.Label(stat_card, text="露点温度：-- ℃", style="Sub.TLabel")
        self.label_dew.pack(anchor="w")
        self.label_delta_t = ttk.Label(stat_card, text="温度变化速率：-- ℃/次", style="Sub.TLabel")
        self.label_delta_t.pack(anchor="w")
        self.label_delta_h = ttk.Label(stat_card, text="湿度变化速率：-- %/次", style="Sub.TLabel")
        self.label_delta_h.pack(anchor="w")
        self.label_recv = ttk.Label(stat_card, text="接收帧数：0 | 错误帧数：0", style="Sub.TLabel")
        self.label_recv.pack(anchor="w")
        self.label_last_t = ttk.Label(stat_card, text="最后接收：--", style="Sub.TLabel")
        self.label_last_t.pack(anchor="w")
        row3.columnconfigure(0, weight=1)
        row3.columnconfigure(1, weight=1)

        # ========== 告警栏 ==========
        alarm_frame = ttk.Frame(self.root, padding=(12,6))
        alarm_frame.pack(fill="x")
        alarm_card = ttk.Frame(alarm_frame, style="Card.TFrame", padding=10)
        alarm_card.pack(fill="x")
        ttk.Label(alarm_card, text="温度告警：", style="Card.TLabel").grid(row=0, column=0)
        ttk.Checkbutton(alarm_card, variable=self.temp_alarm_enable).grid(row=0, column=1)
        ttk.Label(alarm_card, text="上限：", style="Card.TLabel").grid(row=0, column=2)
        ttk.Entry(alarm_card, textvariable=self.temp_high, width=6).grid(row=0, column=3)
        ttk.Label(alarm_card, text="下限：", style="Card.TLabel").grid(row=0, column=4)
        ttk.Entry(alarm_card, textvariable=self.temp_low, width=6).grid(row=0, column=5)
        ttk.Label(alarm_card, text="湿度告警：", style="Card.TLabel").grid(row=0, column=6, padx=(20,0))
        ttk.Checkbutton(alarm_card, variable=self.hum_alarm_enable).grid(row=0, column=7)
        ttk.Label(alarm_card, text="上限：", style="Card.TLabel").grid(row=0, column=8)
        ttk.Entry(alarm_card, textvariable=self.hum_high, width=6).grid(row=0, column=9)
        ttk.Label(alarm_card, text="下限：", style="Card.TLabel").grid(row=0, column=10)
        ttk.Entry(alarm_card, textvariable=self.hum_low, width=6).grid(row=0, column=11)
        self.label_alarm_msg = ttk.Label(alarm_card, text="告警未启用", style="Card.TLabel", foreground=self.text_gray)
        self.label_alarm_msg.grid(row=0, column=12, padx=10)

        # ========== 日志栏 ==========
        log_frame = ttk.Frame(self.root, padding=(12,6))
        log_frame.pack(fill="x")
        log_card = ttk.Frame(log_frame, style="Card.TFrame", padding=10)
        log_card.pack(fill="x")
        ttk.Label(log_card, text="串口调试日志", style="Title.TLabel").pack(anchor="w")
        self.log_text = scrolledtext.ScrolledText(log_card, height=6, font=("Consolas",9), bg="white", relief="solid", borderwidth=1)
        self.log_text.pack(fill="x")

    def log(self, msg, level="INFO"):
        ts = datetime.now().strftime("%H:%M:%S")
        tag = {"INFO":"[信息]","OK":"[成功]","WARN":"[警告]","ERR":"[错误]"}.get(level,"[信息]")
        self.log_text.insert("end", f"{ts} {tag} {msg}\n")
        self.log_text.see("end")
    def clear_log(self):
        self.log_text.delete("1.0", "end")
    def refresh_port(self):
        lst = scan_all_com()
        self.combo_com["values"] = lst
        if lst: self.combo_com.set(lst[0])
        self.log(f"扫描到端口：{lst}")
    def toggle_conn(self):
        if self.hcom is not None:
            kernel32.CloseHandle(self.hcom)
            self.hcom = None
            self.label_conn_status.config(text="未连接", foreground=self.red)
            self.btn_conn.config(text="连接")
            self.label_port_info.config(text="空闲")
            self.log("串口已断开")
            return
        port = self.combo_com.get().strip()
        baud = int(self.combo_baud.get().strip())
        self.port, self.baud = port, baud
        h = open_serial(port, baud)
        if h:
            self.hcom = h
            self.label_conn_status.config(text="已连接", foreground=self.green)
            self.btn_conn.config(text="断开")
            self.label_port_info.config(text=f"{port} @ {baud}")
            self.log(f"打开串口成功：{port}，波特率 {baud}")
        else:
            self.label_conn_status.config(text="连接失败", foreground=self.red)
            self.log("打开串口失败，请检查端口是否被占用", "ERR")

    def parse_line(self, line):
        line = line.strip()
        if not line: return
        if line.startswith("ERROR:"):
            self.error_count += 1
            self.log(f"传感器错误：{line}", "ERR")
            return
        if line.startswith("T:") and "H:" in line:
            try:
                t_str, h_str = line.split()
                t = float(t_str[2:])
                h = float(h_str[2:])
                self.update_data(t, h)
            except Exception as e:
                self.error_count +=1
                self.log(f"解析失败：{line}，{e}", "ERR")

    def update_data(self, t, h):
        self.last_temp, self.last_hum = self.temp, self.hum
        self.temp = max(TEMP_MIN, min(t, TEMP_MAX))
        self.hum = max(HUM_MIN, min(h, HUM_MAX))
        self.recv_count += 1
        self.last_recv_time = datetime.now().strftime("%H:%M:%S")

        if self.temp_min is None or t < self.temp_min: self.temp_min = t
        if self.temp_max is None or t > self.temp_max: self.temp_max = t
        if self.hum_min is None or h < self.hum_min: self.hum_min = h
        if self.hum_max is None or h > self.hum_max: self.hum_max = h

        self.temp_history.append(self.temp)
        self.hum_history.append(self.hum)
        if len(self.temp_history) > HISTORY_MAX:
            self.temp_history.pop(0)
            self.hum_history.pop(0)
        # 直方图分箱
        bin_idx = int((self.temp - TEMP_MIN) / (TEMP_MAX - TEMP_MIN) * HIST_BIN_COUNT)
        bin_idx = max(0, min(HIST_BIN_COUNT-1, bin_idx))
        self.temp_hist[bin_idx] += 1

        self.check_alarm()
        self.log(f"接收：T={self.temp:.1f} H={self.hum:.1f}", "OK")

    def check_alarm(self):
        alarm_text = []
        if self.temp_alarm_enable.get():
            try:
                high = float(self.temp_high.get())
                low = float(self.temp_low.get())
                if self.temp >= high: alarm_text.append(f"温度过高({self.temp:.1f}℃)")
                elif self.temp <= low: alarm_text.append(f"温度过低({self.temp:.1f}℃)")
            except: alarm_text.append("温度阈值格式错误")
        if self.hum_alarm_enable.get():
            try:
                high = float(self.hum_high.get())
                low = float(self.hum_low.get())
                if self.hum >= high: alarm_text.append(f"湿度过高({self.hum:.1f}%)")
                elif self.hum <= low: alarm_text.append(f"湿度过低({self.hum:.1f}%)")
            except: alarm_text.append("湿度阈值格式错误")
        if alarm_text:
            self.label_alarm_msg.config(text="；".join(alarm_text), foreground=self.red)
        else:
            self.label_alarm_msg.config(text="运行正常" if (self.temp_alarm_enable.get() or self.hum_alarm_enable.get()) else "告警未启用", foreground=self.green)

    def redraw_all(self):
        self.label_temp_value.config(text=f"{self.temp:.1f} ℃")
        self.label_hum_value.config(text=f"{self.hum:.1f} %")
        if self.temp_min is not None:
            self.label_temp_minmax.config(text=f"最高：{self.temp_max:.1f}℃   最低：{self.temp_min:.1f}℃")
        if self.hum_min is not None:
            self.label_hum_minmax.config(text=f"最高：{self.hum_max:.1f}%   最低：{self.hum_min:.1f}%")
        # 衍生指标
        td = calc_dew_point(self.temp, self.hum)
        self.label_dew.config(text=f"露点温度：{td if td else '--'} ℃")
        dT = self.temp - self.last_temp if self.last_temp is not None else 0
        dH = self.hum - self.last_hum if self.last_hum is not None else 0
        self.label_delta_t.config(text=f"温度变化速率：{dT:.2f} ℃/次")
        self.label_delta_h.config(text=f"湿度变化速率：{dH:.2f} %/次")
        self.label_recv.config(text=f"接收帧数：{self.recv_count} | 错误帧数：{self.error_count}")
        self.label_last_t.config(text=f"最后接收：{self.last_recv_time or '--'}")

        self.draw_gauge()
        self.draw_time_chart()
        self.draw_bar_chart()
        self.draw_hist_chart()

    def draw_gauge(self):
        c = self.gauge_canvas
        c.delete("all")
        w = c.winfo_width()
        h = c.winfo_height()
        if w < 20 or h <20: return
        cx1, cy1 = w*0.25, h*0.6
        r1 = 45
        cx2, cy2 = w*0.75, h*0.6
        r2 = 45
        # 温度半圆表盘
        ratio_t = (self.temp - TEMP_MIN) / (TEMP_MAX - TEMP_MIN)
        self.draw_semi_gauge(c, cx1, cy1, r1, ratio_t, self.blue, "T")
        # 湿度半圆表盘
        ratio_h = (self.hum - HUM_MIN) / (HUM_MAX - HUM_MIN)
        self.draw_semi_gauge(c, cx2, cy2, r2, ratio_h, self.red, "H")
    def draw_semi_gauge(self, c, cx, cy, r, ratio, color, tag):
        c.create_arc(cx-r, cy-r, cx+r, cy+r, start=180, extent=180, fill="#e8edf4", outline="#bcc2ce")
        end_angle = 180 + ratio*180
        c.create_arc(cx-r, cy-r, cx+r, cy+r, start=180, extent=end_angle-180, fill=color, outline="")
        val = self.temp if tag=="T" else self.hum
        unit = "℃" if tag=="T" else "%"
        c.create_text(cx, cy+15, text=f"{val:.1f}{unit}", font=("Consolas",11,"bold"), fill=color)

    def draw_time_chart(self):
        c = self.chart_time_canvas
        c.delete("all")
        w = c.winfo_width()
        h = c.winfo_height()
        if w<20 or h<20: return
        pl, pr, pt, pb = 40, 10, 10, 30
        pw = w - pl - pr
        ph = h - pt - pb
        c.create_line(pl, pt, pl, h-pb, fill="#9ca3af")
        c.create_line(pl, h-pb, w-pr, h-pb, fill="#9ca3af")
        if len(self.temp_history)>1:
            self.draw_line(c, self.temp_history, TEMP_MIN, TEMP_MAX, pl, pt, pw, ph, self.blue)
        if len(self.hum_history)>1:
            self.draw_line(c, self.hum_history, HUM_MIN, HUM_MAX, pl, pt, pw, ph, self.red)
        c.create_rectangle(pl+8, pt+4, pl+18, pt+14, fill=self.blue)
        c.create_text(pl+22, pt+9, text="温度", fill=self.text, anchor="w")
        c.create_rectangle(pl+78, pt+4, pl+88, pt+14, fill=self.red)
        c.create_text(pl+92, pt+9, text="湿度", fill=self.text, anchor="w")
    def draw_line(self, c, data, vmin, vmax, pl, pt, pw, ph, color):
        step = pw/(len(data)-1)
        pts = []
        for i, v in enumerate(data):
            x = pl + i*step
            y = pt + ph - (v - vmin)/(vmax - vmin)*ph
            pts.extend([x,y])
        c.create_line(*pts, fill=color, width=2, smooth=True)

    def draw_bar_chart(self):
        c = self.chart_bar_canvas
        c.delete("all")
        w = c.winfo_width()
        h = c.winfo_height()
        if w<20 or h<20: return
        pl, pr, pt, pb = 40, 10, 10, 30
        bw = 25
        gap = 15
        try:
            t_high = float(self.temp_high.get())
            t_low = float(self.temp_low.get())
            h_high = float(self.hum_high.get())
            h_low = float(self.hum_low.get())
        except:
            return
        # 温度柱
        x0 = pl + gap
        ratio_t = (self.temp - TEMP_MIN)/(TEMP_MAX - TEMP_MIN)
        h_t = ratio_t * (h - pt - pb)
        c.create_rectangle(x0, h-pb-h_t, x0+bw, h-pb, fill=self.blue)
        c.create_text(x0+bw/2, h-pb+12, text="温度", anchor="n")
        c.create_line(x0, h-pb - (t_low-TEMP_MIN)/(TEMP_MAX-TEMP_MIN)*(h-pt-pb), x0+bw, h-pb - (t_low-TEMP_MIN)/(TEMP_MAX-TEMP_MIN)*(h-pt-pb), fill="#22a06b", dash=(4,2))
        c.create_line(x0, h-pb - (t_high-TEMP_MIN)/(TEMP_MAX-TEMP_MIN)*(h-pt-pb), x0+bw, h-pb - (t_high-TEMP_MIN)/(TEMP_MAX-TEMP_MIN)*(h-pt-pb), fill="#e04545", dash=(4,2))
        # 湿度柱
        x1 = x0 + bw + gap*2
        ratio_h = (self.hum - HUM_MIN)/(HUM_MAX - HUM_MIN)
        h_h = ratio_h * (h - pt - pb)
        c.create_rectangle(x1, h-pb-h_h, x1+bw, h-pb, fill=self.red)
        c.create_text(x1+bw/2, h-pb+12, text="湿度", anchor="n")
        c.create_line(x1, h-pb - (h_low-HUM_MIN)/(HUM_MAX-HUM_MIN)*(h-pt-pb), x1+bw, h-pb - (h_low-HUM_MIN)/(HUM_MAX-HUM_MIN)*(h-pt-pb), fill="#22a06b", dash=(4,2))
        c.create_line(x1, h-pb - (h_high-HUM_MIN)/(HUM_MAX-HUM_MIN)*(h-pt-pb), x1+bw, h-pb - (h_high-HUM_MIN)/(HUM_MAX-HUM_MIN)*(h-pt-pb), fill="#e04545", dash=(4,2))

    def draw_hist_chart(self):
        c = self.chart_hist_canvas
        c.delete("all")
        w = c.winfo_width()
        h = c.winfo_height()
        if w<20 or h<20: return
        pl, pr, pt, pb = 30, 10, 10, 30
        bin_w = (w - pl - pr) / HIST_BIN_COUNT
        max_cnt = max(self.temp_hist) if max(self.temp_hist) > 0 else 1
        for i, cnt in enumerate(self.temp_hist):
            bar_h = cnt / max_cnt * (h - pt - pb)
            x0 = pl + i * bin_w + 2
            x1 = pl + (i+1)*bin_w - 2
            y0 = h - pb - bar_h
            y1 = h - pb
            c.create_rectangle(x0, y0, x1, y1, fill=self.blue, outline="#9ca3af")
        c.create_line(pl, pt, pl, h-pb, fill="#9ca3af")
        c.create_line(pl, h-pb, w-pr, h-pb, fill="#9ca3af")

    def export_data(self):
        if not self.temp_history:
            self.log("暂无数据可导出", "WARN")
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV文件","*.csv")])
        if not path: return
        try:
            with open(path, "w", encoding="utf-8-sig") as f:
                f.write("序号,采集时间,温度(℃),湿度(%),露点温度(℃)\n")
                for i, (t, h) in enumerate(zip(self.temp_history, self.hum_history), start=1):
                    td = calc_dew_point(t, h)
                    f.write(f"{i},{datetime.now().strftime('%H:%M:%S')},{t:.1f},{h:.1f},{td:.2f if td else ''}\n")
            self.log(f"数据导出成功：{path}")
        except Exception as e:
            self.log(f"导出失败：{e}", "ERR")

    def update_loop(self):
        if self.hcom is not None:
            raw = read_data(self.hcom)
            if raw:
                for line in raw.splitlines():
                    self.parse_line(line)
        self.redraw_all()
        self.root.after(200, self.update_loop)

if __name__ == "__main__":
    root = tk.Tk()
    app = MonitorApp(root)
    root.mainloop()
