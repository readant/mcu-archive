# VS Code · ESP-IDF · Wokwi 可视化仿真（learn）

这个目录只练一件事：**在 VS Code 里用 ESP-IDF 扩展建工程、编译，再用 Wokwi 扩展把它跑成可视化仿真**。
所以只有 **1 个工程** `wokwi_esp_idf_demo/`，不是一堆例程合集。

官方依据：<https://docs.wokwi.com/vscode/esp-idf>

## 目录结构

```
learn/
├─ README.md                     ← 本文件：完整操作步骤
├─ wokwi_esp_idf_demo/           ← 唯一工程
│  ├─ CMakeLists.txt             ← project(wokwi_esp_idf_demo) → elf 名字来源
│  ├─ main/main.c                ← LED 闪烁 + 按键调速 + 串口打印
│  ├─ wokwi.toml                 ← 告诉 Wokwi 固件在哪
│  ├─ diagram.json               ← 电路图（板子 + LED + 电阻 + 按键）
│  ├─ sdkconfig.defaults         ← esp32s3 + 8MB flash
│  └─ .vscode/launch.json        ← 调试配置（Wokwi GDB）
└─ tools/activate-idf.ps1        ← 可选：命令行编译时激活 IDF 环境
```

## 前置条件（这台机器已经装好）

| 项 | 位置 |
| --- | --- |
| `espressif.esp-idf-extension` | 2.3.0，已装 |
| `wokwi.wokwi-vscode` | 5.0.0，已装（**未激活许可，第一次启动才开始算试用**） |
| ESP-IDF 5.4.4 | `D:\APP\Espressif\frameworks\esp-idf-v5.4.4` |
| python 环境 | `D:\APP\Espressif\python_env\idf5.4_py3.11_env` |
| 工具链 | `D:\APP\Espressif\tools`（xtensa-esp-elf 14.2、cmake、ninja 等） |
| 当前 IDF 设置 | `.vscode/settings.json` 里 `idf.currentSetup` 已指向 5.4.4 |

> Wokwi 的 VS Code 插件是商业授权：30 天试用后需要许可，离线用还要另买 Offline Add-on。
> 网页版 wokwi.com 对个人学习免费，可以先在网页上验证电路，再回 VS Code 跑。

## 在 VS Code 里跑通（六步）

**第 1 步：打开工程目录**
File → Open Folder → 选 `wokwi_esp_idf_demo`（**不要打开 learn 根目录**，IDF 工程必须正好是含 CMakeLists.txt 的那一层）。

**第 2 步：确认目标芯片**
命令面板（Ctrl+Shift+P）→ `ESP-IDF: Set Espressif Device Target` → 选 **esp32s3**。
（对应命令行 `idf.py set-target esp32s3`。目标必须和 diagram.json 的板子一致，否则固件起不来。）

