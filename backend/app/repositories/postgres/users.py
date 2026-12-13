"""users 表的 PostgreSQL 实现：唯一索引兜底重名，避免并发注册竞态。"""

import secrets
from typing import cast

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.db.models import UserTable
from app.repositories.users import Role, User


def _to_user(row: UserTable) -> User:
    return User(
        id=row.id,
        username=row.username,
        display_name=row.display_name,
        password_hash=row.password_hash,
        role=cast(Role, row.role),
        enabled=row.enabled,
        created_at=row.created_at,
    )


class PostgresUserRepository:
    """users 表的 PostgreSQL 实现，依赖请求级 Session。"""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_username(self, username: str) -> User | None:
        # 唯一索引建在 lower(username) 上，查询必须用同样的表达式才能命中索引
        statement = select(UserTable).where(
            func.lower(UserTable.username) == username.strip().lower()
        )
        row = self._session.exec(statement).first()
        return _to_user(row) if row else None

    def get_by_id(self, user_id: str) -> User | None:
        row = self._session.get(UserTable, user_id)
        return _to_user(row) if row else None

    def create(
        self,
        *,
        username: str,
        display_name: str,
        password_hash: str,
        role: Role = "user",
        user_id: str | None = None,
    ) -> User:
        row = UserTable(
            id=user_id or f"u_{secrets.token_hex(6)}",
            username=username.strip(),
            display_name=display_name,
            password_hash=password_hash,
            role=role,
        )
        self._session.add(row)
        try:
            # 直接落库，让唯一索引拒绝重复，避免「先查后插」的并发竞态
            self._session.flush()
        except IntegrityError as exc:
            self._session.rollback()
            raise ValueError("USERNAME_TAKEN") from exc
        return _to_user(row)
