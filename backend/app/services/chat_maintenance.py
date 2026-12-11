import logging
from datetime import datetime, timedelta, timezone

from app.core.config import Settings
from app.db.session import session_scope
from app.repositories.postgres_chat_runs import PostgresChatRunRepository
from app.repositories.postgres_messages import PostgresMessageRepository

logger = logging.getLogger("app.chat")


def converge_stale_messages(settings: Settings) -> int:
    """启动清理：超过阈值的 pending/generating 消息标记为 interrupted。"""
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=settings.chat_stale_seconds)
    with session_scope() as session:
        count = PostgresMessageRepository(session).converge_stale(older_than=cutoff)
        PostgresChatRunRepository(session).converge_stale(older_than=cutoff)
    if count:
        logger.info("启动清理超时对话消息 %s 条", count)
    return count
