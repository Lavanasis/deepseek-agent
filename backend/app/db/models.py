"""定义表结构，对应 PostgreSQL 数据库中的表。"""

from datetime import datetime, timezone

from sqlalchemy import CHAR, DateTime, Index, Text, text
from sqlalchemy.dialects.postgresql import INET, JSONB
from sqlmodel import Field, SQLModel


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def to_utc(value: datetime) -> datetime:
    """统一把数据库取出的时间补成 UTC 时区。"""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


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
        Index("idx_messages_case", "case_id"),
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
    # 图片消息：关联已登记的媒体；检测消息：关联本次 case
    media_id: str | None = Field(
        default=None,
        foreign_key="media_assets.id",
        ondelete="SET NULL",
        max_length=32,
        nullable=True,
    )
    case_id: str | None = Field(
        default=None,
        foreign_key="cases.id",
        ondelete="SET NULL",
        max_length=32,
        nullable=True,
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


class MediaAssetTable(SQLModel, table=True):
    """media_assets 表：媒体元数据，文件本体落盘不入库。"""

    __tablename__ = "media_assets"
    __table_args__ = (
        Index("uq_media_assets_user_sha", "user_id", "sha256", unique=True),
        Index("idx_media_assets_user_created", "user_id", "created_at"),
    )

    id: str = Field(primary_key=True, max_length=32)
    user_id: str = Field(
        foreign_key="users.id",
        ondelete="CASCADE",
        max_length=32,
        nullable=False,
    )
    sha256: str = Field(sa_type=CHAR(64), nullable=False)
    kind: str = Field(max_length=8, nullable=False)
    source: str = Field(default="upload", max_length=8, nullable=False)
    storage_uri: str = Field(max_length=255, nullable=False)
    mime: str = Field(max_length=64, nullable=False)
    size_bytes: int = Field(nullable=False)
    width: int | None = Field(default=None, nullable=True)
    height: int | None = Field(default=None, nullable=True)
    duration_ms: int | None = Field(default=None, nullable=True)
    fps: float | None = Field(default=None, nullable=True)
    probe: dict = Field(default_factory=dict, nullable=False, sa_type=JSONB)
    status: str = Field(default="ready", max_length=16, nullable=False)
    error_code: str | None = Field(default=None, max_length=64, nullable=True)
    error_message: str | None = Field(default=None, max_length=255, nullable=True)
    created_at: datetime = Field(
        default_factory=_utcnow, nullable=False, sa_type=DateTime(timezone=True)
    )
    expires_at: datetime | None = Field(
        default=None, nullable=True, sa_type=DateTime(timezone=True)
    )


class CaseTable(SQLModel, table=True):
    """cases 表：一个 conversation 最多一个检测 case。"""

    __tablename__ = "cases"
    __table_args__ = (
        Index("uq_cases_conversation", "conversation_id", unique=True),
        Index("idx_cases_user_created", "user_id", "created_at"),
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
    media_id: str = Field(
        foreign_key="media_assets.id",
        ondelete="RESTRICT",
        max_length=32,
        nullable=False,
    )
    status: str = Field(default="registered", max_length=16, nullable=False)
    focus_window: list | None = Field(default=None, nullable=True, sa_type=JSONB)
    mentioned_evidence: list = Field(
        default_factory=list, nullable=False, sa_type=JSONB
    )
    preprocess: dict = Field(default_factory=dict, nullable=False, sa_type=JSONB)
    error_code: str | None = Field(default=None, max_length=64, nullable=True)
    error_message: str | None = Field(default=None, max_length=255, nullable=True)
    created_at: datetime = Field(
        default_factory=_utcnow, nullable=False, sa_type=DateTime(timezone=True)
    )
    updated_at: datetime = Field(
        default_factory=_utcnow, nullable=False, sa_type=DateTime(timezone=True)
    )
    ready_at: datetime | None = Field(
        default=None, nullable=True, sa_type=DateTime(timezone=True)
    )


class EvidenceTable(SQLModel, table=True):
    """evidences 表：算法输出经确定性加工后的可引用事实。"""

    __tablename__ = "evidences"
    __table_args__ = (
        Index("idx_evidences_case_created", "case_id", "created_at"),
        Index("idx_evidences_case_type", "case_id", "type"),
    )

    id: str = Field(primary_key=True, max_length=32)
    case_id: str = Field(
        foreign_key="cases.id",
        ondelete="CASCADE",
        max_length=32,
        nullable=False,
    )
    media_id: str = Field(
        foreign_key="media_assets.id",
        ondelete="RESTRICT",
        max_length=32,
        nullable=False,
    )
    source: str = Field(max_length=64, nullable=False)
    type: str = Field(max_length=32, nullable=False)
    metric: str = Field(max_length=64, nullable=False)
    value_num: float | None = Field(default=None, nullable=True)
    value_text: str | None = Field(default=None, nullable=True, sa_type=Text)
    value_type: str = Field(max_length=16, nullable=False)
    unit: str | None = Field(default=None, max_length=16, nullable=True)
    threshold: float | None = Field(default=None, nullable=True)
    region: str | None = Field(default=None, max_length=32, nullable=True)
    window_start: float | None = Field(default=None, nullable=True)
    window_end: float | None = Field(default=None, nullable=True)
    frame_ts_ms: int | None = Field(default=None, nullable=True)
    artifact_uri: str | None = Field(default=None, max_length=255, nullable=True)
    text: str = Field(nullable=False, sa_type=Text)
    created_at: datetime = Field(
        default_factory=_utcnow, nullable=False, sa_type=DateTime(timezone=True)
    )


class CaseEventTable(SQLModel, table=True):
    """case_events 表：SSE 事件留痕，用于断线重连补发。"""

    __tablename__ = "case_events"
    __table_args__ = (
        Index("uq_case_events_case_seq", "case_id", "seq", unique=True),
        Index("idx_case_events_case_created", "case_id", "created_at"),
    )

    id: str = Field(primary_key=True, max_length=32)
    case_id: str = Field(
        foreign_key="cases.id",
        ondelete="CASCADE",
        max_length=32,
        nullable=False,
    )
    seq: int = Field(nullable=False)
    event_type: str = Field(max_length=16, nullable=False)
    payload: dict = Field(default_factory=dict, nullable=False, sa_type=JSONB)
    created_at: datetime = Field(
        default_factory=_utcnow, nullable=False, sa_type=DateTime(timezone=True)
    )


class CaseReportTable(SQLModel, table=True):
    """case_reports 表：报告快照，保证结论可复现。"""

    __tablename__ = "case_reports"

    case_id: str = Field(
        primary_key=True,
        foreign_key="cases.id",
        ondelete="CASCADE",
        max_length=32,
    )
    status: str = Field(max_length=16, nullable=False)
    algorithms_json: list = Field(
        default_factory=list, nullable=False, sa_type=JSONB
    )
    decision_json: dict = Field(default_factory=dict, nullable=False, sa_type=JSONB)
    report_json: dict = Field(default_factory=dict, nullable=False, sa_type=JSONB)
    generated_at: datetime = Field(
        default_factory=_utcnow, nullable=False, sa_type=DateTime(timezone=True)
    )

