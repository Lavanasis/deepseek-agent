"""messages 表的 PostgreSQL 实现：分页、幂等、增量落库与过期状态收敛。"""

import secrets
from datetime import datetime, timezone

from sqlalchemy import and_, or_, update
from sqlmodel import Session, select

from app.db.models import MessageTable, to_utc
from app.repositories.messages import ACTIVE_STATUSES, Message


def _to_message(row: MessageTable) -> Message:
    return Message(
        id=row.id,
        conversation_id=row.conversation_id,
        user_id=row.user_id,
        role=row.role,
        content=row.content,
        status=row.status,
        client_message_id=row.client_message_id,
        model=row.model,
        prompt_tokens=row.prompt_tokens,
        completion_tokens=row.completion_tokens,
        finish_reason=row.finish_reason,
        error_code=row.error_code,
        error_message=row.error_message,
        cancel_requested_at=(
            to_utc(row.cancel_requested_at) if row.cancel_requested_at else None
        ),
        created_at=to_utc(row.created_at),
        updated_at=to_utc(row.updated_at),
        completed_at=to_utc(row.completed_at) if row.completed_at else None,
        media_id=row.media_id,
        case_id=row.case_id,
    )


class PostgresMessageRepository:
    """messages 表的 PostgreSQL 实现。"""

    def __init__(self, session: Session) -> None:
        self._session = session

    def list_for_conversation(
        self,
        conversation_id: str,
        user_id: str,
        *,
        cursor_id: str | None,
        limit: int,
    ) -> tuple[list[Message], str | None]:
        statement = select(MessageTable).where(
            MessageTable.conversation_id == conversation_id,
            MessageTable.user_id == user_id,
        )

        if cursor_id:
            cursor = self._session.get(MessageTable, cursor_id)
            if (
                cursor is not None
                and cursor.conversation_id == conversation_id
                and cursor.user_id == user_id
            ):
                statement = statement.where(
                    or_(
                        MessageTable.created_at < cursor.created_at,
                        and_(
                            MessageTable.created_at == cursor.created_at,
                            MessageTable.id < cursor.id,
                        ),
                    )
                )

        statement = statement.order_by(
            MessageTable.created_at.desc(), MessageTable.id.desc()
        ).limit(limit + 1)

        rows = list(self._session.exec(statement).all())
        has_more = len(rows) > limit
        rows = rows[:limit]
        # 游标取本页最旧的一条，用于继续向更早历史翻页
        next_cursor = rows[-1].id if has_more and rows else None
        rows.reverse()
        return [_to_message(row) for row in rows], next_cursor

    def get_for_user(self, message_id: str, user_id: str) -> Message | None:
        statement = select(MessageTable).where(
            MessageTable.id == message_id,
            MessageTable.user_id == user_id,
        )
        row = self._session.exec(statement).first()
        return _to_message(row) if row else None

    def get_by_case_id(
        self, case_id: str, user_id: str, *, role: str = "assistant"
    ) -> Message | None:
        statement = (
            select(MessageTable)
            .where(
                MessageTable.case_id == case_id,
                MessageTable.user_id == user_id,
                MessageTable.role == role,
            )
            .order_by(MessageTable.created_at.desc())
        )
        row = self._session.exec(statement).first()
        return _to_message(row) if row else None

    def finalize_for_case(
        self,
        case_id: str,
        *,
        status: str,
        content: str,
        finish_reason: str,
        error_code: str | None = None,
        error_message: str | None = None,
    ) -> int:
        now = datetime.now(timezone.utc)
        statement = (
            update(MessageTable)
            .where(
                MessageTable.case_id == case_id,
                MessageTable.role == "assistant",
            )
            .values(
                status=status,
                content=content,
                finish_reason=finish_reason,
                completed_at=now,
                updated_at=now,
                error_code=error_code,
                error_message=(
                    error_message[:255] if error_message else None
                ),
            )
        )
        result = self._session.execute(statement)
        self._session.flush()
        return result.rowcount or 0

    def get_by_client_id(
        self, conversation_id: str, client_message_id: str
    ) -> Message | None:
        statement = select(MessageTable).where(
            MessageTable.conversation_id == conversation_id,
            MessageTable.client_message_id == client_message_id,
        )
        row = self._session.exec(statement).first()
        return _to_message(row) if row else None

    def has_active_assistant(self, conversation_id: str) -> bool:
        statement = (
            select(MessageTable.id)
            .where(
                MessageTable.conversation_id == conversation_id,
                MessageTable.role == "assistant",
                MessageTable.status.in_(ACTIVE_STATUSES),
            )
            .limit(1)
        )
        return self._session.exec(statement).first() is not None

    def create(
        self,
        *,
        conversation_id: str,
        user_id: str,
        role: str,
        status: str,
        content: str = "",
        client_message_id: str | None = None,
        model: str | None = None,
        message_id: str | None = None,
        media_id: str | None = None,
        case_id: str | None = None,
    ) -> Message:
        now = datetime.now(timezone.utc)
        row = MessageTable(
            id=message_id or f"msg_{secrets.token_hex(8)}",
            conversation_id=conversation_id,
            user_id=user_id,
            role=role,
            content=content,
            status=status,
            client_message_id=client_message_id,
            model=model,
            media_id=media_id,
            case_id=case_id,
            created_at=now,
            updated_at=now,
        )
        self._session.add(row)
        self._session.flush()
        return _to_message(row)

    def set_generating(self, message_id: str, *, model: str, at: datetime) -> None:
        row = self._session.get(MessageTable, message_id)
        if row is None:
            return
        row.status = "generating"
        row.model = model
        row.updated_at = at
        self._session.add(row)
        self._session.flush()

    def update_content(self, message_id: str, *, content: str, at: datetime) -> None:
        row = self._session.get(MessageTable, message_id)
        if row is None:
            return
        row.content = content
        row.updated_at = at
        self._session.add(row)
        self._session.flush()

    def finalize(
        self,
        message_id: str,
        *,
        status: str,
        content: str,
        finish_reason: str,
        completed_at: datetime,
        prompt_tokens: int | None = None,
        completion_tokens: int | None = None,
        error_code: str | None = None,
        error_message: str | None = None,
    ) -> None:
        row = self._session.get(MessageTable, message_id)
        if row is None:
            return
        row.status = status
        row.content = content
        row.finish_reason = finish_reason
        row.completed_at = completed_at
        row.updated_at = completed_at
        if prompt_tokens is not None:
            row.prompt_tokens = prompt_tokens
        if completion_tokens is not None:
            row.completion_tokens = completion_tokens
        row.error_code = error_code
        row.error_message = error_message[:255] if error_message else None
        self._session.add(row)
        self._session.flush()

    def request_cancel(self, message_id: str, *, at: datetime) -> bool:
        row = self._session.get(MessageTable, message_id)
        if row is None:
            return False
        if row.status not in ACTIVE_STATUSES:
            return False
        if row.cancel_requested_at is None:
            row.cancel_requested_at = at
        self._session.add(row)
        self._session.flush()
        return True

    def list_completed_context(
        self,
        conversation_id: str,
        user_id: str,
        *,
        limit: int,
        before: datetime | None = None,
    ) -> list[Message]:
        statement = select(MessageTable).where(
            MessageTable.conversation_id == conversation_id,
            MessageTable.user_id == user_id,
            MessageTable.status == "completed",
        )
        if before is not None:
            statement = statement.where(MessageTable.created_at <= before)
        statement = statement.order_by(
            MessageTable.created_at.desc(), MessageTable.id.desc()
        ).limit(limit)
        rows = list(self._session.exec(statement).all())
        rows.reverse()
        return [_to_message(row) for row in rows]

    def converge_stale(
        self,
        *,
        older_than: datetime,
        conversation_id: str | None = None,
        user_id: str | None = None,
    ) -> int:
        statement = (
            update(MessageTable)
            .where(
                MessageTable.status.in_(ACTIVE_STATUSES),
                MessageTable.updated_at < older_than,
            )
            .values(
                status="interrupted",
                finish_reason="abnormal_interrupt",
                completed_at=datetime.now(timezone.utc),
            )
        )
        if conversation_id:
            statement = statement.where(MessageTable.conversation_id == conversation_id)
        if user_id:
            statement = statement.where(MessageTable.user_id == user_id)
        result = self._session.execute(statement)
        self._session.flush()
        return result.rowcount or 0
