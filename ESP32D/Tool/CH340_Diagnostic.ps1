<#
.SYNOPSIS
    CH340 / CH34x USB 转串口驱动诊断（纯只读检测，不修改系统任何配置）

.DESCRIPTION
    面向「驱动装了但设备仍异常」这类问题的分诊工具。设计原则：

      1. 只读   —— 不安装、不卸载、不写注册表、不改 BCD，全程零副作用
      2. 不说谎 —— 拿不到的数据标注「未知 / 需要管理员」，绝不猜测后下结论
      3. 可分发 —— 单 PS1 + 单 BAT，无第三方依赖，日志本地留存

    检测项（共 9 节）：
      1 运行环境        2 在用设备        3 幽灵设备
      4 驱动时效        5 已安装驱动包    6 驱动安装历史
      7 挂载拓扑        8 系统安全策略    9 COM 端口清单

.PARAMETER NoPause
    结束后不等待回车。由 BAT 调用时传入，避免双重暂停。

.PARAMETER LogDir
    自定义日志目录，默认为脚本目录下的 logs\

.PARAMETER NoAppendix
    不把「原始数据附录」写入日志。终端始终不显示附录，只显示结论。

.PARAMETER NoLogo
    跳过启动画面（自动化 / 批处理调用时用）。

.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File .\CH340_Diagnostic.ps1

.NOTES
    退出码：0 = 未发现问题；1 = 存在风险提示；2 = 存在阻断性问题；3 = 脚本自身异常中断

    输出分层：终端只打印摘要与结论；DEVPKEY / 注册表 / 服务 / 日志原文
    等原始数据全部写入 logs\ 下的报告文件，供 AI 分析或深度排查。
#>
#Requires -Version 5.1
[CmdletBinding()]
param(
    [switch]$NoPause,
    [string]$LogDir,
    [switch]$NoAppendix,
    [switch]$NoLogo
)

$ErrorActionPreference = 'Continue'
# 抑制 Get-PnpDeviceProperty 的进度条，否则会污染控制台与转录日志
$ProgressPreference    = 'SilentlyContinue'

# ============================================================
# 路径与结果收集器
# ============================================================
$scriptDir = $PSScriptRoot
if (-not $scriptDir) { $scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path }
if (-not $LogDir)    { $LogDir    = Join-Path $scriptDir 'logs' }
$sysRoot = $(if ($env:SystemRoot) { $env:SystemRoot } else { 'C:\Windows' })

$script:Errors = New-Object System.Collections.ArrayList
$script:Warns  = New-Object System.Collections.ArrayList
$script:Infos  = New-Object System.Collections.ArrayList

# 详细数据缓冲区：终端不打印，脚本结束后统一追加进日志文件。
# 这样终端保持清爽，日志保留全部原始证据。
$script:Detail = New-Object System.Collections.ArrayList

# 结论段要用到的汇总值。先给安全默认值：某些章节（如找不到 setupapi.dev.log）会整节跳过，
# 届时这些变量不会被赋值，结论段若直接读取会报错。
$script:MaxDriverAge     = 0
$script:OldestDriver     = $null
$script:ReinstallAll     = @()
$script:ReinstallRelated = @()
$script:ErrMarkCount     = 0
$script:DriversFileCount = 0

# 附录要用到的原始数据，各章节顺手留档，避免重复查询
$script:PnpCh34Blocks      = @()
$script:SetupApiCh34Blocks = @()
$script:HitLines           = @()

$script:IsAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

# ============================================================
# 输出函数
# ============================================================
function Write-Section($index, $total, $title) {
    Write-Host ''
    Write-Host "【$index/$total】$title" -ForegroundColor Yellow
}
function Write-Ok($msg)   { Write-Host "  [OK] $msg" -ForegroundColor Green }
function Write-Warn($msg) { Write-Host "  [!]  $msg" -ForegroundColor Yellow }
function Write-Bad($msg)  { Write-Host "  [X]  $msg" -ForegroundColor Red }
function Write-Info($msg) { Write-Host "  [i]  $msg" }

# ── 输出分层 ────────────────────────────────────────────────
# 终端：只打摘要与结论（Write-Host）
# 日志：摘要 + 全部原始数据（Write-Host 经转录 + Add-Detail 追加）
function Add-Detail {
    param([string]$Text = '')
    [void]$script:Detail.Add($Text)
}

# 详细字段只进日志，不占终端
function Write-Field($label, $value) {
    if ($null -eq $value -or "$value" -eq '') { $value = '(未知)' }
    Add-Detail ("  {0}：{1}" -f $label, $value)
}

# 把缓冲的详情追加到日志文件。
# 必须按文件实际编码写入：PowerShell 5.1 的 Start-Transcript 写 UTF-16 LE(BOM)，
# 7.x 写 UTF-8 无 BOM。写错编码会让整段变成乱码。
function Append-DetailToLog {
    param([string]$Path)
    if (-not $Path -or -not (Test-Path -LiteralPath $Path)) { return }
    if ($script:Detail.Count -eq 0) { return }

    $enc = New-Object System.Text.UTF8Encoding($false)
    try {
        $bytes = [System.IO.File]::ReadAllBytes($Path)
        if ($bytes.Length -ge 2 -and $bytes[0] -eq 0xFF -and $bytes[1] -eq 0xFE) {
            $enc = [System.Text.Encoding]::Unicode
        }
    } catch { }

    $sep  = '=' * 60
    $head = @(
        '',
        $sep,
        '  详细数据 / 原始证据（终端未显示，供 AI 分析与深度排查）',
        '  上方为终端摘要的完整转录；以下为未打印的原始数据，按章节顺序排列',
        $sep,
        ''
    ) -join [Environment]::NewLine
    $text = [Environment]::NewLine + $head + [Environment]::NewLine +
            ($script:Detail -join [Environment]::NewLine) + [Environment]::NewLine
    try { [System.IO.File]::AppendAllText($Path, $text, $enc) } catch { }
}

