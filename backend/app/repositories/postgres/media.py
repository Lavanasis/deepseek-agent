"""media_assets 表的 PostgreSQL 实现。"""

import secrets
from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.db.models import MediaAssetTable, to_utc
from app.repositories.media import MediaAsset


def _to_media(row: MediaAssetTable) -> MediaAsset:
    return MediaAsset(
        id=row.id,
        user_id=row.user_id,
        sha256=row.sha256,
        kind=row.kind,
        source=row.source,
        storage_uri=row.storage_uri,
        mime=row.mime,
        size_bytes=row.size_bytes,
        width=row.width,
        height=row.height,
        duration_ms=row.duration_ms,
        fps=row.fps,
        probe=row.probe or {},
        status=row.status,
        error_code=row.error_code,
        error_message=row.error_message,
        created_at=to_utc(row.created_at),
        expires_at=to_utc(row.expires_at) if row.expires_at else None,
    )


class PostgresMediaRepository:
    """媒体仓储实现：依赖请求级或短生命周期 Session。"""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_for_user(self, media_id: str, user_id: str) -> MediaAsset | None:
        statement = select(MediaAssetTable).where(
            MediaAssetTable.id == media_id,
            MediaAssetTable.user_id == user_id,
        )
        row = self._session.exec(statement).first()
        return _to_media(row) if row else None

    def get(self, media_id: str) -> MediaAsset | None:
        """内部任务使用：不按用户过滤，仅 worker 与分析服务调用。"""
        row = self._session.get(MediaAssetTable, media_id)
        return _to_media(row) if row else None

    def get_by_sha256(self, user_id: str, sha256: str) -> MediaAsset | None:
        statement = select(MediaAssetTable).where(
            MediaAssetTable.user_id == user_id,
            MediaAssetTable.sha256 == sha256,
        )
        row = self._session.exec(statement).first()
        return _to_media(row) if row else None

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
    ) -> MediaAsset:
        row = MediaAssetTable(
            id=media_id or f"m_{secrets.token_hex(8)}",
            user_id=user_id,
            sha256=sha256,
            kind=kind,
            source=source,
            storage_uri=storage_uri,
            mime=mime,
            size_bytes=size_bytes,
            width=width,
            height=height,
            duration_ms=duration_ms,
            fps=fps,
            probe=probe,
            status="ready",
            created_at=datetime.now(timezone.utc),
            expires_at=expires_at,
        )
        self._session.add(row)
        try:
            self._session.flush()
        except IntegrityError:
            # 并发上传同一文件：回滚后返回先落库的记录
            self._session.rollback()
            existing = self.get_by_sha256(user_id, sha256)
            if existing is not None:
                return existing
            raise
        return _to_media(row)
