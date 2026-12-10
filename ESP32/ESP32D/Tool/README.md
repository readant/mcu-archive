# CH340 驱动诊断工具

面向「CH340 驱动装了、设备管理器也有，但仍连不上 / 烧录失败 / 偶发掉线」这类问题的**分诊工具**。

三个设计约束：

1. **只读** —— 不装驱动、不卸设备、不写注册表、不改 BCD。全程零副作用，可以放心在别人机器上跑。
2. **不说谎** —— 拿不到的数据标注「未知 / 需要管理员」，绝不猜一个结论出来。
3. **可分发** —— 一个 PS1 + 一个 BAT，无第三方依赖，双击即用。

---

## 文件

| 文件 | 用途 |
|---|---|
| `CH340诊断.bat` | 双击启动，自动 UAC 提权，跑完自动留日志 |
| `CH340_Diagnostic.ps1` | 核心诊断逻辑，也可单独用 PowerShell 调用 |
| `logs\` | 运行产物，`CH340_Report_yyyyMMdd_HHmmss.txt`，已在 `.gitignore` 中排除 |

两个文件必须放在同一目录（BAT 用相对路径调 PS1）。整个目录可直接打包 zip 分发。

---

## 使用

双击 `CH340诊断.bat`，UAC 点「是」。

命令行 / 自动化：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\CH340_Diagnostic.ps1

# 结束后不等待回车（供脚本或 BAT 调用）
powershell -NoProfile -ExecutionPolicy Bypass -File .\CH340_Diagnostic.ps1 -NoPause

# 自定义日志目录
powershell -NoProfile -ExecutionPolicy Bypass -File .\CH340_Diagnostic.ps1 -LogDir D:\diag

# 不把原始数据附录写入日志（终端本来就不显示附录）
powershell -NoProfile -ExecutionPolicy Bypass -File .\CH340_Diagnostic.ps1 -NoAppendix

# 跳过启动画面（自动化 / CI 调用）
powershell -NoProfile -ExecutionPolicy Bypass -File .\CH340_Diagnostic.ps1 -NoLogo

# 一次调用多个开关
powershell -NoProfile -ExecutionPolicy Bypass -File .\CH340_Diagnostic.ps1 -NoPause -NoLogo
```

**退出码**：`0` 无问题 · `1` 有风险提示 · `2` 有阻断性问题 · `3` 脚本自身异常中断

---

## 输出分层：终端看结论，日志看证据

终端和日志是**同一份报告的两个层次**，不是两份不同的报告：

| 内容 | 终端 | `logs\*.txt` |
|---|---|---|
| 启动画面 | 显示 | 不写入（装饰字符不进数据文件） |
| 9 节摘要 + 结论段 | 显示，约 80 行 | 完整转录 |
| DEVPKEY / 注册表 / 服务 / 驱动包原文 | **不显示** | 写入「详细数据」段 |
| 附录 `[A]~[G]` | **不显示** | 写入，默认开启 |

日志文件是**两段式**：上半部分是终端输出的完整转录，下半部分以
`详细数据 / 原始证据` 分隔头开始，按章节顺序排列所有未打印的原始数据。

