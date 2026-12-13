"""认证相关请求/响应模型，字段统一以 camelCase 输出给前端。"""

import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic.alias_generators import to_camel

from app.repositories.sessions import SessionRecord
from app.repositories.users import Role, User


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class RegisterRequest(CamelModel):
    username: str = Field(min_length=3, max_length=20, pattern=r"^[A-Za-z0-9_]+$")
    display_name: str = Field(min_length=1, max_length=20)
    password: str = Field(min_length=8, max_length=72)

    @field_validator("display_name")
    @classmethod
    def strip_display_name(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("昵称不能为空")
        return stripped

    @field_validator("password")
    @classmethod
    def password_strength(cls, value: str) -> str:
        if not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
            raise ValueError("密码需同时包含字母与数字")
        return value


class LoginRequest(CamelModel):
    username: str = Field(min_length=1, max_length=20)
    password: str = Field(min_length=1, max_length=72)


class UserOut(CamelModel):
    id: str
    username: str
    display_name: str
    role: Role


class SessionOut(CamelModel):
    user: UserOut
    expires_at: datetime

    @classmethod
    def from_session(cls, user: User, record: SessionRecord) -> "SessionOut":
        """由用户与会话记录构造登录态输出。"""
        return cls(
            user=UserOut(
                id=user.id,
                username=user.username,
                display_name=user.display_name,
                role=user.role,
            ),
            expires_at=record.expires_at,
        )
