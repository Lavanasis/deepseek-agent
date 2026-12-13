"""用户领域模型与仓储契约：业务层只依赖这里，不关心底层存储实现。"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Literal, Protocol

Role = Literal["admin", "user"]


@dataclass
class User:
    id: str
    username: str
    display_name: str
    password_hash: str
    role: Role
    enabled: bool = True
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class UserRepository(Protocol):
    """用户数据访问抽象；业务只依赖该契约，不关心底层存储。"""

    def get_by_username(self, username: str) -> User | None: ...

    def get_by_id(self, user_id: str) -> User | None: ...

    def create(
        self,
        *,
        username: str,
        display_name: str,
        password_hash: str,
        role: Role = "user",
        user_id: str | None = None,
    ) -> User: ...
