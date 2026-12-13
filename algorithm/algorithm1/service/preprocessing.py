"""推理前预处理：BGR 解码、ImageNet 归一化，与训练保持一致。"""

import base64
import binascii

import cv2
import numpy as np

MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


class ImageDecodeError(ValueError):
    pass


def decode_bgr(image_b64: str) -> np.ndarray:
    try:
        raw = base64.b64decode(image_b64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ImageDecodeError("image_b64 不是合法 base64") from exc
    array = np.frombuffer(raw, dtype=np.uint8)
    image = cv2.imdecode(array, cv2.IMREAD_COLOR)
    if image is None or image.size == 0:
        raise ImageDecodeError("图片解码失败")
    return image


def to_model_input(face_bgr: np.ndarray, size: int) -> np.ndarray:
    """返回 CHW float32，RGB + ImageNet 归一化，直接喂给模型。"""
    resized = cv2.resize(face_bgr, (size, size))
    rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
    normalized = (rgb - MEAN) / STD
    return np.transpose(normalized, (2, 0, 1))
