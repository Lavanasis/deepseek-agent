"""算法 1 推理封装：统一人脸裁剪 + 模型推理 + 概率输出。"""

import base64
import hashlib
import logging
import threading
import time

import cv2

from .preprocessing import decode_bgr, to_model_input
from .settings import ServiceSettings

logger = logging.getLogger(__name__)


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
        self._gradcam = None
        self._lock = threading.Lock()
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
        from .gradcam import GradCamGenerator  # noqa: PLC0415
        from .model_loader import load_cropper, load_model  # noqa: PLC0415

        self._cropper = load_cropper(self._settings)
        self._model = load_model(self._settings)
        self._gradcam = GradCamGenerator(self._model, self._settings.device)

    def infer(self, image_b64: str, params: dict) -> dict:
        started = time.perf_counter()
        image = decode_bgr(image_b64)
        height, width = image.shape[:2]

        if self._mode == "real":
            with self._lock:
                self._ensure_loaded()
                crop = self._cropper.crop_image(image)
                if crop is None:
                    raise FaceNotFound()
                result = self._run_model(crop.image)
                prob = result["prob"]
                logits = result["logits"]
                heatmap_png_b64 = result["heatmap_png_b64"]
                heatmap_stats = result["heatmap_stats"]
                heads = result["heads"]
                flip_prob = result["flip_prob"]
                face_crop_png_b64 = _encode_png(crop.image)
                face_crop = {
                    "box": list(crop.box),
                    "scale": crop.scale,
                    "output_size": list(self._settings.face_output_size),
                }
        else:
            prob, logits = self._fake_prob(image_b64)
            heatmap_png_b64 = None
            heatmap_stats = None
            heads = None
            flip_prob = None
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
            "heatmap_png_b64": heatmap_png_b64,
            "heatmap_stats": heatmap_stats,
            "face_crop": face_crop,
            "face_crop_png_b64": face_crop_png_b64,
            "heads": heads,
            "flip_prob": flip_prob,
            "version": self._settings.version,
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
        }

    def _run_model(self, face_bgr) -> dict:
        import torch  # noqa: PLC0415

        tensor = torch.from_numpy(
            to_model_input(face_bgr, self._settings.input_size)
        ).unsqueeze(0)
        tensor = tensor.to(self._settings.device)

        self._model.zero_grad(set_to_none=True)
        if self._gradcam is not None:
            self._gradcam.reset()

        output = self._model(tensor)
        logits_tensor = output["p_y_given_z"][0].detach().float().cpu()
        probs = torch.softmax(logits_tensor.unsqueeze(0), dim=1)[0]
        prob = float(probs[1].item())
        heads = _build_heads(output, prob)

        heatmap_png_b64 = None
        heatmap_stats = None
        if self._gradcam is not None:
            try:
                heatmap_png_b64, heatmap_stats = self._gradcam.generate(
                    face_bgr, output, target_class=1
                )
            except Exception:
                logger.exception("Grad-CAM 热力图生成失败")
            finally:
                self._model.zero_grad(set_to_none=True)

        # 翻转一致性：水平翻转后再推理一次，用于判断结论是否稳定
        flip_prob = None
        try:
            with torch.no_grad():
                flipped = torch.flip(tensor, dims=[3]).contiguous()
                flip_logits = self._model(flipped)["p_y_given_z"][0]
                flip_probs = torch.softmax(
                    flip_logits.detach().float().cpu().unsqueeze(0), dim=1
                )[0]
                flip_prob = float(flip_probs[1].item())
        except Exception:
            logger.exception("翻转一致性推理失败")

        return {
            "prob": prob,
            "logits": [float(item) for item in logits_tensor.tolist()],
            "heatmap_png_b64": heatmap_png_b64,
            "heatmap_stats": heatmap_stats,
            "heads": heads,
            "flip_prob": flip_prob,
        }

    def _fake_prob(self, image_b64: str) -> tuple[float, list[float]]:
        digest = hashlib.sha256(image_b64.encode("utf-8")).hexdigest()
        prob = round(int(digest[:8], 16) / 0xFFFFFFFF, 6)
        return prob, [prob, round(1 - prob, 6)]


def _build_heads(output: dict, final_prob: float) -> dict | None:
    """汇总模型内部 6 个输出：最终头、baseline 头与 4 个去一骨干头。"""
    if "p_y_given_f_all" not in output or "p_y_given_f1_fn_list" not in output:
        return None
    import torch  # noqa: PLC0415

    baseline_logits = output["p_y_given_f_all"][0].detach().float().cpu()
    baseline_prob = float(torch.softmax(baseline_logits, dim=0)[1].item())
    local_probs = [
        float(torch.softmax(item[0].detach().float().cpu(), dim=0)[1].item())
        for item in output["p_y_given_f1_fn_list"]
    ]
    all_probs = [final_prob, baseline_prob, *local_probs]
    final_is_fake = final_prob >= 0.5
    agree_count = sum((prob >= 0.5) == final_is_fake for prob in all_probs)
    return {
        "baseline_prob": baseline_prob,
        "local_probs": local_probs,
        "head_count": len(all_probs),
        "agree_count": agree_count,
        "heads_agree": agree_count == len(all_probs),
        "head_spread": max(all_probs) - min(all_probs),
    }


def _encode_png(image_bgr) -> str | None:
    """把裁剪后的人脸编码为 PNG base64，供报告页展示模型真正看到的图。"""
    ok, buffer = cv2.imencode(".png", image_bgr)
    if not ok:
        return None
    return base64.b64encode(buffer.tobytes()).decode("ascii")
