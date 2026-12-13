"""create users and user_sessions

Revision ID: 20261210_auth
Revises:
Create Date: 2026-12-10
"""

from collections.abc import Sequence

from alembic import op

revision: str = "20261210_auth"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # users 表此前可能由 create_all 建出，这里用 IF NOT EXISTS 兼容已有开发库
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id            varchar(32)  NOT NULL,
            username      varchar(20)  NOT NULL,
            display_name  varchar(20)  NOT NULL,
            password_hash varchar(255) NOT NULL,
            role          varchar(16)  NOT NULL DEFAULT 'user',
            enabled       boolean      NOT NULL DEFAULT true,
            created_at    timestamptz  NOT NULL DEFAULT now(),
            CONSTRAINT users_pkey PRIMARY KEY (id)
        )
        """
    )
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_users_username_lower "
        "ON users (lower(username))"
    )
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM pg_constraint WHERE conname = 'ck_users_role'
            ) THEN
                ALTER TABLE users
                    ADD CONSTRAINT ck_users_role
                    CHECK (role IN ('admin', 'user'));
            END IF;
            IF NOT EXISTS (
                SELECT 1 FROM pg_constraint WHERE conname = 'ck_users_username_len'
            ) THEN
                ALTER TABLE users
                    ADD CONSTRAINT ck_users_username_len
                    CHECK (char_length(username) BETWEEN 3 AND 20);
            END IF;
        END
        $$;
        """
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS user_sessions (
            token_hash   char(64)    NOT NULL,
            user_id      varchar(32) NOT NULL,
            created_at   timestamptz NOT NULL DEFAULT now(),
            last_seen_at timestamptz NOT NULL DEFAULT now(),
            expires_at   timestamptz NOT NULL,
            revoked_at   timestamptz,
            created_ip   inet,
            user_agent   varchar(255),
            CONSTRAINT user_sessions_pkey PRIMARY KEY (token_hash),
            CONSTRAINT fk_user_sessions_user_id
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        )
        """
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_user_sessions_user_id "
        "ON user_sessions (user_id)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_user_sessions_expires_at "
        "ON user_sessions (expires_at)"
    )


def downgrade() -> None:
    # 注意：回滚会删除 users 与 user_sessions 全部数据，仅限开发库使用
    op.execute("DROP TABLE IF EXISTS user_sessions")
    op.execute("DROP TABLE IF EXISTS users")
