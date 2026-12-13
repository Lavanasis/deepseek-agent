"""会话领域逻辑：7 天滑动过期 + 30 天绝对过期，仅依赖 SessionStore 契约。"""

from datetime import datetime, timedelta, timezone
from typing import Callable

from app.core.config import Settings
from app.core.security import hash_token, new_token
from app.repositories.sessions import SessionRecord, SessionStore

Clock = Callable[[], datetime]


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class SessionManager:
    """会话业务规则：7 天滑动过期 + 30 天绝对过期。

    只依赖 SessionStore 契约，不感知底层存储；路由无需感知存储位置。
    """

    def __init__(
        self,
        settings: Settings,
        store: SessionStore,
        clock: Clock = utcnow,
    ) -> None:
        self._settings = settings
        self._store = store
        self._clock = clock

    def _expiry(self, last_seen: datetime, created_at: datetime) -> datetime:
        return min(
            last_seen + timedelta(days=self._settings.session_ttl_days),
            created_at + timedelta(days=self._settings.session_absolute_days),
        )

    def create(
        self,
        user_id: str,
        *,
        ip: str | None = None,
        user_agent: str | None = None,
    ) -> tuple[str, SessionRecord]:
        now = self._clock()
        token = new_token()
        record = SessionRecord(
            token_hash=hash_token(token),
            user_id=user_id,
            created_at=now,
            last_seen_at=now,
            expires_at=self._expiry(now, now),
            created_ip=ip,
            user_agent=user_agent,
        )
        self._store.save(record)
        return token, record

    def touch(self, token: str | None) -> tuple[SessionRecord, bool] | None:
        """校验令牌并按节流间隔续期；无效会话返回 None。"""
        if not token:
            return None
        record = self._store.get(hash_token(token))
        if record is None or record.revoked_at is not None:
            return None
        now = self._clock()
        if record.expires_at <= now:
            return None
        if (
            now - record.last_seen_at
        ).total_seconds() < self._settings.session_touch_interval_seconds:
            return record, False
        record.last_seen_at = now
        record.expires_at = self._expiry(now, record.created_at)
        self._store.save(record)
        return record, True

    def revoke(self, token: str | None) -> None:
        """主动登出：标记 revoked_at，保留行用于审计。"""
        if not token:
            return
        self._store.revoke(hash_token(token), self._clock())

    def revoke_user(self, user_id: str) -> None:
        """吊销某用户的全部有效会话（封禁、改密、登出所有设备）。"""
        self._store.revoke_user(user_id, self._clock())

    def cookie_max_age(self, record: SessionRecord) -> int:
        return max(1, int((record.expires_at - self._clock()).total_seconds()))
