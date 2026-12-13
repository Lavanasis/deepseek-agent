"""算法适配器协议：算法只负责“看图出分”，不做判定、不写文案。"""

from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class AlgoOutput:
    """算法单次推理输出，只包含算法真实可给出的字段。"""

    algorithm_id: str
    name: str
    version: str
    prob: float
    logits: list[float] | None = None
    heatmap_stats: dict[str, float] | None = None
    heatmap_png_b64: str | None = None
    face_crop_png_b64: str | None = None
    face_crop: dict | None = None
    latency_ms: float = 0.0
    extra: dict = field(default_factory=dict)


class AlgoAdapter(Protocol):
    """算法适配器：后端只依赖该契约，不直接 import 模型代码。"""

    algorithm_id: str
    version: str
    supports_heatmap: bool

    def infer(
        self,
        image: bytes,
        *,
        sha256: str,
        image_size: tuple[int, int] | None,
        params: dict,
    ) -> AlgoOutput: ...
