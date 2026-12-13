"""add media_id and case_id to messages

Revision ID: 20261212_msgdet
Revises: 20261212_case
Create Date: 2026-12-12
"""

from collections.abc import Sequence

from alembic import op

revision: str = "20261212_msgdet"
down_revision: str | None = "20261212_case"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE messages ADD COLUMN IF NOT EXISTS media_id varchar(32)")
    op.execute("ALTER TABLE messages ADD COLUMN IF NOT EXISTS case_id varchar(32)")
    op.execute(
        "ALTER TABLE messages "
        "ADD CONSTRAINT fk_messages_media_id "
        "FOREIGN KEY (media_id) REFERENCES media_assets (id) ON DELETE SET NULL"
    )
    op.execute(
        "ALTER TABLE messages "
        "ADD CONSTRAINT fk_messages_case_id "
        "FOREIGN KEY (case_id) REFERENCES cases (id) ON DELETE SET NULL"
    )
    op.execute("CREATE INDEX IF NOT EXISTS idx_messages_case ON messages (case_id)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS idx_messages_case")
    op.execute("ALTER TABLE messages DROP CONSTRAINT IF EXISTS fk_messages_case_id")
    op.execute("ALTER TABLE messages DROP CONSTRAINT IF EXISTS fk_messages_media_id")
    op.execute("ALTER TABLE messages DROP COLUMN IF EXISTS case_id")
    op.execute("ALTER TABLE messages DROP COLUMN IF EXISTS media_id")
