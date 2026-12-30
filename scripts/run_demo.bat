@echo off
chcp 65001 >nul
cd /d "%~dp0.."

if not exist ".venv\Scripts\python.exe" (
    echo [错误] 未找到 .venv 虚拟环境，请先按照 README.md 完成环境配置。
    pause
    exit /b 1
)

".venv\Scripts\python.exe" scripts\download_assets.py
".venv\Scripts\python.exe" src\vehicle_counter.py --source assets\kitti-inference-vid.mp4 --line-y 0.78 --conf 0.30 --device cpu %*

echo.
echo 运行结束，结果位于 outputs 目录。
pause
