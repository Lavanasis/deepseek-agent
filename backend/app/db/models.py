"""定义表结构，对应 PostgreSQL 数据库中的表。"""
from datetime import datetime, timezone

from sqlalchemy import CHAR, DateTime, Index, Text, text
from sqlalchemy.dialects.postgresql import INET
from sqlmodel import Field, SQLModel


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UserTable(SQLModel, table=True):
    """users 表：一个 Python 类对应 PostgreSQL 的一张表。"""

    __tablename__ = "users"
    # 唯一约束建在 lower(username) 上，保证 Alice / alice 不能同时存在
    __table_args__ = (
        Index("uq_users_username_lower", text("lower(username)"), unique=True),
    )

    id: str = Field(primary_key=True, max_length=32)
    username: str = Field(max_length=20, nullable=False)
    display_name: str = Field(max_length=20, nullable=False)
    password_hash: str = Field(max_length=255, nullable=False)
    role: str = Field(default="user", max_length=16, nullable=False)
    enabled: bool = Field(default=True, nullable=False)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        nullable=False,
        sa_type=DateTime(timezone=True),
    )


class SessionTable(SQLModel, table=True):
    """user_sessions 表：会话的唯一可信来源，数据库只存令牌哈希。"""

    __tablename__ = "user_sessions"
    __table_args__ = (
        Index("idx_user_sessions_user_id", "user_id"),
        Index("idx_user_sessions_expires_at", "expires_at"),
    )

    # 令牌的 SHA-256 十六进制串，固定 64 字符，直接做主键
    token_hash: str = Field(primary_key=True, sa_type=CHAR(64))
    user_id: str = Field(
        foreign_key="users.id",
        ondelete="CASCADE",
        max_length=32,
        nullable=False,
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        nullable=False,
        sa_type=DateTime(timezone=True),
    )
    last_seen_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        nullable=False,
        sa_type=DateTime(timezone=True),
    )
    expires_at: datetime = Field(
        nullable=False,
        sa_type=DateTime(timezone=True),
    )
    revoked_at: datetime | None = Field(
        default=None,
        nullable=True,
        sa_type=DateTime(timezone=True),
    )
    created_ip: str | None = Field(default=None, nullable=True, sa_type=INET)
    user_agent: str | None = Field(default=None, max_length=255, nullable=True)


class ConversationTable(SQLModel, table=True):
    """conversations 表：用户侧 AI 对话会话。"""

    __tablename__ = "conversations"
    __table_args__ = (
        Index("idx_conversations_user_updated", "user_id", "updated_at"),
        Index("idx_conversations_deleted", "deleted_at"),
    )

    id: str = Field(primary_key=True, max_length=32)
    user_id: str = Field(
        foreign_key="users.id",
        ondelete="CASCADE",
        max_length=32,
        nullable=False,
    )
    title: str = Field(default="新对话", max_length=60, nullable=False)
    message_count: int = Field(default=0, nullable=False)
    last_message_at: datetime | None = Field(
        default=None, nullable=True, sa_type=DateTime(timezone=True)
    )
    created_at: datetime = Field(
        default_factory=_utcnow, nullable=False, sa_type=DateTime(timezone=True)
    )
    updated_at: datetime = Field(
        default_factory=_utcnow, nullable=False, sa_type=DateTime(timezone=True)
    )
    deleted_at: datetime | None = Field(
        default=None, nullable=True, sa_type=DateTime(timezone=True)
    )


class MessageTable(SQLModel, table=True):
    """messages 表：会话中的用户消息与助手消息。"""

    __tablename__ = "messages"
    __table_args__ = (
        Index("idx_messages_conversation_created", "conversation_id", "created_at"),
        Index("idx_messages_user", "user_id"),
        Index("idx_messages_status_updated", "status", "updated_at"),
        Index(
            "uq_messages_client",
            "conversation_id",
            "client_message_id",
            unique=True,
            postgresql_where=text("client_message_id IS NOT NULL"),
        ),
    )

    id: str = Field(primary_key=True, max_length=32)
    conversation_id: str = Field(
        foreign_key="conversations.id",
        ondelete="CASCADE",
        max_length=32,
        nullable=False,
    )
    user_id: str = Field(
        foreign_key="users.id",
        ondelete="CASCADE",
        max_length=32,
        nullable=False,
    )
    role: str = Field(max_length=16, nullable=False)
    content: str = Field(default="", nullable=False, sa_type=Text)
    status: str = Field(max_length=16, nullable=False)
    client_message_id: str | None = Field(default=None, max_length=64, nullable=True)
    model: str | None = Field(default=None, max_length=64, nullable=True)
    prompt_tokens: int | None = Field(default=None, nullable=True)
    completion_tokens: int | None = Field(default=None, nullable=True)
    finish_reason: str | None = Field(default=None, max_length=32, nullable=True)
    error_code: str | None = Field(default=None, max_length=64, nullable=True)
    error_message: str | None = Field(default=None, max_length=255, nullable=True)
    cancel_requested_at: datetime | None = Field(
        default=None, nullable=True, sa_type=DateTime(timezone=True)
    )
    created_at: datetime = Field(
        default_factory=_utcnow, nullable=False, sa_type=DateTime(timezone=True)
    )
    updated_at: datetime = Field(
        default_factory=_utcnow, nullable=False, sa_type=DateTime(timezone=True)
    )
    completed_at: datetime | None = Field(
        default=None, nullable=True, sa_type=DateTime(timezone=True)
    )


class ChatRunTable(SQLModel, table=True):
    """chat_runs 表：记录每次生成尝试，用于排查模型、耗时与失败原因。"""

    __tablename__ = "chat_runs"
    __table_args__ = (
        Index("idx_chat_runs_conversation", "conversation_id", "created_at"),
        Index("idx_chat_runs_user", "user_id", "created_at"),
    )

    id: str = Field(primary_key=True, max_length=32)
    conversation_id: str = Field(
        foreign_key="conversations.id",
        ondelete="CASCADE",
        max_length=32,
        nullable=False,
    )
    user_id: str = Field(
        foreign_key="users.id",
        ondelete="CASCADE",
        max_length=32,
        nullable=False,
    )
    user_message_id: str = Field(
        foreign_key="messages.id", ondelete="CASCADE", max_length=32, nullable=False
    )
    assistant_message_id: str = Field(
        foreign_key="messages.id", ondelete="CASCADE", max_length=32, nullable=False
    )
    model: str = Field(max_length=64, nullable=False)
    status: str = Field(max_length=16, nullable=False)
    first_token_ms: int | None = Field(default=None, nullable=True)
    duration_ms: int | None = Field(default=None, nullable=True)
    prompt_tokens: int | None = Field(default=None, nullable=True)
    completion_tokens: int | None = Field(default=None, nullable=True)
    error_code: str | None = Field(default=None, max_length=64, nullable=True)
    created_at: datetime = Field(
        default_factory=_utcnow, nullable=False, sa_type=DateTime(timezone=True)
    )
    finished_at: datetime | None = Field(
        default=None, nullable=True, sa_type=DateTime(timezone=True)
    )
