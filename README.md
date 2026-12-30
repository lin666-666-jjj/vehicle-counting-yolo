# 基于 YOLO 的车辆自动计数系统

一个在 Ultralytics YOLO 开源项目基础上扩展的小型计算机视觉应用。系统可以读取视频文件或摄像头画面，完成车辆检测、多目标跟踪、虚拟检测线越线计数，并输出标注视频、事件明细 CSV、汇总 JSON/CSV 和结果截图。

## 1. 功能说明

- 使用 YOLOv8n 检测 `car`、`motorcycle`、`bus`、`truck` 四类车辆；
- 使用 ByteTrack 为每辆车分配跟踪 ID；
- 根据车辆检测框底部中心点是否越过虚拟检测线判断通过；
- 区分 `up` 和 `down` 两个方向；
- 在视频画面上绘制检测框、跟踪 ID、轨迹、检测线和实时统计面板；
- 保存每一次计数事件，包括帧号、时间、车辆 ID、类别、置信度、方向和坐标；
- 输出按车型和方向汇总的 CSV/JSON；
- 支持视频文件、摄像头编号、检测线位置、置信度阈值和最大处理帧数等参数。

## 2. 演示效果

KITTI 道路视频处理结果（16.6 秒，498 帧，计数 20 辆）：

![KITTI 视频最终计数结果](outputs/kitti-inference-vid_annotated_final.jpg)

ANPR 道路视频计数瞬间（5.6 秒，168 帧，计数 2 辆）：

![ANPR 视频计数截图](outputs/anpr-demo-video_snapshot.jpg)

> 注：演示视频来自 Ultralytics 官方资产仓库，仅用于课程实验和功能验证。

其他交付文件：

- KITTI 演示预览视频（8 秒压缩版）：[`outputs/kitti-demo-preview.mp4`](outputs/kitti-demo-preview.mp4)
- Word 实验报告：[`docs/车辆自动计数系统实验报告.docx`](docs/车辆自动计数系统实验报告.docx)
- 完整源码与结果压缩包：[`vehicle-counting-yolo-source.zip`](vehicle-counting-yolo-source.zip)

## 3. 项目结构

```text
vehicle-counting-yolo/
├── assets/                         # 演示视频和图片
├── docs/                           # 实验报告
├── outputs/                        # 运行结果
│   ├── *_annotated.mp4             # 标注后的视频
│   ├── *_events.csv                # 计数事件明细
│   ├── *_summary.csv               # 车型/方向汇总表
│   ├── *_summary.json              # 运行参数和结果汇总
│   └── *_snapshot.jpg              # 首次计数截图
├── scripts/
│   ├── download_assets.py          # 下载官方演示素材
│   ├── run_demo.ps1                # Windows PowerShell 一键运行
│   └── run_demo.bat                # Windows 批处理一键运行
├── src/
│   ├── __init__.py
│   └── vehicle_counter.py          # 主程序
├── tests/
│   └── test_counter.py             # 越线判断单元测试
├── requirements.txt
└── README.md
```

## 4. 环境配置

本机实际验证环境：

- Windows 10/11
- Python 3.10.10
- Ultralytics 8.4.265
- PyTorch 2.14.1+cpu
- OpenCV 5.1.0.95
- 无独立 NVIDIA GPU，使用 CPU 推理

### 4.1 创建虚拟环境

在项目根目录打开 PowerShell：

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
```

如果 PowerShell 禁止运行脚本，可以先执行：

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

### 4.2 安装依赖

没有 NVIDIA GPU 时，先安装 CPU 版 PyTorch：

```powershell
python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements.txt
python -m pip install pytest python-docx
```

有 NVIDIA GPU 时，可按 PyTorch 官网命令安装 CUDA 版本，再安装 `requirements.txt`。

## 5. 运行方法

### 5.1 下载演示素材

```powershell
python scripts\download_assets.py
```

### 5.2 运行默认演示

```powershell
python src\vehicle_counter.py `
  --source assets\kitti-inference-vid.mp4 `
  --line-y 0.78 `
  --conf 0.30 `
  --device cpu
