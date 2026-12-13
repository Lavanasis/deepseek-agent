"""媒体数据模型与仓储契约：所有查询都必须带 user_id，避免越权。"""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass
class MediaAsset:
    id: str
    user_id: str
    sha256: str
    kind: str
    source: str
    storage_uri: str
    mime: str
    size_bytes: int
    width: int | None
    height: int | None
    duration_ms: int | None
    fps: float | None
    probe: dict
    status: str
    error_code: str | None
    error_message: str | None
    created_at: datetime
    expires_at: datetime | None


class MediaRepository(Protocol):
    """媒体数据访问契约：按用户去重、按归属读取。"""

    def get_for_user(self, media_id: str, user_id: str) -> MediaAsset | None: ...

    def get(self, media_id: str) -> MediaAsset | None: ...

    def get_by_sha256(self, user_id: str, sha256: str) -> MediaAsset | None: ...

    def create(
        self,
        *,
        user_id: str,
        sha256: str,
        kind: str,
        source: str,
        storage_uri: str,
        mime: str,
        size_bytes: int,
        width: int | None,
        height: int | None,
        duration_ms: int | None,
        fps: float | None,
        probe: dict,
        expires_at: datetime | None,
        media_id: str | None = None,
    ) -> MediaAsset: ...
