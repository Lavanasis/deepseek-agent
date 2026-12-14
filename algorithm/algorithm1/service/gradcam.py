"""Grad-CAM 热力图：把模型关注的区域叠加到算法裁剪后的人脸图上。

实现参考 algorithm1/gradcam 下的脚本，但做了两点收敛：
1. 不依赖 matplotlib，直接用 OpenCV 生成 JET 热力图；
2. 优先使用 MI_Net_original 暴露的 region_i_layer，保持热力图与检测模型一致。
"""

from __future__ import annotations

import base64
import logging

import cv2
import numpy as np
import torch
import torch.nn.functional as F

logger = logging.getLogger(__name__)

# 高响应区域阈值：归一化 CAM >= 0.5 视为高响应
HEAT_AREA_THRESHOLD = 0.5


class GradCamGenerator:
    """在模型 forward 时挂 hook，backward 后合并四个骨干的 CAM。"""

    def __init__(self, model: torch.nn.Module, device: str = "cpu") -> None:
        self._model = model
        self._device = device
        self._layers = _resolve_target_layers(model)
        self._feature_maps: list[torch.Tensor | None] = [None] * len(self._layers)
        self._gradients: list[torch.Tensor | None] = [None] * len(self._layers)
        self._handles = []

        for index, layer in enumerate(self._layers):
            self._handles.append(
                layer.register_forward_hook(
                    lambda module, inputs, output, idx=index: self._feature_maps.__setitem__(
                        idx, output
                    )
                )
            )
            self._handles.append(
                layer.register_full_backward_hook(
                    lambda module, grad_input, grad_output, idx=index: self._gradients.__setitem__(
                        idx, grad_output[0]
                    )
                )
            )

    @property
    def available(self) -> bool:
        return bool(self._layers)

    def reset(self) -> None:
        self._feature_maps[:] = [None] * len(self._layers)
        self._gradients[:] = [None] * len(self._layers)

    def generate(
        self,
        face_bgr: np.ndarray,
        output: dict,
        target_class: int = 1,
    ) -> tuple[str | None, dict[str, float] | None]:
        """返回 (热力图叠加 PNG base64, 统计值)；失败返回 (None, None)。"""
        if not self._layers:
            return None, None
        if "p_y_given_z" not in output:
            return None, None

        score = output["p_y_given_z"][0, target_class]
        self._model.zero_grad(set_to_none=True)
        score.backward()

        cams: list[np.ndarray] = []
        height, width = face_bgr.shape[:2]
        for feature_map, gradient in zip(self._feature_maps, self._gradients):
            if feature_map is None or gradient is None:
                continue
            cam = _layer_cam(feature_map, gradient)
            if cam is None:
                continue
            cam = cv2.resize(cam, (width, height), interpolation=cv2.INTER_LINEAR)
            cams.append(_normalize(cam))

        if not cams:
            return None, None

        merged = _normalize(np.mean(cams, axis=0))
        stats = {
            "heat_mean": round(float(merged.mean()), 6),
            "heat_max": round(float(merged.max()), 6),
            "heat_area_ratio": round(
                float((merged >= HEAT_AREA_THRESHOLD).mean()), 6
            ),
        }
        return _overlay_png(face_bgr, merged), stats


def _resolve_target_layers(model: torch.nn.Module) -> list[torch.nn.Module]:
    """优先使用 MI_Net_original 暴露的 region_i_layer。"""
    region_layers = [getattr(model, f"region_{i}_layer", None) for i in range(1, 5)]
    if all(layer is not None for layer in region_layers):
        return region_layers  # type: ignore[return-value]

    # 兼容将 region_model 定义为 nn.Sequential 的变体
    try:
        region_models = [getattr(model, f"region_model{i}") for i in range(1, 5)]
        if all(isinstance(item, torch.nn.Sequential) for item in region_models):
            return [item[-1] for item in region_models]
    except AttributeError:
        pass

    logger.warning("无法解析 Grad-CAM 目标层，热力图关闭")
    return []


def _layer_cam(
    feature_map: torch.Tensor, gradient: torch.Tensor
) -> np.ndarray | None:
    if not isinstance(feature_map, torch.Tensor) or not isinstance(
        gradient, torch.Tensor
    ):
        return None

    if feature_map.dim() == 2:
        feature_map = feature_map.unsqueeze(-1).unsqueeze(-1)
        gradient = gradient.unsqueeze(-1).unsqueeze(-1)
    elif feature_map.dim() == 3:
        batch, tokens, channels = feature_map.shape
        side = int(tokens**0.5)
        if side * side != tokens:
            return None
        feature_map = feature_map.permute(0, 2, 1).reshape(
            batch, channels, side, side
        )
        gradient = gradient.permute(0, 2, 1).reshape(batch, channels, side, side)

    if feature_map.dim() != 4 or gradient.dim() != 4:
        return None
    if feature_map.shape[1] != gradient.shape[1]:
        return None

    weights = gradient.mean(dim=(2, 3), keepdim=True)
    cam = F.relu((feature_map * weights).sum(dim=1, keepdim=True))
    return cam[0, 0].detach().cpu().numpy()


def _normalize(cam: np.ndarray) -> np.ndarray:
    cam = cam.astype(np.float32)
    minimum = float(cam.min())
    maximum = float(cam.max())
    if maximum - minimum <= 1e-6:
        return np.zeros_like(cam)
    return (cam - minimum) / (maximum - minimum)


def _overlay_png(face_bgr: np.ndarray, cam: np.ndarray) -> str | None:
    heat = cv2.applyColorMap(
        np.uint8(np.clip(cam, 0.0, 1.0) * 255), cv2.COLORMAP_JET
    )
    heat = cv2.resize(heat, (face_bgr.shape[1], face_bgr.shape[0]))
    overlay = cv2.addWeighted(face_bgr, 0.55, heat, 0.45, 0)
    ok, buffer = cv2.imencode(".png", overlay)
    if not ok:
        return None
    return base64.b64encode(buffer.tobytes()).decode("ascii")
