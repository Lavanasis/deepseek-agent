"""会话列表/详情/创建/重命名的请求与响应模型。"""

from datetime import datetime

from pydantic import Field, field_validator

from app.schemas.auth import CamelModel


class ConversationOut(CamelModel):
    id: str
    title: str
    message_count: int
    case_id: str | None = None
    created_at: datetime
    updated_at: datetime


class ConversationListOut(CamelModel):
    items: list[ConversationOut]
    next_cursor: str | None = None


class CreateConversationRequest(CamelModel):
    title: str | None = Field(default=None, max_length=60)


class UpdateConversationRequest(CamelModel):
    title: str = Field(min_length=1, max_length=60)

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("标题不能为空")
        return stripped
