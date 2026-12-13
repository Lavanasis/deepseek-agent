"""conversations 表的 PostgreSQL 实现：游标分页、删除与消息计数维护。"""

import secrets
from datetime import datetime, timezone

from sqlalchemy import and_, delete, or_
from sqlmodel import Session, select

from app.db.models import CaseTable, ConversationTable, MessageTable, to_utc
from app.repositories.conversations import Conversation


def _to_conversation(
    row: ConversationTable, case_id: str | None = None
) -> Conversation:
    return Conversation(
        id=row.id,
        user_id=row.user_id,
        title=row.title,
        message_count=row.message_count,
        last_message_at=(to_utc(row.last_message_at) if row.last_message_at else None),
        created_at=to_utc(row.created_at),
        updated_at=to_utc(row.updated_at),
        case_id=case_id,
    )


class PostgresConversationRepository:
    """conversations 表的 PostgreSQL 实现，依赖请求级或短生命周期 Session。"""

    def __init__(self, session: Session) -> None:
        self._session = session

    def list_for_user(
        self,
        user_id: str,
        *,
        cursor_id: str | None,
        limit: int,
    ) -> tuple[list[Conversation], str | None]:
        statement = (
            select(ConversationTable, CaseTable.id)
            .outerjoin(
                CaseTable,
                CaseTable.conversation_id == ConversationTable.id,
            )
            .where(
                ConversationTable.user_id == user_id,
                ConversationTable.deleted_at.is_(None),
            )
        )

        if cursor_id:
            cursor = self._session.get(ConversationTable, cursor_id)
            if cursor is not None and cursor.user_id == user_id:
                statement = statement.where(
                    or_(
                        ConversationTable.updated_at < cursor.updated_at,
                        and_(
                            ConversationTable.updated_at == cursor.updated_at,
                            ConversationTable.id < cursor.id,
                        ),
                    )
                )

        statement = statement.order_by(
            ConversationTable.updated_at.desc(), ConversationTable.id.desc()
        ).limit(limit + 1)

        rows = list(self._session.exec(statement).all())
        has_more = len(rows) > limit
        rows = rows[:limit]
        next_cursor = rows[-1][0].id if has_more and rows else None
        return [
            _to_conversation(row[0], row[1])
            for row in rows
        ], next_cursor

    def get_for_user(self, conversation_id: str, user_id: str) -> Conversation | None:
        statement = (
            select(ConversationTable, CaseTable.id)
            .outerjoin(
                CaseTable,
                CaseTable.conversation_id == ConversationTable.id,
            )
            .where(
                ConversationTable.id == conversation_id,
                ConversationTable.user_id == user_id,
                ConversationTable.deleted_at.is_(None),
            )
        )
        row = self._session.exec(statement).first()
        return _to_conversation(row[0], row[1]) if row else None

    def create(
        self,
        *,
        user_id: str,
        title: str,
        conversation_id: str | None = None,
    ) -> Conversation:
        now = datetime.now(timezone.utc)
        row = ConversationTable(
            id=conversation_id or f"conv_{secrets.token_hex(6)}",
            user_id=user_id,
            title=title[:60],
            created_at=now,
            updated_at=now,
        )
        self._session.add(row)
        self._session.flush()
        return _to_conversation(row)

    def rename(
        self, conversation_id: str, user_id: str, title: str
    ) -> Conversation | None:
        statement = select(ConversationTable).where(
            ConversationTable.id == conversation_id,
            ConversationTable.user_id == user_id,
            ConversationTable.deleted_at.is_(None),
        )
        row = self._session.exec(statement).first()
        if row is None:
            return None
        row.title = title[:60]
        row.updated_at = datetime.now(timezone.utc)
        self._session.add(row)
        self._session.flush()
        return self.get_for_user(conversation_id, user_id)

    def delete(self, conversation_id: str, user_id: str) -> bool:
        statement = select(ConversationTable).where(
            ConversationTable.id == conversation_id,
            ConversationTable.user_id == user_id,
        )
        row = self._session.exec(statement).first()
        if row is None:
            return False
        # 本期物理删除：先删消息，再删会话
        self._session.exec(
            delete(MessageTable).where(MessageTable.conversation_id == conversation_id)
        )
        self._session.delete(row)
        self._session.flush()
        return True

    def touch_with_message(
        self,
        conversation_id: str,
        user_id: str,
        *,
        at: datetime,
        added_messages: int,
        title: str | None = None,
    ) -> None:
        row = self._session.get(ConversationTable, conversation_id)
        if row is None or row.user_id != user_id:
            return
        row.message_count = row.message_count + added_messages
        row.last_message_at = at
        row.updated_at = at
        if title is not None:
            row.title = title[:60]
        self._session.add(row)
        self._session.flush()
