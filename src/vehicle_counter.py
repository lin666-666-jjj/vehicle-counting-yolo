"""基于 Ultralytics YOLO 的车辆检测、跟踪与越线计数系统。

功能：
1. 使用 YOLO 检测汽车、摩托车、公交车和卡车；
2. 使用 Ultralytics 内置跟踪器为车辆分配稳定 ID；
3. 根据车辆底部中心点是否越过虚拟检测线进行计数；
4. 区分上行和下行方向；
5. 输出标注视频、事件明细 CSV、汇总 JSON/CSV 和截图。
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import time
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
from ultralytics import YOLO

# COCO 数据集中与车辆相关的类别编号。
DEFAULT_VEHICLE_CLASSES = {
    2: "car",
    3: "motorcycle",
    5: "bus",
    7: "truck",
}

# 画在视频上的颜色（BGR）。
COLOR_DOWN = (0, 165, 255)
COLOR_UP = (255, 120, 0)
COLOR_LINE = (0, 255, 0)
COLOR_BOX = (0, 200, 0)
COLOR_PANEL = (20, 20, 20)
COLOR_TEXT = (255, 255, 255)


@dataclass
class CountEvent:
    frame: int
    time_seconds: float
    track_id: int
    class_id: int
    class_name: str
    confidence: float
    direction: str
    x: float
    y: float


class VehicleCounter:
    """处理视频帧并维护车辆跟踪、计数和输出文件。"""

    def __init__(
        self,
        model_path: str = "yolov8n.pt",
        tracker: str = "bytetrack.yaml",
        classes: Optional[List[int]] = None,
        conf: float = 0.35,
        iou: float = 0.5,
        device: str = "cpu",
        line_y_ratio: float = 0.62,
        line_x1_ratio: float = 0.0,
        line_x2_ratio: float = 1.0,
        show_trails: bool = True,
    ) -> None:
        self.model_path = model_path
        self.tracker = tracker
        self.classes = classes if classes is not None else list(DEFAULT_VEHICLE_CLASSES)
        self.conf = conf
        self.iou = iou
        self.device = device
        self.line_y_ratio = line_y_ratio
        self.line_x1_ratio = line_x1_ratio
        self.line_x2_ratio = line_x2_ratio
        self.show_trails = show_trails

        self.model = YOLO(model_path)
        self.class_names = DEFAULT_VEHICLE_CLASSES

        self.frame_width = 0
        self.frame_height = 0
        self.line_y = 0
        self.line_x1 = 0
        self.line_x2 = 0

        self.previous_bottom: Dict[int, Tuple[float, float]] = {}
        self.trails: Dict[int, List[Tuple[float, float]]] = defaultdict(list)
        self.counted_ids: set[int] = set()
        self.events: List[CountEvent] = []
        self.direction_counts = {"up": 0, "down": 0, "total": 0}
        self.class_counts: Dict[str, Dict[str, int]] = defaultdict(
            lambda: {"up": 0, "down": 0, "total": 0}
        )

    def configure_line(self, width: int, height: int) -> None:
        """根据视频尺寸把比例坐标转换为像素坐标。"""
        self.frame_width = width
        self.frame_height = height
        self.line_y = int(height * self.line_y_ratio)
        self.line_x1 = int(width * self.line_x1_ratio)
        self.line_x2 = int(width * self.line_x2_ratio)

    @staticmethod
    def crossing_direction(
        previous_y: float,
        current_y: float,
        line_y: int,
        current_x: float,
        line_x1: int,
        line_x2: int,
    ) -> str:
        """判断车辆底部中心点是否越过检测线。"""
        if not (line_x1 <= current_x <= line_x2):
            return ""
        if previous_y < line_y <= current_y:
            return "down"
        if previous_y > line_y >= current_y:
            return "up"
        return ""

    def _draw_panel(self, frame: np.ndarray) -> None:
        """绘制左上角统计面板。"""
        panel_w, panel_h = 310, 132
        overlay = frame.copy()
        cv2.rectangle(overlay, (12, 12), (panel_w, panel_h), COLOR_PANEL, -1)
        cv2.addWeighted(overlay, 0.72, frame, 0.28, 0, frame)

        lines = [
            f"TOTAL: {self.direction_counts['total']}",
            f"DOWN: {self.direction_counts['down']}",
            f"UP: {self.direction_counts['up']}",
            f"LINE Y: {self.line_y}",
        ]
        for i, text in enumerate(lines):
            cv2.putText(
                frame,
                text,
                (28, 43 + i * 27),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.72,
                COLOR_TEXT,
                2,
                cv2.LINE_AA,
            )

    def _draw_line(self, frame: np.ndarray) -> None:
        """绘制虚拟检测线。"""
        cv2.line(
            frame,
            (self.line_x1, self.line_y),
            (self.line_x2, self.line_y),
            COLOR_LINE,
            3,
            cv2.LINE_AA,
        )
        label = "COUNT LINE"
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.62, 2)
        label_x = max(12, self.line_x1 + 12)
        cv2.rectangle(
            frame,
            (label_x - 7, self.line_y - th - 12),
            (label_x + tw + 7, self.line_y),
            COLOR_LINE,
            -1,
        )
        cv2.putText(
            frame,
            label,
            (label_x, self.line_y - 8),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.62,
            (0, 0, 0),
            2,
            cv2.LINE_AA,
        )

    def _draw_trail(self, frame: np.ndarray, track_id: int) -> None:
        """绘制车辆底部中心点的运动轨迹。"""
        points = self.trails.get(track_id, [])
        if len(points) < 2:
            return
        for i in range(1, len(points)):
            alpha_color = (
                int(255 * i / len(points)),
                int(180 * i / len(points)),
                0,
            )
            cv2.line(
                frame,
                (int(points[i - 1][0]), int(points[i - 1][1])),
                (int(points[i][0]), int(points[i][1])),
                alpha_color,
                2,
                cv2.LINE_AA,
            )

    def process_frame(
        self,
        frame: np.ndarray,
        frame_index: int,
        fps: float,
    ) -> Tuple[np.ndarray, List[CountEvent]]:
        """处理一帧，返回标注后的图像和本帧新增计数事件。"""
        if self.frame_width == 0:
            self.configure_line(frame.shape[1], frame.shape[0])

        results = self.model.track(
            frame,
            persist=True,
            tracker=self.tracker,
            conf=self.conf,
            iou=self.iou,
            classes=self.classes,
            device=self.device,
            verbose=False,
        )
        result = results[0]
        annotated = frame.copy()
        self._draw_line(annotated)

        new_events: List[CountEvent] = []

        if result.boxes is not None and result.boxes.id is not None:
            boxes_xyxy = result.boxes.xyxy.cpu().numpy()
            track_ids = result.boxes.id.int().cpu().numpy()
            class_ids = result.boxes.cls.int().cpu().numpy()
            confidences = result.boxes.conf.cpu().numpy()

            for box, track_id, class_id, confidence in zip(
                boxes_xyxy, track_ids, class_ids, confidences
            ):
                x1, y1, x2, y2 = [float(v) for v in box]
                track_id = int(track_id)
                class_id = int(class_id)
                confidence = float(confidence)
                class_name = self.class_names.get(class_id, str(class_id))

                center_x = (x1 + x2) / 2.0
                bottom_y = y2

                if self.show_trails:
                    trail = self.trails[track_id]
                    trail.append((center_x, bottom_y))
                    if len(trail) > 35:
                        trail.pop(0)
                    self._draw_trail(annotated, track_id)

                color = COLOR_BOX
                label = f"{class_name} ID:{track_id} {confidence:.2f}"
                cv2.rectangle(
                    annotated,
                    (int(x1), int(y1)),
                    (int(x2), int(y2)),
                    color,
                    2,
                    cv2.LINE_AA,
                )
                (tw, th), _ = cv2.getTextSize(
                    label, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 2
                )
                cv2.rectangle(
                    annotated,
                    (int(x1), max(0, int(y1) - th - 10)),
                    (int(x1) + tw + 10, int(y1)),
                    color,
                    -1,
                )
                cv2.putText(
                    annotated,
                    label,
                    (int(x1) + 5, max(18, int(y1) - 6)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.55,
                    (0, 0, 0),
                    2,
                    cv2.LINE_AA,
                )

                previous = self.previous_bottom.get(track_id)
                direction = ""

                # 仅对每个跟踪 ID 计数一次，避免同一辆车反复触发。
                if previous is not None and track_id not in self.counted_ids:
                    _, prev_y = previous
                    direction = self.crossing_direction(
                        previous_y=prev_y,
                        current_y=bottom_y,
                        line_y=self.line_y,
                        current_x=center_x,
                        line_x1=self.line_x1,
                        line_x2=self.line_x2,
                    )

                if direction:
                    event = CountEvent(
                        frame=frame_index,
                        time_seconds=round(frame_index / max(fps, 1.0), 3),
                        track_id=track_id,
                        class_id=class_id,
                        class_name=class_name,
                        confidence=round(confidence, 4),
                        direction=direction,
                        x=round(center_x, 2),
                        y=round(bottom_y, 2),
                    )
                    self.events.append(event)
                    new_events.append(event)
                    self.counted_ids.add(track_id)
                    self.direction_counts[direction] += 1
                    self.direction_counts["total"] += 1
                    self.class_counts[class_name][direction] += 1
                    self.class_counts[class_name]["total"] += 1

                    event_color = COLOR_DOWN if direction == "down" else COLOR_UP
                    cv2.circle(
                        annotated,
                        (int(center_x), self.line_y),
                        10,
                        event_color,
                        -1,
                        cv2.LINE_AA,
                    )
                    cv2.putText(
                        annotated,
                        direction.upper(),
                        (int(center_x) + 12, self.line_y - 12),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.7,
                        event_color,
                        2,
                        cv2.LINE_AA,
                    )

                self.previous_bottom[track_id] = (center_x, bottom_y)

        self._draw_panel(annotated)
        return annotated, new_events

    def write_event_csv(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        fieldnames = list(CountEvent.__dataclass_fields__.keys())
        with path.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for event in self.events:
                writer.writerow(asdict(event))

    def write_summary_csv(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["class_name", "up", "down", "total"])
            for class_name in sorted(self.class_counts):
                row = self.class_counts[class_name]
                writer.writerow([class_name, row["up"], row["down"], row["total"]])
            writer.writerow(
                [
                    "ALL",
                    self.direction_counts["up"],
                    self.direction_counts["down"],
                    self.direction_counts["total"],
                ]
            )

    def write_summary_json(
        self,
        path: Path,
        source: str,
        fps: float,
        total_frames: int,
        output_video: Optional[str],
        elapsed_seconds: float,
    ) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        summary = {
            "source": source,
            "model": self.model_path,
            "tracker": self.tracker,
            "device": self.device,
            "confidence_threshold": self.conf,
            "iou_threshold": self.iou,
            "vehicle_classes": self.classes,
            "line_y_ratio": self.line_y_ratio,
            "line_y_pixel": self.line_y,
            "video_fps": round(fps, 3),
            "total_frames": total_frames,
            "duration_seconds": round(total_frames / max(fps, 1.0), 3),
            "processing_seconds": round(elapsed_seconds, 3),
            "counts": self.direction_counts,
            "class_counts": dict(self.class_counts),
            "event_count": len(self.events),
            "output_video": output_video,
        }
        path.write_text(
            json.dumps(summary, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def run(
        self,
        source: str,
        output_video: Path,
        event_csv: Path,
        summary_csv: Path,
        summary_json: Path,
        snapshot_path: Optional[Path] = None,
        max_frames: int = 0,
    ) -> Dict[str, object]:
        """读取视频或摄像头，执行完整处理流程并保存结果。"""
        output_video.parent.mkdir(parents=True, exist_ok=True)
        event_csv.parent.mkdir(parents=True, exist_ok=True)
        summary_csv.parent.mkdir(parents=True, exist_ok=True)
        summary_json.parent.mkdir(parents=True, exist_ok=True)
        if snapshot_path is not None:
            snapshot_path.parent.mkdir(parents=True, exist_ok=True)

        source_value: object = int(source) if source.isdigit() else source
        cap = cv2.VideoCapture(source_value)
        if not cap.isOpened():
            raise RuntimeError(f"无法打开视频源：{source}")

        fps = cap.get(cv2.CAP_PROP_FPS)
        if not math.isfinite(fps) or fps <= 1:
            fps = 25.0
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.configure_line(width, height)

        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(
            str(output_video), fourcc, fps, (width, height)
        )
        if not writer.isOpened():
            cap.release()
            raise RuntimeError(f"无法创建输出视频：{output_video}")

        started = time.time()
        frame_index = 0
        snapshot_saved = False
        last_frame: Optional[np.ndarray] = None
        print(
            f"开始处理：{source} | {width}x{height} | {fps:.2f} FPS | "
            f"检测线 y={self.line_y}"
        )

        try:
            while True:
                ok, frame = cap.read()
                if not ok:
                    break

                annotated, new_events = self.process_frame(frame, frame_index, fps)
                writer.write(annotated)
                last_frame = annotated

                if snapshot_path is not None and not snapshot_saved and new_events:
                    cv2.imwrite(str(snapshot_path), annotated)
                    snapshot_saved = True

                if frame_index % 30 == 0:
                    print(
                        f"帧 {frame_index + 1}/{total_frames or '?'} | "
                        f"累计车辆 {self.direction_counts['total']} | "
                        f"本帧新增 {len(new_events)}"
                    )
                frame_index += 1
                if max_frames > 0 and frame_index >= max_frames:
                    print(f"已达到 --max-frames={max_frames}，提前结束处理。")
                    break
        finally:
            cap.release()
            writer.release()

        if last_frame is not None:
            final_snapshot_path = output_video.with_name(
                f"{output_video.stem}_final.jpg"
            )
            cv2.imwrite(str(final_snapshot_path), last_frame)

        elapsed = time.time() - started
        self.write_event_csv(event_csv)
        self.write_summary_csv(summary_csv)
        self.write_summary_json(
            summary_json,
            source=source,
            fps=fps,
            total_frames=frame_index,
            output_video=str(output_video),
            elapsed_seconds=elapsed,
        )

        print(
            f"处理完成：共 {frame_index} 帧，计数 {self.direction_counts['total']} 辆，"
            f"用时 {elapsed:.1f} 秒。"
        )
        print(f"标注视频：{output_video}")
        print(f"事件明细：{event_csv}")
        print(f"汇总文件：{summary_json}")

        return {
            "frames": frame_index,
            "counts": self.direction_counts,
            "events": len(self.events),
            "elapsed_seconds": elapsed,
        }


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="基于 YOLO 的车辆检测、跟踪与越线计数系统"
    )
    parser.add_argument(
        "--source",
        default="assets/ground-vehicles-airport.mp4",
        help="视频文件路径、图片序列或摄像头编号，例如 0",
    )
    parser.add_argument("--model", default="yolov8n.pt", help="YOLO 模型权重")
    parser.add_argument("--tracker", default="bytetrack.yaml", help="跟踪器配置")
    parser.add_argument("--device", default="cpu", help="推理设备，例如 cpu 或 0")
    parser.add_argument("--conf", type=float, default=0.35, help="置信度阈值")
    parser.add_argument("--iou", type=float, default=0.5, help="NMS IoU 阈值")
    parser.add_argument(
        "--line-y",
        type=float,
        default=0.62,
        help="检测线纵向位置比例，范围 0~1，默认 0.62",
    )
    parser.add_argument("--line-x1", type=float, default=0.0, help="检测线起点比例")
    parser.add_argument("--line-x2", type=float, default=1.0, help="检测线终点比例")
    parser.add_argument(
        "--output-dir",
        default="outputs",
        help="输出目录",
    )
    parser.add_argument("--no-trails", action="store_true", help="不绘制车辆轨迹")
    parser.add_argument(
        "--max-frames",
        type=int,
        default=0,
        help="最多处理多少帧；0 表示处理完整视频",
    )
    return parser


def main() -> None:
    args = build_arg_parser().parse_args()
    root = Path(__file__).resolve().parents[1]
    output_dir = (root / args.output_dir).resolve()
    source_path = args.source
    if not source_path.isdigit():
        candidate = Path(source_path)
        if not candidate.is_absolute():
            candidate = root / candidate
        source_path = str(candidate.resolve())

    stem = Path(source_path).stem if not source_path.isdigit() else "camera"
    counter = VehicleCounter(
        model_path=args.model,
        tracker=args.tracker,
        conf=args.conf,
        iou=args.iou,
        device=args.device,
        line_y_ratio=args.line_y,
        line_x1_ratio=args.line_x1,
        line_x2_ratio=args.line_x2,
        show_trails=not args.no_trails,
    )
    counter.run(
        source=source_path,
        output_video=output_dir / f"{stem}_annotated.mp4",
        event_csv=output_dir / f"{stem}_events.csv",
        summary_csv=output_dir / f"{stem}_summary.csv",
        summary_json=output_dir / f"{stem}_summary.json",
        snapshot_path=output_dir / f"{stem}_snapshot.jpg",
        max_frames=args.max_frames,
    )


if __name__ == "__main__":
    main()
