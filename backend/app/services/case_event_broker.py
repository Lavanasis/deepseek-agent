"""Case 事件代理：事件先落库再推送，支持断线按 seq 补发。"""

import asyncio
import json
import threading
from dataclasses import dataclass

from app.db.session import session_scope
from app.repositories.evidence import CaseEvent
from app.repositories.postgres.evidence import PostgresCaseEventRepository

TERMINAL_EVENTS = {"done", "error"}


@dataclass(frozen=True)
class EventFrame:
    seq: int
    event: str
    data: str

    def to_sse(self) -> str:
        return f"id: {self.seq}\nevent: {self.event}\ndata: {self.data}\n\n"


class CaseEventBroker:
    """进程内 pub/sub；事件同时写入 case_events，保证可重放。"""

    def __init__(self) -> None:
        self._loop: asyncio.AbstractEventLoop | None = None
        self._subscribers: dict[str, set[asyncio.Queue[EventFrame]]] = {}
        self._lock = threading.Lock()

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def publish(self, case_id: str, event_type: str, payload: dict) -> EventFrame:
        with session_scope() as session:
            row = PostgresCaseEventRepository(session).append(
                case_id, event_type=event_type, payload=payload
            )
        frame = _to_frame(row)
        self._dispatch(case_id, frame)
        return frame

    def subscribe(self, case_id: str) -> asyncio.Queue[EventFrame]:
        queue: asyncio.Queue[EventFrame] = asyncio.Queue()
        with self._lock:
            self._subscribers.setdefault(case_id, set()).add(queue)
        return queue

    def unsubscribe(self, case_id: str, queue: asyncio.Queue[EventFrame]) -> None:
        with self._lock:
            queues = self._subscribers.get(case_id)
            if not queues:
                return
            queues.discard(queue)
            if not queues:
                self._subscribers.pop(case_id, None)

    def replay(self, case_id: str, after_seq: int) -> list[EventFrame]:
        with session_scope() as session:
            rows = PostgresCaseEventRepository(session).list_after(
                case_id, after_seq=after_seq
            )
        return [_to_frame(row) for row in rows]

    def latest(self, case_id: str) -> EventFrame | None:
        with session_scope() as session:
            row = PostgresCaseEventRepository(session).get_latest(case_id)
        return _to_frame(row) if row else None

    def _dispatch(self, case_id: str, frame: EventFrame) -> None:
        with self._lock:
            queues = list(self._subscribers.get(case_id, ()))
        if not queues:
            return
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        for queue in queues:
            loop.call_soon_threadsafe(_offer, queue, frame)


def _to_frame(row: CaseEvent) -> EventFrame:
    return EventFrame(
        seq=row.seq,
        event=row.event_type,
        data=json.dumps(row.payload, ensure_ascii=False),
    )


def _offer(queue: asyncio.Queue[EventFrame], frame: EventFrame) -> None:
    try:
        queue.put_nowait(frame)
    except asyncio.QueueFull:
        pass
