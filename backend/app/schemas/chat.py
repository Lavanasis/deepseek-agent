from datetime import datetime

from pydantic import Field, field_validator

from app.repositories.messages import Message
from app.schemas.auth import CamelModel

RETRYABLE_ERROR_CODES = {
    "LLM_TIMEOUT",
    "LLM_UNAVAILABLE",
    "LLM_RATE_LIMITED",
    "INTERNAL_ERROR",
}


class MessageErrorOut(CamelModel):
    code: str
    message: str
    retryable: bool


class MessageOut(CamelModel):
    id: str
    conversation_id: str
    role: str
    content: str
    status: str
    created_at: datetime
    updated_at: datetime | None = None
    client_message_id: str | None = None
    finish_reason: str | None = None
    error: MessageErrorOut | None = None


def message_to_out(message: Message) -> MessageOut:
    error = None
    if message.error_code:
        error = MessageErrorOut(
            code=message.error_code,
            message=message.error_message or "生成失败，请重试",
            retryable=message.error_code in RETRYABLE_ERROR_CODES,
        )
    return MessageOut(
        id=message.id,
        conversation_id=message.conversation_id,
        role=message.role,
        content=message.content,
        status=message.status,
        created_at=message.created_at,
        updated_at=message.updated_at,
        client_message_id=message.client_message_id,
        finish_reason=message.finish_reason,
        error=error,
    )


class MessageListOut(CamelModel):
    items: list[MessageOut]
    next_cursor: str | None = None


class SendMessageRequest(CamelModel):
    client_message_id: str = Field(min_length=1, max_length=64)
    content: str = Field(min_length=1, max_length=8000)

    @field_validator("content")
    @classmethod
    def strip_content(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("消息内容不能为空")
        return stripped


class ChatMetaOut(CamelModel):
    conversation_id: str
    user_message_id: str
    assistant_message_id: str
    model: str


class ChatDoneOut(CamelModel):
    message_id: str
    finish_reason: str
    usage: dict[str, int] | None = None


class ChatStreamErrorOut(CamelModel):
    code: str
    message: str
    retryable: bool
    finish_reason: str
