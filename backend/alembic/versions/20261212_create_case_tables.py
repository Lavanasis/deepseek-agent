"""create media, cases, evidences, case_events and case_reports

Revision ID: 20261212_case
Revises: 20261210_chat
Create Date: 2026-12-12
"""

from collections.abc import Sequence

from alembic import op

revision: str = "20261212_case"
down_revision: str | None = "20261210_chat"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS media_assets (
            id            varchar(32)  NOT NULL,
            user_id       varchar(32)  NOT NULL,
            sha256        char(64)     NOT NULL,
            kind          varchar(8)   NOT NULL,
            source        varchar(8)   NOT NULL DEFAULT 'upload',
            storage_uri   varchar(255) NOT NULL,
            mime          varchar(64)  NOT NULL,
            size_bytes    bigint       NOT NULL,
            width         integer,
            height        integer,
            duration_ms   integer,
            fps           double precision,
            probe         jsonb        NOT NULL DEFAULT '{}'::jsonb,
            status        varchar(16)  NOT NULL DEFAULT 'ready',
            error_code    varchar(64),
            error_message varchar(255),
            created_at    timestamptz  NOT NULL DEFAULT now(),
            expires_at    timestamptz,
            CONSTRAINT media_assets_pkey PRIMARY KEY (id),
            CONSTRAINT fk_media_assets_user_id
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
            CONSTRAINT ck_media_assets_kind
                CHECK (kind IN ('image', 'video')),
            CONSTRAINT ck_media_assets_source
                CHECK (source IN ('upload', 'url')),
            CONSTRAINT ck_media_assets_status
                CHECK (status IN ('ready', 'failed')),
            CONSTRAINT ck_media_assets_size
                CHECK (size_bytes >= 0)
        )
        """
    )
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_media_assets_user_sha "
        "ON media_assets (user_id, sha256)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_media_assets_user_created "
        "ON media_assets (user_id, created_at DESC)"
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS cases (
            id                 varchar(32)  NOT NULL,
            conversation_id    varchar(32)  NOT NULL,
            user_id            varchar(32)  NOT NULL,
            media_id           varchar(32)  NOT NULL,
            status             varchar(16)  NOT NULL DEFAULT 'registered',
            focus_window       jsonb,
            mentioned_evidence jsonb        NOT NULL DEFAULT '[]'::jsonb,
            preprocess         jsonb        NOT NULL DEFAULT '{}'::jsonb,
            error_code         varchar(64),
            error_message      varchar(255),
            created_at         timestamptz  NOT NULL DEFAULT now(),
            updated_at         timestamptz  NOT NULL DEFAULT now(),
            ready_at           timestamptz,
            CONSTRAINT cases_pkey PRIMARY KEY (id),
            CONSTRAINT fk_cases_conversation_id
                FOREIGN KEY (conversation_id) REFERENCES conversations (id)
                ON DELETE CASCADE,
            CONSTRAINT fk_cases_user_id
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
            CONSTRAINT fk_cases_media_id
                FOREIGN KEY (media_id) REFERENCES media_assets (id)
                ON DELETE RESTRICT,
            CONSTRAINT ck_cases_status
                CHECK (status IN ('registered', 'analyzing', 'ready', 'failed'))
        )
        """
    )
    # 一个 conversation 最多一个 case
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_cases_conversation "
        "ON cases (conversation_id)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_cases_user_created "
        "ON cases (user_id, created_at DESC)"
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS evidences (
            id           varchar(32)  NOT NULL,
            case_id      varchar(32)  NOT NULL,
            media_id     varchar(32)  NOT NULL,
            source       varchar(64)  NOT NULL,
            type         varchar(32)  NOT NULL,
            metric       varchar(64)  NOT NULL,
            value_num    double precision,
            value_text   text,
            value_type   varchar(16)  NOT NULL,
            unit         varchar(16),
            threshold    double precision,
            region       varchar(32),
            window_start double precision,
            window_end   double precision,
            frame_ts_ms  integer,
            artifact_uri varchar(255),
            text         text         NOT NULL,
            created_at   timestamptz  NOT NULL DEFAULT now(),
            CONSTRAINT evidences_pkey PRIMARY KEY (id),
            CONSTRAINT fk_evidences_case_id
                FOREIGN KEY (case_id) REFERENCES cases (id) ON DELETE CASCADE,
            CONSTRAINT fk_evidences_media_id
                FOREIGN KEY (media_id) REFERENCES media_assets (id)
                ON DELETE RESTRICT,
            CONSTRAINT ck_evidences_value_type
                CHECK (value_type IN ('number', 'string', 'boolean')),
            CONSTRAINT ck_evidences_unit
                CHECK (unit IS NULL OR unit IN (
                    'probability', 'ratio', 'px', 'ms', 'count'
                )),
            CONSTRAINT ck_evidences_region
                CHECK (region IS NULL OR region IN ('whole_face'))
        )
        """
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_evidences_case_created "
        "ON evidences (case_id, created_at)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_evidences_case_type "
        "ON evidences (case_id, type)"
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS case_events (
            id         varchar(32) NOT NULL,
            case_id    varchar(32) NOT NULL,
            seq        integer     NOT NULL,
            event_type varchar(16) NOT NULL,
            payload    jsonb       NOT NULL DEFAULT '{}'::jsonb,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT case_events_pkey PRIMARY KEY (id),
            CONSTRAINT fk_case_events_case_id
                FOREIGN KEY (case_id) REFERENCES cases (id) ON DELETE CASCADE,
            CONSTRAINT ck_case_events_type
                CHECK (event_type IN ('message', 'done', 'error')),
            CONSTRAINT ck_case_events_seq
                CHECK (seq >= 1)
        )
        """
    )
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_case_events_case_seq "
        "ON case_events (case_id, seq)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_case_events_case_created "
        "ON case_events (case_id, created_at)"
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS case_reports (
            case_id         varchar(32) NOT NULL,
            status          varchar(16) NOT NULL,
            algorithms_json jsonb       NOT NULL DEFAULT '[]'::jsonb,
            decision_json   jsonb       NOT NULL DEFAULT '{}'::jsonb,
            report_json     jsonb       NOT NULL DEFAULT '{}'::jsonb,
            generated_at    timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT case_reports_pkey PRIMARY KEY (case_id),
            CONSTRAINT fk_case_reports_case_id
                FOREIGN KEY (case_id) REFERENCES cases (id) ON DELETE CASCADE,
            CONSTRAINT ck_case_reports_status
                CHECK (status IN ('ready', 'failed'))
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS case_reports")
    op.execute("DROP TABLE IF EXISTS case_events")
    op.execute("DROP TABLE IF EXISTS evidences")
    op.execute("DROP TABLE IF EXISTS cases")
    op.execute("DROP TABLE IF EXISTS media_assets")
