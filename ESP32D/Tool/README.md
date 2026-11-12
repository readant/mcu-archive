# CH340 驱动诊断工具

纯只读检测，不修改任何系统配置，用于排查 CH340/CH341 驱动安装失败问题。

## 文件说明

| 文件 | 用途 |
|---|---|
| `CH340诊断.bat` | 双击启动，自动 UAC 提权，无需手动改执行策略 |
| `CH340_Diagnostic.ps1` | 核心诊断脚本，也可单独用 PowerShell 调用 |
| `logs\` | 运行后自动生成，存放带时间戳的诊断日志 |

## 使用方法

### 方式一：双击运行（推荐，便于分发）

双击 `CH340诊断.bat`，在 UAC 弹窗点“是”即可。

### 方式二：命令行运行

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\CH340_Diagnostic.ps1
```

自动化场景（结束不暂停）：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\CH340_Diagnostic.ps1 -NoPause
```

## 检测项（共 8 项）

1. 系统版本 / 架构 / PowerShell 版本 / 管理员权限
2. CH340 设备状态与错误码（代码 10/28/39/43/45/52 等）
3. 已安装驱动包（`pnputil` 枚举，`Get-WindowsDriver` 兜底）
4. 驱动强制签名 / 测试签名模式（兼容中英文系统）
5. Secure Boot 状态
6. Windows Defender 实时保护状态
7. USB 控制器（USB 2.0 / 3.0 数量）
8. 当前 COM 端口清单

## 分发注意

- 两个文件必须放在**同一目录**，BAT 通过相对路径调用 PS1
- 整个目录可直接打包为 zip 分发，无需安装任何依赖
- 日志自动写入同目录 `logs\`，回收该文件即可远程协助排查
- 仅支持 Windows 10 / 11（UEFI、Secure Boot 检测依赖系统自带 cmdlet）
