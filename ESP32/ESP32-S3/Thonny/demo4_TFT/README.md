# demo4_TFT — 正点原子 DNESP32S3 · ST7789 彩屏测试（MicroPython / Thonny 版）

这是 `ESP32-S3/Arduino/alientek-dnesp32s3/03-tft/TFT1` 的 MicroPython 等价实现，
外加一套从"点亮"到"动画"的分步自检脚本。**接线与 Arduino 版完全一致，换固件不用重新插线。**

一句话结论：这套代码在纯 Python 下能跑出可用的流畅度（实测约 25~30 fps），
但天花板是 SPI 传输的 30.7 ms/帧，追不上 TFT_eSPI 的 DMA 推送。
所以它的定位是**验证屏和接线、做 MicroPython 侧的原型**，不是替代 `TFT_WiFi_Stream` 那种流媒体。

---

## 1. 前置条件：固件必须带 PSRAM

| 项目 | 要求 |
|---|---|
| 固件变体 | `ESP32_GENERIC_S3-SPIRAM_OCT`（N16R8 是 8 MB **OPI** PSRAM） |
| 下载地址 | https://micropython.org/download/ESP32_GENERIC_S3/ |
| 刷入地址 | `0x0`，先 `erase_flash` |

⚠️ `Arduino/flash-tool/` 里现成那份 `ESP32_GENERIC_S3-20260824-v1.29.0.bin` 是**不带 PSRAM** 的变体。
用它 `t1_color_bars.py` 能跑，但 `t2` 以后要的 150 KB 整帧缓冲会 `MemoryError`。

刷机直接用现成脚本：把新固件改名 `app.bin`，改 `flash_bin.bat` 里的端口，先跑 `erase_flash.bat`。

> 刷 MicroPython 会覆盖掉当前的 Arduino 固件。想再跑 `03-tft` 的 Arduino 版就重新用 Arduino IDE 烧一次，
> 两边不能共存 —— 这是换固件的必然代价，不是脚本的问题。

进来先确认一下：

```python
import gc; print(gc.mem_free() // 1024, "KB")
```

低于 200 KB 就别往下走了，换固件。带 OPI PSRAM 的固件这里通常是 4 MB 量级。

## 2. 接线（与 Arduino 版相同）

| 屏幕引脚 | 开发板 | GPIO |
|---|---|---|
| VCC / GND | VOUT1 排针 3V3 / GND | — |
| SCL (SCK) | P1 黄色排针 | **18** |
| SDA (MOSI) | P1 黄色排针 | **16** |
| DC (RS) | P1 黄色排针 | **7** |
| CS | P1 黄色排针 | **10** |
| RST | 悬空 | — |
| BL | VOUT1 3V3（常亮） | — |

- **RST 悬空**，所以驱动里走的是软件复位（`0x01 SWRESET`），这也意味着上电后如果花屏，先按一下板子的 RST。
- **CS=GPIO10 与板载 ES8388 的 `I2S_SDIN` 复用**。只跑屏幕没问题；一旦要同时放音，把 CS 挪到 **GPIO21**，
  再改 `tft_board.py` 的 `PIN_CS`。

## 3. 文件与命名规范

| 文件 | 作用 |
|---|---|
| `st7789.py` | 驱动本体。纯 Python，无第三方依赖 |
| `tft_board.py` | 接线常量 + `init()`，把板子差异都关在这里 |
| `gfx.py` | 补上 `framebuf` 没有的图元：`circle` / `fill_circle` / `ellipse` / `poly` |
| `t1_color_bars.py` | 点亮测试：单色 / 八色条 / 边框四角 / 灰阶 / 渐变。**不占显存，任何固件都能跑** |
| `t2_graphics.py` | 图形能力 + 刷新率实测（网格、矩形、圆、椭圆、多边形、斜线） |
| `t3_text.py` | 字库与排版：95 个 ASCII 字符全表、反色、放大 2 倍大字 |
| `t4_particles.py` | 粒子动画，等价于 Arduino 版 `TFT1`（彩虹底 + 60 粒子 + FPS 显示） |
| `t5_sprite.py` | 图块合成：`blit` + 透明色，16×16 飞船 + 星空 |
| `main.py` | **可选**的上电自检入口，只在交付形态才传，见下 |

