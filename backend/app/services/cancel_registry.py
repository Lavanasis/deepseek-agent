"""进程内取消标记与单用户并发流计数；多实例部署时需替换为 Redis。"""

import secrets
from threading import Event, Lock


class CancelRegistry:
    """进程内取消标记。

    限制：多实例部署时仅对当前进程内的生成器生效，后续可用 Redis/DB 轮询替换。
    """

    def __init__(self) -> None:
        self._lock = Lock()
        self._events: dict[str, Event] = {}

    def register(self, message_id: str) -> Event:
        with self._lock:
            event = self._events.get(message_id)
            if event is None:
                event = Event()
                self._events[message_id] = event
            return event

    def request(self, message_id: str) -> None:
        with self._lock:
            event = self._events.get(message_id)
            if event is None:
                event = Event()
                self._events[message_id] = event
            event.set()

    def is_requested(self, message_id: str) -> bool:
        with self._lock:
            event = self._events.get(message_id)
            return bool(event and event.is_set())

    def unregister(self, message_id: str) -> None:
        with self._lock:
            self._events.pop(message_id, None)


class ConcurrencyGuard:
    """单用户并发流式请求计数，仅在当前进程内有效。

    使用一次性 token 释放，保证生成器 finally 与响应后台任务重复释放不会误伤其他请求。
    """

    def __init__(self) -> None:
        self._lock = Lock()
        self._slots: dict[str, set[str]] = {}

    def acquire(self, user_id: str, limit: int) -> str | None:
        with self._lock:
            active = self._slots.setdefault(user_id, set())
            if len(active) >= limit:
                return None
            token = secrets.token_hex(8)
            active.add(token)
            return token

    def release(self, user_id: str, token: str) -> None:
        with self._lock:
            active = self._slots.get(user_id)
            if active is None:
                return
            active.discard(token)
            if not active:
                self._slots.pop(user_id, None)
