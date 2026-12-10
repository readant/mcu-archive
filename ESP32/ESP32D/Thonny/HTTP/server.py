import csv
import os
from datetime import datetime

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

app = FastAPI(title="DHT11监控")
MAX_CACHE_NUM = 50
data_cache = []
CSV_FILE = "sensor_data.csv"


# 数据模型
class SensorData(BaseModel):
    temperature: float
    humidity: float


# 前端页面
WEB_HTML = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>DHT11-ESP32 Professional Monitor</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.8/dist/chart.umd.min.js"></script>
<style>
*{box-sizing:border-box;margin:0;padding:0;}
body {font-family:system-ui, -apple-system, Segoe UI, Roboto, sans-serif;background:#f0f2f5;padding:2rem;}
.container {max-width:1080px;margin:0 auto;background:#ffffff;border-radius:12px;box-shadow:0 1px 12px rgba(0,0,0,0.08);padding:28px;}
.header {display:flex;justify-content:space-between;align-items:center;margin-bottom:24px;}
.info-bar {display:flex;gap:40px;margin-bottom:24px;font-size:19px;}
.info-item > span {color:#777;}
.info-item > b {font-size:24px;color:#111;margin-left:6px;}
#chart_container {width:100%;height:460px;}
.btn {padding:9px 18px;border:none;background:#2563eb;color:#fff;border-radius:6px;font-size:15px;cursor:pointer;}
</style>
</head>
<body>
<div class="container">
    <div class="header">
        <h2>DHT11-ESP32 温湿度监控系统</h2>
        <button class="btn" onclick="location.href='/api/download/csv'">导出全部CSV数据</button>
    </div>
    <div class="info-bar">
        <div class="info-item"><span>温度：</span><b id="disp_temp">--</b><span> ℃</span></div>
        <div class="info-item"><span>湿度：</span><b id="disp_hum">--</b><span> %RH</span></div>
        <div class="info-item"><span>采集时刻：</span><b id="disp_ts">--</b></div>
    </div>
    <div id="chart_container">
        <canvas id="sensor_chart"></canvas>
    </div>
</div>

<script>
const POLL_INTERVAL = 1200;
const ctx = document.getElementById('sensor_chart').getContext('2d');
const chartIns = new Chart(ctx, {
    type: 'line',
    data: {labels:[], datasets:[
        {label:"温度 ℃",data:[],borderColor:"#dc2626",fill:false,tension:0.2},
        {label:"湿度 %RH",data:[],borderColor:"#2563eb",fill:false,tension:0.2}
    ]},
    options: {responsive:true, maintainAspectRatio:false, scales:{y:{suggestedMin:0,suggestedMax:60}}}
});

async function pollSensorData(){
    try{
        const resp = await fetch("/api/sensor/cache");
        if(!resp.ok) return;
        const records = await resp.json();
        if(!records || records.length === 0) return;
        const last = records.at(-1);
        document.getElementById("disp_temp").innerText = last.temperature;
        document.getElementById("disp_hum").innerText = last.humidity;
        document.getElementById("disp_ts").innerText = last.timestamp;

        chartIns.data.labels = records.map(r=>r.timestamp.slice(-8));
        chartIns.data.datasets[0].data = records.map(r=>r.temperature);
        chartIns.data.datasets[1].data = records.map(r=>r.humidity);
        chartIns.update("none");
    }catch(err){
        console.warn("poll error:",err);
    }
}

setInterval(pollSensorData, POLL_INTERVAL);
pollSensorData();
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
async def index():
    return WEB_HTML


@app.post("/api/sensor/upload")
async def upload(data: SensorData, request: Request):
    global data_cache
    client_ip = request.client.host if request.client else "unknown"
    print(
        f"[UPLOAD] from={client_ip} t={data.temperature} h={data.humidity}", flush=True
    )
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    record = {
        "temperature": data.temperature,
        "humidity": data.humidity,
        "timestamp": now_str,
    }
    data_cache.append(record)
    if len(data_cache) > MAX_CACHE_NUM:
        data_cache.pop(0)

    # 写入csv
    file_exists = os.path.exists(CSV_FILE)
    with open(CSV_FILE, "a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["temperature", "humidity", "timestamp"])
        if not file_exists:
            writer.writeheader()
        writer.writerow(record)
    return {"msg": "ok", "data": record}


@app.get("/api/sensor/cache")
async def get_cache():
    return data_cache


@app.get("/api/download/csv")
async def download_csv():
    from fastapi.responses import FileResponse

    if not os.path.exists(CSV_FILE):
        return {"msg": "暂无数据"}
    return FileResponse(CSV_FILE, filename="sensor_data.csv")


if __name__ == "__main__":
    uvicorn.run("server:app", host="0.0.0.0", port=8000)
