"""算法服务配置：全部来自环境变量，权重缺失时回落到 fake 模式。"""

import os
from dataclasses import dataclass, field
from pathlib import Path

ALGORITHM_ROOT = Path(__file__).resolve().parents[1]
# MI_Net_original（4 × ResNet34）基线权重；其他同结构 checkpoint 可通过
# ALGO_WEIGHTS_PATH 覆盖（如 model_best_FF++LQ.pth）。
DEFAULT_WEIGHTS_PATH = (
    ALGORITHM_ROOT / "weights" / "model_best_FF++C23_baseline.pth"
)


@dataclass(frozen=True)
class ServiceSettings:
    # auto：有可用权重就走真实推理，否则 fake；real 强制要求权重
    mode: str = os.getenv("ALGO_MODE", "auto")
    version: str = os.getenv("ALGO_VERSION", "v1.0.0")
    device: str = os.getenv("ALGO_DEVICE", "cpu")
    weights_path: str = os.getenv("ALGO_WEIGHTS_PATH", str(DEFAULT_WEIGHTS_PATH))
    face_scale: float = float(os.getenv("ALGO_FACE_SCALE", "1.5"))
    face_output_size: tuple[int, int] = field(
        default_factory=lambda: _parse_size(
            os.getenv("ALGO_FACE_OUTPUT_SIZE", "320x320")
        )
    )
    input_size: int = int(os.getenv("ALGO_INPUT_SIZE", "224"))
    num_regions: int = int(os.getenv("ALGO_NUM_REGIONS", "4"))

    @property
    def resolved_weights(self) -> Path | None:
        if not self.weights_path:
            return None
        path = Path(self.weights_path)
        return path if path.is_file() else None


def _parse_size(value: str) -> tuple[int, int]:
    left, _, right = value.lower().partition("x")
    return int(left), int(right or left)


settings = ServiceSettings()
