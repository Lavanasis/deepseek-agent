"""媒体内容探测：以真实解码结果为准，不信任扩展名。

Pillow 负责图片解码与 EXIF 读取；视频魔数只用于在图片入口给出明确错误。
"""

from dataclasses import dataclass, field
from io import BytesIO

from PIL import Image, UnidentifiedImageError

from app.core.errors import AppError, ErrorCode

ALLOWED_IMAGE_FORMATS = {
    "JPEG": ("image/jpeg", "jpg"),
    "PNG": ("image/png", "png"),
    "WEBP": ("image/webp", "webp"),
}

EXIF_TAGS = {
    271: "make",
    272: "model",
    305: "software",
    306: "datetime",
}

_VIDEO_MAGICS = (
    b"AVI ",
    b"\x1aE\xdf\xa3",
    b"\x00\x00\x01\xba",
    b"\x00\x00\x01\xb3",
)


@dataclass
class ImageProbeResult:
    mime: str
    ext: str
    width: int
    height: int
    probe: dict = field(default_factory=dict)
    normalized: bytes = b""


def looks_like_video(raw: bytes) -> bool:
    """根据文件头判断是否是常见视频容器。"""
    if len(raw) >= 12 and raw[4:8] == b"ftyp":
        return True
    if raw[:4] == b"RIFF" and raw[8:12] == b"AVI ":
        return True
    return any(raw.startswith(magic) for magic in _VIDEO_MAGICS)


def probe_image(
    raw: bytes,
    *,
    max_bytes: int,
    max_pixels: int,
) -> ImageProbeResult:
    """真实解码图片并重新编码，剥离 EXIF 中的敏感信息。"""
    if not raw:
        raise AppError(400, ErrorCode.INVALID_IMAGE, "图片内容为空")
    if len(raw) > max_bytes:
        raise AppError(413, ErrorCode.MEDIA_TOO_LARGE, "图片超过大小限制")
    if looks_like_video(raw):
        raise AppError(
            422,
            ErrorCode.WRONG_ENDPOINT,
            "检测到视频文件，请使用视频直链接口",
        )

    try:
        with Image.open(BytesIO(raw)) as image:
            image_format = (image.format or "").upper()
            if image_format not in ALLOWED_IMAGE_FORMATS:
                raise AppError(
                    422,
                    ErrorCode.MEDIA_TYPE_UNSUPPORTED,
                    "仅支持 jpg / png / webp 图片",
                )
            width, height = image.size
            if width <= 0 or height <= 0:
                raise AppError(400, ErrorCode.INVALID_IMAGE, "图片尺寸非法")
            if width * height > max_pixels:
                raise AppError(413, ErrorCode.MEDIA_TOO_LARGE, "图片像素过大")
            probe = _read_exif(image)
            image.load()
            normalized = _reencode(image, image_format)
    except AppError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise AppError(400, ErrorCode.INVALID_IMAGE, "图片解码失败") from exc

    mime, ext = ALLOWED_IMAGE_FORMATS[image_format]
    probe["format"] = image_format
    return ImageProbeResult(
        mime=mime,
        ext=ext,
        width=width,
        height=height,
        probe=probe,
        normalized=normalized,
    )


def _read_exif(image: Image.Image) -> dict:
    """只保留与鉴伪相关的 EXIF 字段，GPS 等敏感信息不落库。"""
    try:
        exif = image.getexif()
    except (AttributeError, OSError, ValueError):
        return {}
    result: dict = {}
    for tag, name in EXIF_TAGS.items():
        value = exif.get(tag)
        if value:
            result[name] = str(value)[:120]
    return result


def _reencode(image: Image.Image, image_format: str) -> bytes:
    """重新编码以剥离原始 EXIF，保持原格式与透明通道。"""
    buffer = BytesIO()
    if image_format == "JPEG":
        image.convert("RGB").save(buffer, format="JPEG", quality=92, optimize=True)
    elif image_format == "PNG":
        image.save(buffer, format="PNG", optimize=True)
    else:
        image.save(buffer, format="WEBP", quality=92, method=4)
    return buffer.getvalue()
