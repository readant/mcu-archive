# wokwi_esp_idf_demo

ESP-IDF + Wokwi 联合仿真的最小可跑工程。用来练「编译 → 仿真 → 改代码 → 重载 → 断点调试」这条链路。

## 现象

- LED（GPIO4）每 500ms 翻转一次；
- 按绿色按键 `MODE`（GPIO5）→ 周期变 150ms，再按变回 500ms；
- 串口每 10 次翻转打印一行：`demo: 已翻转 10 次，当前周期 500 ms，运行 5 s`。

## 接线（diagram.json 里已经画好）

| 器件 | 接法 |
| --- | --- |
| LED 正极 | 串 220Ω 电阻到 GPIO4 |
| LED 负极 | GND |
| 按键一端 | GPIO5 |
| 按键另一端 | GND（代码里打开内部上拉，所以按下是低电平） |

## 改引脚的方法

1. `main/main.c`：改 `LED_GPIO` / `BTN_GPIO`；
2. `diagram.json`：把 `esp:4`、`esp:5` 换成新引脚号（ESP32-S3 的引脚在 Wokwi 里就写 `esp:<GPIO号>`）；
3. 重新 Build，仿真自动重载。

## 文件说明

| 文件 | 作用 |
| --- | --- |
| `CMakeLists.txt` | `project(wokwi_esp_idf_demo)` → 决定 elf 名字 |
| `main/main.c` | 全部业务代码（GPIO 输出 + 输入 + 日志） |
| `wokwi.toml` | 指向 `build/flasher_args.json` 与 elf |
| `diagram.json` | 板子 + 元件 + 连线 |
| `sdkconfig.defaults` | esp32s3、8MB flash |
| `.vscode/launch.json` | F5 调试用，端口 3333 |

## 怎么跑

见上一级 `README.md` 的「六步」。最短路径：

1. 打开本目录；
2. `ESP-IDF: Set Espressif Device Target` → esp32s3；
3. `ESP-IDF: Build your project`；
4. F1 → `Wokwi: Start Simulator`。

## 练习方向

- 把 LED 换成 `wokwi-led-bar-graph`，做成流水灯；
- 加一个 `wokwi-potentiometer` 接 GPIO1，代码里用 ADC 读，串口打印电压（记得 `#include "esp_adc/adc_oneshot.h"`）；
- 加 `wokwi-dht22` 接 GPIO6，装 `idf_component.yml` 引入 DHT 驱动，验证“仿真里读传感器”；
- 用 `Wokwi: Start Simulator and Wait for Debugger` + F5 在 `gpio_set_level` 那行下断点。