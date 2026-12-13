"""媒体探测：真实解码、大小限制与视频误入口。"""

from io import BytesIO

from PIL import Image

from app.core.errors import AppError
from app.core.media_probe import probe_image


def make_png(size: tuple[int, int] = (32, 24)) -> bytes:
    buffer = BytesIO()
    Image.new("RGB", size, (120, 130, 140)).save(buffer, format="PNG")
    return buffer.getvalue()


def test_png_is_probed_and_reencoded() -> None:
    raw = make_png()
    result = probe_image(raw, max_bytes=1024 * 1024, max_pixels=10_000_000)

    assert result.mime == "image/png"
    assert result.ext == "png"
    assert (result.width, result.height) == (32, 24)
    assert result.normalized
    assert result.probe["format"] == "PNG"


def test_video_magic_is_rejected_by_image_endpoint() -> None:
    raw = b"\x00\x00\x00\x18ftypmp42" + b"0" * 32

    try:
        probe_image(raw, max_bytes=1024, max_pixels=10_000)
    except AppError as exc:
        assert exc.status_code == 422
        assert exc.code.value == "WRONG_ENDPOINT"
        return
    raise AssertionError("视频文件必须被图片入口拒绝")


def test_corrupted_image_is_invalid() -> None:
    try:
        probe_image(b"not-an-image", max_bytes=1024, max_pixels=10_000)
    except AppError as exc:
        assert exc.status_code == 400
        assert exc.code.value == "INVALID_IMAGE"
        return
    raise AssertionError("损坏文件必须返回 INVALID_IMAGE")


def test_oversized_image_is_rejected() -> None:
    raw = make_png()

    try:
        probe_image(raw, max_bytes=len(raw) - 1, max_pixels=10_000_000)
    except AppError as exc:
        assert exc.status_code == 413
        assert exc.code.value == "MEDIA_TOO_LARGE"
        return
    raise AssertionError("超大图片必须被拒绝")