因此**让 AI 分析时不需要人工挑段**：把 `logs\` 里最新那份 `.txt` 整份交给它即可。

实现上用 `Add-Detail` / `Write-Field` 收集详情，脚本结束、`Stop-Transcript` 之后
再追加写入（转录期间文件被句柄占用，必须先停）。追加时会先探测转录文件的实际编码：
Windows PowerShell 5.1 与 7.x 的 `Start-Transcript` 编码不同（本机实测 5.1 写 UTF-8 BOM、
7.6 写 UTF-8 无 BOM，部分系统写 UTF-16 LE），写错编码会让整段变成乱码。

## 启动画面

`Show-Logo` 绘制「L 君 · 雄心工作室 / AMBITION STUDIO」的 ASCII 标识，逐行淡入（合计约 0.4 秒）。
它只打终端、不写日志；`-NoLogo` 可跳过，供自动化调用。

`░` / `█` 在 GBK(936) 控制台下没有字形，会显示成方块，所以函数会临时切到 UTF-8 代码页打印，
**结束后立刻恢复原代码页**。这一步是必要的：BAT 刻意不调用 `chcp 65001`，否则 Windows 会返回
英文设备名（`Generic USB Hub`），中文报告反而更难读。

---

## 检测项（9 节）

| # | 检测项 | 数据来源 | 能回答什么 |
|---|---|---|---|
| 1 | 运行环境 | `Win32_OperatingSystem` | 系统版本、Build、是否管理员（决定后两项能否读到） |
| 2 | 在用设备 | `Get-PnpDevice`（`VID_1A86`） | 插着的 CH34x 有几块、状态、`CM_PROB_*` 问题码 |
| 3 | 幽灵设备 | `Present=False` 的记录 | 「设备管理器里明明有 3 个 CH340」与实际连接数为何不符 |
| 4 | 驱动时效 + 二进制清点 | `DEVPKEY_Device_DriverDate` + `drivers` 目录 | 实际生效的驱动有多老；`drivers` 里是否残留历史版本的 `CH34*.SYS` |
| 5 | 已安装驱动包 | `pnputil /enum-drivers` | 系统里有几份 ch341ser、版本、签名者、是否多版本并存 |
| 6 | 安装历史 | `%SystemRoot%\INF\setupapi.dev.log` | `Needs Reinstall`、`!!!` 错误——驱动安装失败的唯一权威证据 |
| 7 | 挂载拓扑 | `DEVPKEY_Device_Parent` 逐级上溯 | 主板直出还是经 Hub 级联（Hub 供电是掉线高发原因） |
| 8 | 系统安全策略 | 注册表 / `SecurityCenter2` | 测试签名、Secure Boot、杀软实时保护 |
| 9 | COM 端口清单 | 注册表 `Device Parameters\PortName` + `SerialPort.GetPortNames()` | 哪个设备对应哪个 COM，以及映射与实际枚举是否一致 |

### 为什么用这些数据源

- **`Get-PnpDevice` 而不是 `Win32_PnPEntity`**：后者不返回幽灵设备，看不到「曾经装坏过」的痕迹，也没有 `CM_PROB_*` 名称（只有裸数字）。
- **`DEVPKEY_Device_DriverDate` 而不是 `pnputil` 的版本号**：`pnputil` 报的是**驱动包**版本，设备实际加载的可能是另一份。两者不一致时，以设备属性为准。
- **注册表 `PortName` 而不是正则抓 `FriendlyName`**：COM 号大于 9、或名称被本地化时，正则会抓错。
- **`setupapi.dev.log`**：所有「装不上 / 装完是未知设备」的根因都在这份日志里。只看设备状态永远推不出原因。

### 报告末尾的结论段

前 9 节都是证据，**最后三段才是结论**——不懂驱动的人只看这三段也够用：

1. **能不能正常用** —— 一句话给出四种判定之一：`可以正常使用` / `可能无法正常使用` / `不能正常使用` / `现在没检测到设备`
2. **这几条提示要不要紧** —— 把技术性提示逐条翻译成「现在不用管 / 需要处理」，并给出判断依据。例如「日志里 4 条 Needs Reinstall」会自动比对当前在用设备的实例 ID，全部不匹配时直接说明「这些是以前插过的板子留下的，不需要处理」
3. **如果报告说能正常用但实际不行** —— 按症状给排查顺序（打不开 / 没数据 / 中途断开 / 时好时坏）

设计意图：诊断工具最容易犯的错是「输出一堆指标却不说结论」。本工具宁可少报，也要把「所以你该不该动手」讲清楚。

### 原始数据附录（供 AI 分析）

正文各节是**给人看的摘要**，末尾附录是**给机器看的原始证据**。
附录**只写日志、终端不显示**，默认开启，加 `-NoAppendix` 可关闭。

| 段 | 内容 |
|---|---|
| `[A]` 环境 | OS / Build / 架构 / PowerShell / 是否管理员 / UI 语言 / 控制台代码页 |
| `[B]` 设备全部属性 | 每台 CH34x 的**全部** DEVPKEY，未筛选。数组会展开（`VID_1A86&PID_7523&REV_0264 \| VID_1A86&PID_7523`），字节数组给前 16 字节 hex |
| `[C]` 注册表 | `Enum` 与 `Device Parameters` 下所有键值，含 `ConfigFlags`、`UpperFilters`、`PortName`、`SymbolicName` |
| `[D]` 服务与文件 | `CH341SER_A64` / `serenum` 的 Start·Type·ErrorControl·ImagePath；`drivers` 下全部 `CH34*` 文件的版本与时间 |
| `[D2]` 清点结论 | 多份驱动文件时指明服务实际引用哪一份，其余标为残留 |
| `[E]` pnputil 原文 | CH34x 相关驱动包完整块，不按字段名筛选（避免中英文字段名差异导致漏行） |
| `[F]` setupapi 原文 | 最近 3 次 CH34x 安装事务；最新一次完整输出，其余保留关键行 |
| `[G]` 命中行号 | `Needs Reinstall` / `!!!` 的原始行 + 日志行号，可对照原文件定位 |

设计意图：**AI 判断问题需要原始值，不需要我的判断**。所以附录不做筛选、不做缩写、不做总结。

把 `logs\` 里整份日志贴给 AI，它拿到的证据与人完全相同，无需人工挑段。

### 附录里刻意做了两处「翻译」

原始数据不一定等于可判断的数据，这两处必须解释，否则会误导：

1. **`Device Status: 0x01806400 [0x01 - 0xc0000493]`** —— 这是位标志，`0x400`(DN_STARTED) + `0x2000`(DN_DRIVER_LOADED) 都在，是**正常**状态。附录会显式标注 `→ 正常：已启动、驱动已加载`。
2. **`exit(0xe000020e)`** —— `0xE000020E` 是 `ERROR_DI_DO_DEFAULT`（交默认安装器处理），**不是失败**。早期版本把它当错误报出来，会让人误以为驱动装坏了。

---

## 做不到的事（明确边界）

| 需求 | 为什么不支持 |
|---|---|
| 检测端口是否被别的程序占用 | 可靠做法需要枚举系统句柄（`handle.exe` 或 `NtQuerySystemInformation`），前者是外部工具，后者要写代码；「尝试打开串口」本身属于写操作，违背只读原则。报告里只给排查方向。 |
| 自动修复（清幽灵设备、换驱动） | 本版定位是「检测原因」，不含修复动作。修复清单在报告结论里给。 |
| 非 Windows / Win7 及更早 | `Get-PnpDevice`、`Confirm-SecureBootUEFI` 依赖 Win8+；`#Requires -Version 5.1` 会直接拒绝更老的 PowerShell。 |
| 判断「驱动是否官方签名版」 | `inf` 本身不签名，签名在 `.cat` 上；本工具只转述 `pnputil` 报告的签名者名称，不做二次验签。 |

