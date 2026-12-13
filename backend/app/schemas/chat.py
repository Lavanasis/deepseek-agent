"""聊天消息与 SSE 事件的响应模型，以及数据模型到输出模型的转换。"""

from datetime import datetime

from pydantic import Field, field_validator, model_validator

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
    media_id: str | None = None
    case_id: str | None = None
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
        media_id=message.media_id,
        case_id=message.case_id,
        error=error,
    )


class SendMessageRequest(CamelModel):
    client_message_id: str = Field(min_length=1, max_length=64)
    content: str = Field(default="", max_length=8000)
    media_id: str | None = Field(default=None, max_length=32)

    @field_validator("content")
    @classmethod
    def strip_content(cls, value: str) -> str:
        return value.strip()

    @model_validator(mode="after")
    def require_content_or_media(self) -> "SendMessageRequest":
        if not self.content and not self.media_id:
            raise ValueError("消息内容不能为空")
        return self


class ChatStartOut(CamelModel):
    """首条 `message` 事件：告知前端本次生成涉及的消息与会话。"""

    conversation_id: str
    user_message_id: str
    message_id: str
    model: str
    context_truncated: bool = False
    case_id: str | None = None


class ChatDeltaOut(CamelModel):
    """增量 `message` 事件。"""

    message_id: str
    text: str


class ChatDoneOut(CamelModel):
    """`done` 事件：终态与结束原因。"""

    message_id: str
    finish_reason: str
    usage: dict[str, int] | None = None


class ChatErrorDetailsOut(CamelModel):
    retryable: bool
    finish_reason: str


class ChatErrorOut(CamelModel):
    """`error` 事件内的错误结构。"""

    code: str
    message: str
    details: ChatErrorDetailsOut


def chat_error_event(
    code: str,
    message: str,
    *,
    retryable: bool,
    finish_reason: str,
) -> dict:
    """构造 `event: error` 的 data：`{"error": {code, message, details}}`。"""
    return {
        "error": ChatErrorOut(
            code=code,
            message=message,
            details=ChatErrorDetailsOut(
                retryable=retryable,
                finish_reason=finish_reason,
            ),
        ).model_dump(by_alias=True)
    }