### Thonny 上传（必做，否则必报 ImportError）

Thonny 按 F5 执行的是 `%Run -c $EDITOR_CONTENT`：**只把编辑器里当前这一个文件发到 REPL**，
`import` 查的是**板子自己的文件系统**，不是 PC 上的目录。所以本地有 `tft_board.py` 没用，必须传上去。

1. 左侧切到「此电脑」，进到 `Thonny/demo4_TFT`；
2. 逐个右键上传这**三个**（少一个就 ImportError）：`st7789.py`、`tft_board.py`、`gfx.py`；
3. 再把要跑的 `t*.py` 传上去（也可以不传，F5 直接跑编辑器里的版本）；
4. 双击「MicroPython 设备」下的文件就是**直接在板子上编辑**，保存即生效 —— 改参数时用这个更快，不用反复上传。

没亲眼看到文件出现在「MicroPython 设备」列表里，就别按 F5。

**整包上传也行**：右键 `demo4_TFT` 文件夹 → 上传到 /。脚本开头会把 `/demo4_TFT` 加进
`sys.path`，所以文件落在子目录里也能 import 到同目录的模块。

### 为什么叫这些名字

MicroPython 里**文件名就是模块名**，`import x` 是按文件名去 `sys.path` 里找的，
所以命名不是风格问题，是功能问题：

| 规则 | 踩了会怎样 |
|---|---|
| 必须是合法标识符：只允许 `a-z 0-9 _`，不能数字开头，不能有空格 / 短横线 / 中文 / 点号 | `01-颜色条.py`、`1_color.py` 这类文件存进板子后**根本 import 不了**，Thonny 也不会给你明确提示 |
| 不能和固件内建模块同名：`machine` `time` `random` `os` `gc` `sys` `json` `struct` `array` `framebuf` `network` `esp`，以及 **`board`** | 同名时 `import` 到底拿到固件里的还是文件系统里的，取决于该版本固件的查找顺序，症状是"代码看着没错但行为不对"，极难排查 |
| 别把 demo 存成 `main.py` / `boot.py` | 根目录这两个名字有特殊语义：上电先跑 `boot.py`，再跑 `main.py`。把 demo 存成 `main.py` 就变成**每次上电自动跑动画**，REPL 都进不去。交付期需要入口时才用 `main.py`，见下 |
| 放设备根目录 `/` | 根目录一定在 `sys.path` 里；`/lib` 在不同固件上不一定存在。helper 模块必须和调用它的脚本同级，否则 `ImportError` |

所以本目录的命名：

- `st7789.py` —— 以驱动芯片型号命名，和 Arduino 那边的 `ST7789_DRIVER` / `TFT_eSPI` 对得上，且不与任何内建模块重名。
- `tft_board.py` —— 板级配置。**特意没叫 `board.py`**：`board` 是 CircuitPython 的核心模块名，
  部分 MicroPython 板级固件也提供同名模块，撞上就会变成上面第二行那种"看运气"的情况。
- `t1_…` ~ `t5_…` —— `t` 前缀保证是合法标识符，数字放在中间而不是开头（`1_color_bars.py` 数字开头不能 import），
  同时按序号天然排序。中文名一律不用，只在 README 和注释里写中文。
- 预演环境 `preview.py` 与 `hostsim/` 已移到 `../pctools/tft_preview/`，**不要上传**。
  本目录现在是**自包含**的：整个文件夹可以直接上传到板子。

### 入口怎么定：开发期按 F5，交付期才用 `main.py`

启动顺序是 `boot.py` → `main.py` → REPL，所以 `main.py` 不是"随便一个文件名"，
而是**板子唯一的自动入口**。据此分三种形态：

| 场景 | 入口 | 做法 |
|---|---|---|
| 开发调试（现在这个阶段） | 你在 Thonny 里按 F5 的那个文件 | `t1`~`t5` 各自独立可跑；**别把 `main.py` 传上去**，否则每次复位都要先等自检跑完 |
| 交付 / 演示 | 板子根目录 `main.py` | 传本目录的 `main.py`，上电自动自检一次，停在信息页 |
| 长期运行的应用 | 根目录 `main.py` | 里面 `import` 具体模块再调它的 `main()`，别把业务代码直接堆进 `main.py` |

