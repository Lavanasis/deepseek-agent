"""P1 进程内任务队列：后续可替换 Redis Stream，接口保持不变。"""

import asyncio

from app.core.errors import AppError, ErrorCode


class CaseQueue:
    """有界异步队列；同步路由线程通过事件循环安全投递。"""

    def __init__(self, max_size: int) -> None:
        self._queue: asyncio.Queue[str] = asyncio.Queue(maxsize=max(1, max_size))
        self._loop: asyncio.AbstractEventLoop | None = None

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def submit(self, case_id: str) -> None:
        if self._queue.qsize() >= self._queue.maxsize:
            raise AppError(
                429,
                ErrorCode.RATE_LIMITED,
                "检测任务过多，请稍后再试",
                headers={"Retry-After": "5"},
            )
        loop = self._loop
        if loop is None or loop.is_closed():
            raise AppError(
                503, ErrorCode.ALGORITHM_UNAVAILABLE, "分析服务尚未就绪"
            )
        loop.call_soon_threadsafe(self._put, case_id)

    async def get(self) -> str:
        return await self._queue.get()

    def task_done(self) -> None:
        self._queue.task_done()

    def _put(self, case_id: str) -> None:
        try:
            self._queue.put_nowait(case_id)
        except asyncio.QueueFull:
            # 兜底：极端并发下丢弃投递，worker 会把超时 case 收敛为 failed
            pass
