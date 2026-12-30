# Windows PowerShell 一键运行脚本
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $Python)) {
    throw "未找到虚拟环境 Python：$Python。请先按照 README.md 完成环境配置。"
}

& $Python "scripts\download_assets.py"
& $Python "src\vehicle_counter.py" --source "assets\kitti-inference-vid.mp4" --line-y 0.78 --conf 0.30 --device cpu @args
