"""cases 表的 PostgreSQL 实现：conversation 唯一约束 + 状态机更新。"""

import secrets
from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.db.models import CaseTable, to_utc
from app.repositories.cases import Case, CaseAlreadyExists


def _to_case(row: CaseTable) -> Case:
    return Case(
        id=row.id,
        conversation_id=row.conversation_id,
        user_id=row.user_id,
        media_id=row.media_id,
        status=row.status,
        focus_window=row.focus_window,
        mentioned_evidence=row.mentioned_evidence or [],
        preprocess=row.preprocess or {},
        error_code=row.error_code,
        error_message=row.error_message,
        created_at=to_utc(row.created_at),
        updated_at=to_utc(row.updated_at),
        ready_at=to_utc(row.ready_at) if row.ready_at else None,
    )


class PostgresCaseRepository:
    """Case 仓储实现：唯一索引负责兜底一对一约束。"""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_for_user(self, case_id: str, user_id: str) -> Case | None:
        statement = select(CaseTable).where(
            CaseTable.id == case_id,
            CaseTable.user_id == user_id,
        )
        row = self._session.exec(statement).first()
        return _to_case(row) if row else None

    def get(self, case_id: str) -> Case | None:
        """内部任务使用：不按用户过滤，仅 worker 与分析服务调用。"""
        row = self._session.get(CaseTable, case_id)
        return _to_case(row) if row else None

    def get_by_conversation(
        self, conversation_id: str, user_id: str
    ) -> Case | None:
        statement = select(CaseTable).where(
            CaseTable.conversation_id == conversation_id,
            CaseTable.user_id == user_id,
        )
        row = self._session.exec(statement).first()
        return _to_case(row) if row else None

    def create(
        self,
        *,
        conversation_id: str,
        user_id: str,
        media_id: str,
        case_id: str | None = None,
    ) -> Case:
        now = datetime.now(timezone.utc)
        row = CaseTable(
            id=case_id or f"c_{secrets.token_hex(8)}",
            conversation_id=conversation_id,
            user_id=user_id,
            media_id=media_id,
            status="registered",
            created_at=now,
            updated_at=now,
        )
        self._session.add(row)
        try:
            self._session.flush()
        except IntegrityError as exc:
            # 唯一索引兜底：同一 conversation 并发创建只能成功一次
            self._session.rollback()
            raise CaseAlreadyExists() from exc
        return _to_case(row)

    def mark_status(
        self,
        case_id: str,
        *,
        status: str,
        error_code: str | None = None,
        error_message: str | None = None,
        at: datetime | None = None,
    ) -> Case | None:
        row = self._session.get(CaseTable, case_id)
        if row is None:
            return None
        now = at or datetime.now(timezone.utc)
        row.status = status
        row.updated_at = now
        row.error_code = error_code
        row.error_message = error_message
        if status == "ready":
            row.ready_at = now
        self._session.add(row)
        self._session.flush()
        return _to_case(row)

    def update_preprocess(
        self, case_id: str, *, preprocess: dict, at: datetime | None = None
    ) -> None:
        row = self._session.get(CaseTable, case_id)
        if row is None:
            return
        row.preprocess = preprocess
        row.updated_at = at or datetime.now(timezone.utc)
        self._session.add(row)
        self._session.flush()

    def update_focus(
        self,
        case_id: str,
        *,
        focus_window: list | None,
        mentioned_evidence: list,
        at: datetime | None = None,
    ) -> None:
        row = self._session.get(CaseTable, case_id)
        if row is None:
            return
        row.focus_window = focus_window
        row.mentioned_evidence = mentioned_evidence
        row.updated_at = at or datetime.now(timezone.utc)
        self._session.add(row)
        self._session.flush()
