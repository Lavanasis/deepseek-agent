"""算法 1 独立推理服务：GET /health、POST /infer。

权重接入前以 fake 模式提供稳定输出；接入后设置 ALGO_WEIGHTS_PATH 即生效。
"""

import logging

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from .adapter import Algorithm1Inference, FaceNotFound
from .preprocessing import ImageDecodeError
from .schemas import InferRequest, InferResponse
from .settings import settings

logger = logging.getLogger(__name__)

app = FastAPI(title="人脸鉴伪算法 1 推理服务", version=settings.version)
engine = Algorithm1Inference(settings)


def _error(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message}},
    )


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "mode": engine.mode,
        "version": engine.version,
        "weights": str(settings.resolved_weights) if settings.resolved_weights else None,
    }


@app.post("/infer", response_model=InferResponse)
def infer(payload: InferRequest):
    try:
        result = engine.infer(payload.image_b64, payload.params)
    except ImageDecodeError as exc:
        return _error(400, "INVALID_IMAGE", str(exc))
    except FaceNotFound:
        return _error(422, "FACE_NOT_FOUND", "未检测到清晰人脸")
    except Exception:
        logger.exception("算法推理失败")
        return _error(503, "ALGORITHM_UNAVAILABLE", "算法服务暂不可用")
    return InferResponse(**result)