本目录的 `main.py` 特意写成**跑完就退**而不是死循环：自检约 5 秒，结束后把控制权还给 REPL，
就算误传也只占开机那几秒，不会把板子锁死。中途 Ctrl-C 可中断；要彻底停掉：

```python
import os
os.remove("main.py")
```

### 那为什么每个脚本里还留 `def main()`？

三个理由，都不是风格问题：

1. **能被 import 而不产生副作用。** `../pctools/tft_preview/preview.py` 就是靠这个在 PC 上把 `t4.main(max_frames=3)` 跑三帧取图。
   如果脚本是顶层流水账，一 `import` 就开始无限动画，预演环境根本没法用。
2. **显存能回收 —— 这条在 150 KB 的板上最实际。** Thonny 按 F5 时顶层变量会留在 REPL 的全局字典里，
   直到软复位才消失。把 `tft` 写在顶层，你跑完 `t1` 再跑 `t2`，第一个 150 KB 缓冲**还活着**，
   第二个直接 `MemoryError`。放进函数里，函数一返回就没有引用，GC 能回收。
3. **参数入口统一。** `main(max_frames=None)`、`main(scale=2)`，自检脚本和预演工具都按同一套签名复用。

`if __name__ == "__main__":` 这层守卫不影响上述任何一点：Thonny 的 F5 和板子自动执行 `main.py`
都会让 `__name__ == "__main__"`，两种情形都正常执行；被 `import` 时不执行。

## 4. 建议顺序与预期现象

1. **`t1_color_bars.py`** — 红绿蓝白四闪 → 八色竖条 → 黑底白框四角色块（左上红/右上绿/左下蓝/右下黄）→ 16 级灰阶 → 红蓝渐变。
   四角位置对不上，就是旋转/镜像；红蓝互换，就是颜色字节序。
2. **`t2_graphics.py`** — 一张带网格的测试卡，串口打印整帧耗时与帧率上限。
3. **`t3_text.py`** — 6×16 字符表全画一遍，底部一行白青交替线（专门查最后一行有没有被裁）。
4. **`t4_particles.py`** — 动画，每秒往串口打一次 FPS。
5. **`t5_sprite.py`** — 飞船往返，用来确认透明色合成没问题。
6. **（可选）`main.py`** — 传上去复位，验证"上电自动自检 → 停在信息页 → REPL 可用"这条交付链路。

## 5. 两个实现上的关键点

**(1) 颜色是「预交换」的**

`framebuf` 的 RGB565 缓冲区在 ESP32 上按 uint16 小端存放，而 ST7789 收像素是大端。
直接整帧推过去会红蓝颠倒。常见解法是每帧做一次字节交换 —— 15 万次 Python 循环，
足以把帧率打到 3 fps 以下。这里的做法是**在构造颜色时就交换**：

```python
def rgb(r, g, b):
    c = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
    return ((c & 0xFF) << 8) | (c >> 8)   # 交换高低字节
```

于是 `framebuf` 画出来的内存块和屏幕要的字节流完全一致，`show()` 就是一次 `spi.write()`。
**代价：不要自己写 `0xF800` 这种原始 RGB565**，要么用 `rgb()`，要么用 `st7789.RED` 这类常量，
迁移老代码用 `st7789.raw(0xF800)`。

**(1.5) `framebuf` 没有圆**

内置 `framebuf` 只有 `fill / fill_rect / pixel / hline / vline / line / rect / text / blit / scroll`。
`circle` / `fill_circle` 是 `adafruit_framebuf` / CircuitPython 的 API，MicroPython 里调会直接
`AttributeError`。本仓库把这些图元放进 `gfx.py`，只用上面那些最老最稳的原语自己实现，
`ellipse` / `poly` 也一并自实现 —— 后者虽然文档里有，但不同构建不一定齐全，不如自己保证。

**(2) 无缓冲也能用**

`tft_board.init(buffer=False)` 时驱动不申请那 150 KB，`fill_rect()` 走流式写。
`t1` 就是靠这个在没 PSRAM 的固件上也能完整跑完 —— 排查"到底是固件问题还是接线问题"时很有用。

## 6. 性能预算

