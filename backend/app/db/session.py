"""负责如何连接 PostgreSQL 数据库。"""

from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy.engine import Engine
from sqlmodel import Session, create_engine

from app.core.config import get_settings


@lru_cache
def get_engine() -> Engine:
    """全进程复用一个连接池；engine 本身是线程安全的。"""
    settings = get_settings()
    if not settings.database_url:
        raise RuntimeError("未配置 DATABASE_URL，无法连接 PostgreSQL")
    return create_engine(settings.database_url, pool_pre_ping=True, echo=False)


def get_db_session() -> Iterator[Session]:
    """FastAPI 依赖：每个请求一个 Session，成功提交、异常回滚。"""
    with Session(get_engine(), expire_on_commit=False) as session:
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise


@contextmanager
def session_scope() -> Iterator[Session]:
    """短生命周期 Session：用于流式生成过程中的独立写库，避免长事务。"""
    with Session(get_engine(), expire_on_commit=False) as session:
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
