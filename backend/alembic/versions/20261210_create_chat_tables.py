"""create conversations, messages and chat_runs

Revision ID: 20261210_chat
Revises: 20261210_auth
Create Date: 2026-12-10
"""
from collections.abc import Sequence

from alembic import op

revision: str = "20261210_chat"
down_revision: str | None = "20261210_auth"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS conversations (
            id              varchar(32)  NOT NULL,
            user_id         varchar(32)  NOT NULL,
            title           varchar(60)  NOT NULL DEFAULT '新对话',
            message_count   integer      NOT NULL DEFAULT 0,
            last_message_at timestamptz,
            created_at      timestamptz  NOT NULL DEFAULT now(),
            updated_at      timestamptz  NOT NULL DEFAULT now(),
            deleted_at      timestamptz,
            CONSTRAINT conversations_pkey PRIMARY KEY (id),
            CONSTRAINT fk_conversations_user_id
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
            CONSTRAINT ck_conversations_title_len
                CHECK (char_length(title) BETWEEN 1 AND 60),
            CONSTRAINT ck_conversations_message_count
                CHECK (message_count >= 0)
        )
        """
    )
    # 会话列表按用户 + 更新时间倒序查询
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_conversations_user_updated "
        "ON conversations (user_id, updated_at DESC)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_conversations_deleted "
        "ON conversations (deleted_at)"
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS messages (
            id                  varchar(32)  NOT NULL,
            conversation_id     varchar(32)  NOT NULL,
            user_id             varchar(32)  NOT NULL,
            role                varchar(16)  NOT NULL,
            content             text         NOT NULL DEFAULT '',
            status              varchar(16)  NOT NULL,
            client_message_id   varchar(64),
            model               varchar(64),
            prompt_tokens       integer,
            completion_tokens   integer,
            finish_reason       varchar(32),
            error_code          varchar(64),
            error_message       varchar(255),
            cancel_requested_at timestamptz,
            created_at          timestamptz  NOT NULL DEFAULT now(),
            updated_at          timestamptz  NOT NULL DEFAULT now(),
            completed_at        timestamptz,
            CONSTRAINT messages_pkey PRIMARY KEY (id),
            CONSTRAINT fk_messages_conversation_id
                FOREIGN KEY (conversation_id) REFERENCES conversations (id)
                ON DELETE CASCADE,
            CONSTRAINT fk_messages_user_id
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
            CONSTRAINT ck_messages_role
                CHECK (role IN ('user', 'assistant')),
            CONSTRAINT ck_messages_status
                CHECK (status IN (
                    'pending', 'generating', 'completed',
                    'failed', 'canceled', 'interrupted'
                )),
            CONSTRAINT ck_messages_finish_reason
                CHECK (finish_reason IS NULL OR finish_reason IN (
                    'stop', 'length', 'user_canceled',
                    'abnormal_interrupt', 'upstream_error', 'timeout'
                ))
        )
        """
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_messages_conversation_created "
        "ON messages (conversation_id, created_at)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_messages_user ON messages (user_id)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_messages_status_updated "
        "ON messages (status, updated_at)"
    )
    # 幂等键：同一会话内 client_message_id 唯一，仅对用户消息生效
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_messages_client "
        "ON messages (conversation_id, client_message_id) "
        "WHERE client_message_id IS NOT NULL"
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS chat_runs (
            id                   varchar(32)  NOT NULL,
            conversation_id      varchar(32)  NOT NULL,
            user_id              varchar(32)  NOT NULL,
            user_message_id      varchar(32)  NOT NULL,
            assistant_message_id varchar(32)  NOT NULL,
            model                varchar(64)  NOT NULL,
            status               varchar(16)  NOT NULL,
            first_token_ms       integer,
            duration_ms          integer,
            prompt_tokens        integer,
            completion_tokens    integer,
            error_code           varchar(64),
            created_at           timestamptz  NOT NULL DEFAULT now(),
            finished_at          timestamptz,
            CONSTRAINT chat_runs_pkey PRIMARY KEY (id),
            CONSTRAINT fk_chat_runs_conversation_id
                FOREIGN KEY (conversation_id) REFERENCES conversations (id)
                ON DELETE CASCADE,
            CONSTRAINT fk_chat_runs_user_id
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
            CONSTRAINT fk_chat_runs_user_message_id
                FOREIGN KEY (user_message_id) REFERENCES messages (id)
                ON DELETE CASCADE,
            CONSTRAINT fk_chat_runs_assistant_message_id
                FOREIGN KEY (assistant_message_id) REFERENCES messages (id)
                ON DELETE CASCADE,
            CONSTRAINT ck_chat_runs_status
                CHECK (status IN (
                    'pending', 'generating', 'completed',
                    'failed', 'canceled', 'interrupted'
                ))
        )
        """
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_chat_runs_conversation "
        "ON chat_runs (conversation_id, created_at DESC)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_chat_runs_user "
        "ON chat_runs (user_id, created_at DESC)"
    )


def downgrade() -> None:
    # 回滚顺序与创建相反，会删除对话、消息与运行记录
    op.execute("DROP TABLE IF EXISTS chat_runs")
    op.execute("DROP TABLE IF EXISTS messages")
    op.execute("DROP TABLE IF EXISTS conversations")
