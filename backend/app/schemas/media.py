"""媒体上传、详情与内容的请求 / 响应模型。"""

from datetime import datetime

from app.repositories.media import MediaAsset
from app.schemas.auth import CamelModel


class MediaOut(CamelModel):
    id: str
    sha256: str
    kind: str
    source: str
    mime: str
    size_bytes: int
    width: int | None = None
    height: int | None = None
    duration_ms: int | None = None
    fps: float | None = None
    probe: dict
    status: str
    error_code: str | None = None
    error_message: str | None = None
    created_at: datetime


def media_to_out(media: MediaAsset) -> MediaOut:
    return MediaOut(
        id=media.id,
        sha256=media.sha256,
        kind=media.kind,
        source=media.source,
        mime=media.mime,
        size_bytes=media.size_bytes,
        width=media.width,
        height=media.height,
        duration_ms=media.duration_ms,
        fps=media.fps,
        probe=media.probe,
        status=media.status,
        error_code=media.error_code,
        error_message=media.error_message,
        created_at=media.created_at,
    )
