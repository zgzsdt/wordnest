# 一句话把词巢挂到公网：启动本地服务 + 隧道，打印 https 地址
# 用法：
#   .\tools\public_demo.ps1          # 启动（会先关掉旧的同名进程）
#   .\tools\public_demo.ps1 -Stop    # 全部关掉
# 说明：隧道用的是 tunnelmole（免费、无需注册）；本机睡眠/关机/断网即失效，地址每次启动都会变。
param(
    [int]$Port = 5001,
    [switch]$Stop
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root

function Stop-WordNest {
    Get-CimInstance Win32_Process -Filter "Name='python.exe' or Name='pythonw.exe'" |
        Where-Object { $_.CommandLine -like '*run_server.py*' } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Get-CimInstance Win32_Process -Filter "Name='node.exe'" |
        Where-Object { $_.CommandLine -like '*tunnelmole*' } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
}

if ($Stop) {
    Stop-WordNest
    Write-Host '已停止本地服务与隧道。'
    exit 0
}

Stop-WordNest
Start-Sleep -Seconds 1

$py = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $py)) {
    throw '找不到 .venv\Scripts\python.exe，请先建虚拟环境并安装依赖。'
}

$serverOut = Join-Path $env:TEMP 'wordnest-server.out.log'
$serverErr = Join-Path $env:TEMP 'wordnest-server.err.log'
Start-Process -FilePath $py -ArgumentList 'run_server.py' -WorkingDirectory $root `
    -RedirectStandardOutput $serverOut -RedirectStandardError $serverErr -WindowStyle Hidden

$ready = $false
for ($i = 0; $i -lt 20; $i++) {
    Start-Sleep -Milliseconds 500
    try {
        $h = Invoke-WebRequest -Uri "http://127.0.0.1:$Port/api/health" -UseBasicParsing -TimeoutSec 3
        if ($h.StatusCode -eq 200) { $ready = $true; break }
    } catch { }
}
if (-not $ready) {
    throw "本地 $Port 没起来，看日志：$serverErr"
}
Write-Host "本地服务 OK: http://127.0.0.1:$Port"

if (-not (Get-Command tmole -ErrorAction SilentlyContinue)) {
    Write-Host '未装 tunnelmole，正在安装...'
    npm install -g tunnelmole | Out-Null
}

$tunnelLog = Join-Path $env:TEMP 'wordnest-tunnel.log'
Remove-Item -LiteralPath $tunnelLog -ErrorAction SilentlyContinue
Start-Process -FilePath 'cmd.exe' -ArgumentList "/c tmole $Port > `"$tunnelLog`" 2>&1" -WindowStyle Hidden

$url = $null
for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Seconds 1
    $txt = Get-Content -LiteralPath $tunnelLog -Raw -ErrorAction SilentlyContinue
    if ($txt -match 'https://[a-z0-9-]+\.tunnelmole\.net') { $url = $Matches[0]; break }
}
if (-not $url) {
    throw "隧道没拿到地址，看日志：$tunnelLog"
}

$url | Set-Content -LiteralPath (Join-Path $root '.public_url.txt') -Encoding ascii

Write-Host ''
Write-Host "公网地址: $url" -ForegroundColor Green
Write-Host '演示账号: 26101720725 / 26101720725'
Write-Host '提示：本机别睡眠；关掉窗口不影响，重启用本脚本即可（地址会变）。'
