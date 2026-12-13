"""消息业务规则：内容校验、幂等重放、并发控制、构造生成任务与取消。"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from app.agent.prompts import PLAIN_SYSTEM_PROMPT
from app.core.config import Settings
from app.core.errors import AppError, ErrorCode
from app.repositories.chat_runs import ChatRunRepository
from app.repositories.conversations import ConversationRepository
from app.repositories.messages import ACTIVE_STATUSES, Message, MessageRepository
from app.services.cancel_registry import CancelRegistry
from app.services.context_builder import compose_messages, make_title, select_history

MAX_LIMIT = 50


@dataclass
class PreparedReply:
    conversation_id: str
    user_id: str
    user_message: Message
    assistant_message: Message
    run_id: str
    model: str
    context: list[dict[str, str]]
    context_truncated: bool = False
    replay: bool = False
    # 已裁剪的历史消息，供 case 追问重建受证据约束的上下文
    history: list[dict[str, str]] = field(default_factory=list)


class MessageService:
    """消息业务规则：分页、幂等、并发控制、上下文构建与取消标记。"""

    def __init__(
        self,
        conversations: ConversationRepository,
        messages: MessageRepository,
        runs: ChatRunRepository,
        settings: Settings,
        cancel_registry: CancelRegistry,
    ) -> None:
        self._conversations = conversations
        self._messages = messages
        self._runs = runs
        self._settings = settings
        self._cancel_registry = cancel_registry

    def _get_conversation(self, user_id: str, conversation_id: str):
        conversation = self._conversations.get_for_user(conversation_id, user_id)
        if conversation is None:
            raise AppError(404, ErrorCode.RESOURCE_NOT_FOUND, "会话不存在")
        return conversation

    def _validate_content(self, content: str) -> str:
        normalized = content.strip()
        if not normalized:
            raise AppError(422, ErrorCode.VALIDATION_FAILED, "消息内容不能为空")
        if len(normalized) > self._settings.chat_max_input_chars:
            raise AppError(
                422,
                ErrorCode.VALIDATION_FAILED,
                f"单条消息不能超过 {self._settings.chat_max_input_chars} 字符",
            )
        return normalized

    def list_messages(
        self,
        user_id: str,
        conversation_id: str,
        *,
        cursor: str | None,
        limit: int,
    ) -> tuple[list[Message], str | None]:
        self._get_conversation(user_id, conversation_id)
        self.converge_stale(conversation_id=conversation_id, user_id=user_id)
        safe_limit = max(1, min(limit, MAX_LIMIT))
        return self._messages.list_for_conversation(
            conversation_id, user_id, cursor_id=cursor, limit=safe_limit
        )

    def converge_stale(
        self, *, conversation_id: str | None = None, user_id: str | None = None
    ) -> int:
        cutoff = datetime.now(timezone.utc) - timedelta(
            seconds=self._settings.chat_stale_seconds
        )
        return self._messages.converge_stale(
            older_than=cutoff, conversation_id=conversation_id, user_id=user_id
        )

    def prepare_send(
        self,
        user_id: str,
        conversation_id: str,
        *,
        client_message_id: str,
        content: str,
    ) -> PreparedReply:
        conversation = self._get_conversation(user_id, conversation_id)
        normalized = self._validate_content(content)
        model = self._settings.deepseek_chat_model

        existing = self._messages.get_by_client_id(conversation_id, client_message_id)
        if existing is not None:
            run = self._runs.get_latest_for_user_message(existing.id, user_id)
            assistant = (
                self._messages.get_for_user(run.assistant_message_id, user_id)
                if run
                else None
            )
            if assistant is not None and assistant.status == "completed":
                return PreparedReply(
                    conversation_id=conversation_id,
                    user_id=user_id,
                    user_message=existing,
                    assistant_message=assistant,
                    run_id=run.id,
                    model=assistant.model or model,
                    context=[],
                    replay=True,
                )
            raise AppError(409, ErrorCode.RUN_IN_PROGRESS, "正在生成，请稍候")

        if self._messages.has_active_assistant(conversation_id):
            raise AppError(409, ErrorCode.RUN_IN_PROGRESS, "正在生成，请稍候")

        user_message = self._messages.create(
            conversation_id=conversation_id,
            user_id=user_id,
            role="user",
            status="completed",
            content=normalized,
            client_message_id=client_message_id,
        )
        assistant_message = self._messages.create(
            conversation_id=conversation_id,
            user_id=user_id,
            role="assistant",
            status="pending",
            content="",
            model=model,
        )
        run = self._runs.create(
            conversation_id=conversation_id,
            user_id=user_id,
            user_message_id=user_message.id,
            assistant_message_id=assistant_message.id,
            model=model,
        )

        if conversation.message_count == 0:
            self._conversations.touch_with_message(
                conversation_id,
                user_id,
                at=datetime.now(timezone.utc),
                added_messages=2,
                title=make_title(normalized),
            )
        else:
            self._conversations.touch_with_message(
                conversation_id,
                user_id,
                at=datetime.now(timezone.utc),
                added_messages=2,
            )

        history = self._messages.list_completed_context(
            conversation_id,
            user_id,
            limit=self._settings.chat_context_message_limit + 1,
        )
        selected, truncated = select_history(history, settings=self._settings)
        context = compose_messages(selected, system_prompt=PLAIN_SYSTEM_PROMPT)
        return PreparedReply(
            conversation_id=conversation_id,
            user_id=user_id,
            user_message=user_message,
            assistant_message=assistant_message,
            run_id=run.id,
            model=model,
            context=context,
            context_truncated=truncated,
            history=selected,
        )

    def prepare_retry(self, user_id: str, user_message_id: str) -> PreparedReply:
        user_message = self._messages.get_for_user(user_message_id, user_id)
        if user_message is None or user_message.role != "user":
            raise AppError(404, ErrorCode.RESOURCE_NOT_FOUND, "消息不存在")
        conversation = self._get_conversation(user_id, user_message.conversation_id)
        model = self._settings.deepseek_chat_model

        last_run = self._runs.get_latest_for_user_message(user_message.id, user_id)
        if last_run is not None and last_run.status in ACTIVE_STATUSES:
            raise AppError(409, ErrorCode.RUN_IN_PROGRESS, "正在生成，请稍候")
        if self._messages.has_active_assistant(conversation.id):
            raise AppError(409, ErrorCode.RUN_IN_PROGRESS, "正在生成，请稍候")

        assistant_message = self._messages.create(
            conversation_id=conversation.id,
            user_id=user_id,
            role="assistant",
            status="pending",
            content="",
            model=model,
        )
        run = self._runs.create(
            conversation_id=conversation.id,
            user_id=user_id,
            user_message_id=user_message.id,
            assistant_message_id=assistant_message.id,
            model=model,
        )
        self._conversations.touch_with_message(
            conversation.id,
            user_id,
            at=datetime.now(timezone.utc),
            added_messages=1,
        )

        history = self._messages.list_completed_context(
            conversation.id,
            user_id,
            limit=self._settings.chat_context_message_limit + 1,
            before=user_message.created_at,
        )
        selected, truncated = select_history(history, settings=self._settings)
        context = compose_messages(selected, system_prompt=PLAIN_SYSTEM_PROMPT)
        return PreparedReply(
            conversation_id=conversation.id,
            user_id=user_id,
            user_message=user_message,
            assistant_message=assistant_message,
            run_id=run.id,
            model=model,
            context=context,
            context_truncated=truncated,
            history=selected,
        )

    def prepare_replay(self, user_id: str, assistant_message_id: str) -> PreparedReply:
        """幂等重放：同一幂等键重复请求时，直接回放首次生成的终态。"""
        message = self._messages.get_for_user(assistant_message_id, user_id)
        if message is None or message.role != "assistant":
            raise AppError(404, ErrorCode.RESOURCE_NOT_FOUND, "消息不存在")
        if message.status in ACTIVE_STATUSES:
            raise AppError(409, ErrorCode.RUN_IN_PROGRESS, "正在生成，请稍候")

        run = self._runs.get_by_assistant_message(message.id, user_id)
        user_message = (
            self._messages.get_for_user(run.user_message_id, user_id) if run else None
        )
        if run is None or user_message is None:
            raise AppError(404, ErrorCode.RESOURCE_NOT_FOUND, "消息不存在")

        return PreparedReply(
            conversation_id=message.conversation_id,
            user_id=user_id,
            user_message=user_message,
            assistant_message=message,
            run_id=run.id,
            model=message.model or self._settings.deepseek_chat_model,
            context=[],
            replay=True,
        )

    def cancel(self, user_id: str, message_id: str) -> None:
        message = self._messages.get_for_user(message_id, user_id)
        if message is None or message.role != "assistant":
            raise AppError(404, ErrorCode.RESOURCE_NOT_FOUND, "消息不存在")
        if message.status not in ACTIVE_STATUSES:
            # 已是终态：幂等返回
            return
        self._messages.request_cancel(message_id, at=datetime.now(timezone.utc))
        self._cancel_registry.request(message_id)
