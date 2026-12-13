"""媒体业务：真实解码、去重、落盘与内容读取。"""

import hashlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.core.config import Settings
from app.core.errors import AppError, ErrorCode
from app.core.media_probe import probe_image
from app.core.storage import LocalStorage
from app.repositories.media import MediaAsset, MediaRepository


class MediaService:
    def __init__(
        self,
        settings: Settings,
        media: MediaRepository,
        storage: LocalStorage,
    ) -> None:
        self._settings = settings
        self._media = media
        self._storage = storage

    def ingest_image(self, user_id: str, raw: bytes) -> MediaAsset:
        probe = probe_image(
            raw,
            max_bytes=self._settings.max_image_bytes,
            max_pixels=self._settings.max_image_pixels,
        )
        sha256 = hashlib.sha256(raw).hexdigest()
        existing = self._media.get_by_sha256(user_id, sha256)
        if existing is not None:
            return existing

        storage_uri = self._storage.save_media(
            sha256, probe.ext, probe.normalized
        )
        expires_at = datetime.now(timezone.utc) + timedelta(
            days=self._settings.media_retention_days
        )
        return self._media.create(
            user_id=user_id,
            sha256=sha256,
            kind="image",
            source="upload",
            storage_uri=storage_uri,
            mime=probe.mime,
            size_bytes=len(probe.normalized),
            width=probe.width,
            height=probe.height,
            duration_ms=None,
            fps=None,
            probe=probe.probe,
            expires_at=expires_at,
        )

    def get_or_404(self, user_id: str, media_id: str) -> MediaAsset:
        media = self._media.get_for_user(media_id, user_id)
        if media is None:
            raise AppError(404, ErrorCode.RESOURCE_NOT_FOUND, "媒体不存在")
        return media

    def content_path(self, media: MediaAsset) -> Path:
        path = self._storage.media_path(media.storage_uri)
        if not path.is_file():
            raise AppError(404, ErrorCode.RESOURCE_NOT_FOUND, "媒体文件不存在")
        return path
