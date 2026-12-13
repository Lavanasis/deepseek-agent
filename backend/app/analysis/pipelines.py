"""按 kind 选择分析流水线，新增输入形态时只追加实现。"""

from app.analysis.base import Pipeline
from app.analysis.image_pipeline import ImagePipeline
from app.core.errors import AppError, ErrorCode

PIPELINES: dict[str, Pipeline] = {
    "image": ImagePipeline(),
}


def get_pipeline(kind: str) -> Pipeline:
    pipeline = PIPELINES.get(kind)
    if pipeline is None:
        raise AppError(
            422,
            ErrorCode.MEDIA_TYPE_UNSUPPORTED,
            "当前版本仅支持图片检测",
        )
    return pipeline
