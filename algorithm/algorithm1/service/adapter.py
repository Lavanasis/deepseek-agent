"""算法 1 推理封装：统一人脸裁剪 + 模型推理 + 概率输出。"""

import base64
import hashlib
import time

import cv2

from .preprocessing import decode_bgr, to_model_input
from .settings import ServiceSettings


class FaceNotFound(Exception):
    pass


class Algorithm1Inference:
    """权重缺失时以 fake 模式返回确定性概率，便于先跑通后端契约。"""

    algorithm_id = "algo_a"
    name = "算法 1"

    def __init__(self, settings: ServiceSettings) -> None:
        self._settings = settings
        self._model = None
        self._cropper = None
        self._mode = self._resolve_mode()

    @property
    def mode(self) -> str:
        return self._mode

    @property
    def version(self) -> str:
        return self._settings.version

    def _resolve_mode(self) -> str:
        if self._settings.mode == "fake":
            return "fake"
        if self._settings.resolved_weights is not None:
            return "real"
        if self._settings.mode == "real":
            raise RuntimeError("ALGO_MODE=real 但未找到算法权重")
        return "fake"

    def _ensure_loaded(self) -> None:
        if self._model is not None:
            return
        from .model_loader import load_cropper, load_model  # noqa: PLC0415

        self._cropper = load_cropper(self._settings)
        self._model = load_model(self._settings)

    def infer(self, image_b64: str, params: dict) -> dict:
        started = time.perf_counter()
        image = decode_bgr(image_b64)
        height, width = image.shape[:2]

        if self._mode == "real":
            self._ensure_loaded()
            crop = self._cropper.crop_image(image)
            if crop is None:
                raise FaceNotFound()
            prob, logits = self._run_model(crop.image)
            face_crop_png_b64 = _encode_png(crop.image)
            face_crop = {
                "box": list(crop.box),
                "scale": crop.scale,
                "output_size": list(self._settings.face_output_size),
            }
        else:
            prob, logits = self._fake_prob(image_b64)
            face_crop_png_b64 = None
            face_crop = {
                "box": [0, 0, width, height],
                "scale": 1.0,
                "output_size": [
                    self._settings.input_size,
                    self._settings.input_size,
                ],
            }

        return {
            "algorithm_id": self.algorithm_id,
            "name": self.name,
            "prob": prob,
            "logits": logits,
            "heatmap_png_b64": None,
            "heatmap_stats": None,
            "face_crop": face_crop,
            "face_crop_png_b64": face_crop_png_b64,
            "version": self._settings.version,
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
        }

    def _run_model(self, face_bgr) -> tuple[float, list[float]]:
        import torch  # noqa: PLC0415

        tensor = torch.from_numpy(
            to_model_input(face_bgr, self._settings.input_size)
        ).unsqueeze(0)
        tensor = tensor.to(self._settings.device)
        with torch.no_grad():
            output = self._model(tensor)
        logits = output["p_y_given_z"][0].detach().float().cpu()
        probs = torch.softmax(logits.unsqueeze(0), dim=1)[0]
        return float(probs[1].item()), [float(item) for item in logits.tolist()]

    def _fake_prob(self, image_b64: str) -> tuple[float, list[float]]:
        digest = hashlib.sha256(image_b64.encode("utf-8")).hexdigest()
        prob = round(int(digest[:8], 16) / 0xFFFFFFFF, 6)
        return prob, [prob, round(1 - prob, 6)]


def _encode_png(image_bgr) -> str | None:
    """把裁剪后的人脸编码为 PNG base64，供报告页展示模型真正看到的图。"""
    ok, buffer = cv2.imencode(".png", image_bgr)
    if not ok:
        return None
    return base64.b64encode(buffer.tobytes()).decode("ascii")
