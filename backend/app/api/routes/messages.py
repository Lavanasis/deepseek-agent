from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from starlette.background import BackgroundTask

from app.core.config import Settings, get_settings
from app.core.errors import AppError, ErrorCode
from app.core.rate_limit import InMemoryRateLimiter
from app.db.session import session_scope
from app.deps.auth import get_current_user, verify_origin
from app.deps.providers import (
    get_cancel_registry,
    get_chat_service,
    get_message_service,
    get_rate_limiter,
)
from app.repositories.chat_runs import ChatRunRepository
from app.repositories.conversations import ConversationRepository
from app.repositories.messages import MessageRepository
from app.repositories.postgres_chat_runs import PostgresChatRunRepository
from app.repositories.postgres_conversations import PostgresConversationRepository
from app.repositories.postgres_messages import PostgresMessageRepository
from app.repositories.users import User
from app.schemas.chat import MessageListOut, SendMessageRequest, message_to_out
from app.schemas.common import ApiResponse, ok
from app.services.cancel_registry import CancelRegistry
from app.services.chat_service import SSE_HEADERS, ChatService
from app.services.message_service import MessageService

router = APIRouter(tags=["messages"])

SEND_WINDOW_SECONDS = 60


def _ensure_not_rate_limited(
    limiter: InMemoryRateLimiter,
    key: str,
    *,
    limit: int,
    window_seconds: int,
) -> None:
    retry_after = limiter.hit(key, limit=limit, window_seconds=window_seconds)
    if retry_after is not None:
        raise AppError(
            429,
            ErrorCode.RATE_LIMITED,
            "操作过于频繁，请稍后再试",
            headers={"Retry-After": str(retry_after)},
        )


def _build_message_service(
    conversations: ConversationRepository,
    messages: MessageRepository,
    runs: ChatRunRepository,
    settings: Settings,
    registry: CancelRegistry,
) -> MessageService:
    return MessageService(conversations, messages, runs, settings, registry)


def _rate_limit_send(
    limiter: InMemoryRateLimiter, settings: Settings, user: User
) -> None:
    _ensure_not_rate_limited(
        limiter,
        f"chat:send:{user.id}",
        limit=settings.chat_rate_limit_per_minute,
        window_seconds=SEND_WINDOW_SECONDS,
    )


def _acquire_stream_slot(chat: ChatService, user: User) -> str:
    token = chat.acquire_slot(user.id)
    if token is None:
        raise AppError(
            429,
            ErrorCode.RATE_LIMITED,
            "当前并发对话过多，请稍候再试",
            headers={"Retry-After": "3"},
        )
    return token


@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=ApiResponse[MessageListOut],
)
def list_messages(
    conversation_id: str,
    limit: int = Query(default=30, ge=1, le=50),
    cursor: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    service: MessageService = Depends(get_message_service),
) -> ApiResponse[MessageListOut]:
    items, next_cursor = service.list_messages(
        user.id, conversation_id, cursor=cursor, limit=limit
    )
    return ok(
        MessageListOut(
            items=[message_to_out(item) for item in items],
            next_cursor=next_cursor,
        )
    )


@router.post(
    "/conversations/{conversation_id}/messages",
    dependencies=[Depends(verify_origin)],
)
def send_message(
    conversation_id: str,
    payload: SendMessageRequest,
    user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
    chat: ChatService = Depends(get_chat_service),
    limiter: InMemoryRateLimiter = Depends(get_rate_limiter),
    registry: CancelRegistry = Depends(get_cancel_registry),
) -> StreamingResponse:
    _rate_limit_send(limiter, settings, user)
    slot_token = _acquire_stream_slot(chat, user)
    try:
        with session_scope() as session:
            service = _build_message_service(
                PostgresConversationRepository(session),
                PostgresMessageRepository(session),
                PostgresChatRunRepository(session),
                settings,
                registry,
            )
            prepared = service.prepare_send(
                user.id,
                conversation_id,
                client_message_id=payload.client_message_id,
                content=payload.content,
            )
    except Exception:
        chat.release_slot(user.id, slot_token)
        raise

    return StreamingResponse(
        chat.stream(prepared, slot_token),
        media_type="text/event-stream",
        headers=SSE_HEADERS,
        background=BackgroundTask(chat.release_slot, user.id, slot_token),
    )


@router.post(
    "/messages/{message_id}/retry",
    dependencies=[Depends(verify_origin)],
)
def retry_message(
    message_id: str,
    user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
    chat: ChatService = Depends(get_chat_service),
    limiter: InMemoryRateLimiter = Depends(get_rate_limiter),
    registry: CancelRegistry = Depends(get_cancel_registry),
) -> StreamingResponse:
    _rate_limit_send(limiter, settings, user)
    slot_token = _acquire_stream_slot(chat, user)
    try:
        with session_scope() as session:
            service = _build_message_service(
                PostgresConversationRepository(session),
                PostgresMessageRepository(session),
                PostgresChatRunRepository(session),
                settings,
                registry,
            )
            prepared = service.prepare_retry(user.id, message_id)
    except Exception:
        chat.release_slot(user.id, slot_token)
        raise

    return StreamingResponse(
        chat.stream(prepared, slot_token),
        media_type="text/event-stream",
        headers=SSE_HEADERS,
        background=BackgroundTask(chat.release_slot, user.id, slot_token),
    )


@router.post(
    "/messages/{message_id}/cancel",
    response_model=ApiResponse[None],
    dependencies=[Depends(verify_origin)],
)
def cancel_message(
    message_id: str,
    user: User = Depends(get_current_user),
    service: MessageService = Depends(get_message_service),
) -> ApiResponse[None]:
    service.cancel(user.id, message_id)
    return ok(None, "已停止生成")