---

## 日志与隐私

日志由 `Start-Transcript` 生成，包含**机器名、用户名、设备实例 ID、物理端口位置**。

对外分享前请自行脱敏：搜 `Username`、`Machine`、`实例ID` 三段删掉即可。

`logs/` 已在 `.gitignore` 中排除，不要提交进仓库。

---

## 实测记录（2026-11-12，Windows 11 26100 / PowerShell 7.6 与 5.1）

在本机验证通过的判据：

- 3 条 `VID_1A86` 记录 → 正确区分 1 在用（COM11）+ 2 幽灵（COM7 / COM14）
- 驱动日期 `2014-08-08` → 正确报「距今约 12 年」
- `setupapi.dev.log` 抓到 `Needs Reinstall` 4 条、`!!!` 2 处（含 `Error uninstalling OEM INF 'ch341ser.inf'`）
- 父链正确解析为 `CH340 → 通用 USB 集线器 → 根集线器(USB 3.0) → AMD 控制器`，判定「经 1 层 USB 2.0 Hub 级联」
- 幽灵设备的残留 `PortName` 不再被误报为「端口未枚举」

**PowerShell 5.1 已验证**：2026-11-12 双击 `CH340诊断.bat` 实跑通过，日志内 `PowerShell：5.1.26100.1`、管理员权限、9 节全部正常输出、退出码 1（3 条风险提示）。输出分层改造后又用 5.1 子进程把 stdout 重定向到文件复核：Logo 的 12 行 art 连续、中文正常、stderr 为空。

输出分层专项验证：

- 终端约 80 行纯结论；日志 1203 行（转录 + 详情区 + 附录 `[A]~[G]`），`U+FFFD` 乱码 0 处
- 编码探测：5.1 日志为 UTF-8 BOM、7.6 为 UTF-8 无 BOM，两种都正确追加详情，无 NUL 字节
- `-NoAppendix`：详情区仍保留，附录 `[A]~[G]` 不写入
- 代码页恢复后中文设备名保持本地化（`通用 USB 集线器` / `USB 根集线器(USB 3.0)`），未被切成英文

已知无害现象：在部分终端（如 IDE 内置终端）运行时，`Get-PnpDeviceProperty` 可能短暂刷出进度条残影。日志文件不受影响。

