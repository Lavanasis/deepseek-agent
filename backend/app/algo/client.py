"""调用算法推理服务的 HTTP 客户端：超时、熔断与错误码映射。"""

import threading
import time

import httpx

from app.algo.errors import AlgoFaceNotFound, AlgoTimeout, AlgoUnavailable
from app.core.config import Settings


class AlgoHttpClient:
    """同步 httpx 客户端，供 worker 线程调用独立推理服务。"""

    def __init__(self, settings: Settings) -> None:
        self._endpoint = settings.algo_a_endpoint.rstrip("/")
        self._timeout = settings.algo_a_timeout_s
        self._max_failures = max(1, settings.algo_a_max_failures)
        self._cooldown = settings.algo_a_circuit_cooldown_s
        self._lock = threading.Lock()
        self._failures = 0
        self._opened_until = 0.0

    def post_infer(self, payload: dict) -> dict:
        self._ensure_closed()
        try:
            with httpx.Client(
                timeout=httpx.Timeout(self._timeout, connect=10.0)
            ) as client:
                response = client.post(f"{self._endpoint}/infer", json=payload)
        except httpx.TimeoutException as exc:
            self._record_failure()
            raise AlgoTimeout() from exc
        except httpx.HTTPError as exc:
            self._record_failure()
            raise AlgoUnavailable() from exc

        if response.status_code == 422:
            raise AlgoFaceNotFound()
        if response.status_code >= 400:
            self._record_failure()
            raise AlgoUnavailable()

        try:
            data = response.json()
        except ValueError as exc:
            self._record_failure()
            raise AlgoUnavailable() from exc

        self._record_success()
        return data

    def _ensure_closed(self) -> None:
        with self._lock:
            if self._opened_until > time.monotonic():
                raise AlgoUnavailable("算法服务熔断中，请稍后重试")

    def _record_failure(self) -> None:
        with self._lock:
            self._failures += 1
            if self._failures >= self._max_failures:
                self._opened_until = time.monotonic() + self._cooldown
                self._failures = 0

    def _record_success(self) -> None:
        with self._lock:
            self._failures = 0
            self._opened_until = 0.0
