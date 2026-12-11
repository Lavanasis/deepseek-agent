from fastapi import APIRouter, Depends, Query, status

from app.deps.auth import get_current_user, verify_origin
from app.deps.providers import get_conversation_service
from app.repositories.conversations import Conversation
from app.repositories.users import User
from app.schemas.common import ApiResponse, ok
from app.schemas.conversation import (
    ConversationListOut,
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
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
    )


@router.get("", response_model=ApiResponse[ConversationListOut])
def list_conversations(
    limit: int = Query(default=20, ge=1, le=50),
    cursor: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    service: ConversationService = Depends(get_conversation_service),
) -> ApiResponse[ConversationListOut]:
    items, next_cursor = service.list(user.id, cursor=cursor, limit=limit)
    return ok(
        ConversationListOut(
            items=[_to_out(item) for item in items],
            next_cursor=next_cursor,
        )
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[ConversationOut],
    dependencies=[Depends(verify_origin)],
)
def create_conversation(
    payload: CreateConversationRequest,
    user: User = Depends(get_current_user),
    service: ConversationService = Depends(get_conversation_service),
) -> ApiResponse[ConversationOut]:
    conversation = service.create(user.id, payload.title)
    return ok(_to_out(conversation), "会话已创建")


@router.get("/{conversation_id}", response_model=ApiResponse[ConversationOut])
def get_conversation(
    conversation_id: str,
    user: User = Depends(get_current_user),
    service: ConversationService = Depends(get_conversation_service),
) -> ApiResponse[ConversationOut]:
    return ok(_to_out(service.get(user.id, conversation_id)))


@router.patch(
    "/{conversation_id}",
    response_model=ApiResponse[ConversationOut],
    dependencies=[Depends(verify_origin)],
)
def rename_conversation(
    conversation_id: str,
    payload: UpdateConversationRequest,
    user: User = Depends(get_current_user),
    service: ConversationService = Depends(get_conversation_service),
) -> ApiResponse[ConversationOut]:
    conversation = service.rename(user.id, conversation_id, payload.title)
    return ok(_to_out(conversation), "会话已重命名")


@router.delete(
    "/{conversation_id}",
    response_model=ApiResponse[None],
    dependencies=[Depends(verify_origin)],
)
def delete_conversation(
    conversation_id: str,
    user: User = Depends(get_current_user),
    service: ConversationService = Depends(get_conversation_service),
) -> ApiResponse[None]:
    service.delete(user.id, conversation_id)
    return ok(None, "会话已删除")
