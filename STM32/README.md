# STM32

工具链路线：**STM32CubeCLI（bundle）+ CMake 工程**，不再使用 Keil MDK。

## 工具链在哪

不在 C 盘，也不在 VSCode 扩展目录里，全部落在 `D:\APP\STM32`：

```
D:\APP\STM32\
├── bundles\          # GCC 15.3.1 / CMake 4.4.3 / Ninja 1.13.2 / CubeProgrammer 2.24.0 / ST-LINK GDB 7.14.0
├── Packs\            # CMSIS / STM32Cube 器件包
├── cache\            # cube 下载缓存
├── CubeMX\           # 图形化配置（需要时装这里）
├── _installers\      # 安装包留底
├── Programmer-Logs\  # 下载器日志
└── setup-env.ps1     # 把上面这些 bin 接进用户 PATH
```

这些 bundle 由 STM32CubeIDE for VS Code 自带的 `cube.exe` 从 `developer.st.com/bundles` 拉取，
通过三个环境变量固定在 D 盘：`CUBE_BUNDLE_PATH`、`CMSIS_PACK_ROOT`、`CUBE_CACHE_PATH`。

已安装的关键组件：

| 组件 | 版本 |
|---|---|
| GNU Tools for STM32（arm-none-eabi-gcc） | 15.3.1 |
| CMake | 4.4.3 |
| Ninja | 1.13.2 |
| STM32CubeProgrammer | 2.24.0 |
| ST-LINK GDB Server | 7.14.0 |

## 本目录的编辑器配置

| 文件 | 作用 |
|---|---|
| `.vscode/settings.json` | UTF-8、关闭 cpptools 语言服务（只留 clangd）、`cmake.configureOnOpen: false`、clangd 读 `build/compile_commands.json` |
| `.vscode/extensions.json` | 推荐 ST 官方扩展包；不推荐 cpptools / cortex-debug / PlatformIO |

## 新增工程的流程

1. 用 CubeMX 或 ST 扩展的项目向导生成 **CMake** 工程到 `STM32/<工程名>/`。
2. VSCode 打开该工程目录（配置文件选 `STM32`），执行一次「STM32Cube: Build」。
3. 首次构建生成 `build/compile_commands.json`，clangd 从此按真实编译参数解析。

## 注意

- `build/`、`.vscode/` 都不入库（见仓库根 `.gitignore`）。
- 换机器时先跑一遍 `D:\APP\STM32\setup-env.ps1`，PATH 才有 arm-none-eabi-gcc。
