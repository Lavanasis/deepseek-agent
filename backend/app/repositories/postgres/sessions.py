"""user_sessions 表的 PostgreSQL 实现：IP 合法性校验与时间统一转 UTC。"""

from datetime import datetime, timezone
from ipaddress import ip_address

from sqlalchemy import update
from sqlmodel import Session

from app.db.models import SessionTable
from app.repositories.sessions import SessionRecord


def _parse_ip(value: str | None) -> str | None:
    """inet 列只接受合法 IP；代理头可能缺失或给出 'unknown'。"""
    if not value:
        return None
    try:
        ip_address(value)
    except ValueError:
        return None
    return value


def _to_record(row: SessionTable) -> SessionRecord:
    # psycopg 按数据库会话时区返回 timestamptz，统一转成 UTC 保证响应格式稳定
    return SessionRecord(
        token_hash=row.token_hash,
        user_id=row.user_id,
        created_at=row.created_at.astimezone(timezone.utc),
        last_seen_at=row.last_seen_at.astimezone(timezone.utc),
        expires_at=row.expires_at.astimezone(timezone.utc),
        revoked_at=(
            row.revoked_at.astimezone(timezone.utc) if row.revoked_at else None
        ),
        created_ip=str(row.created_ip) if row.created_ip else None,
        user_agent=row.user_agent,
    )


class PostgresSessionStore:
    """user_sessions 表的 PostgreSQL 实现，依赖请求级 Session。"""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, token_hash: str) -> SessionRecord | None:
        # 主键等值查询；已吊销与已过期交给 SessionManager 判断
        row = self._session.get(SessionTable, token_hash)
        return _to_record(row) if row else None

    def save(self, record: SessionRecord) -> None:
        row = self._session.get(SessionTable, record.token_hash)
        if row is None:
            row = SessionTable(
                token_hash=record.token_hash,
                user_id=record.user_id,
                created_at=record.created_at,
                last_seen_at=record.last_seen_at,
                expires_at=record.expires_at,
                created_ip=_parse_ip(record.created_ip),
                user_agent=record.user_agent[:255] if record.user_agent else None,
            )
        else:
            row.last_seen_at = record.last_seen_at
            row.expires_at = record.expires_at
        self._session.add(row)
        self._session.flush()

    def revoke(self, token_hash: str, revoked_at: datetime) -> None:
        """标记 revoked_at，保留行用于审计。"""
        row = self._session.get(SessionTable, token_hash)
        if row is not None and row.revoked_at is None:
            row.revoked_at = revoked_at

    def revoke_user(self, user_id: str, revoked_at: datetime) -> None:
        """吊销某用户的全部有效会话（封禁、改密、登出所有设备）。"""
        statement = (
            update(SessionTable)
            .where(
                SessionTable.user_id == user_id,
                SessionTable.revoked_at.is_(None),
            )
            .values(revoked_at=revoked_at)
        )
        self._session.execute(statement)
