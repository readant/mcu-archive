# 列出当前可用的串口
Get-WmiObject Win32_SerialPort | Select-Object Name, DeviceID, Description | Format-Table -AutoSize
Write-Host ""
Write-Host "按回车退出"
[void](Read-Host)