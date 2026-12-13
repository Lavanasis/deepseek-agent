"""会话路由：列表、创建、详情、重命名与删除，全部限定当前登录用户。

按 Agent.md 约定：创建使用 `POST /conversations`（201 + Location），
删除返回 204 空响应，列表分页信息放在 `meta.nextCursor`。
"""

from fastapi import APIRouter, Depends, Query, Request, Response, status

from app.core.config import Settings, get_settings
from app.core.idempotency import IdempotencyRegistry
from app.deps.auth import get_current_user, verify_origin
from app.deps.providers import get_conversation_service, get_idempotency_registry
from app.repositories.conversations import Conversation
from app.repositories.users import User
from app.schemas.common import DataResponse, PagedResponse, PageMeta
from app.schemas.conversation import (
    ConversationOut,
    CreateConversationRequest,
    UpdateConversationRequest,
)
from app.services.conversation_service import ConversationService

router = APIRouter(prefix="/conversations", tags=["conversations"])


def _to_out(conversation: Conversation) -> ConversationOut:
    return ConversationOut(
        id=conversation.id,
        title=conversation.title,
        message_count=conversation.message_count,
        case_id=conversation.case_id,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
    )


def _location(settings: Settings, conversation_id: str) -> str:
    return f"{settings.api_prefix}/conversations/{conversation_id}"


@router.get("", response_model=PagedResponse[ConversationOut])
def list_conversations(
    limit: int = Query(default=20, ge=1, le=50),
    cursor: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    service: ConversationService = Depends(get_conversation_service),
) -> PagedResponse[ConversationOut]:
    items, next_cursor = service.list(user.id, cursor=cursor, limit=limit)
    return PagedResponse[ConversationOut](
        data=[_to_out(item) for item in items],
        meta=PageMeta(next_cursor=next_cursor),
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=DataResponse[ConversationOut],
    dependencies=[Depends(verify_origin)],
)
def create_conversation(
    payload: CreateConversationRequest,
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
    service: ConversationService = Depends(get_conversation_service),
    registry: IdempotencyRegistry = Depends(get_idempotency_registry),
) -> DataResponse[ConversationOut]:
    scope = f"conversations:create:{user.id}"
    key = (request.headers.get("Idempotency-Key") or "").strip()

    if key:
        existing_id = registry.get(scope, key)
        if existing_id is not None:
            conversation = service.get(user.id, existing_id)
            response.headers["Location"] = _location(settings, conversation.id)
            return DataResponse[ConversationOut](data=_to_out(conversation))

    conversation = service.create(user.id, payload.title)
    if key:
        registry.remember(scope, key, conversation.id)
    response.headers["Location"] = _location(settings, conversation.id)
    return DataResponse[ConversationOut](data=_to_out(conversation))


@router.get("/{conversation_id}", response_model=DataResponse[ConversationOut])
def get_conversation(
    conversation_id: str,
    user: User = Depends(get_current_user),
    service: ConversationService = Depends(get_conversation_service),
) -> DataResponse[ConversationOut]:
    return DataResponse[ConversationOut](
        data=_to_out(service.get(user.id, conversation_id))
    )


@router.patch(
    "/{conversation_id}",
    response_model=DataResponse[ConversationOut],
    dependencies=[Depends(verify_origin)],
)
def rename_conversation(
    conversation_id: str,
    payload: UpdateConversationRequest,
    user: User = Depends(get_current_user),
    service: ConversationService = Depends(get_conversation_service),
) -> DataResponse[ConversationOut]:
    conversation = service.rename(user.id, conversation_id, payload.title)
    return DataResponse[ConversationOut](data=_to_out(conversation))


@router.delete(
    "/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    dependencies=[Depends(verify_origin)],
)
def delete_conversation(
    conversation_id: str,
    user: User = Depends(get_current_user),
    service: ConversationService = Depends(get_conversation_service),
) -> Response:
    service.delete(user.id, conversation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
