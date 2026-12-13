"""案例运行时：装配算法、队列、事件代理与 worker，随应用生命周期启停。"""

import asyncio
import logging

from anyio import to_thread

from app.algo.base import AlgoAdapter
from app.algo.registry import build_algo_adapter
from app.core.config import Settings
from app.core.storage import LocalStorage
from app.jobs.queue import CaseQueue
from app.services.analysis_service import AnalysisService
from app.services.case_event_broker import CaseEventBroker

logger = logging.getLogger("app.jobs")

_runtime: "CaseRuntime | None" = None


class CaseRuntime:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.storage = LocalStorage(settings.media_dir, settings.artifact_dir)
        self.broker = CaseEventBroker()
        self.queue = CaseQueue(settings.case_queue_max_size)
        self.adapter: AlgoAdapter = build_algo_adapter(settings)
        self.analysis = AnalysisService(
            settings, self.adapter, self.broker, self.storage
        )
        self._tasks: list[asyncio.Task] = []

    def start(self) -> None:
        loop = asyncio.get_running_loop()
        self.broker.bind_loop(loop)
        self.queue.bind_loop(loop)
        for index in range(max(1, self.settings.case_worker_count)):
            self._tasks.append(
                asyncio.create_task(self._worker(index), name=f"case-worker-{index}")
            )

    async def stop(self) -> None:
        for task in self._tasks:
            task.cancel()
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks.clear()

    async def _worker(self, index: int) -> None:
        while True:
            case_id = await self.queue.get()
            try:
                await to_thread.run_sync(self.analysis.run, case_id)
            except Exception:
                logger.exception("worker 执行分析失败 case_id=%s", case_id)
            finally:
                self.queue.task_done()


def init_runtime(settings: Settings) -> CaseRuntime:
    global _runtime
    _runtime = CaseRuntime(settings)
    return _runtime


def get_runtime() -> CaseRuntime:
    if _runtime is None:
        raise RuntimeError("案例分析运行时尚未启动")
    return _runtime