**第 3 步：编译**
命令面板 → `ESP-IDF: Build your project`（等价 `idf.py build`）。
产物在 `build\`：`flasher_args.json`、`wokwi_esp_idf_demo.elf`、`wokwi_esp_idf_demo.bin`、`bootloader\`、`partition_table\`。

**第 4 步：启动仿真**
按 **F1**（或 Ctrl+Shift+P）→ 选 **`Wokwi: Start Simulator`**。
仿真面板里会出现 ESP32-S3 板子、LED、电阻、按键；串口监视器会打印 `demo: ...` 日志。

**第 5 步：验证现象**

- LED 每 500ms 闪一次；
- 点一下绿色按键 `MODE`，闪烁间隔变成 150ms，再点一次变回 500ms；
- 串口里每 10 次翻转打印一行运行时间。

**第 6 步：改代码再跑**
改完 `main/main.c` → 再 `ESP-IDF: Build your project` → Wokwi 会**自动重载新固件**，不用重启仿真。

## 三个关键文件（整套东西的核心）

**① `wokwi.toml`** —— 必须和 `CMakeLists.txt` 同层：

```toml
[wokwi]
version = 1
firmware = 'build/flasher_args.json'          # 注意是 flasher_args.json，不是 .bin
elf = 'build/wokwi_esp_idf_demo.elf'          # 名字来自 project(...)
gdbServerPort = 3333                          # 调试用，和 launch.json 对齐
```

- `flasher_args.json` 里列了 bootloader / 分区表 / 应用的偏移，Wokwi 按同样偏移加载，所以自定义分区表、SPIFFS/LittleFS 都能仿；
- 用 `idf.py -B out build` 换过构建目录，这里要同步改成 `out/…`。

**② `diagram.json`** —— 电路图，板子必须匹配目标芯片：

| 连接 | 含义 |
| --- | --- |
| `esp:4` → `r1:1` → `led1:A`，`led1:C` → `esp:GND.1` | GPIO4 驱动 LED（串 220Ω） |
| `btn1:1.l` → `esp:5`，`btn1:2.l` → `esp:GND.2` | GPIO5 接按键到地（代码里开内部上拉） |
| `esp:TX` / `esp:RX` → `$serialMonitor` | 串口输出到监视器 |

Flash 容量**不用**在 diagram 里写，来自 `flasher_args.json` 的 `flash_settings`（跟 sdkconfig 走）。
如果是八线 PSRAM（`CONFIG_SPIRAM_MODE_OCT`），要在板子的 attrs 里加 `"psramType": "octal"`。

**③ `sdkconfig.defaults`** —— 只在第一次生成 sdkconfig 时生效：

```
CONFIG_IDF_TARGET="esp32s3"
CONFIG_ESPTOOLPY_FLASHSIZE_8MB=y
```

## 调试（断点看变量）

1. F1 → **`Wokwi: Start Simulator and Wait for Debugger`**，仿真起来但程序暂停；
2. 按 **F5**，断点配置选 `Wokwi GDB（先启动仿真再 F5）`；
3. 命中断点后可看变量、单步。

`.vscode/launch.json` 里 `miDebuggerPath` 用的是 `${command:espIdf.getToolchainGdb}`，会自动取对 arch 的 GDB，不用手写路径。

**顺序不能反**：先启动仿真（等调试器），再启动调试器。反过来会连不上 3333 端口。

## 常见报错对照

| 报错 | 原因 | 处理 |
| --- | --- | --- |
| `Could not read file: bootloader/bootloader.bin` | 没编译 / 编译到了别的目录 / `idf.py fullclean` 清掉了 | 重新 Build；检查 `firmware` 指向的目录 |
| `The IDF project is targeting esp32s3, but the diagram is for esp32`（CLI） | diagram 板子和 set-target 不一致 | 换板子或换 target |
| 程序不启动 / `invalid header` | `firmware` 指向了应用的 `.bin` 而不是 `flasher_args.json` | 改成 `build/flasher_args.json` |
| 点 Start Simulator 卡住/提示需要联网 | Wokwi 运行时依赖 wokwi.com 与许可校验 | 联网；确认许可证状态 |
| 编辑器里 `#include "freertos/FreeRTOS.h"` 标红，但 `idf.py build` 成功 | IntelliSense 没拿到 ESP-IDF 的 `-I/-D`（全局 `C_Cpp.default.compilerPath` 指向了 MinGW） | 工程里已放 `.vscode/c_cpp_properties.json`，指向 `build/compile_commands.json`；重载窗口生效 |

## 本次验证结果（2026-12-09）

命令行编译已通过（`idf.py build` exit 0）：

| 产物 | 大小 |
| --- | --- |
| `build\wokwi_esp_idf_demo.bin` | 190.2 KB（0x2f900，分区剩余 81%） |
| `build\wokwi_esp_idf_demo.elf` | 3673.2 KB |
| `build\bootloader\bootloader.bin` | 20.4 KB |
| `build\partition_table\partition-table.bin` | 3 KB |
| `build\flasher_args.json` | 0.9 KB，flash_size = 8MB，chip = esp32s3 |

仿真界面本身**没有启动过**（会消耗 30 天试用），留给你自己第一次点。

## 命令行方式（可选，不想用按钮时）

这台机器的官方 `export.ps1` 会报错（activate.py 多打印了几行日志，导致点源失败）。用仓库里的脚本代替：

```powershell
cd E:\Projects0\Github\mcu-archive\ESP32\ESP32-S3\ESP-IDF\learn
. .\tools\activate-idf.ps1        # 注意前面那个点
cd wokwi_esp_idf_demo
idf.py build
```

## 参考

- 官方：ESP-IDF 工程的 Wokwi 仿真 <https://docs.wokwi.com/vscode/esp-idf>
- 官方：调试配置 <https://docs.wokwi.com/vscode/debugging>
- 官方示例仓库（含 launch.json 写法）<https://github.com/wokwi/esp32-idf-hello-wifi>
- IDF 自带例程：`D:\APP\Espressif\frameworks\esp-idf-v5.4.4\examples\`
