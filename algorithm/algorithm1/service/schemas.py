"""/infer 与 /health 的请求 / 响应结构。"""

from pydantic import BaseModel, Field


class InferRequest(BaseModel):
    image_b64: str
    params: dict = Field(default_factory=dict)


class FaceCropOut(BaseModel):
    box: list[int]
    scale: float
    output_size: list[int]


class InferResponse(BaseModel):
    algorithm_id: str
    name: str
    prob: float
    logits: list[float] | None = None
    heatmap_png_b64: str | None = None
    heatmap_stats: dict[str, float] | None = None
    face_crop: FaceCropOut | None = None
    face_crop_png_b64: str | None = None
    # 模型内部一致性：final / baseline / 4 个 leave-one-out 头
    heads: dict | None = None
    # 水平翻转后的伪造概率，用于判定稳定度
    flip_prob: float | None = None
    version: str
    latency_ms: float
