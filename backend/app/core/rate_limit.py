"""进程内滑动窗口限流器，以及超限时统一抛出 429 的辅助函数。"""

from collections import deque
from threading import Lock
from time import monotonic

from app.core.errors import AppError, ErrorCode


class InMemoryRateLimiter:
    """内存滑动窗口限流，进程重启即清空；后续可替换为 Redis 实现。"""

    def __init__(self) -> None:
        self._lock = Lock()
        self._events: dict[str, deque[float]] = {}
        self._last_cleanup = monotonic()

    def hit(self, key: str, *, limit: int, window_seconds: int) -> int | None:
        """记录一次请求。超限时返回建议的 Retry-After（秒），否则返回 None。"""
        now = monotonic()
        with self._lock:
            bucket = self._events.setdefault(key, deque())
            while bucket and now - bucket[0] > window_seconds:
                bucket.popleft()
            if len(bucket) >= limit:
                retry_after = max(1, int(window_seconds - (now - bucket[0])) + 1)
                return retry_after
            bucket.append(now)
            self._cleanup(now, window_seconds)
            return None

    def _cleanup(self, now: float, window_seconds: int) -> None:
        if now - self._last_cleanup < 300:
            return
        self._last_cleanup = now
        stale = [
            key
            for key, bucket in self._events.items()
            if not bucket or now - bucket[-1] > window_seconds
        ]
        for key in stale:
            self._events.pop(key, None)


def enforce_rate_limit(
    limiter: InMemoryRateLimiter,
    key: str,
    *,
    limit: int,
    window_seconds: int,
) -> None:
    """超限时抛出统一的 429 业务异常。"""
    retry_after = limiter.hit(key, limit=limit, window_seconds=window_seconds)
    if retry_after is not None:
        raise AppError(
            429,
            ErrorCode.RATE_LIMITED,
            "操作过于频繁，请稍后再试",
            headers={"Retry-After": str(retry_after)},
        )
