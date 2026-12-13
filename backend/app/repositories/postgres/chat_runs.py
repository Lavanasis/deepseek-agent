"""chat_runs 表的 PostgreSQL 实现：生成状态流转与可观测指标记录。"""

import secrets
from datetime import datetime, timezone

from sqlalchemy import delete, update
from sqlmodel import Session, select

from app.db.models import ChatRunTable, to_utc
from app.repositories.chat_runs import ChatRun
from app.repositories.messages import ACTIVE_STATUSES


def _to_run(row: ChatRunTable) -> ChatRun:
    return ChatRun(
        id=row.id,
        conversation_id=row.conversation_id,
        user_id=row.user_id,
        user_message_id=row.user_message_id,
        assistant_message_id=row.assistant_message_id,
        model=row.model,
        status=row.status,
        first_token_ms=row.first_token_ms,
        duration_ms=row.duration_ms,
        prompt_tokens=row.prompt_tokens,
        completion_tokens=row.completion_tokens,
        error_code=row.error_code,
        created_at=to_utc(row.created_at),
        finished_at=to_utc(row.finished_at) if row.finished_at else None,
    )


class PostgresChatRunRepository:
    """chat_runs 表的 PostgreSQL 实现。"""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(
        self,
        *,
        conversation_id: str,
        user_id: str,
        user_message_id: str,
        assistant_message_id: str,
        model: str,
        run_id: str | None = None,
    ) -> ChatRun:
        row = ChatRunTable(
            id=run_id or f"run_{secrets.token_hex(8)}",
            conversation_id=conversation_id,
            user_id=user_id,
            user_message_id=user_message_id,
            assistant_message_id=assistant_message_id,
            model=model,
            status="pending",
            created_at=datetime.now(timezone.utc),
        )
        self._session.add(row)
        self._session.flush()
        return _to_run(row)

    def get_latest_for_user_message(
        self, user_message_id: str, user_id: str
    ) -> ChatRun | None:
        statement = (
            select(ChatRunTable)
            .where(
                ChatRunTable.user_message_id == user_message_id,
                ChatRunTable.user_id == user_id,
            )
            .order_by(ChatRunTable.created_at.desc())
            .limit(1)
        )
        row = self._session.exec(statement).first()
        return _to_run(row) if row else None

    def get_by_assistant_message(
        self, assistant_message_id: str, user_id: str
    ) -> ChatRun | None:
        statement = (
            select(ChatRunTable)
            .where(
                ChatRunTable.assistant_message_id == assistant_message_id,
                ChatRunTable.user_id == user_id,
            )
            .order_by(ChatRunTable.created_at.desc())
            .limit(1)
        )
        row = self._session.exec(statement).first()
        return _to_run(row) if row else None

    def mark_running(self, run_id: str) -> None:
        row = self._session.get(ChatRunTable, run_id)
        if row is None or row.status not in ACTIVE_STATUSES:
            return
        row.status = "generating"
        self._session.add(row)
        self._session.flush()

    def finish(
        self,
        run_id: str,
        *,
        status: str,
        finished_at: datetime,
        first_token_ms: int | None = None,
        duration_ms: int | None = None,
        prompt_tokens: int | None = None,
        completion_tokens: int | None = None,
        error_code: str | None = None,
    ) -> None:
        row = self._session.get(ChatRunTable, run_id)
        if row is None:
            return
        row.status = status
        row.finished_at = finished_at
        row.first_token_ms = first_token_ms
        row.duration_ms = duration_ms
        row.prompt_tokens = prompt_tokens
        row.completion_tokens = completion_tokens
        row.error_code = error_code
        self._session.add(row)
        self._session.flush()

    def converge_stale(self, *, older_than: datetime) -> int:
        statement = (
            update(ChatRunTable)
            .where(
                ChatRunTable.status.in_(ACTIVE_STATUSES),
                ChatRunTable.created_at < older_than,
            )
            .values(
                status="interrupted",
                finished_at=datetime.now(timezone.utc),
            )
        )
        result = self._session.execute(statement)
        self._session.flush()
        return result.rowcount or 0

    def delete_older_than(self, cutoff: datetime) -> int:
        """删除保留期外的生成记录，避免 chat_runs 无限增长。"""
        statement = delete(ChatRunTable).where(ChatRunTable.created_at < cutoff)
        result = self._session.execute(statement)
        self._session.flush()
        return result.rowcount or 0
