"""下载项目演示所需的官方素材。

素材来自 Ultralytics 官方 GitHub Release，仅用于课程实验演示。
"""

from pathlib import Path
from urllib.request import urlretrieve

ASSETS = {
    "kitti-inference-vid.mp4": (
        "https://github.com/ultralytics/assets/releases/download/v0.0.0/"
        "kitti-inference-vid.mp4"
    ),
    "anpr-demo-video.mp4": (
        "https://github.com/ultralytics/assets/releases/download/v0.0.0/"
        "anpr-demo-video.mp4"
    ),
    "ground-vehicles-airport.mp4": (
        "https://github.com/ultralytics/assets/releases/download/v0.0.0/"
        "ground-vehicles-airport.mp4"
    ),
    "parking-management-compressed.mp4": (
        "https://github.com/ultralytics/assets/releases/download/v0.0.0/"
        "parking-management-compressed.mp4"
    ),
    "vehicles.jpg": (
        "https://github.com/ultralytics/assets/releases/download/v0.0.0/vehicles.jpg"
    ),
}


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    asset_dir = root / "assets"
    asset_dir.mkdir(parents=True, exist_ok=True)

    for filename, url in ASSETS.items():
        target = asset_dir / filename
        if target.exists() and target.stat().st_size > 0:
            print(f"已存在，跳过：{target.name}")
            continue
        print(f"正在下载：{filename}")
        urlretrieve(url, target)
        print(f"下载完成：{target}")


if __name__ == "__main__":
    main()
