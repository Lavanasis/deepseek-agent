"""启动时清理：把崩溃/重启遗留的「生成中」消息收敛为 interrupted。"""

import logging
from datetime import datetime, timedelta, timezone

from app.core.config import Settings
from app.db.session import session_scope
from app.repositories.postgres.chat_runs import PostgresChatRunRepository
from app.repositories.postgres.messages import PostgresMessageRepository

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


def purge_old_chat_runs(settings: Settings) -> int:
    """启动清理：删除超过保留期的 chat_runs 记录。"""
    cutoff = datetime.now(timezone.utc) - timedelta(
        days=settings.chat_runs_retention_days
    )
    with session_scope() as session:
        count = PostgresChatRunRepository(session).delete_older_than(cutoff)
    if count:
        logger.info(
            "启动清理过期 chat_runs %s 条（保留 %s 天）",
            count,
            settings.chat_runs_retention_days,
        )
    return count