```

也可以直接双击或在 PowerShell 中运行：

```powershell
.\scripts\run_demo.ps1
```

### 5.3 运行 ANPR 视频

```powershell
python src\vehicle_counter.py `
  --source assets\anpr-demo-video.mp4 `
  --line-y 0.72 `
  --conf 0.30
```

### 5.4 使用自己的视频或摄像头

```powershell
# 自己的视频
python src\vehicle_counter.py --source C:\path\to\traffic.mp4 --line-y 0.65

# 0 表示默认摄像头
python src\vehicle_counter.py --source 0 --line-y 0.65
```

`--line-y` 是检测线在画面高度中的比例。例如 `0.65` 表示检测线位于画面高度 65% 的位置。不同视频的机位不同，需要根据画面调整。

## 6. 实现原理

程序逐帧读取视频，并调用 `model.track()` 完成检测和跟踪。每辆车会得到一个跟踪 ID、检测框、类别和置信度。

程序取检测框底部中心点作为车辆在地面上的近似位置。设检测线纵向坐标为 `line_y`，上一帧车辆底部坐标为 `prev_y`，当前帧为 `curr_y`：

- 当 `prev_y < line_y <= curr_y` 时，判断为向下越过检测线；
- 当 `prev_y > line_y >= curr_y` 时，判断为向上越过检测线；
- 同一个跟踪 ID 只计数一次，避免车辆在检测线附近抖动时重复统计。

计数事件会实时写入内存列表，视频处理结束后保存为 CSV 和 JSON。

## 7. 实际运行结果

| 视频 | 帧数 | 时长 | 检测线比例 | 计数结果 | CPU 处理耗时 |
|---|---:|---:|---:|---:|---:|
| `kitti-inference-vid.mp4` | 498 | 16.6 秒 | 0.78 | 20 辆：下行 19，上行 1；汽车 18、卡车 1、公交车 1 | 约 31.3 秒 |
| `anpr-demo-video.mp4` | 168 | 5.6 秒 | 0.72 | 2 辆，均为汽车下行 | 约 19.9 秒 |

单元测试：

```text
4 passed
```

## 8. 输出文件说明

- `*_annotated.mp4`：带检测框、ID、轨迹、检测线和计数面板的视频；
- `*_events.csv`：每一次越线计数的明细；
- `*_summary.csv`：按车型和方向统计的结果；
- `*_summary.json`：运行参数、视频信息、计数结果和处理耗时；
- `*_snapshot.jpg`：第一次发生计数时的截图；
- `*_annotated_final.jpg`：视频处理结束时的最后一帧。

## 9. 不足与改进方向

当前版本是课程实验性质的实现，存在一些局限：

1. 检测线为固定水平线，不能适应所有摄像机角度；
2. 车辆严重遮挡时，跟踪 ID 可能切换，造成重复计数或漏计；
3. 相机自身运动时，检测线和车辆运动关系会变得复杂；
4. YOLOv8n 是轻量模型，对远处小目标和特殊车辆的检测精度有限。

后续可以增加区域计数、车道级统计、车牌识别、拥堵判断、Web 实时看板，或使用更高精度的 YOLO 模型和专用跟踪算法。

## 10. 参考项目

- Ultralytics YOLO：<https://github.com/ultralytics/ultralytics>
- Ultralytics 官方文档：<https://docs.ultralytics.com/>
- YOLOv5：<https://github.com/ultralytics/yolov5>
- ByteTrack：<https://github.com/ifzhang/ByteTrack>
- COCO 数据集类别：<https://cocodataset.org/>

## 11. GitHub 上传说明

如果本机已经安装 Git，可在项目根目录执行：

```powershell
git init
git add .
git commit -m "feat: 完成基于YOLO的车辆自动计数系统"
git branch -M main
git remote add origin https://github.com/你的用户名/vehicle-counting-yolo.git
git push -u origin main
```

如果没有安装 Git，也可以在 GitHub 网页新建仓库后，通过 “uploading an existing file” 上传项目压缩包，或使用 GitHub Desktop 提交。
