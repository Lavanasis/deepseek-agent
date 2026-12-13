"""对话内检测：图片消息 → 创建 case → 异步分析 → 结果回到对话。"""

import asyncio
import json
import time
from dataclasses import dataclass

from app.core.config import Settings
from app.core.errors import AppError, ErrorCode
from app.db.session import session_scope
from app.repositories.cases import CaseRepository
from app.repositories.conversations import ConversationRepository
from app.repositories.media import MediaRepository
from app.repositories.messages import Message, MessageRepository
from app.repositories.postgres.messages import PostgresMessageRepository
from app.schemas.chat import ChatDeltaOut, ChatStartOut, chat_error_event
from app.services.case_event_broker import (
    TERMINAL_EVENTS,
    CaseEventBroker,
    EventFrame,
)
from app.services.case_service import CaseService
from app.services.chat_service import sse
from app.services.context_builder import make_title

HEARTBEAT_SECONDS = 15


@dataclass
class PreparedDetection:
    conversation_id: str
    user_id: str
    user_message: Message
    assistant_message: Message
    case_id: str
    case_status: str
    replay: bool = False


class DetectionChatService:
    """处理带图片的消息：创建 case、返回检测流、回放已有结果。"""

    def __init__(
        self,
        conversations: ConversationRepository,
        messages: MessageRepository,
        media: MediaRepository,
        cases: CaseRepository,
        case_service: CaseService,
        settings: Settings,
    ) -> None:
        self._conversations = conversations
        self._messages = messages
        self._media = media
        self._cases = cases
        self._case_service = case_service
        self._settings = settings

    def prepare(
        self,
        user_id: str,
        conversation_id: str,
        *,
        client_message_id: str,
        content: str,
        media_id: str,
    ) -> PreparedDetection:
        conversation = self._conversations.get_for_user(conversation_id, user_id)
        if conversation is None:
            raise AppError(404, ErrorCode.RESOURCE_NOT_FOUND, "会话不存在")

        existing = self._messages.get_by_client_id(
            conversation_id, client_message_id
        )
        if existing is not None:
            if existing.case_id is None:
                raise AppError(409, ErrorCode.CONFLICT, "该请求已被其他消息占用")
            case = self._cases.get_for_user(existing.case_id, user_id)
            if case is None:
                raise AppError(404, ErrorCode.RESOURCE_NOT_FOUND, "检测任务不存在")
            assistant = self._messages.get_by_case_id(case.id, user_id)
            if assistant is None:
                raise AppError(404, ErrorCode.RESOURCE_NOT_FOUND, "检测消息不存在")
            return PreparedDetection(
                conversation_id=conversation_id,
                user_id=user_id,
                user_message=existing,
                assistant_message=assistant,
                case_id=case.id,
                case_status=case.status,
                replay=True,
            )

        media = self._media.get_for_user(media_id, user_id)
        if media is None:
            raise AppError(404, ErrorCode.RESOURCE_NOT_FOUND, "媒体不存在")
        if media.status != "ready":
            raise AppError(409, ErrorCode.CONFLICT, "媒体尚未就绪，请稍后再试")

        if self._cases.get_by_conversation(conversation_id, user_id) is not None:
            raise AppError(
                409,
                ErrorCode.CASE_ALREADY_EXISTS,
                "该对话已有检测任务，请新建对话后再上传媒体",
            )
        if self._messages.has_active_assistant(conversation_id):
            raise AppError(409, ErrorCode.RUN_IN_PROGRESS, "正在生成，请稍候")

        normalized = content.strip()
        if len(normalized) > self._settings.chat_max_input_chars:
            raise AppError(
                422,
                ErrorCode.VALIDATION_FAILED,
                f"单条消息不能超过 {self._settings.chat_max_input_chars} 字符",
            )

        case = self._case_service.create(user_id, conversation_id, media.id)
        user_message = self._messages.create(
            conversation_id=conversation_id,
            user_id=user_id,
            role="user",
            status="completed",
            content=normalized,
            client_message_id=client_message_id,
            media_id=media.id,
            case_id=case.id,
        )
        assistant_message = self._messages.create(
            conversation_id=conversation_id,
            user_id=user_id,
            role="assistant",
            status="pending",
            content="",
            model="detector",
            case_id=case.id,
        )

        title = make_title(normalized) if normalized else "图片检测"
        self._conversations.touch_with_message(
            conversation_id,
            user_id,
            at=assistant_message.created_at,
            added_messages=2,
            title=title if conversation.message_count == 0 else None,
        )

        return PreparedDetection(
            conversation_id=conversation_id,
            user_id=user_id,
            user_message=user_message,
            assistant_message=assistant_message,
            case_id=case.id,
            case_status=case.status,
        )

    async def stream(
        self,
        prepared: PreparedDetection,
        broker: CaseEventBroker,
    ):
        """转发检测终态；进度事件只用于心跳，不写入消息内容。"""
        assistant_id = prepared.assistant_message.id
        yield sse(
            "message",
            ChatStartOut(
                conversation_id=prepared.conversation_id,
                user_message_id=prepared.user_message.id,
                message_id=assistant_id,
                model="detector",
                context_truncated=False,
                case_id=prepared.case_id,
            ).model_dump(by_alias=True),
        )

        queue = broker.subscribe(prepared.case_id)
        started = time.monotonic()
        try:
            frames = await asyncio.to_thread(
                broker.replay, prepared.case_id, 0
            )
            terminal: EventFrame | None = next(
                (frame for frame in frames if frame.event in TERMINAL_EVENTS),
                None,
            )
            if terminal is None:
                latest = await asyncio.to_thread(
                    broker.latest, prepared.case_id
                )
                if latest is not None and latest.event in TERMINAL_EVENTS:
                    terminal = latest

            while terminal is None:
                elapsed = time.monotonic() - started
                if elapsed >= self._settings.chat_max_duration_seconds:
                    yield sse(
                        "error",
                        chat_error_event(
                            "ALGORITHM_TIMEOUT",
                            "检测超时，请稍后重试",
                            retryable=True,
                            finish_reason="timeout",
                        ),
                    )
                    return
                try:
                    frame = await asyncio.wait_for(
                        queue.get(), timeout=HEARTBEAT_SECONDS
                    )
                except TimeoutError:
                    yield ": heartbeat\n\n"
                    continue
                if frame.event in TERMINAL_EVENTS:
                    terminal = frame

            if terminal.event == "done":
                message = await asyncio.to_thread(
                    self._read_message, assistant_id, prepared.user_id
                )
                content = (
                    message.content
                    if message is not None and message.content
                    else "检测完成，请查看报告。"
                )
                yield sse(
                    "message",
                    ChatDeltaOut(
                        message_id=assistant_id, text=content
                    ).model_dump(by_alias=True),
                )
                yield sse(
                    "done",
                    {"messageId": assistant_id, "finishReason": "stop"},
                )
                return

            payload = json.loads(terminal.data or "{}")
            error = payload.get("error") or {}
            yield sse(
                "error",
                chat_error_event(
                    str(error.get("code") or "ALGORITHM_UNAVAILABLE"),
                    str(error.get("message") or "检测失败，请稍后重试"),
                    retryable=True,
                    finish_reason="upstream_error",
                ),
            )
        finally:
            broker.unsubscribe(prepared.case_id, queue)

    def _read_message(self, message_id: str, user_id: str) -> Message | None:
        with session_scope() as session:
            return PostgresMessageRepository(session).get_for_user(
                message_id, user_id
            )
