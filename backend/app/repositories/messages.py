"""消息数据模型与仓储契约：分页、幂等查询、流式状态更新与过期收敛。"""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

Role = str
Status = str

ACTIVE_STATUSES = ("pending", "generating")


@dataclass
class Message:
    id: str
    conversation_id: str
    user_id: str
    role: str
    content: str
    status: str
    client_message_id: str | None
    model: str | None
    prompt_tokens: int | None
    completion_tokens: int | None
    finish_reason: str | None
    error_code: str | None
    error_message: str | None
    cancel_requested_at: datetime | None
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None
    media_id: str | None = None
    case_id: str | None = None


class MessageRepository(Protocol):
    """消息数据访问契约：读写都必须带 user_id 归属条件。"""

    def list_for_conversation(
        self,
        conversation_id: str,
        user_id: str,
        *,
        cursor_id: str | None,
        limit: int,
    ) -> tuple[list[Message], str | None]: ...

    def get_for_user(self, message_id: str, user_id: str) -> Message | None: ...

    def get_by_case_id(
        self, case_id: str, user_id: str, *, role: str = "assistant"
    ) -> Message | None: ...

    def finalize_for_case(
        self,
        case_id: str,
        *,
        status: str,
        content: str,
        finish_reason: str,
        error_code: str | None = None,
        error_message: str | None = None,
    ) -> int: ...

    def get_by_client_id(
        self, conversation_id: str, client_message_id: str
    ) -> Message | None: ...

    def has_active_assistant(self, conversation_id: str) -> bool: ...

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
    ) -> Message: ...

    def set_generating(self, message_id: str, *, model: str, at: datetime) -> None: ...

    def update_content(
        self, message_id: str, *, content: str, at: datetime
    ) -> None: ...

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
    ) -> None: ...

    def request_cancel(self, message_id: str, *, at: datetime) -> bool: ...

    def list_completed_context(
        self,
        conversation_id: str,
        user_id: str,
        *,
        limit: int,
        before: datetime | None = None,
    ) -> list[Message]: ...

    def converge_stale(
        self,
        *,
        older_than: datetime,
        conversation_id: str | None = None,
        user_id: str | None = None,
    ) -> int: ...
