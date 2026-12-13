"""幂等键登记表：同一 (scope, key) 在 TTL 内映射到首次请求创建的资源 ID。

内存实现，单实例部署直接可用；多实例部署时应替换为 Redis 或数据库唯一约束。
"""

import time
from threading import Lock

from fastapi import Request

from app.core.errors import AppError, ErrorCode

DEFAULT_TTL_SECONDS = 24 * 3600
MAX_KEY_LENGTH = 128


class IdempotencyRegistry:
    """记录幂等键到资源 ID 的映射，重复 key 返回首次结果。"""

    def __init__(self, ttl_seconds: int = DEFAULT_TTL_SECONDS) -> None:
        self._ttl_seconds = ttl_seconds
        self._lock = Lock()
        self._entries: dict[tuple[str, str], tuple[str, float]] = {}

    def get(self, scope: str, key: str) -> str | None:
        now = time.monotonic()
        with self._lock:
            entry = self._entries.get((scope, key))
            if entry is None:
                return None
            value, created_at = entry
            if now - created_at > self._ttl_seconds:
                self._entries.pop((scope, key), None)
                return None
            return value

    def remember(self, scope: str, key: str, value: str) -> None:
        with self._lock:
            self._entries[(scope, key)] = (value, time.monotonic())


def require_idempotency_key(request: Request) -> str:
    """读取必备的 Idempotency-Key 请求头，缺失或超长按参数错误拒绝。"""
    key = (request.headers.get("Idempotency-Key") or "").strip()
    if not key:
        raise AppError(
            400,
            ErrorCode.VALIDATION_FAILED,
            "缺少 Idempotency-Key 请求头",
        )
    if len(key) > MAX_KEY_LENGTH:
        raise AppError(
            400,
            ErrorCode.VALIDATION_FAILED,
            f"Idempotency-Key 不能超过 {MAX_KEY_LENGTH} 个字符",
        )
    return key
