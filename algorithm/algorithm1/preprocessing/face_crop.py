"""统一人脸裁剪工具。

训练数据是裁剪后的人脸，推理阶段也必须使用同一套裁剪逻辑。
本文件提供图片、视频帧的统一入口，后续所有裁剪都从这里调用。
"""

from __future__ import annotations

import argparse
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import cv2
import numpy as np

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "True")
# 人脸检测器权重固定放在项目内，避免写入用户目录失败或污染全局缓存
os.environ.setdefault(
    "TORCH_HOME",
    str(Path(__file__).resolve().parents[1] / ".cache" / "torch"),
)

try:
    import torch
except ImportError:  # pragma: no cover - 允许在未安装 torch 的环境导入类型
    torch = None

from face_alignment import FaceAlignment, LandmarksType


def _resolve_landmarks_type() -> LandmarksType:
    """兼容不同版本 face_alignment 的枚举命名。"""
    if hasattr(LandmarksType, "TWO_D"):
        return LandmarksType.TWO_D
    return LandmarksType._2D  # type: ignore[attr-defined]


@dataclass(frozen=True)
class FaceCropResult:
    """一次人脸裁剪的结果。"""

    image: np.ndarray          # BGR，已缩放到 output_size
    box: tuple[int, int, int, int]  # left, top, right, bottom
    landmarks: np.ndarray      # N×2 关键点
    scale: float
    frame_index: int | None = None
    timestamp_ms: int | None = None


def zoom(
    box: tuple[int, int, int, int],
    scale: float,
    image_shape: tuple[int, ...],
) -> tuple[int, int, int, int]:
    """按比例向外扩展人脸框，并裁剪到图像边界内。

    参数使用 (left, top, right, bottom)，与原脚本的
    (top, right, bottom, left) 语义不同，避免坐标歧义。
    """
    left, top, right, bottom = box
    height = bottom - top
    width = right - left

    offset_x = int(width * (scale - 1) / 2)
    offset_y = int(height * (scale - 1) / 2)

    image_height, image_width = image_shape[:2]
    left = max(0, left - offset_x)
    right = min(image_width, right + offset_x)
    top = max(0, top - offset_y)
    bottom = min(image_height, bottom + offset_y)
    return left, top, right, bottom


class FaceCropper:
    """人脸检测 + 裁剪的统一封装。

    使用方式：
        cropper = FaceCropper()
        result = cropper.crop_image(image_bgr)
        if result is None:
            ...  # 未检测到人脸
    """

    def __init__(
        self,
        device: str | None = None,
        scale: float = 1.5,
        output_size: tuple[int, int] = (320, 320),
    ) -> None:
        if scale < 1.0:
            raise ValueError("scale 必须 >= 1.0")

        self.device = device or (
            "cuda" if torch is not None and torch.cuda.is_available() else "cpu"
        )
        self.scale = scale
        self.output_size = output_size
        self.fa = FaceAlignment(
            _resolve_landmarks_type(),
            device=self.device,
            # Windows 无 MSVC 编译器时 torch.compile 会在首次 forward 抛错，
            # 这里显式使用 eager，结果与编译模式一致。
            compile=False,
        )

    def crop_image(self, image: np.ndarray) -> FaceCropResult | None:
        """从 BGR 图像中裁剪最大人脸；未检测到返回 None。"""
        if image is None or image.size == 0:
            return None
        if image.ndim == 2:
            image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
        elif image.shape[2] == 4:
            image = cv2.cvtColor(image, cv2.COLOR_BGRA2BGR)

        landmarks = self.fa.get_landmarks(image)
        if not landmarks:
            return None

        # 选择面积最大的人脸，避免多人场景裁剪到背景小脸
        points = max(landmarks, key=lambda item: _points_area(item))
        left = int(np.min(points[:, 0]))
        right = int(np.max(points[:, 0]))
        top = int(np.min(points[:, 1]))
        bottom = int(np.max(points[:, 1]))

        left, top, right, bottom = zoom(
            (left, top, right, bottom), self.scale, image.shape
        )
        if right <= left or bottom <= top:
            return None

        face = image[top:bottom, left:right]
        if face.size == 0:
            return None

        face = cv2.resize(face, self.output_size)
        return FaceCropResult(
            image=face,
            box=(left, top, right, bottom),
            landmarks=points,
            scale=self.scale,
        )

    def crop_file(self, image_path: str | Path) -> FaceCropResult | None:
        """读取图片文件并裁剪人脸。"""
        image = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError(f"无法读取图片: {image_path}")
        return self.crop_image(image)

    def crop_video(
        self,
        video_path: str | Path,
        output_dir: str | Path,
        max_frames: int = 270,
        filename_prefix: str | None = None,
    ) -> list[FaceCropResult]:
        """按均匀间隔抽帧并裁剪人脸，保存到 output_dir。

        返回成功裁剪的结果列表；无人脸的帧会被跳过。
        """
        video_path = Path(video_path)
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        capture = cv2.VideoCapture(str(video_path))
        if not capture.isOpened():
            raise ValueError(f"无法打开视频: {video_path}")

        try:
            total_frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
            if total_frames <= 0:
                return []

            fps = float(capture.get(cv2.CAP_PROP_FPS) or 0)
            frame_indices = _sample_frame_indices(total_frames, max_frames)
            prefix = filename_prefix or video_path.stem
            results: list[FaceCropResult] = []

            for index, frame_index in enumerate(frame_indices):
                capture.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
                ok, frame = capture.read()
                if not ok or frame is None:
                    continue

                result = self.crop_image(frame)
                if result is None:
                    continue

                timestamp_ms = (
                    int(round(frame_index / fps * 1000)) if fps > 0 else None
                )
                result = FaceCropResult(
                    image=result.image,
                    box=result.box,
                    landmarks=result.landmarks,
                    scale=result.scale,
                    frame_index=frame_index,
                    timestamp_ms=timestamp_ms,
                )

                output_path = output_dir / f"{prefix}_{index:04d}.jpg"
                cv2.imwrite(str(output_path), result.image)
                results.append(result)
            return results
        finally:
            capture.release()


