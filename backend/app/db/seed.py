"""启动时补齐演示账号；表中已存在同名用户则跳过，可重复执行。"""

from sqlmodel import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.session import get_engine
from app.repositories.postgres.users import PostgresUserRepository
from app.repositories.users import Role


def seed_users() -> None:
    settings = get_settings()
    seeds: list[tuple[str, str, str, Role]] = [
        (settings.seed_admin_username, "管理员", settings.seed_admin_password, "admin"),
        (settings.seed_user_username, "普通用户", settings.seed_user_password, "user"),
    ]
    with Session(get_engine()) as session:
        users = PostgresUserRepository(session)
        inserted = False
        for username, display_name, password, role in seeds:
            if users.get_by_username(username) is not None:
                continue
            users.create(
                username=username,
                display_name=display_name,
                password_hash=hash_password(password),
                role=role,
            )
            inserted = True
        if inserted:
            session.commit()