# ── 启动画面 ────────────────────────────────────────────────
# 只打终端，不进日志：日志是数据文件，不该被装饰字符污染。
function Show-Logo {
    param([switch]$NoAnimation)

    $bar = '  ' + ('=' * 60)
    $art = @(
        '     ░░░░░░░░    ░░░░░░░░                   ░░░░░░░',
        '    ░████████   ░████████                   ███████',
        '    ░░████████ ░███████░                    ░████░',
        '     ░████████ ░███████░                     ░███░',
        '     ░████░███████░█████  ███████████░      ░█████',
        '     ░████ ░░████░ ████░  ░░████░░████░     ░████░',
        '     ░████  ░████  ████░   ░████  ░███░     ░████░',
        '     ░████         █████   ░████            ░█████',
        '     ░████         ████░   ░████             ░███░        ░',
        '     ░████         █████   ░████             █████       ░█',
        '    ░██████░      ███████ ███████      ░███ ███████████████',
        '    ░██████░      ░██████ ░██████       ██░ ███████████████'
    )

    # ░ █ 在 GBK(936) 控制台下没有字形，会显示成方块。
    # 临时切到 UTF-8 打印，结束后立刻恢复，避免影响后续 PnP 查询的中文设备名。
    $prevCP = $null
    try {
        $cpOut = (& "$env:SystemRoot\System32\chcp.com" 2>$null) -join ' '
        if ($cpOut -match '(\d+)') { $prevCP = [int]$Matches[1] }
    } catch { }

    $switched = $false
    if ($prevCP -and $prevCP -ne 65001) {
        try {
            & "$env:SystemRoot\System32\chcp.com" 65001 *> $null
            [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
            $switched = $true
        } catch { $switched = $false }
    }

    try {
        Write-Host ''
        Write-Host $bar -ForegroundColor DarkCyan
        Write-Host ''
        foreach ($l in $art) {
            Write-Host $l -ForegroundColor Cyan
            if (-not $NoAnimation) { Start-Sleep -Milliseconds 26 }
        }
        Write-Host ''
        Write-Host '                       L 君 · 雄心工作室' -ForegroundColor White
        Write-Host '                        AMBITION STUDIO' -ForegroundColor DarkGray
        Write-Host ''
        Write-Host '                   CH340 驱动诊断 · 只读模式' -ForegroundColor DarkGray
        Write-Host ''
        Write-Host $bar -ForegroundColor DarkCyan
        Write-Host ''
        if (-not $NoAnimation) { Start-Sleep -Milliseconds 120 }
    } finally {
        if ($switched) {
            try {
                & "$env:SystemRoot\System32\chcp.com" $prevCP *> $null
                [Console]::OutputEncoding = [System.Text.Encoding]::GetEncoding($prevCP)
            } catch { }
        }
    }
}

# 记录 + 输出，避免「只打印不计数」导致总结漏项
function Add-Error($msg) { [void]$script:Errors.Add($msg); Write-Bad  $msg }
function Add-Warn($msg)  { [void]$script:Warns.Add($msg);  Write-Warn $msg }
function Add-Info($msg)  { [void]$script:Infos.Add($msg);  Write-Info $msg }

# ============================================================
# 基础查询封装
# ============================================================

# 设备属性缓存：按实例 ID 缓存「整包属性」
# 关键优化：一次 Get-PnpDeviceProperty（不带 -KeyName）取回全部属性，
# 而不是每个字段调一次。后者在真机上会反复刷进度条并拖慢一倍以上。
$script:PropCache = @{}

function Get-DevPropBag {
    param([string]$InstanceId)
    if (-not $InstanceId) { return @{} }
    if ($script:PropCache.ContainsKey($InstanceId)) { return $script:PropCache[$InstanceId] }

    $ProgressPreference = 'SilentlyContinue'
    $bag = @{}
    try {
        foreach ($p in @(Get-PnpDeviceProperty -InstanceId $InstanceId -ErrorAction Stop)) {
            if ($p.KeyName) { $bag[$p.KeyName] = $p.Data }
        }
    } catch { }
    $script:PropCache[$InstanceId] = $bag
    return $bag
}

# 取单个属性；失败返回 $null（由调用方决定如何呈现「未知」）
function Get-DevProp {
    param([string]$InstanceId, [string]$Key)
    $bag = Get-DevPropBag -InstanceId $InstanceId
    if ($bag.ContainsKey($Key)) { return $bag[$Key] }
    return $null
}

# 设备显示名。注意：FriendlyName 对 Hub / 控制器常常为空，
# 必须回退到 DeviceDesc，否则拓扑判定会拿到实例 ID 而不是「通用 USB 集线器」。
function Get-DeviceLabel {
    param([string]$InstanceId)
    $n = Get-DevProp -InstanceId $InstanceId -Key 'DEVPKEY_Device_FriendlyName'
    if (-not $n) { $n = Get-DevProp -InstanceId $InstanceId -Key 'DEVPKEY_Device_DeviceDesc' }
    if (-not $n) { $n = $InstanceId }
    return $n
}

# CH34x 设备快照。关键：必须用 Get-PnpDevice 而非 Win32_PnPEntity，
# 因为后者不返回幽灵设备（Present=False 的历史残留），会漏掉「曾经装坏过」的痕迹。
function Get-Ch34Snapshot {
    $result = [pscustomobject]@{
        Source  = 'Get-PnpDevice'
        All     = @()
        Present = @()
        Phantom = @()
    }

    $raw = @()
    if (Get-Command Get-PnpDevice -ErrorAction SilentlyContinue) {
        $raw = @(Get-PnpDevice -ErrorAction SilentlyContinue |
                 Where-Object { $_.InstanceId -match 'VID_1A86' })
    } else {
        # 降级路径：Win32_PnPEntity 无 Present / Problem 属性，能力受限
        $result.Source = 'Win32_PnPEntity（降级）'
        $raw = @(Get-CimInstance Win32_PnPEntity -ErrorAction SilentlyContinue |
                 Where-Object { $_.DeviceID -match 'VID_1A86' } |
                 ForEach-Object {
                     [pscustomobject]@{
                         Status       = $(if ([int]$_.ConfigManagerErrorCode -eq 0) { 'OK' } else { 'Error' })
                         Class        = $_.PNPClass
                         FriendlyName = $_.Name
                         InstanceId   = $_.DeviceID
                         Present      = ([int]$_.ConfigManagerErrorCode -ne 45)
                         Problem      = "ConfigManagerErrorCode=$($_.ConfigManagerErrorCode)"
                     }
                 })
    }

    $result.All = @($raw)
    foreach ($d in $result.All) {
        # 防御：不同 PnpDevice 模块版本可能没有 Present 属性
        $isPresent = $true
        if ($d.PSObject.Properties['Present'])    { $isPresent = [bool]$d.Present }
        elseif ($d.PSObject.Properties['Status']) { $isPresent = ($d.Status -ne 'Unknown') }

        if ($isPresent) { $result.Present += $d } else { $result.Phantom += $d }
    }
    return $result
}

# 从注册表取「设备 -> COM 口」的权威映射。
# 比用正则从 FriendlyName 抓 COMxx 可靠：COM 号 >9 或名称被本地化时都不会猜错。
function Get-PortNameFromRegistry {
    param([string]$InstanceId)
    if (-not $InstanceId -or $InstanceId -notmatch '^USB\\') { return $null }
    $regPath = 'HKLM:\SYSTEM\CurrentControlSet\Enum\' + $InstanceId + '\Device Parameters'
    try {
        return (Get-ItemProperty -LiteralPath $regPath -Name 'PortName' -ErrorAction Stop).PortName
    } catch { return $null }
}

# 读取设备 Enum 注册表项下的单个值。
# ConfigFlags / UpperFilters / HardwareID 这些关键信息只存在于注册表，
# DEVPKEY 里拿不全（尤其 ConfigFlags 直接指示 FAILEDINSTALL）。
function Get-EnumRegValue {
    param([string]$InstanceId, [string]$Name)
    if (-not $InstanceId -or $InstanceId -notmatch '^USB\\') { return $null }
    try {
        $p = Get-ItemProperty -LiteralPath ("HKLM:\SYSTEM\CurrentControlSet\Enum\" + $InstanceId) -Name $Name -ErrorAction Stop
        return $p.$Name
    } catch { return $null }
}

# 沿父设备链向上追溯，用于判断「主板直出」还是「经 Hub 级联」
function Get-ParentChain {
    param([string]$InstanceId, [int]$MaxDepth = 3)
    $chain = @()
    $cur = $InstanceId
    for ($i = 0; $i -lt $MaxDepth; $i++) {
        $parent = Get-DevProp -InstanceId $cur -Key 'DEVPKEY_Device_Parent'
        if ($parent -is [array]) { $parent = $parent[0] }
        if (-not $parent) { break }

        $pName = Get-DeviceLabel -InstanceId $parent
        $chain += [pscustomobject]@{ InstanceId = $parent; Name = $pName }
        $cur = $parent
    }
    return $chain
}

# 时间字符串 -> DateTime；无法解析返回 $null，绝不抛异常
function Convert-ToDate {
    param($Value)
    if ($null -eq $Value) { return $null }
    if ($Value -is [datetime]) { return $Value }
    $d = [datetime]::MinValue
    if ([datetime]::TryParse([string]$Value,
            [Globalization.CultureInfo]::InvariantCulture,
            [Globalization.DateTimeStyles]::None, [ref]$d)) { return $d }
    return $null
}

# 把属性值格式化成一行可读文本。
# 关键：DEVPKEY / 注册表里的多字符串值在 PowerShell 中是 string[]，
# 直接插值只会得到 "System.String[]" —— AI 拿到这个等于没有信息，必须展开。
function Format-PropValue {
    param($Value)
    if ($null -eq $Value) { return '(null)' }
    if ($Value -is [string]) { return $Value }
    if ($Value -is [System.Array]) {
        if ($Value.Count -eq 0) { return '(empty)' }
        if ($Value[0] -is [byte]) {
            $head = ($Value | Select-Object -First 16 | ForEach-Object { ([byte]$_).ToString('x2') }) -join ' '
            $more = $(if ($Value.Count -gt 16) { " … (共 $($Value.Count) 字节)" } else { '' })
            return "byte[$($Value.Count)]: $head$more"
        }
        return ($Value -join ' | ')
    }
    return [string]$Value
}

# 把 setupapi 的 "Device Status: 0x01806400 [0x01 - 0xc0000493]" 翻译成可判断的形式。
# 0x01806400 含 DN_STARTED(0x400) + DN_DRIVER_LOADED(0x2000)，是正常态；
# 不解释就会被人当成错误码。未收录的位组合只报告原始值，不做臆测。
function Format-DeviceStatus {
    param([string]$Line)
    if ($Line -match 'Device Status:\s*0x([0-9A-Fa-f]{8})\s*\[0x([0-9A-Fa-f]+)\s*-\s*0x([0-9A-Fa-f]+)\]') {
        $flags   = [Convert]::ToInt64($Matches[1], 16)
        $codeSeg = [Convert]::ToInt64($Matches[2], 16)
        $status  = $Matches[3]
        $started = [bool]($flags -band 0x00000400)
        $loaded  = [bool]($flags -band 0x00002000)
        $verdict = $(if ($started -and $loaded -and $codeSeg -eq 1) { '正常：已启动、驱动已加载' } else { '需关注：未完全启动' })
        return ("0x{0}  started={1} driverLoaded={2} codeSegment=0x{3:x} ntstatus=0x{4}  → {5}" -f $Matches[1], $started, $loaded, $codeSeg, $status, $verdict)
    }
    return $Line.Trim()
}

# ============================================================
# 启动画面（终端专属，必须放在 Start-Transcript 之前，以免写进日志）
# ============================================================
# 动画与 -NoPause 解耦：BAT 固定传 -NoPause 以避免双重暂停，
# 但双击运行时仍应看到完整的启动画面。
if (-not $NoLogo) { Show-Logo }

# ============================================================
# 日志（写入失败不致命）
# ============================================================
$TranscriptionOn = $false
$logFile = $null
try {
    if (-not (Test-Path -LiteralPath $LogDir)) {
        New-Item -ItemType Directory -Path $LogDir -Force -ErrorAction Stop | Out-Null
    }
    $stamp   = Get-Date -Format 'yyyyMMdd_HHmmss'
    $logFile = Join-Path $LogDir "CH340_Report_$stamp.txt"
    Start-Transcript -Path $logFile -Force -ErrorAction Stop | Out-Null
    $TranscriptionOn = $true
} catch {
    $logFile = $null
}

$SectionTotal = 9
# 悲观初值：若脚本中途异常退出，返回 3，而不是让调用方误以为"检测通过"
$exitCode = 3

try {
    # ========================================================
    # 报告头
    # ========================================================
    Write-Host '========================================' -ForegroundColor Cyan
    Write-Host '  CH340 驱动诊断报告（只读检测）'          -ForegroundColor Cyan
    Write-Host "  时间: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" -ForegroundColor Cyan
    Write-Host '========================================' -ForegroundColor Cyan
    if (-not $TranscriptionOn) {
        Write-Warn "日志写入失败，本次仅屏幕输出（$LogDir 不可写？）"
    }

    # ========================================================
    # 1. 运行环境
    # ========================================================
    Write-Section 1 $SectionTotal '运行环境'
    $os = $null
    try { $os = Get-CimInstance Win32_OperatingSystem -ErrorAction Stop } catch { }

    # 终端摘要（一行）
    $osBrief = $(if ($os) { "$($os.Caption) $($os.BuildNumber) · $($os.OSArchitecture)" } else { '系统信息读取失败' })
    Write-Host "  $osBrief · PowerShell $($PSVersionTable.PSVersion)"

    # 详情进日志
    if ($os) {
        Write-Field '系统版本' $os.Caption
        Write-Field '版本号'   "$($os.Version) (Build $($os.BuildNumber))"
        Write-Field '架构'     $os.OSArchitecture
    } else {
        Write-Field '系统版本' '(读取失败)'
    }
    Write-Field 'PowerShell' $PSVersionTable.PSVersion

    if ($script:IsAdmin) {
        Write-Ok '管理员权限，检测项完整'
    } else {
        Add-Info '非管理员运行：签名与测试签名模式两项将标记「未知」（不代表异常）'
    }

    # ========================================================
    # 2. 在用设备
    # ========================================================
    Write-Section 2 $SectionTotal '在用设备（当前已连接）'
    $snap = Get-Ch34Snapshot
    if ($snap.All.Count -gt 0) {
        Write-Host "  共 $($snap.All.Count) 条记录（在用 $($snap.Present.Count) / 历史 $($snap.Phantom.Count)）"
    }
    Add-Detail "  枚举来源: $($snap.Source)   命中总数: $($snap.All.Count)  （在用 $($snap.Present.Count) / 幽灵 $($snap.Phantom.Count)）"

    # 只对常见问题码给出中文解释；未收录的保留 CM_PROB 原名，不做臆测
    $probMap = @{
        'CM_PROB_NONE'                       = '正常'
        'CM_PROB_PHANTOM'                    = '幽灵设备：当前未连接，仅为历史残留记录'
        'CM_PROB_DISABLED'                   = '设备已被禁用'
        'CM_PROB_NEED_RESTART'               = '需要重启才能生效'
        'CM_PROB_REINSTALL'                  = '需要重装驱动'
        'CM_PROB_REGISTRY'                   = '注册表配置信息损坏'
        'CM_PROB_FAILED_START'               = '设备无法启动（驱动不匹配 / 供电不足 / 硬件故障）'
        'CM_PROB_FAILED_INSTALL'             = '驱动安装未完成'
        'CM_PROB_FAILED_ADD'                 = '驱动加载失败'
        'CM_PROB_FAILED_POST_START'          = '设备启动后报告失败（多见于硬件 / 线材 / 供电）'
        'CM_PROB_DRIVER_FAILED_LOAD'         = '驱动加载失败（签名或文件损坏）'
        'CM_PROB_DRIVER_FAILED_PRIOR_UNLOAD' = '驱动加载失败：旧驱动未能卸载'
        'CM_PROB_FAILED_DRIVER_ENTRY'        = '驱动入口加载失败（常见于数字签名验证不通过，即设备管理器「代码 52」）'
        'CM_PROB_DEVICE_NOT_THERE'           = '设备已不存在'
    }

    if ($snap.Present.Count -eq 0) {
        if ($snap.All.Count -eq 0) {
            Add-Warn '未检测到任何 CH340/CH34x 设备，也无历史记录'
            Write-Info '可能原因：数据线无数据引脚（仅充电线）/ USB 口接触不良 / 芯片未供电或损坏'
            Write-Info '排查顺序：换一根确认能传数据的线 → 换主板后置 USB 口 → 换一块已知正常的板子'
        } else {
            Add-Warn "全部 $($snap.All.Count) 条 CH340 记录均为幽灵设备，当前没有任何一个真实连接"
            Write-Info '若板子已插上却查不到：优先检查数据线与供电，而非驱动'
        }
    } else {
        foreach ($dev in $snap.Present) {
            $name = $(if ($dev.FriendlyName) { $dev.FriendlyName } else { $dev.InstanceId })
            $devPid = $null
            if ($dev.InstanceId -match 'PID_([0-9A-Fa-f]{4})') { $devPid = $Matches[1].ToUpper() }
            $model = switch ($devPid) {
                '7523'  { 'CH340' }
                '5523'  { 'CH341' }
                '7522'  { 'CH342' }
                '55D3'  { 'CH343' }
                '55D4'  { 'CH9102' }
                default { "PID_$devPid" }
            }

            $ver   = Get-DevProp $dev.InstanceId 'DEVPKEY_Device_DriverVersion'
            $date  = Get-DevProp $dev.InstanceId 'DEVPKEY_Device_DriverDate'
            $prov  = Get-DevProp $dev.InstanceId 'DEVPKEY_Device_DriverProvider'
            $loc   = Get-DevProp $dev.InstanceId 'DEVPKEY_Device_LocationInfo'
            $com   = Get-PortNameFromRegistry $dev.InstanceId
            $infP  = Get-DevProp $dev.InstanceId 'DEVPKEY_Device_DriverInfPath'
            $svcN  = Get-DevProp $dev.InstanceId 'DEVPKEY_Device_Service'
            $instD = Get-DevProp $dev.InstanceId 'DEVPKEY_Device_InstallDate'
            $arrD  = Get-DevProp $dev.InstanceId 'DEVPKEY_Device_LastArrivalDate'
            $hwid  = Get-EnumRegValue $dev.InstanceId 'HardwareID'
            $upper = Get-EnumRegValue $dev.InstanceId 'UpperFilters'
            $cfg   = Get-EnumRegValue $dev.InstanceId 'ConfigFlags'

            $prob    = $dev.Problem
            $hasProb = ($prob -and $prob -ne 'CM_PROB_NONE')

            # ── 终端摘要：一台设备一行 ──
            $stateTxt = $(if ($hasProb) { $prob } else { $dev.Status })
            Write-Host ("  · {0}   {1}   {2}   {3}" -f `
                $name, $stateTxt, `
                $(if ($ver) { "驱动 $ver" } else { '驱动未知' }), `
                $(if ($com) { $com } else { '无端口' }))

            # ── 详情：只进日志 ──
            Add-Detail ''
            Add-Detail "  ── $name"
            Write-Field '型号'      $model
            Write-Field '实例ID'    $dev.InstanceId
            Write-Field '状态'      $dev.Status

            if ($hasProb) {
                $desc = $(if ($probMap.ContainsKey($prob)) { $probMap[$prob] } else { "（未收录解释，原始值：$prob）" })
                Add-Error "$name → $prob : $desc"
            } else {
                Add-Detail '  [OK] 设备状态正常，无问题码'
            }

            Write-Field '驱动版本'   $ver
            Write-Field '驱动日期'   $date
            Write-Field '驱动提供者' $prov
            Write-Field '驱动 INF'   $infP
            Write-Field '驱动服务'   $svcN
            Write-Field '硬件 ID'    (@($hwid) -join ' ')
            Write-Field '上层过滤'   (@($upper) -join ' ')
            Write-Field '物理位置'   $loc
            Write-Field 'COM 口'     $com
            Write-Field '安装时间'   $instD
            Write-Field '最近插入'   $arrD

            # ConfigFlags 是注册表层面的「设备状态标记」，比翻日志更快定位安装失败
            if ($null -ne $cfg) {
                $cfgInt   = [int]$cfg
                $cfgFlags = @()
                if ($cfgInt -band 0x01) { $cfgFlags += 'DISABLED（设备被禁用）' }
                if ($cfgInt -band 0x02) { $cfgFlags += 'REMOVED（已不在位）' }
                if ($cfgInt -band 0x20) { $cfgFlags += 'REINSTALL（需重装驱动）' }
                if ($cfgInt -band 0x40) { $cfgFlags += 'FAILEDINSTALL（安装失败）' }
                if ($cfgFlags.Count -gt 0) {
                    Add-Error "ConfigFlags=$cfgInt → $($cfgFlags -join ' / ')"
                } else {
                    Write-Field '配置标志' "$cfgInt（正常）"
                }
            }

            if ($dev.Status -ne 'OK' -and -not $hasProb) {
                Add-Warn "$name → 状态为 $($dev.Status)，但未报告问题码，建议重启后再测"
            }
        }
    }

    # 当前在用设备的实例 ID 集合：后续用来判断"某条历史问题是否与现在这块板子有关"
    $presentIds = @($snap.Present | ForEach-Object { $_.InstanceId.ToUpperInvariant() })

    # ========================================================
    # 3. 幽灵设备
    # ========================================================
    Write-Section 3 $SectionTotal '幽灵设备（历史残留，当前未连接）'
    if ($snap.Phantom.Count -eq 0) {
        Write-Ok '无历史残留记录'
    } else {
        # 终端：数量 + 端口名摘要
        $phantomNames = @($snap.Phantom | ForEach-Object {
            if ($_.FriendlyName -match '\((COM\d+)\)') { $Matches[1] } else { $_.InstanceId }
        })
        $head = @($phantomNames | Select-Object -First 5)
        $more = $(if ($phantomNames.Count -gt 5) { " 等 $($phantomNames.Count) 个" } else { '' })
        Write-Host "  $($snap.Phantom.Count) 条：$($head -join ' / ')$more"
        Write-Info '历史记录，当前未连接，不影响使用；明细见日志'

        # 详情
        Add-Detail ''
        Add-Detail "  幽灵设备明细（Present=False，共 $($snap.Phantom.Count) 条）:"
        foreach ($dev in $snap.Phantom) {
            $nm = $(if ($dev.FriendlyName) { $dev.FriendlyName } else { $dev.InstanceId })
            Add-Detail "    · $nm   InstanceId=$($dev.InstanceId)"
        }
        Add-Detail '  说明：幽灵设备本身无害，但会让「设备管理器里明明有 X 个 CH340」与实际连接数不符'
        Add-Detail '  清理：设备管理器 → 查看 → 显示隐藏的设备 → 卸载灰色条目'
    }

    # ========================================================
    # 4. 驱动时效
    # ========================================================
    Write-Section 4 $SectionTotal '驱动时效'
    Add-Detail '  阈值：CH341SER 版本线 3.4=2014 / 3.5=2020 / 3.8=2022 / 3.9=2023 / 4.0=2026，最终以官网最新版为准'

    $checkedAny = $false
    # 供结论段使用：记录最老的驱动年龄，用来判断"值不值得现在动它"
    $script:MaxDriverAge = 0
    $script:OldestDriver  = $null
    foreach ($dev in $snap.Present) {
        $rawDate = Get-DevProp $dev.InstanceId 'DEVPKEY_Device_DriverDate'
        $ver     = Get-DevProp $dev.InstanceId 'DEVPKEY_Device_DriverVersion'
        $dt      = Convert-ToDate $rawDate
        $nm      = $(if ($dev.FriendlyName) { $dev.FriendlyName } else { $dev.InstanceId })

        if (-not $dt) {
            Add-Warn "$nm → 驱动日期未知，无法判断时效"
            continue
        }
        $checkedAny = $true

        $ageYears = [int][math]::Floor(((Get-Date) - $dt).TotalDays / 365)
        if ($ageYears -gt $script:MaxDriverAge) {
            $script:MaxDriverAge = $ageYears
            $script:OldestDriver  = "$ver / $($dt.ToString('yyyy-MM-dd'))"
        }

        if ($ageYears -ge 8) {
            Add-Warn "$nm → 驱动 $ver 已是 $ageYears 年前（$($dt.ToString('yyyy-MM-dd'))）"
            Add-Detail '       老驱动与新芯片组 / Win11 24H2 及以上存在兼容风险，是「偶发掉线、烧录中断」的常见成因'
        } elseif ($ageYears -ge 4) {
            Write-Host "  [!]  驱动 $ver 约 $ageYears 年前，偏旧但通常可用"
        } else {
            Write-Ok "驱动 $ver，约 $ageYears 年前"
        }
    }
    if (-not $checkedAny -and $snap.Present.Count -gt 0) {
        Add-Warn '未能读取任一在用设备的驱动日期'
    }

    # 驱动二进制清点：drivers 目录里有几份 CH34*。
    # 正常只需 1 份（服务 ImagePath 指向的那个）。多份是"装了新版仍走旧版"的常见物证，
    # 也是历史卸载失败（setupapi 里那条 Error uninstalling OEM INF）的直接后果。
    $drvRoot = Join-Path $sysRoot 'System32\drivers'
    $drvList = @(Get-ChildItem -LiteralPath $drvRoot -Filter 'CH34*' -File -ErrorAction SilentlyContinue)
    if ($drvList.Count -eq 0) {
        Add-Warn 'drivers 目录里未找到任何 CH34* 驱动文件（服务将无法启动）'
    } elseif ($drvList.Count -eq 1) {
        Write-Ok "驱动文件 $($drvList[0].Name)（1 份，正常）"
        Add-Detail ("     FileVersion=$($drvList[0].VersionInfo.FileVersion)  修改时间=$($drvList[0].LastWriteTime.ToString('yyyy-MM-dd'))")
    } else {
        Add-Warn "drivers 目录里有 $($drvList.Count) 份 CH34 驱动文件（正常只需 1 份）"
        $script:DriversFileCount = $drvList.Count
        foreach ($f in $drvList) {
            Add-Detail ("      - {0,-16} FileVersion={1,-10} {2}" -f $f.Name, $f.VersionInfo.FileVersion, $f.LastWriteTime.ToString('yyyy-MM-dd'))
        }
        Add-Detail '  多份多为历史卸载残留，一般不影响使用；但会让「当前到底用哪个版本」难以判断，也是升级后行为没变的常见原因'
    }

    # ========================================================
    # 5. 已安装驱动包
    # ========================================================
    Write-Section 5 $SectionTotal '已安装驱动包（pnputil，普通权限可读）'
    $pkgCount = 0
    try {
        $rawPnp = & pnputil /enum-drivers 2>&1
        if ($LASTEXITCODE -ne 0) { throw "pnputil 返回 $LASTEXITCODE" }

        # 按空行切块；不依赖具体字段顺序
        $blocks = @(); $cur = @()
        foreach ($line in $rawPnp) {
            if ($line -match '^\s*$') { if ($cur.Count) { $blocks += ,$cur; $cur = @() } }
            else { $cur += $line }
        }
        if ($cur.Count) { $blocks += ,$cur }

        # 整块原样输出，不再按字段名筛选。
        # 理由：① 中英文系统的字段名不同（「类名」vs「类名称」），筛选必漏行；
        #       ② AI 分析要的是完整块，筛过的摘要会丢证据。
        foreach ($blk in $blocks) {
            $joined = ($blk -join [Environment]::NewLine)
            if ($joined -notmatch 'ch34|CH34|wch|WCH|沁恒') { continue }
            $pkgCount++
            $script:PnpCh34Blocks += ,$blk

            # 终端：只报包名与版本
            $pkgName = ''; $pkgVer = ''
            foreach ($line in $blk) {
                if (-not $pkgName -and $line -match 'oem\d+\.inf') { $pkgName = $Matches[0] }
                if (-not $pkgVer  -and $line -match '(\d+\.\d+\.\d+\.\d+)') { $pkgVer = $Matches[1] }
            }
            Write-Host ("  · {0}   {1}" -f $(if ($pkgName) { $pkgName } else { "包 #$pkgCount" }), $(if ($pkgVer) { $pkgVer } else { '(版本未知)' }))

            # 详情：整块原文进日志
            Add-Detail ''
            Add-Detail "  ── 驱动包 #$pkgCount"
            foreach ($line in $blk) {
                if ($line.Trim()) { Add-Detail "     $($line.Trim())" }
            }
        }

        if ($pkgCount -eq 0) {
            Add-Error '未检测到任何 CH34x 驱动包（oem*.inf 列表中没有 ch341ser.inf）'
            Add-Detail '  官方下载：https://www.wch.cn/downloads/CH341SER_EXE.html'
        } else {
            Add-Detail "  共 $pkgCount 个 CH34x 驱动包。多个版本并存时系统按匹配度选择，可能出现「装了新版仍走旧版」"
        }
    } catch {
        Write-Warn "pnputil 枚举失败：$($_.Exception.Message)"
        Write-Info '可改用：设备管理器 → 端口属性 → 驱动程序 → 驱动程序详细信息'
    }

    # ========================================================
    # 6. 驱动安装历史（setupapi.dev.log）
    # ========================================================
    Write-Section 6 $SectionTotal '驱动安装历史（setupapi.dev.log）'
    $setupLog = Join-Path $sysRoot 'INF\setupapi.dev.log'

    if (-not (Test-Path -LiteralPath $setupLog)) {
        Write-Info '未找到 setupapi.dev.log，跳过本节'
    } else {
        $fi = Get-Item -LiteralPath $setupLog -ErrorAction SilentlyContinue
        if ($fi) {
            $kb = [math]::Round($fi.Length / 1KB, 0)
            Add-Detail "  日志: $setupLog  ($kb KB, 最后写入 $($fi.LastWriteTime))"
        }

        # ① 最近安装事务：以「>>>  [」为块首切分。
        #    必须排除「>>>  Section start」，否则每条事务会被拆成两段、列表里一半是噪音。
        $tail = @(Get-Content -LiteralPath $setupLog -Tail 2000 -ErrorAction SilentlyContinue)

        $gblocks = @(); $gcur = $null
        foreach ($line in $tail) {
            if ($line -match '^>>>\s*\[') {
                if ($gcur) { $gblocks += ,$gcur }
                $gcur = New-Object System.Collections.ArrayList
                [void]$gcur.Add($line)
            } elseif ($gcur) { [void]$gcur.Add($line) }
        }
        if ($gcur) { $gblocks += ,$gcur }

        # 优先展示与 CH34x 相关的事务：真实日志里混有大量 FTDI / 蓝牙 / 存储设备噪音，
        # 直接取「最近 8 个」会让报告一半以上与本工具无关。
        $ch34Blocks = @($gblocks | Where-Object { (($_ -join "`n") -match 'VID_1A86|ch34|CH34') })
        if ($ch34Blocks.Count -gt 0) {
            $recent = @($ch34Blocks | Select-Object -Last 5)
            # 附录输出最近 3 个原始块，够 AI 还原一次完整安装过程
            $script:SetupApiCh34Blocks = @($ch34Blocks | Select-Object -Last 3)
            Add-Detail "  最近 $($recent.Count) 个与 CH34x 相关的安装事务："
        } else {
            $recent = @($gblocks | Select-Object -Last 5)
            Add-Detail "  未找到 CH34x 相关事务，改为显示最近 $($recent.Count) 个其它设备事务："
        }
        foreach ($blk in $recent) {
            $head = (($blk | Select-Object -First 1) -replace '^>>>\s*', '')
            Add-Detail "    · $head"

            # 时间戳：判断"什么时候装的"，是还原经过的关键
            foreach ($sl in @($blk | Where-Object { $_ -match 'Section start\s+(\S+\s+\S+)' })) {
                if ($sl -match 'Section start\s+(\S+\s+\S+)') {
                    Add-Detail "        时间  $($Matches[1])"
                    break
                }
            }
            # 非零退出码：DIF 阶段真正失败的证据。
            # 必须排除 0xE000020E（ERROR_DI_DO_DEFAULT）——它表示"交默认安装器处理"，是正常返回；
            # 把它当失败会让人以为驱动装坏了。另外 setupapi 里 exit 的右括号常写成 '}'，正则要兼容。
            $failCount = 0
            foreach ($el in @($blk)) {
                if ($el -match 'exit\(0x([0-9A-Fa-f]{8})[\)\}]') {
                    $code = $Matches[1].ToUpperInvariant()
                    if ($code -eq '00000000' -or $code -eq 'E000020E') { continue }
                    Add-Detail "        非零退出  $($el.Trim())"
                    $failCount++
                }
            }
            if ($failCount -eq 0) {
                Add-Detail '        阶段返回  均为成功或 ERROR_DI_DO_DEFAULT（正常）'
            }

            # Device Status 是位标志，不翻译就会把 0x01806400（正常）误读成错误码
            foreach ($dl in @($blk | Where-Object { $_ -match 'Device Status:\s*0x' })) {
                Add-Detail "        状态  $(Format-DeviceStatus $dl)"
            }

            # 事务最终结果，比逐行推断可靠
            foreach ($rl in @($blk | Where-Object { $_ -match '\[Exit status:' })) {
                if ($rl -match '\[Exit status:\s*(\w+)\]') {
                    $st = $Matches[1]
                    Add-Detail "        结果  $st"
                }
            }
        }
        Write-Host "  共 $($recent.Count) 个安装事务；逐条时间戳 / 退出码 / 原文见日志" -ForegroundColor DarkGray

        # ② 失败标记：默认全文扫描。
        #    只扫尾部会漏掉较早的 Needs Reinstall —— 实测该记录位于 491 KB 日志的靠前位置。
        $bigFile = ($fi -and $fi.Length -gt 20MB)
        $reinstallHits = @()
        $errorHits     = @()

        if ($bigFile) {
            foreach ($line in $tail) {
                if ($line -match 'Needs Reinstall:\s*(\S+)') { $reinstallHits += $Matches[1] }
                if ($line -match '^\s*!!!\s*(.+)$')         { $errorHits     += $Matches[1].Trim() }
            }
            Write-Info '日志超过 20 MB，仅扫描尾部 2000 行（可能漏掉较早记录）'
        } else {
            $ProgressPreference = 'SilentlyContinue'
            $hits = @(Select-String -LiteralPath $setupLog -ErrorAction SilentlyContinue `
                        -Pattern 'Needs Reinstall:\s*(\S+)', '^\s*!!!\s*(.+)$')
            foreach ($h in $hits) {
                $ln = $h.Line
                if ($ln -match 'Needs Reinstall:\s*(\S+)')  { $reinstallHits += $Matches[1] }
                elseif ($ln -match '^\s*!!!\s*(.+)$')       { $errorHits     += $Matches[1].Trim() }
            }
            # 附录用：带行号的原始命中，便于对照原日志定位
            $script:HitLines = @($hits | Select-Object -Last 12 | ForEach-Object {
                "L$($_.LineNumber): $($_.Line.Trim())"
            })
        }

        $script:ReinstallAll     = @()
        $script:ReinstallRelated = @()
        $script:ErrMarkCount     = 0

        if ($reinstallHits.Count -gt 0) {
            $uniq    = @($reinstallHits | Sort-Object -Unique)
            # 关键判断：这些实例里有没有就是你现在插着的那块板子。
            # 有 → 真要处理；没有 → 只是以前插过的设备留下的痕迹，不用管。
            $related = @($uniq | Where-Object { $presentIds -contains $_.ToUpperInvariant() })
            $script:ReinstallAll     = $uniq
            $script:ReinstallRelated = $related

            if ($related.Count -eq 0) {
                Add-Warn "安装日志里有 $($uniq.Count) 个实例被标记 Needs Reinstall，但都不是当前在用的设备"
            } else {
                Add-Warn "安装日志里有 $($related.Count) 个当前在用设备被标记 Needs Reinstall"
            }
            foreach ($u in $uniq) {
                $tag = $(if ($presentIds -contains $u.ToUpperInvariant()) { '   ← 当前在用设备' } else { '   （历史设备，已拔掉）' })
                Add-Detail "      - $u$tag"
            }
            if ($related.Count -eq 0) {
                Write-Info '说明：这些是以前插过的板子留下的记录，与现在这块无关，不需要处理'
            } else {
                Write-Info '处理方式：设备管理器 → 卸载该设备（勾选「删除驱动程序软件」）→ 重新插拔让它重装'
            }
        }

        if ($errorHits.Count -gt 0) {
            $uniqErr = @($errorHits | Sort-Object -Unique)
            $script:ErrMarkCount = $uniqErr.Count
            Add-Warn "安装日志里有 $($uniqErr.Count) 处 !!! 错误标记（历史记录）"
            foreach ($e in @($uniqErr | Select-Object -Last 5)) {
                Add-Detail "      - $e"
            }
            Write-Info '这类错误多来自以前卸载 / 重装驱动时的失败尝试，无法对应到具体设备；若当前设备状态正常，可以不管'
        }
        if ($reinstallHits.Count -eq 0 -and $errorHits.Count -eq 0) {
            Write-Ok '安装日志中未发现 Needs Reinstall 或 !!! 错误'
        }
    }

    # ========================================================
    # 7. 挂载拓扑
    # ========================================================
    Write-Section 7 $SectionTotal '挂载拓扑（主板直出 / 经 Hub 级联）'
    Write-Info 'CH340 经外置 Hub 级联时供电与枚举稳定性都会下降，是「偶发掉线」的高发原因'

    if ($snap.Present.Count -eq 0) {
        Write-Info '无在用设备，跳过'
    } else {
        foreach ($dev in $snap.Present) {
            $nm = $(if ($dev.FriendlyName) { $dev.FriendlyName } else { $dev.InstanceId })
            Write-Host "  ── $nm" -ForegroundColor Cyan

            $chain = @(Get-ParentChain -InstanceId $dev.InstanceId -MaxDepth 3)
            if ($chain.Count -eq 0) {
                Write-Info '无法读取父设备链（PnpDevice 模块不可用或权限不足）'
                continue
            }

            $depth = 0
            foreach ($p in $chain) {
                $depth++
                $indent = '    ' + ('  ' * ($depth - 1)) + '└ '
                Write-Host "$indent$($p.Name)"
            }

            # 沿整条父链统计 Hub 层级。
            # 不能只看 chain[0].Name：FriendlyName 对 Hub 往往为空，必须靠 Get-DeviceLabel
            # 回退到 DeviceDesc 才拿得到「通用 USB 集线器」这样的名字。
            $hubHops = @($chain | Where-Object {
                $_.InstanceId -notmatch '^USB\\ROOT_HUB' -and
                $_.InstanceId -match '^USB\\' -and
                $_.Name -match '集线器|Hub|hub'
            })
            $hasSuperSpeed = @($hubHops | Where-Object { $_.Name -match 'SuperSpeed|USB 3' }).Count -gt 0

            if ($hubHops.Count -eq 0) {
                Write-Ok '直连根集线器 / 控制器，无外置 Hub 级联（拓扑最优）'
            } else {
                $hubType = $(if ($hasSuperSpeed) { 'USB 3.x Hub' } else { 'USB 2.0 Hub' })
                Add-Info "经 $($hubHops.Count) 层 $hubType 级联（最近一层：$($hubHops[0].Name)）"
                Write-Info '若出现掉线 / 枚举失败，优先改为直连主板后置 USB 口，排除 Hub 供电因素'
            }
        }
    }

    Add-Detail ''
    Add-Detail '  USB 控制器（原始名称，仅作参考，不做 2.0/3.x 数量统计）:'
    $ctrls = @(Get-CimInstance Win32_USBController -ErrorAction SilentlyContinue)
    if ($ctrls.Count -eq 0) {
        Add-Detail '    (读取失败)'
    } else {
        foreach ($c in $ctrls) { Add-Detail "    · $($c.Name)" }
    }

    # ========================================================
    # 8. 系统安全策略
    # ========================================================
    Write-Section 8 $SectionTotal '系统安全策略'

    # --- 8.1 测试签名模式 ---
    # 修复点：bcdedit 在 testsigning 关闭时根本不输出该字段。
    # 原实现无条件调用 $tsLine.ToString()，$null 时抛异常并被误报成「需管理员权限」。
    $tsState = 'unknown'
    if (-not $script:IsAdmin) {
        $tsState = 'needadmin'
    } else {
        try {
            $bcd = & bcdedit /enum 2>&1
            if ($LASTEXITCODE -eq 0 -and $bcd) {
                $tsLine = @($bcd | Where-Object { $_ -match 'testsigning' }) | Select-Object -First 1
                if (-not $tsLine) {
                    $tsState = 'off'                       # 无该字段 = 未开启
                } elseif ($tsLine -match 'Yes|On|是|开') {
                    $tsState = 'on'
                } else {
                    $tsState = 'off'
                }
            }
        } catch { $tsState = 'unknown' }
    }

    switch ($tsState) {
        'on'        { Add-Warn '测试签名模式已开启（testsigning=Yes）：系统不校验驱动签名，存在安全风险' }
        'off'       { Write-Ok '测试签名模式未开启（驱动需有效签名才能加载）' }
        'needadmin' { Write-Info '测试签名模式：需要管理员权限，已跳过（跳过不等于异常）' }
        default     { Write-Info '测试签名模式：读取失败，状态未知' }
    }

    # --- 8.2 Secure Boot ---
    # 优先读注册表：非管理员可读，且不会像 Confirm-SecureBootUEFI 那样抛
    # terminating error（后者会被 Start-Transcript 记成 "PS>TerminatingError" 污染日志）。
    $sbState = 'unknown'
    try {
        $sbKey = 'HKLM:\SYSTEM\CurrentControlSet\Control\SecureBoot\State'
        $sbVal = (Get-ItemProperty -LiteralPath $sbKey -Name UEFISecureBootEnabled -ErrorAction Stop).UEFISecureBootEnabled
        if ($null -ne $sbVal) { $sbState = $(if ([int]$sbVal -eq 1) { 'on' } else { 'off' }) }
    } catch { }

    if ($sbState -eq 'unknown') {
        try {
            $sb = Confirm-SecureBootUEFI -ErrorAction Stop
            $sbState = $(if ($sb) { 'on' } else { 'off' })
        } catch { }
    }

    switch ($sbState) {
        'on'    { Write-Info 'Secure Boot 已启用：未签名驱动会被拦截，需使用带 EV 签名的驱动（WCH 3.9+）' }
        'off'   { Write-Ok 'Secure Boot 已关闭' }
        default { Write-Info 'Secure Boot 状态未知（非 UEFI 启动 / 精简系统 / 权限不足）' }
    }

    # --- 8.3 安全软件（不止 Defender，覆盖第三方） ---
    $avFound = $false
    try {
        $avs = @(Get-CimInstance -Namespace 'root/SecurityCenter2' -ClassName AntiVirusProduct -ErrorAction Stop)
        foreach ($av in $avs) {
            $avFound = $true
            $rtOn  = [bool]($av.productState -band 0x1000)
            $state = $(if ($rtOn) { '实时保护 开' } else { '实时保护 关' })
            if ($rtOn) {
                Write-Info "$($av.displayName) — $state（安装 inf 时可能拦截，属正常现象）"
            } else {
                Write-Ok "$($av.displayName) — $state"
            }
        }
    } catch {
        Write-Info '无法枚举安全软件（SecurityCenter2 不可用）'
    }
    if (-not $avFound) {
        try {
            $mp = Get-MpComputerStatus -ErrorAction Stop
            $rt = $(if ($mp.RealTimeProtectionEnabled) { '开' } else { '关' })
            Write-Info "Windows Defender — 实时保护 $rt"
        } catch { }
    }

    # ========================================================
    # 9. COM 端口清单
    # ========================================================
    Write-Section 9 $SectionTotal 'COM 端口清单'
    $portNames = @()
    try { $portNames = @([System.IO.Ports.SerialPort]::GetPortNames() | Sort-Object) } catch { }

    Write-Host '  系统当前可用端口（SerialPort.GetPortNames）:' -ForegroundColor DarkGray
    if ($portNames.Count -eq 0) {
        Add-Warn '系统当前无任何 COM 端口'
    } else {
        foreach ($p in $portNames) { Write-Host "    · $p" }
    }

    Write-Host ''
    Write-Host '  CH340 端口映射（注册表设备 → 端口名，权威映射）:' -ForegroundColor DarkGray
    $mapped        = @()
    $mappedPresent = @()
    foreach ($dev in $snap.All) {
        $com = Get-PortNameFromRegistry $dev.InstanceId
        if (-not $com) { continue }
        $mapped += $com
        $flag = $(if ($dev.Present) { '在用' } else { '幽灵' })
        $nm   = $(if ($dev.FriendlyName) { $dev.FriendlyName } else { $dev.InstanceId })
        Write-Host ("    · {0,-8} {1}  {2}" -f $com, $flag, $nm)
        # 只有「在用」设备才参与下面的交叉校验：
        # 幽灵设备在注册表里留有 PortName 属于正常残留，不该报成「端口未枚举」。
        if ($dev.Present) { $mappedPresent += $com }
    }
    if ($mapped.Count -eq 0) {
        Write-Info '无 CH340 端口映射记录（设备未成功安装为串口时会出现此情况）'
    }
    if ($mapped.Count -gt 0 -and $mappedPresent.Count -eq 0) {
        Write-Info "注册表中的 $($mapped.Count) 条端口记录全部来自幽灵设备（历史残留），当前无真实串口"
    }

    # 交叉校验：在用设备有端口映射但系统枚举不到 → 端口未就绪或被独占
    $missing = @($mappedPresent | Where-Object { $portNames -notcontains $_ } | Sort-Object -Unique)
    if ($missing.Count -gt 0) {
        Add-Warn "在用设备的端口未被系统枚举：$($missing -join ', ')"
        Write-Info '常见原因：设备被禁用 / 端口被其他程序独占 / 设备刚插上尚未完成枚举'
    }

    # ========================================================
    # 总结
    # ========================================================
    Write-Host ''
    Write-Host '========================================' -ForegroundColor Cyan
    Write-Host '  诊断总结' -ForegroundColor Cyan
    Write-Host '========================================' -ForegroundColor Cyan

    if ($script:Errors.Count -gt 0)      { $exitCode = 2 }
    elseif ($script:Warns.Count -gt 0)   { $exitCode = 1 }
    else                                 { $exitCode = 0 }

    # ---------- 第一段：直接回答「能不能正常用」 ----------
    # 前面 9 节都是证据，这一段才是结论。新手只看得懂这一段也够用。
    $presentTotal = $snap.Present.Count
    $presentOkCnt = @($snap.Present | Where-Object { $_.Status -eq 'OK' }).Count
    $portUsable   = ($mappedPresent.Count -gt 0 -and $missing.Count -eq 0)

    Write-Host ''
    Write-Host '  ▍能不能正常用' -ForegroundColor Cyan
    Write-Host ''

    if ($presentTotal -eq 0) {
        Write-Host '  【现在没检测到设备】' -ForegroundColor Yellow
        Write-Host '  板子没插，或者插了但没被系统认出来。'
        Write-Host '  如果是后者，按这个顺序试：换一根确认能传数据的 USB 线（有些线只供电）'
        Write-Host '  → 换一个主板后置 USB 口 → 换一块已知能用的板子。驱动放到最后再怀疑。'
    }
    elseif ($script:Errors.Count -gt 0) {
        Write-Host '  【不能正常使用】' -ForegroundColor Red
        Write-Host '  设备有阻断性问题，按下面「阻断性问题」清单逐条处理。'
    }
    elseif ($presentOkCnt -eq $presentTotal -and $portUsable -and $script:Warns.Count -eq 0) {
        Write-Host '  【可以正常使用】' -ForegroundColor Green
        Write-Host '  设备、驱动、端口映射全部正常，没有发现问题。'
    }
    elseif ($presentOkCnt -eq $presentTotal -and $portUsable) {
        Write-Host '  【可以正常使用】' -ForegroundColor Green
        Write-Host "  设备状态正常，端口可用，现在就能烧录 / 通信。下面 $($script:Warns.Count) 条提示不影响当前使用。"
    }
    else {
        Write-Host '  【可能无法正常使用】' -ForegroundColor Yellow
        Write-Host '  设备状态或端口映射有异常，按下面的清单排查。'
    }

    # ---------- 阻断性问题清单（必须处理） ----------
    if ($script:Errors.Count -gt 0) {
        Write-Host ''
        Write-Host '  ▼ 阻断性问题' -ForegroundColor Red
        $i = 1
        foreach ($x in $script:Errors) { Write-Host "   $i. $x"; $i++ }
    }

    # ---------- 第二段：每条提示到底要不要紧 ----------
    if ($script:Warns.Count -gt 0) {
        Write-Host ''
        Write-Host '  ▍这几条提示要不要紧' -ForegroundColor Cyan
        $n = 0

        if ($script:MaxDriverAge -ge 8) {
            $n++
            Write-Host ''
            Write-Host "  $n. 驱动是 $($script:MaxDriverAge) 年前的（$($script:OldestDriver)）"
            if ($presentOkCnt -eq $presentTotal -and $portUsable) {
                Write-Host '     现在不用管。设备工作正常，老驱动只要还能用就不必去动它。'
                Write-Host '     只有当你真的遇到「烧录到一半断开」或「串口时有时无」时，才去官网换新版。'
            } else {
                Write-Host '     建议处理：设备当前状态已经不对，老驱动是常见原因之一。'
                Write-Host '     去 https://www.wch.cn/downloads/CH341SER_EXE.html 下载最新版覆盖安装。'
            }
        }

        if ($script:ReinstallAll.Count -gt 0) {
            $n++
            Write-Host ''
            Write-Host "  $n. 安装日志里 $($script:ReinstallAll.Count) 条「需要重装驱动」的记录"
            if ($script:ReinstallRelated.Count -eq 0) {
                Write-Host '     现在不用管。这些记录对应的都不是你现在插着的这块板子，'
                Write-Host '     是以前插过的设备留下的痕迹，不影响使用。'
            } else {
                Write-Host "     需要处理：其中 $($script:ReinstallRelated.Count) 条对应你现在插着的设备。"
                Write-Host '     做法：设备管理器 → 找到这个设备 → 右键卸载 → 勾选「删除驱动程序软件」'
                Write-Host '     → 拔掉再插上，让系统重新安装一遍。'
            }
        }

        if ($script:ErrMarkCount -gt 0) {
            $n++
            Write-Host ''
            Write-Host "  $n. 安装日志里 $($script:ErrMarkCount) 处安装错误"
            Write-Host '     现在不用管。这是以前卸载或重装驱动失败留下的记录，'
            Write-Host '     无法对应到具体设备；只要现在的设备状态正常，就与它无关。'
        }

        if ($script:DriversFileCount -gt 1) {
            $n++
            Write-Host ''
            Write-Host "  $n. drivers 目录里有 $($script:DriversFileCount) 份 CH34* 驱动文件"
            Write-Host '     现在不用管。正常只需要 1 份，多出来的是以前卸载没清干净的残留。'
            Write-Host '     它不直接影响使用，但会让人误判「到底在用哪个版本」，也是升级后行为没变的常见原因。'
        }

        # 兜底：只列上面确实没解释到的，避免把已解读的又重复一遍
        $rest = @($script:Warns | Where-Object {
            $w = $_
            -not (($w -match '已是 \d+ 年前|偏旧但通常可用') -or
                  ($w -match 'Needs Reinstall') -or
                  ($w -match '!!! 错误标记') -or
                  ($w -match '份 CH34.*驱动文件'))
        })
        if ($rest.Count -gt 0) {
            Write-Host ''
            Write-Host '  其余提示（详见对应章节）：' -ForegroundColor Yellow
            foreach ($x in $rest) { Write-Host "    · $x" -ForegroundColor DarkGray }
        }
    }

    Write-Host ''
    Write-Host "  统计：阻断性问题 $($script:Errors.Count) · 风险提示 $($script:Warns.Count) · 环境信息 $($script:Infos.Count)" -ForegroundColor DarkGray

    # ---------- 第三段：真出问题时的排查顺序 ----------
    Write-Host ''
    Write-Host '  ▍如果报告说「能正常用」但实际还是不行，按症状查' -ForegroundColor DarkGray
    Write-Host '    · 打不开端口       → 被别的软件占着（串口助手 / IDE / 另一个烧录窗口）' -ForegroundColor DarkGray
    Write-Host '    · 能打开但没数据   → 波特率不匹配 / TX-RX 接反 / 板子没上电 / 固件没在跑' -ForegroundColor DarkGray
    Write-Host '    · 烧录中途断开     → 先换 USB 线，再换主板后置口，最后才查驱动版本' -ForegroundColor DarkGray
    Write-Host '    · 时好时坏         → 换主板后置口，避开前置面板和 USB Hub' -ForegroundColor DarkGray

    # ========================================================
    # 附录：原始数据（供 AI 分析 / 深度排查）
    # ========================================================
    # 正文各节是「给人看的摘要」，本节是「给机器/日志看的原始证据」。
    # 所有值均未筛选、未改写，便于外部 AI 交叉验证。
    if (-not $NoAppendix) {
        Write-Host ''
        Write-Host '  详细原始数据已写入日志（终端从略）；把日志整份交给 AI 即可分析' -ForegroundColor DarkGray
        Add-Detail ''
        Add-Detail '========================================'
        Add-Detail '  附录：原始数据（供 AI 分析 / 深度排查）'
        Add-Detail '  人可跳过本节；要让 AI 判断问题时，把本节到文末整段复制过去'
        Add-Detail '========================================'

        # ---- A. 环境 ----
        Add-Detail ''
        Add-Detail '[A] 环境'
        Add-Detail "  OS.Caption    = $(if ($os) { $os.Caption } else { '(unknown)' })"
        Add-Detail "  OS.Version    = $(if ($os) { $os.Version } else { '(unknown)' })"
        Add-Detail "  OS.Build      = $(if ($os) { $os.BuildNumber } else { '(unknown)' })"
        Add-Detail "  OS.Arch       = $(if ($os) { $os.OSArchitecture } else { '(unknown)' })"
        Add-Detail "  PowerShell    = $($PSVersionTable.PSVersion)"
        Add-Detail "  IsAdmin       = $($script:IsAdmin)"
        Add-Detail "  UICulture     = $([Globalization.CultureInfo]::CurrentUICulture.Name)"
        Add-Detail "  ConsoleCP     = $([Console]::OutputEncoding.CodePage)"
        Add-Detail "  EnumerSource  = $($snap.Source)"

        # ---- B. 设备全部属性 ----
        Add-Detail ''
        Add-Detail '[B] CH34x 设备全部属性（DEVPKEY 原样，未筛选）'
        if ($snap.All.Count -eq 0) {
            Add-Detail '  (无)'
        } else {
            foreach ($dev in $snap.All) {
                $tag = $(if ($dev.Present) { 'PRESENT' } else { 'PHANTOM' })
                Add-Detail "  --- [$tag] $($dev.InstanceId)"
                Add-Detail "      Status=$($dev.Status)  Problem=$($dev.Problem)"
                $bag = Get-DevPropBag -InstanceId $dev.InstanceId
                if ($bag.Count -eq 0) {
                    Add-Detail '      (属性读取为空)'
                } else {
                    foreach ($kv in ($bag.GetEnumerator() | Sort-Object Key)) {
                        Add-Detail ("      {0} = {1}" -f $kv.Key, (Format-PropValue $kv.Value))
                    }
                }
            }
        }

        # ---- C. 注册表 ----
        Add-Detail ''
        Add-Detail '[C] 设备注册表键值（Enum / Device Parameters）'
        $regShown = 0
        foreach ($dev in $snap.All) {
            if ($dev.InstanceId -notmatch '^USB\\') { continue }
            Add-Detail "  --- $($dev.InstanceId)"
            foreach ($sub in @(@{ Path = ''; Label = 'Enum' }, @{ Path = '\Device Parameters'; Label = 'Device Parameters' })) {
                $rp = "HKLM:\SYSTEM\CurrentControlSet\Enum\$($dev.InstanceId)$($sub.Path)"
                Add-Detail "    [$($sub.Label)]"
                if (Test-Path -LiteralPath $rp) {
                    try {
                        (Get-ItemProperty -LiteralPath $rp -ErrorAction Stop).PSObject.Properties |
                            Where-Object { $_.Name -notlike 'PS*' } |
                            Sort-Object Name |
                            ForEach-Object { Add-Detail ("      {0} = {1}" -f $_.Name, (Format-PropValue $_.Value)) }
                    } catch { Add-Detail '      (读取失败)' }
                } else {
                    Add-Detail '      (不存在)'
                }
                $regShown++
            }
        }
        if ($regShown -eq 0) { Add-Detail '  (无 USB 实例可读)' }

        # ---- D. 驱动服务与文件 ----
        Add-Detail ''
        Add-Detail '[D] 驱动服务与驱动文件'
        foreach ($sn in @('CH341SER_A64', 'CH341SER', 'serenum')) {
            $sk = "HKLM:\SYSTEM\CurrentControlSet\Services\$sn"
            if (Test-Path -LiteralPath $sk) {
                $sp = Get-ItemProperty -LiteralPath $sk
                Add-Detail "  [service] $sn"
                Add-Detail "      Start=$($sp.Start) Type=$($sp.Type) ErrorControl=$($sp.ErrorControl)"
                Add-Detail "      ImagePath=$($sp.ImagePath)"
            } else {
                Add-Detail "  [service] $sn  (不存在)"
            }
        }

        # 扫描 drivers 目录下所有 CH34* 文件。
        # 价值：能发现"卸载失败留下的残留二进制"，这是"装了新版仍走旧驱动"的常见物证。
        $drvDir   = Join-Path $sysRoot 'System32\drivers'
        $drvFiles = @(Get-ChildItem -LiteralPath $drvDir -Filter 'CH34*' -File -ErrorAction SilentlyContinue)
        if ($drvFiles.Count -eq 0) {
            Add-Detail "  [file] $drvDir\CH34*  (无)"
        } else {
            foreach ($f in $drvFiles) {
                $fv = $f.VersionInfo
                Add-Detail ("  [file] {0}  Size={1}  FileVersion={2}  Company={3}  Modified={4}" -f `
                    $f.Name, $f.Length, $fv.FileVersion, $fv.CompanyName, $f.LastWriteTime)
            }
            # 正常只应有 1 份（当前服务 ImagePath 指向的那个）。
            # 多份往往是历史上卸载失败留下的残留，会干扰"装了新版为何还是旧行为"的判断。
            if ($drvFiles.Count -gt 1) {
                Add-Detail "  [note] drivers 目录里有 $($drvFiles.Count) 份 CH34* 驱动文件，正常只需 1 份"
                Add-Detail '         多份通常来自历史卸载未清理干净；一般不影响使用，但会让"版本到底用哪个"变得难以判断'
            }
        }

        # ---- D2. 多份驱动文件时，指明哪份才是生效的 ----
        if ($drvFiles.Count -gt 1) {
            Add-Detail ''
            Add-Detail '[D2] 驱动文件清点结论'
            $svcKey = 'HKLM:\SYSTEM\CurrentControlSet\Services\CH341SER_A64'
            $active = $null
            if (Test-Path -LiteralPath $svcKey) {
                $img = (Get-ItemProperty -LiteralPath $svcKey -Name ImagePath -ErrorAction SilentlyContinue).ImagePath
                if ($img) { $active = Split-Path -Leaf ($img -replace '^\\SystemRoot\\', ($sysRoot + '\')) }
            }
            Add-Detail "  共 $($drvFiles.Count) 份 CH34* 文件；服务 CH341SER_A64 实际引用：$(if ($active) { $active } else { '(未能解析 ImagePath)' })"
            foreach ($f in $drvFiles) {
                $mark = $(if ($active -and $f.Name -eq $active) { '   ← 生效' } else { '   （未被引用，属残留）' })
                Add-Detail ("    - {0,-16} FileVersion={1,-10} {2}{3}" -f `
                    $f.Name, $f.VersionInfo.FileVersion, $f.LastWriteTime.ToString('yyyy-MM-dd'), $mark)
            }
        }

        # ---- E. pnputil 原文 ----
        Add-Detail ''
        Add-Detail '[E] pnputil /enum-drivers —— CH34x 相关块原文'
        if ($script:PnpCh34Blocks.Count -eq 0) {
            Add-Detail '  (无)'
        } else {
            $bi = 0
            foreach ($blk in $script:PnpCh34Blocks) {
                $bi++
                Add-Detail "  --- 块 #$bi"
                foreach ($line in $blk) {
                    if ($line.Trim()) { Add-Detail "      $($line.Trim())" }
                }
            }
        }

        # ---- F. setupapi 原文 ----
        Add-Detail ''
        Add-Detail '[F] setupapi.dev.log —— CH34x 事务原文'
        Add-Detail "  File = $setupLog"
        if ($script:SetupApiCh34Blocks.Count -eq 0) {
            Add-Detail '  (无 CH34x 相关事务)'
        } else {
            $bi    = 0
            $total = $script:SetupApiCh34Blocks.Count
            foreach ($blk in $script:SetupApiCh34Blocks) {
                $bi++
                # 只对最新一次事务输出完整原文（约 100 行，够还原全过程）；
                # 更早的仅保留关键行，否则附录会长到无法粘贴。
                $isLatest = ($bi -eq $total)
                Add-Detail "  --- 事务 #$bi（$(if ($isLatest) { '最新，完整输出' } else { '仅关键行' })）"
                foreach ($line in $blk) {
                    if ($isLatest) {
                        Add-Detail "      $line"
                    } elseif ($line -match '^>>>|Section start|exit\(0x|Device Status:|Needs Reinstall|!!!|Error|Driver INF|Configuration|Add Service') {
                        Add-Detail "      $line"
                    }
                }
            }
        }

        # ---- G. 命中行号 ----
        Add-Detail ''
        Add-Detail '[G] Needs Reinstall / !!! 命中原文（带行号）'
        if ($script:HitLines.Count -eq 0) {
            Add-Detail '  (无)'
        } else {
            foreach ($l in $script:HitLines) { Add-Detail "      $l" }
        }
    }

    Add-Detail ''
    Write-Host '  官方驱动: https://www.wch.cn/downloads/CH341SER_EXE.html'
    if ($logFile) { Write-Host "  日志文件: $logFile" }
    Write-Host ''
    Write-Info '日志内含机器名与用户名，对外分享前请自行脱敏'
}
finally {
    # 必须先停转录再追加：转录期间文件被句柄占用，AppendAllText 会失败
    if ($TranscriptionOn) {
        try { Stop-Transcript | Out-Null } catch { }
    }
    if ($logFile) { Append-DetailToLog -Path $logFile }
}

if (-not $NoPause) {
    Write-Host ''
    Read-Host '按回车键退出' | Out-Null
}

exit $exitCode