def _points_area(points: np.ndarray) -> float:
    width = float(np.max(points[:, 0]) - np.min(points[:, 0]))
    height = float(np.max(points[:, 1]) - np.min(points[:, 1]))
    return width * height


def _sample_frame_indices(total_frames: int, max_frames: int) -> list[int]:
    """均匀抽取不超过 max_frames 帧，保留最后一帧。"""
    if total_frames <= max_frames:
        return list(range(total_frames))

    step = total_frames / max_frames
    indices = [int(index * step) for index in range(max_frames)]
    if indices[-1] != total_frames - 1:
        indices[-1] = total_frames - 1
    return sorted(set(indices))


def _parse_size(value: str) -> tuple[int, int]:
    parts = value.lower().replace("x", ",").split(",")
    if len(parts) != 2:
        raise argparse.ArgumentTypeError("size 格式应为 320x320")
    return int(parts[0]), int(parts[1])


def main() -> None:
    parser = argparse.ArgumentParser(description="统一人脸裁剪工具")
    parser.add_argument("--image", type=str, help="输入图片路径")
    parser.add_argument("--video", type=str, help="输入视频路径")
    parser.add_argument("--output-dir", type=str, default="data/faces", help="输出目录")
    parser.add_argument("--size", type=_parse_size, default=(320, 320))
    parser.add_argument("--scale", type=float, default=1.5)
    parser.add_argument("--device", type=str, default=None, help="cuda / cpu")
    parser.add_argument("--max-frames", type=int, default=270)
    args = parser.parse_args()

    if not args.image and not args.video:
        parser.error("至少提供 --image 或 --video")

    cropper = FaceCropper(
        device=args.device,
        scale=args.scale,
        output_size=args.size,
    )

    if args.image:
        result = cropper.crop_file(args.image)
        if result is None:
            print("未检测到人脸")
            return
        output_dir = Path(args.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f"{Path(args.image).stem}_face.jpg"
        cv2.imwrite(str(output_path), result.image)
        print(f"已保存: {output_path}")

    if args.video:
        results = cropper.crop_video(
            args.video,
            args.output_dir,
            max_frames=args.max_frames,
        )
        print(f"完成，共裁剪 {len(results)} 帧")


if __name__ == "__main__":
    main()
