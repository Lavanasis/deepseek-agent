"""依赖装配：把配置、仓储实现和服务对象组装成 FastAPI 依赖，供路由注入。"""

from functools import lru_cache

from fastapi import Depends
from sqlmodel import Session

from app.core.config import Settings, get_settings
from app.core.idempotency import IdempotencyRegistry
from app.core.rate_limit import InMemoryRateLimiter
from app.core.sessions import SessionManager
from app.db.session import get_db_session
from app.repositories.chat_runs import ChatRunRepository
from app.repositories.conversations import ConversationRepository
from app.repositories.messages import MessageRepository
from app.repositories.postgres.chat_runs import PostgresChatRunRepository
from app.repositories.postgres.conversations import PostgresConversationRepository
from app.repositories.postgres.messages import PostgresMessageRepository
from app.repositories.postgres.sessions import PostgresSessionStore
from app.repositories.postgres.users import PostgresUserRepository
from app.repositories.sessions import SessionStore
from app.repositories.users import UserRepository
from app.services.cancel_registry import CancelRegistry, ConcurrencyGuard
from app.services.chat_service import ChatService
from app.services.conversation_service import ConversationService
from app.services.deepseek_client import DeepSeekClient
from app.services.message_service import MessageService


def get_user_repository(
    session: Session = Depends(get_db_session),
) -> UserRepository:
    """请求级仓储：与 SessionManager 共享同一个事务。"""
    return PostgresUserRepository(session)


def get_session_store(
    session: Session = Depends(get_db_session),
) -> SessionStore:
    return PostgresSessionStore(session)


def get_session_manager(
    store: SessionStore = Depends(get_session_store),
    settings: Settings = Depends(get_settings),
) -> SessionManager:
    return SessionManager(settings, store)


@lru_cache
def get_rate_limiter() -> InMemoryRateLimiter:
    """限流窗口需要跨请求共享，必须是进程级单例。"""
    return InMemoryRateLimiter()


def get_conversation_repository(
    session: Session = Depends(get_db_session),
) -> ConversationRepository:
    return PostgresConversationRepository(session)


def get_message_repository(
    session: Session = Depends(get_db_session),
) -> MessageRepository:
    return PostgresMessageRepository(session)


def get_chat_run_repository(
    session: Session = Depends(get_db_session),
) -> ChatRunRepository:
    return PostgresChatRunRepository(session)


def get_conversation_service(
    conversations: ConversationRepository = Depends(get_conversation_repository),
    settings: Settings = Depends(get_settings),
) -> ConversationService:
    return ConversationService(conversations, settings)


@lru_cache
def get_cancel_registry() -> CancelRegistry:
    """取消标记需要跨请求共享，必须是进程级单例。"""
    return CancelRegistry()


@lru_cache
def get_idempotency_registry() -> IdempotencyRegistry:
    """幂等键映射需要跨请求共享，必须是进程级单例。"""
    return IdempotencyRegistry()


@lru_cache
def get_concurrency_guard() -> ConcurrencyGuard:
    return ConcurrencyGuard()


def get_message_service(
    conversations: ConversationRepository = Depends(get_conversation_repository),
    messages: MessageRepository = Depends(get_message_repository),
    runs: ChatRunRepository = Depends(get_chat_run_repository),
    settings: Settings = Depends(get_settings),
    registry: CancelRegistry = Depends(get_cancel_registry),
) -> MessageService:
    return MessageService(conversations, messages, runs, settings, registry)


def get_deepseek_client(settings: Settings = Depends(get_settings)) -> DeepSeekClient:
    return DeepSeekClient(settings)


def get_chat_service(
    settings: Settings = Depends(get_settings),
    client: DeepSeekClient = Depends(get_deepseek_client),
    registry: CancelRegistry = Depends(get_cancel_registry),
    guard: ConcurrencyGuard = Depends(get_concurrency_guard),
) -> ChatService:
    return ChatService(settings, client, registry, guard)
