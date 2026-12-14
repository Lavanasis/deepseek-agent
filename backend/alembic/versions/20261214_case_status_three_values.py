"""cases.status 收敛为 analyzing / ready / failed 三态

置任务创建即进入 analyzing，取消 registered 中间态。

Revision ID: 20261214_case_status
Revises: 20261212_msgdet
Create Date: 2026-12-14
"""

from collections.abc import Sequence

from alembic import op

revision: str = "20261214_case_status"
down_revision: str | None = "20261212_msgdet"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE cases DROP CONSTRAINT IF EXISTS ck_cases_status")
    # 历史数据：已登记但未开始的任务并入 analyzing
    op.execute("UPDATE cases SET status = 'analyzing' WHERE status = 'registered'")
    op.execute("ALTER TABLE cases ALTER COLUMN status SET DEFAULT 'analyzing'")
    op.execute(
        "ALTER TABLE cases ADD CONSTRAINT ck_cases_status "
        "CHECK (status IN ('analyzing', 'ready', 'failed'))"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE cases DROP CONSTRAINT IF EXISTS ck_cases_status")
    op.execute("ALTER TABLE cases ALTER COLUMN status SET DEFAULT 'registered'")
    op.execute(
        "ALTER TABLE cases ADD CONSTRAINT ck_cases_status "
        "CHECK (status IN ('registered', 'analyzing', 'ready', 'failed'))"
    )
