<#
.SYNOPSIS
    CH340 驱动安装失败诊断脚本（纯只读，不修改任何系统配置）
.DESCRIPTION
    检测项：系统信息 / CH340 设备状态与错误码 / 已安装驱动包 /
            驱动签名策略 / Secure Boot / Defender / USB 控制器 / COM 口
    全程只读，并通过 Start-Transcript 自动保存日志到脚本目录 logs\
.PARAMETER NoPause
    自动化模式：结束后不等待回车（BAT 调用时可传）
.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File .\CH340_Diagnostic.ps1
#>
[CmdletBinding()]
param(
    [switch]$NoPause
)

$ErrorActionPreference = 'Continue'
$scriptDir = $PSScriptRoot
if (-not $scriptDir) { $scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path }

# ---------- 日志：脚本目录\logs\CH340_Report_yyyyMMdd_HHmmss.txt ----------
$logDir = Join-Path $scriptDir 'logs'
if (-not (Test-Path -LiteralPath $logDir)) {
    New-Item -ItemType Directory -Path $logDir -Force | Out-Null
}
$stamp   = Get-Date -Format 'yyyyMMdd_HHmmss'
$logFile = Join-Path $logDir "CH340_Report_$stamp.txt"
Start-Transcript -Path $logFile -Force | Out-Null

# ---------- 工具函数 ----------
function Write-Section($index, $total, $title) {
    Write-Host ""
    Write-Host "【$index/$total】$title" -ForegroundColor Yellow
}
function Write-Ok($msg)   { Write-Host "  [OK] $msg" -ForegroundColor Green }
function Write-Warn($msg) { Write-Host "  [!]  $msg" -ForegroundColor Yellow }
function Write-Bad($msg)  { Write-Host "  [X]  $msg" -ForegroundColor Red }

$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator)

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  CH340 驱动问题诊断报告（只读检测）" -ForegroundColor Cyan
Write-Host "  时间: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

$total = 8
$issues = @()

# ============================================================
# 1. 系统基本信息
# ============================================================
Write-Section 1 $total '系统基本信息'
$os = Get-CimInstance Win32_OperatingSystem
Write-Host "  系统版本: $($os.Caption)"
Write-Host "  版本号:   $($os.Version) (Build $($os.BuildNumber))"
Write-Host "  架构:     $($os.OSArchitecture)"
Write-Host "  PowerShell: $($PSVersionTable.PSVersion)"
if ($isAdmin) { Write-Ok '管理员权限运行，检测项完整' }
else {
    Write-Warn '非管理员运行，驱动包/签名/Secure Boot 检测可能受限'
    $issues += '未以管理员身份运行，部分检测结果不完整（建议用 BAT 自动提权后重跑）'
}

# ============================================================
# 2. CH340 设备状态
# ============================================================
Write-Section 2 $total 'CH340 设备状态检测'

# CH340/CH341 常见 VID_1A86，PID 7523/5523/7522/4523 等
$ch340Devices = Get-CimInstance Win32_PnPEntity | Where-Object {
    $_.Name -match 'CH340|CH341|USB-SERIAL|USB Serial|USB 转串口' -or
    $_.DeviceID -match 'VID_1A86'
}

$errCodeMap = @{
    10 = '代码10 - 设备无法启动（驱动不匹配/硬件故障）'
    19 = '代码19 - 注册表配置信息损坏'
    28 = '代码28 - 未安装驱动程序'
    31 = '代码31 - 驱动程序加载失败'
    39 = '代码39 - 驱动程序损坏或缺失'
    43 = '代码43 - 设备报告问题已停止（多为硬件/供电）'
    45 = '代码45 - 设备当前未连接（重新插拔）'
    52 = '代码52 - 驱动数字签名验证失败（最常见）'
}

if (-not $ch340Devices) {
    Write-Warn '未检测到 CH340 系列设备'
    Write-Host  '       可能原因: 数据线无数据引脚 / USB 口接触不良 / 芯片未供电或损坏'
    $issues += '未检测到 CH340 硬件：检查数据线（须带数据引脚）、换 USB2.0 口、确认板子供电'
} else {
    foreach ($dev in @($ch340Devices)) {
        Write-Host "  设备名称: $($dev.Name)"
        Write-Host "  设备ID:   $($dev.DeviceID)"
        Write-Host "  状态:     $($dev.Status)"
        $code = [int]$dev.ConfigManagerErrorCode
        if ($code -ne 0) {
            $desc = if ($errCodeMap.ContainsKey($code)) { $errCodeMap[$code] } else { "代码$code - 未知错误" }
            Write-Bad $desc
            $issues += "设备 $($dev.Name)：$desc"
        } else {
            Write-Ok '设备工作正常'
            if ($dev.Name -match 'COM(\d+)') { Write-Host "  端口号: COM$($Matches[1])" }
        }
        Write-Host ''
    }
}

# ============================================================
# 3. 已安装驱动包（pnputil，普通权限可用；Get-WindowsDriver 兜底）
# ============================================================
Write-Section 3 $total '已安装驱动程序检测'
$foundDriver = $false
try {
    $blocks = (& pnputil /enum-drivers) -join "`r`n" -split "(?m)^\s*$"
    foreach ($blk in $blocks) {
        if ($blk -match 'ch34|wch|usbser|QinHeng|沁恒') {
            $foundDriver = $true
            foreach ($line in ($blk -split "`r?`n")) {
                if ($line -match '发布名称|原始名称|提供程序|驱动程序版本|类名称|Published Name|Original Name|Provider Name|Driver Version|Class Name') {
                    Write-Host "  $($line.Trim())"
                }
            }
            Write-Host ''
        }
    }
} catch {
    Write-Warn "pnputil 枚举失败: $($_.Exception.Message)"
}

