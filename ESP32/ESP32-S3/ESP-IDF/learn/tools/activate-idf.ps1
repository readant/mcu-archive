# ============================================================
# 激活 ESP-IDF 5.4.4 环境（在 PowerShell 里用）
#
# 用法（注意前面那个点，表示在当前终端生效）：
#   . .\tools\activate-idf.ps1
#
# 为什么不用官方 export.ps1：
#   这台机器的 activate.py 会多打印几行日志（提示旧工具版本），
#   官方 export.ps1 直接把多行输出当脚本路径去点源，于是报
#   "The expression after '.' ... was not valid"。
#   本脚本改为从输出里挑最后一行 .ps1 路径，绕开这个问题。
# ============================================================
$env:IDF_TOOLS_PATH = 'D:\APP\Espressif'
$py  = 'D:\APP\Espressif\python_env\idf5.4_py3.11_env\Scripts\python.exe'
$idf = 'D:\APP\Espressif\frameworks\esp-idf-v5.4.4'

if (-not (Test-Path -LiteralPath $py))  { throw "找不到 IDF 的 python：$py" }
if (-not (Test-Path -LiteralPath $idf)) { throw "找不到 ESP-IDF 源码：$idf" }

$out  = & $py "$idf\tools\activate.py" --export 2>$null
$file = ($out | Where-Object { $_ -like '*.ps1' } | Select-Object -Last 1)
if (-not $file -or -not (Test-Path -LiteralPath $file)) { throw '激活失败：没有生成环境脚本' }

. $file *>$null
function global:idf-py { & $py "$idf\tools\idf.py" @args }

Write-Host ''
Write-Host "ESP-IDF 已激活：$env:IDF_PATH" -ForegroundColor Green
Write-Host "python 环境：$env:IDF_PYTHON_ENV_PATH" -ForegroundColor Green
Write-Host '现在可以直接用：idf.py build / flash / monitor / menuconfig' -ForegroundColor Green