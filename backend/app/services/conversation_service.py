"""会话业务规则：归属校验、标题规范化与分页边界。"""

from app.core.config import Settings
from app.core.errors import AppError, ErrorCode
from app.repositories.conversations import Conversation, ConversationRepository

DEFAULT_TITLE = "新对话"
MAX_LIMIT = 50


class ConversationService:
    """会话业务规则：归属校验、标题规则与分页边界。"""

    def __init__(
        self,
        conversations: ConversationRepository,
        settings: Settings,
    ) -> None:
        self._conversations = conversations
        self._settings = settings

    def list(
        self,
        user_id: str,
        *,
        cursor: str | None,
        limit: int,
    ) -> tuple[list[Conversation], str | None]:
        safe_limit = max(1, min(limit, MAX_LIMIT))
        return self._conversations.list_for_user(
            user_id, cursor_id=cursor, limit=safe_limit
        )

    def get(self, user_id: str, conversation_id: str) -> Conversation:
        conversation = self._conversations.get_for_user(conversation_id, user_id)
        if conversation is None:
            raise AppError(404, ErrorCode.RESOURCE_NOT_FOUND, "会话不存在")
        return conversation

    def create(self, user_id: str, title: str | None) -> Conversation:
        if title is None:
            normalized = DEFAULT_TITLE
        else:
            normalized = title.strip()
            if not normalized:
                raise AppError(422, ErrorCode.INVALID_TITLE, "标题不能为空")
        return self._conversations.create(user_id=user_id, title=normalized[:60])

    def rename(self, user_id: str, conversation_id: str, title: str) -> Conversation:
        normalized = title.strip()
        if not normalized:
            raise AppError(422, ErrorCode.INVALID_TITLE, "标题不能为空")
        conversation = self._conversations.rename(
            conversation_id, user_id, normalized[:60]
        )
        if conversation is None:
            raise AppError(404, ErrorCode.RESOURCE_NOT_FOUND, "会话不存在")
        return conversation

    def delete(self, user_id: str, conversation_id: str) -> None:
        if not self._conversations.delete(conversation_id, user_id):
            raise AppError(404, ErrorCode.RESOURCE_NOT_FOUND, "会话不存在")