if (-not $foundDriver -and $isAdmin) {
    try {
        $drivers = Get-WindowsDriver -Online -ErrorAction Stop | Where-Object {
            $_.OriginalFileName -match 'ch34|wch|usbser' -or $_.ProviderName -match 'QinHeng|WCH|沁恒'
        }
        foreach ($drv in @($drivers)) {
            $foundDriver = $true
            Write-Host "  驱动: $($drv.OriginalFileName) | $($drv.ProviderName) | $($drv.DriverVersion)"
        }
    } catch { Write-Warn "Get-WindowsDriver 不可用: $($_.Exception.Message)" }
}

if (-not $foundDriver) {
    Write-Warn '未检测到 CH340/WCH 驱动包（未安装，或当前权限无法枚举）'
    $issues += '未检测到 CH340 驱动包：下载沁恒官方 CH341SER 驱动，管理员身份安装'
}

# ============================================================
# 4. 驱动签名策略（兼容中英文系统 Yes/是）
# ============================================================
Write-Section 4 $total '驱动签名策略检测'
$testSigningOn = $false
try {
    $bcd = bcdedit /enum '{current}'
    $tsLine = $bcd | Select-String -Pattern 'testsigning' | Select-Object -First 1
    if ($tsLine -match 'Yes|是|On') { $testSigningOn = $true }
    Write-Host "  testsigning 原始值: $($tsLine.ToString().Trim())"
} catch { Write-Warn 'bcdedit 读取失败（需管理员权限）' }

if ($testSigningOn) {
    Write-Warn '测试签名模式已开启（驱动强制签名已禁用）'
} else {
    Write-Host '  驱动强制签名: 已启用'
}
if (-not $testSigningOn -and ($ch340Devices | Where-Object { [int]$_.ConfigManagerErrorCode -eq 52 })) {
    Write-Bad '存在代码52且签名强制开启：需禁用驱动强制签名或换用最新签名版驱动'
    $issues += '代码52签名失败：高级启动 F7 禁用驱动强制签名，或安装沁恒最新版驱动'
}

# ============================================================
# 5. Secure Boot
# ============================================================
Write-Section 5 $total 'Secure Boot 状态检测'
try {
    $uefi = Confirm-SecureBootUEFI -ErrorAction Stop
    if ($uefi) {
        Write-Warn 'Secure Boot 已启用：未签名驱动会被拦截，F7 禁用签名选项可能不可用'
    } else {
        Write-Ok 'Secure Boot 已关闭'
    }
} catch {
    Write-Warn '无法读取 Secure Boot 状态（非 UEFI 启动、虚拟机或权限不足）'
}

# ============================================================
# 6. Defender 实时保护
# ============================================================
Write-Section 6 $total '安全软件状态检测'
try {
    $mp = Get-MpComputerStatus -ErrorAction Stop
    if ($mp.RealTimeProtectionEnabled) {
        Write-Warn 'Defender 实时保护已开启：安装驱动时可能拦截 inf，可临时关闭'
    } else {
        Write-Ok 'Defender 实时保护已关闭'
    }
} catch {
    Write-Warn '无法读取 Defender 状态（系统精简或权限不足）'
}

# ============================================================
# 7. USB 控制器
# ============================================================
Write-Section 7 $total 'USB 控制器检测'
$usb = @(Get-CimInstance Win32_USBController)
$usb3 = @($usb | Where-Object { $_.Name -match 'USB 3\.0|USB3|xHCI' }).Count
Write-Host "  USB 控制器总数: $($usb.Count)  (USB3/xHCI: $usb3, 其余: $($usb.Count - $usb3))"
Write-Host '  建议: CH340 优先插 USB2.0 口（黑色），避开 USB3.0 蓝色口'

# ============================================================
# 8. 当前 COM 端口清单
# ============================================================
Write-Section 8 $total 'COM 端口清单'
try {
    $ports = [System.IO.Ports.SerialPort]::GetPortNames()
    if ($ports) {
        foreach ($p in $ports) { Write-Host "  $p" }
        Write-Ok 'COM 口已枚举；若设备正常但打不开，检查是否被其他软件占用'
    } else {
        Write-Warn '系统当前无任何 COM 端口'
    }
} catch {
    Write-Warn "串口枚举失败: $($_.Exception.Message)"
}

# ============================================================
# 总结
# ============================================================
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  诊断总结" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
if ($issues.Count -eq 0) {
    Write-Ok '未检测到明显异常。若仍无法使用，检查：开发板硬件、串口波特率/端口号、端口占用'
} else {
    Write-Warn '检测到以下可能问题：'
    $i = 1
    foreach ($x in $issues) { Write-Host "  $i. $x"; $i++ }
}
Write-Host ""
Write-Host '官方驱动: https://www.wch.cn/downloads/CH341SER_EXE.html'
Write-Host "日志文件: $logFile"

Stop-Transcript | Out-Null

if (-not $NoPause) {
    Write-Host ""
    Read-Host '按回车键退出' | Out-Null
}
