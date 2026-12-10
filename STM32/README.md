# STM32

工具链路线：**STM32CubeCLT + CubeMX（CMake 工程）**，不再使用 Keil MDK。

## 目录约定

- 本目录只放**自己写的 STM32 工程**（每个工程一个子目录，内含 `CMakeLists.txt`、`*.ioc`、`Core/`、`Drivers/`）。
- 工具链、器件包、安装包全部放在 `D:\APP\STM32`，不占 C 盘：

```
D:\APP\STM32\
├── CubeCLT-1.22.0\   # arm-none-eabi-gcc / GDB / CubeProgrammer / SVD
├── CubeMX\           # 图形化配置，生成 .ioc 与初始化代码
├── Packs\            # STM32Cube 固件包（HAL/LL）
├── _installers\      # 安装包留底，便于重装
└── Programmer-Logs\  # 下载器日志
```

## 本目录的编辑器配置

| 文件 | 作用 |
|---|---|
| `.vscode/settings.json` | UTF-8、关闭 cpptools 语言服务（只留 clangd）、`cmake.configureOnOpen: false`、clangd 读 `build/compile_commands.json` |
| `.vscode/extensions.json` | 推荐 ST 官方扩展包；不推荐 cpptools / cortex-debug / PlatformIO |

## 新增工程的流程

1. CubeMX 里选芯片 → 生成 **CMake** 工程到 `STM32/<工程名>/`。
2. VSCode 打开该工程目录（配置文件选 `STM32`），首选一次「STM32Cube: Build」。
3. 首次构建会生成 `build/compile_commands.json`，clangd 从此按真实编译参数解析。

## 注意

- 构建产物 `build/`、`sdkconfig` 之类的中间文件不入库（见仓库根 `.gitignore`）。
- `.vscode` 下的配置只在本机生效，不入库。
