from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass
class Conversation:
    id: str
    user_id: str
    title: str
    message_count: int
    last_message_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ConversationRepository(Protocol):
    """会话数据访问契约：所有查询都必须带 user_id，避免越权。"""

    def list_for_user(
        self,
        user_id: str,
        *,
        cursor_id: str | None,
        limit: int,
    ) -> tuple[list[Conversation], str | None]: ...

    def get_for_user(
        self, conversation_id: str, user_id: str
    ) -> Conversation | None: ...

    def create(
        self,
        *,
        user_id: str,
        title: str,
        conversation_id: str | None = None,
    ) -> Conversation: ...

    def rename(
        self, conversation_id: str, user_id: str, title: str
    ) -> Conversation | None: ...

    def delete(self, conversation_id: str, user_id: str) -> bool: ...

    def touch_with_message(
        self,
        conversation_id: str,
        user_id: str,
        *,
        at: datetime,
        added_messages: int,
        title: str | None = None,
    ) -> None: ...