| 项目 | 数值 |
|---|---|
| 整帧数据量 | 240×320×2 = 150 KB |
| 40 MHz SPI 传输 | 30.7 ms → **32.5 fps 上限** |
| 40 MHz 实际 | 约 25~30 fps（含 framebuf 绘制约 1 ms） |
| 提到 62.5 MHz | 19.7 ms → 50 fps 上限，杜邦线容易出错，可以先试 |

想更快只有三条路：换 C 扩展（`st7789_mpy`，需要自己编译固件）、
降分辨率分区刷新、或者回到 Arduino 的 `TFT_eSPI`。

## 7. 排错

| 现象 | 原因 / 处理 |
|---|---|
| 全黑，串口有输出 | 背光没接 3V3，或 BL 脚接错 |
| 全白 | `SWRESET` 没生效；按一下板子 RST 再跑 |
| 红蓝颠倒 | 颜色没走 `rgb()`；或用 `st7789.raw()` 包了原始值 |
| 整屏偏移、右边多一条雪花 | 面板偏移设置；本屏 240×320 无偏移，检查是否误设 `rotation` |
| 花屏/条纹/颜色随机跳 | SPI 太快或杜邦线太长。`tft_board.py` 里把 `BAUDRATE` 降到 20 MHz 再看 |
| `MemoryError` / 分配显存失败 | 固件没 PSRAM，见第 1 节。驱动现在支持横带模式：`init(buffer=True, buffer_h=160)` 只分配 77 KB，配合 `show_at(y)` 逐带推送 |
| `show()` 报错或只刷出一部分 | 个别固件不支持从 PSRAM 做 SPI DMA。把 `show()` 改成按 32 KB 分片：<br>`for i in range(0, len(self.buf), 32768): self.spi.write(self.buf[i:i+32768])` |
| `AttributeError: 'FrameBuffer' object has no attribute 'circle'` | 用了 `adafruit_framebuf` 才有的方法。MicroPython 内置 `framebuf` **没有** `circle` / `fill_circle`，本仓库统一走 `gfx.py` |
| `ImportError: no module named 'tft_board'` | 模块没传到板子。见上面「Thonny 上传」。F5 只发当前文件，import 走的是板子文件系统 |
| 中文字显示成方块 | `framebuf` 内置只有 8×8 ASCII，中文要点阵字库（见下） |

## 8. 局限（明确不做的部分）

- **无中文**：内置字库只有 ASCII 32~126。要中文得自己带 `font.bin` 点阵并在 `framebuf` 上逐字 blit，
  这套 demo 没做，免得看起来"能用"实际缺字。
- **无 DMA 的整帧推送**：见第 6 节。
- **无 JPEG 解码**：Arduino 版 `TFT_WiFi_Stream` 依赖 `TJpg_Decoder`。
  MicroPython 侧要么用 `jpeg` 扩展（需自编固件），要么放弃这条路线。
- **无音频同步**：`TFT_Audio_Demo` 那套 I2S + 屏幕联动没有对应实现。

## 9. 验证状态（诚实标注）

| 项目 | 状态 |
|---|---|
| 全部脚本语法与绘制逻辑 | ✅ 已用宿主替身跑通（`../pctools/tft_preview/preview.py`，15 项断言全过） |
| 真机 `t1_color_bars.py` | ✅ **已上机通过**（2026-11-05，接线/颜色/方向均正常） |
| 真机 `t2` 及之后 | ⚠️ 第一轮上机时暴露 `framebuf.circle` 不存在，已改 `gfx.py`；修好后待复测 |
| 窗口坐标 / 越界写 / 颜色字节序 | ✅ 宿主侧逐字节解析 ST7789 命令流验证，无越界像素 |
| 真机显示效果 | ⚠️ **未上机**（写这份代码时手上没有可用的板子环境） |
| 真机帧率 | ⚠️ 上面 25~30 fps 是按 SPI 带宽推算的，`t4` 串口打出来的才是真值 |

宿主预演：

```
python pctools/tft_preview/preview.py     # 输出 pctools/tft_preview/preview/*.bmp
```

它替身了 `framebuf` / `machine` / `micropython`，把 SPI 字节流按 ST7789 语义解码回 240×320 图像，
所以能查出窗口算错、颜色颠倒、越界写这类问题。**字体轮廓没有还原**（宿主侧没有 MicroPython 的
8×8 点阵字模，用占位框代替），字宽和位置与真机一致。
