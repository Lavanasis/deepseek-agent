"""权重加载：权重路径与模型结构都在算法侧，后端不感知。"""

import sys
from pathlib import Path
from types import ModuleType

from .settings import ServiceSettings

ALGORITHM_ROOT = Path(__file__).resolve().parents[1]


def _import_model_module() -> ModuleType:
    root = str(ALGORITHM_ROOT)
    if root not in sys.path:
        sys.path.insert(0, root)

    # 当前使用 MI_Net_original（4 × ResNet34），与
    # weights/model_best_FF++C23_baseline.pth 等基线 checkpoint 对齐。
    from models.MI_Net_original import MI_Net  # noqa: PLC0415

    return MI_Net


def load_model(settings: ServiceSettings):
    path = settings.resolved_weights
    if path is None:
        raise FileNotFoundError("未配置可用的算法权重")

    import torch  # noqa: PLC0415

    model_class = _import_model_module()
    model = model_class(num_regions=settings.num_regions, num_classes=2)
    checkpoint = torch.load(str(path), map_location=settings.device)
    state_dict = checkpoint.get("state_dict", checkpoint)
    result = model.load_state_dict(state_dict, strict=False)
    if result.missing_keys or result.unexpected_keys:
        raise RuntimeError(
            "权重与 MI_Net_original 结构不匹配："
            f"缺少 {len(result.missing_keys)} 个参数、"
            f"多余 {len(result.unexpected_keys)} 个参数；"
            "请使用 4 × ResNet34 的 MI_Net_original checkpoint"
        )
    model.to(settings.device)
    model.eval()
    return model


def load_cropper(settings: ServiceSettings):
    from preprocessing.face_crop import FaceCropper  # noqa: PLC0415

    return FaceCropper(
        device=None if settings.device == "auto" else settings.device,
        scale=settings.face_scale,
        output_size=settings.face_output_size,
    )
