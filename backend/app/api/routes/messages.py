"""消息路由：历史消息分页、发送/重试（SSE 流式返回）与停止生成。

按 Agent.md 约定：
- 列表分页信息放 `meta.nextCursor`；
- 停止生成动作用 `stop`（`POST /messages/{id}/stop`）；
- 流式触发接口必须同时具备幂等键（`Idempotency-Key`）与状态机校验。
"""

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from starlette.background import BackgroundTask

from app.core.config import Settings, get_settings
from app.core.errors import AppError, ErrorCode
from app.core.idempotency import IdempotencyRegistry, require_idempotency_key
from app.core.rate_limit import InMemoryRateLimiter, enforce_rate_limit
from app.db.session import session_scope
from app.deps.auth import get_current_user, verify_origin
from app.deps.providers import (
    get_cancel_registry,
    get_chat_service,
    get_idempotency_registry,
    get_message_service,
    get_rate_limiter,
)
from app.jobs.runtime import get_runtime
from app.repositories.chat_runs import ChatRunRepository
from app.repositories.conversations import ConversationRepository
from app.repositories.messages import MessageRepository
from app.repositories.postgres.cases import PostgresCaseRepository
from app.repositories.postgres.chat_runs import PostgresChatRunRepository
from app.repositories.postgres.conversations import PostgresConversationRepository
from app.repositories.postgres.evidence import (
    PostgresCaseReportRepository,
    PostgresEvidenceRepository,
)
from app.repositories.postgres.media import PostgresMediaRepository
from app.repositories.postgres.messages import PostgresMessageRepository
from app.repositories.users import User
from app.schemas.case import error_event
from app.schemas.chat import MessageOut, SendMessageRequest, message_to_out
from app.schemas.common import NullDataResponse, PagedResponse, PageMeta
from app.services.cancel_registry import CancelRegistry
from app.services.case_chat_service import CaseChatService
from app.services.case_service import CaseService
from app.services.chat_service import SSE_HEADERS, ChatService
from app.services.detection_chat_service import DetectionChatService
from app.services.message_service import MessageService, PreparedReply

router = APIRouter(tags=["messages"])

SEND_WINDOW_SECONDS = 60


def _ensure_body_size(request: Request, settings: Settings) -> None:
    """按 Content-Length 拒绝超大请求体，默认上限 1MB。"""
    raw = request.headers.get("content-length")
    if not raw:
        return
    try:
        length = int(raw)
    except ValueError:
        return
    if length > settings.chat_max_request_bytes:
        raise AppError(413, ErrorCode.PAYLOAD_TOO_LARGE, "请求体过大")


def _build_message_service(
    conversations: ConversationRepository,
    messages: MessageRepository,
    runs: ChatRunRepository,
    settings: Settings,
    registry: CancelRegistry,
) -> MessageService:
    return MessageService(conversations, messages, runs, settings, registry)


def _apply_case_context(session, prepared: PreparedReply) -> PreparedReply:
    """有 case 且是追问时，用证据约束上下文；幂等回放保持原样。"""
    if prepared.replay:
        return prepared
    return CaseChatService(
        PostgresCaseRepository(session),
        PostgresCaseReportRepository(session),
        PostgresEvidenceRepository(session),
    ).apply(prepared, text=prepared.user_message.content)


def _build_detection_service(session, settings: Settings) -> DetectionChatService:
    conversations = PostgresConversationRepository(session)
    media = PostgresMediaRepository(session)
    cases = PostgresCaseRepository(session)
    case_service = CaseService(
        conversations,
        media,
        cases,
        PostgresEvidenceRepository(session),
        PostgresCaseReportRepository(session),
    )
    return DetectionChatService(
        conversations,
        PostgresMessageRepository(session),
        media,
        cases,
        case_service,
        settings,
    )


def _send_detection(
    *,
    conversation_id: str,
    payload: SendMessageRequest,
    user: User,
    settings: Settings,
    chat: ChatService,
    slot_token: str,
    idempotency: IdempotencyRegistry,
    idempotency_key: str,
    client_message_id: str,
    scope: str,
) -> StreamingResponse:
    with session_scope() as session:
        service = _build_detection_service(session, settings)
        prepared = service.prepare(
            user.id,
            conversation_id,
            client_message_id=client_message_id,
            content=payload.content,
            media_id=payload.media_id or "",
        )

    runtime = get_runtime()
    if not prepared.replay or prepared.case_status == "registered":
        try:
            runtime.queue.submit(prepared.case_id)
        except AppError as exc:
            with session_scope() as session:
                PostgresCaseRepository(session).mark_status(
                    prepared.case_id,
                    status="failed",
                    error_code=exc.code.value,
                    error_message=exc.message[:255],
                )
                PostgresMessageRepository(session).finalize_for_case(
                    prepared.case_id,
                    status="failed",
                    content="",
                    finish_reason="upstream_error",
                    error_code=exc.code.value,
                    error_message=exc.message,
                )
            runtime.broker.publish(
                prepared.case_id,
                "error",
                error_event(exc.code.value, exc.message),
            )
            raise

    idempotency.remember(scope, idempotency_key, client_message_id)
    return StreamingResponse(
        service.stream(prepared, runtime.broker),
        media_type="text/event-stream",
        headers=SSE_HEADERS,
        background=BackgroundTask(chat.release_slot, user.id, slot_token),
    )


