"""会话过期与吊销规则的单元测试：滑动过期、绝对过期、单会话/全会话失效。"""

import copy
from datetime import datetime, timedelta, timezone

import pytest

from app.core.config import Settings
from app.core.security import hash_token
from app.core.sessions import SessionManager
from app.repositories.sessions import SessionRecord

START = datetime(2026, 1, 1, tzinfo=timezone.utc)


class FakeClock:
    def __init__(self, now: datetime = START) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **kwargs: float) -> None:
        self.now += timedelta(**kwargs)


class FakeSessionStore:
    """用字典模拟存储，返回副本避免测试与实现共享同一对象。"""

    def __init__(self) -> None:
        self.rows: dict[str, SessionRecord] = {}

    def get(self, token_hash: str) -> SessionRecord | None:
        record = self.rows.get(token_hash)
        return copy.deepcopy(record) if record else None

    def save(self, record: SessionRecord) -> None:
        self.rows[record.token_hash] = copy.deepcopy(record)

    def revoke(self, token_hash: str, revoked_at: datetime) -> None:
        if token_hash in self.rows:
            self.rows[token_hash].revoked_at = revoked_at

    def revoke_user(self, user_id: str, revoked_at: datetime) -> None:
        for record in self.rows.values():
            if record.user_id == user_id and record.revoked_at is None:
                record.revoked_at = revoked_at


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def store() -> FakeSessionStore:
    return FakeSessionStore()


@pytest.fixture
def manager(store: FakeSessionStore, clock: FakeClock) -> SessionManager:
    settings = Settings(_env_file=None, app_env="dev")
    return SessionManager(settings, store, clock=clock)


def test_create_sets_sliding_expiry_and_audit_fields(manager, store, clock):
    token, record = manager.create("u_1", ip="203.0.113.9", user_agent="pytest")

    assert record.token_hash == hash_token(token)
    assert record.expires_at == START + timedelta(days=7)
    stored = store.get(record.token_hash)
    assert stored is not None
    assert stored.created_ip == "203.0.113.9"
    assert stored.user_agent == "pytest"


def test_touch_does_not_refresh_inside_throttle_interval(manager, clock):
    token, _ = manager.create("u_1")
    clock.advance(seconds=60)

    touched = manager.touch(token)

    assert touched is not None
    record, refreshed = touched
    assert refreshed is False
    assert record.last_seen_at == START


def test_touch_refreshes_after_throttle_interval(manager, clock):
    token, _ = manager.create("u_1")
    clock.advance(minutes=10)

    touched = manager.touch(token)

    assert touched is not None
    record, refreshed = touched
    assert refreshed is True
    assert record.last_seen_at == clock.now
    assert record.expires_at == clock.now + timedelta(days=7)


def test_touch_respects_absolute_expiry_cap(manager, clock):
    token, _ = manager.create("u_1")

    # 每 6 天活跃一次，滑动续期本应无限延长，但必须被 30 天绝对过期截断
    touched = None
    for _ in range(4):
        clock.advance(days=6)
        touched = manager.touch(token)
        assert touched is not None
        assert touched[1] is True

    record, _ = touched
    assert record.expires_at == START + timedelta(days=30)

    clock.advance(days=6)
    assert manager.touch(token) is None


def test_touch_rejects_expired_session(manager, clock):
    token, _ = manager.create("u_1")
    clock.advance(days=8)

    assert manager.touch(token) is None


def test_touch_rejects_missing_or_empty_token(manager):
    assert manager.touch(None) is None
    assert manager.touch("") is None


def test_revoke_invalidates_only_target_session(manager):
    keep, _ = manager.create("u_1")
    target, _ = manager.create("u_1")

    manager.revoke(target)

    assert manager.touch(target) is None
    assert manager.touch(keep) is not None


def test_revoke_user_invalidates_all_sessions_of_user(manager):
    first, _ = manager.create("u_1")
    second, _ = manager.create("u_1")
    other, _ = manager.create("u_2")

    manager.revoke_user("u_1")

    assert manager.touch(first) is None
    assert manager.touch(second) is None
    assert manager.touch(other) is not None


def test_cookie_max_age_matches_remaining_ttl(manager):
    _, record = manager.create("u_1")

    assert manager.cookie_max_age(record) == 7 * 24 * 3600
