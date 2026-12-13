"""会话存储契约与 SessionRecord 结构，底层可替换为 PostgreSQL / Redis。"""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass
class SessionRecord:
    """会话的存储无关表示；revoked_at 保留用于审计与失效判断。"""

    token_hash: str
    user_id: str
    created_at: datetime
    last_seen_at: datetime
    expires_at: datetime
    revoked_at: datetime | None = None
    created_ip: str | None = None
    user_agent: str | None = None


class SessionStore(Protocol):
    """会话数据访问契约；业务只依赖该接口，底层可替换为 PostgreSQL / Redis。"""

    def get(self, token_hash: str) -> SessionRecord | None: ...

    def save(self, record: SessionRecord) -> None: ...

    def revoke(self, token_hash: str, revoked_at: datetime) -> None: ...

    def revoke_user(self, user_id: str, revoked_at: datetime) -> None: ...