def _rate_limit_send(
    limiter: InMemoryRateLimiter, settings: Settings, user: User
) -> None:
    enforce_rate_limit(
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


def _stream_response(
    chat: ChatService, prepared: PreparedReply, user: User, slot_token: str
) -> StreamingResponse:
    return StreamingResponse(
        chat.stream(prepared, slot_token),
        media_type="text/event-stream",
        headers=SSE_HEADERS,
        background=BackgroundTask(chat.release_slot, user.id, slot_token),
    )


@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=PagedResponse[MessageOut],
)
def list_messages(
    conversation_id: str,
    limit: int = Query(default=30, ge=1, le=50),
    cursor: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    service: MessageService = Depends(get_message_service),
) -> PagedResponse[MessageOut]:
    items, next_cursor = service.list_messages(
        user.id, conversation_id, cursor=cursor, limit=limit
    )
    return PagedResponse[MessageOut](
        data=[message_to_out(item) for item in items],
        meta=PageMeta(next_cursor=next_cursor),
    )


@router.post(
    "/conversations/{conversation_id}/messages",
    dependencies=[Depends(verify_origin)],
)
def send_message(
    conversation_id: str,
    payload: SendMessageRequest,
    request: Request,
    user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
    chat: ChatService = Depends(get_chat_service),
    limiter: InMemoryRateLimiter = Depends(get_rate_limiter),
    cancel_registry: CancelRegistry = Depends(get_cancel_registry),
    idempotency: IdempotencyRegistry = Depends(get_idempotency_registry),
) -> StreamingResponse:
    _ensure_body_size(request, settings)
    idempotency_key = require_idempotency_key(request)
    _rate_limit_send(limiter, settings, user)
    slot_token = _acquire_stream_slot(chat, user)

    scope = f"chat:send:{user.id}:{conversation_id}"
    client_message_id = (
        idempotency.get(scope, idempotency_key) or payload.client_message_id
    )

    if payload.media_id:
        try:
            return _send_detection(
                conversation_id=conversation_id,
                payload=payload,
                user=user,
                settings=settings,
                chat=chat,
                slot_token=slot_token,
                idempotency=idempotency,
                idempotency_key=idempotency_key,
                client_message_id=client_message_id,
                scope=scope,
            )
        except Exception:
            chat.release_slot(user.id, slot_token)
            raise

    try:
        with session_scope() as session:
            service = _build_message_service(
                PostgresConversationRepository(session),
                PostgresMessageRepository(session),
                PostgresChatRunRepository(session),
                settings,
                cancel_registry,
            )
            prepared = service.prepare_send(
                user.id,
                conversation_id,
                client_message_id=client_message_id,
                content=payload.content,
            )
            prepared = _apply_case_context(session, prepared)
    except Exception:
        chat.release_slot(user.id, slot_token)
        raise

    idempotency.remember(scope, idempotency_key, client_message_id)
    return _stream_response(chat, prepared, user, slot_token)


@router.post(
    "/messages/{message_id}/retry",
    dependencies=[Depends(verify_origin)],
)
def retry_message(
    message_id: str,
    request: Request,
    user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
    chat: ChatService = Depends(get_chat_service),
    limiter: InMemoryRateLimiter = Depends(get_rate_limiter),
    cancel_registry: CancelRegistry = Depends(get_cancel_registry),
    idempotency: IdempotencyRegistry = Depends(get_idempotency_registry),
) -> StreamingResponse:
    _ensure_body_size(request, settings)
    idempotency_key = require_idempotency_key(request)
    _rate_limit_send(limiter, settings, user)
    slot_token = _acquire_stream_slot(chat, user)

    scope = f"chat:retry:{user.id}"
    replayed_message_id = idempotency.get(scope, idempotency_key)
    created_message_id: str | None = None
    try:
        with session_scope() as session:
            service = _build_message_service(
                PostgresConversationRepository(session),
                PostgresMessageRepository(session),
                PostgresChatRunRepository(session),
                settings,
                cancel_registry,
            )
            if replayed_message_id is not None:
                prepared = service.prepare_replay(user.id, replayed_message_id)
            else:
                prepared = service.prepare_retry(user.id, message_id)
                created_message_id = prepared.assistant_message.id
            prepared = _apply_case_context(session, prepared)
    except Exception:
        chat.release_slot(user.id, slot_token)
        raise

    if created_message_id is not None:
        idempotency.remember(scope, idempotency_key, created_message_id)
    return _stream_response(chat, prepared, user, slot_token)


@router.post(
    "/messages/{message_id}/stop",
    response_model=NullDataResponse,
    dependencies=[Depends(verify_origin)],
)
def stop_message(
    message_id: str,
    user: User = Depends(get_current_user),
    service: MessageService = Depends(get_message_service),
) -> NullDataResponse:
    service.cancel(user.id, message_id)
    return NullDataResponse()