**关于代码页**：BAT 刻意**不调用** `chcp 65001`。UTF-8 代码页会让 Windows 返回英文设备名（`Generic USB Hub`、`USB Root Hub (USB 3.0)`），中文报告里反而更难读；用系统默认代码页时设备名保持本地化，PowerShell 5.1 的中文输出也正常。若在你的机器上中文显示为乱码，把 BAT 里被注释的 `chcp 65001 >nul` 放开即可。

---

## 与旧版（2026-11-12 之前）的关键差异

| 旧版行为 | 问题 | 现版本 |
|---|---|---|
| `bcdedit` 无 `testsigning` 字段时调 `$null.ToString()` | 必然抛异常，被 catch 误报成「需管理员权限」，随后又断言「强制签名已启用」 | 无字段直接判为未开启，不再调用 `.ToString()`；非管理员明确标注「已跳过」 |
| `-match 'USB 3.0\|USB3\|xHCI'` 统计 USB3 控制器 | 中文系统名为「USB 3.10 可扩展主机控制器」，三条全部漏匹配，报「USB3: 0」并给出错误的插口建议 | 删除该统计，改为解析父设备链得出真实拓扑 |
| `-match 'USB Serial\|USB 转串口'` 认设备 | 把 FTDI、ESP32 原生串口一并算成 CH340 | 只以 `VID_1A86` 为判据 |
| 用 `Win32_PnPEntity` | 看不到幽灵设备，`ConfigManagerErrorCode` 只有数字 | 改用 `Get-PnpDevice`，拿到 `Present` 与 `CM_PROB_*` |
| 只看设备状态，不读安装日志 | 「装过新版又被回滚」这类情况完全查不出 | 新增第 6 节，全文扫描 `setupapi.dev.log` |
| 不判断驱动新旧 | 2014 年的驱动仍报「未检测到明显异常」 | 新增第 4 节，按驱动日期给出年龄与风险 |
| BAT 调 PS1 未传 `-NoPause` | 用户要按两次回车 | BAT 固定传 `-NoPause` |
| UAC 点「否」直接闪退 | 无任何提示 | 打印提示并给出免提权的运行方式 |
| `net session` 判管理员 | Server 服务被禁用时误判 | 优先 `fltmc`，`net session` 兜底 |
| 无退出码 | 无法用于自动化 | 0 / 1 / 2 / 3 四级 |
| `Start-Transcript` 无 `finally` | 中途异常会留下被锁定的日志文件 | `try/finally` 保证关闭 |
| 结论只有「阻断性问题 0 / 风险提示 3」 | 看完不知道到底该不该动手 | 新增三段结论：能不能用 → 每条提示要不要紧 → 症状排查顺序 |
| `Needs Reinstall` 一律报为问题 | 历史记录与当前故障混在一起 | 与当前在用设备的实例 ID 比对，无关的明确标「历史设备，已拔掉」 |
| BAT 里 `chcp 65001` | 设备名被切成英文（`Generic USB Hub`），中文报告可读性下降 | 去掉该行，保持本地化设备名；需要时可在 BAT 内放开注释恢复 |
| 附录里显示 `System.String[]` | PowerShell 未展开数组，AI 拿到这个等于没有信息 | `Format-PropValue` 展开为 `a \| b`；字节数组输出前 16 字节 hex |
| setupapi 的 `exit(0xe000020e)` 被当失败 | `0xE000020E` 是 `ERROR_DI_DO_DEFAULT`（交给默认安装器），属正常返回 | 显式排除该值，并补充事务级 `[Exit status: SUCCESS]` |
| `Device Status: 0x01806400` 被当成错误码 | 它其实是「已启动 + 驱动已加载」的正常位组合 | 解析位标志并标注 `→ 正常：已启动、驱动已加载` |
| 只看 `pnputil` 版本号判断驱动旧 | 设备实际加载的可能是另一份文件 | 第 2 节取 `DEVPKEY_Device_DriverDate`，第 4 节清点 `drivers` 下全部 `CH34*` 文件 |
| 终端刷 700+ 行 DEVPKEY / 注册表 / 日志原文 | 新手看不懂；给 AI 的证据又混在装饰里 | 输出分层：终端约 80 行结论，原始数据与附录 `[A]~[G]` 全部写进日志；追加时按转录文件实际编码写入 |
| 无启动画面 | 双击时与其它工具没有辨识度 | `Show-Logo` 专属 ASCII 标识，临时切 UTF-8 代码页打印后立刻恢复 |
