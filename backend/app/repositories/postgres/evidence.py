"""evidences / case_events / case_reports 的 PostgreSQL 实现。"""

import secrets
from datetime import datetime, timezone

from sqlalchemy import func
from sqlmodel import Session, select

from app.db.models import (
    CaseEventTable,
    CaseReportTable,
    CaseTable,
    EvidenceTable,
    to_utc,
)
from app.repositories.evidence import CaseEvent, CaseReport, Evidence


def _to_evidence(row: EvidenceTable) -> Evidence:
    return Evidence(
        id=row.id,
        case_id=row.case_id,
        media_id=row.media_id,
        source=row.source,
        type=row.type,
        metric=row.metric,
        value_num=row.value_num,
        value_text=row.value_text,
        value_type=row.value_type,
        unit=row.unit,
        threshold=row.threshold,
        region=row.region,
        window_start=row.window_start,
        window_end=row.window_end,
        frame_ts_ms=row.frame_ts_ms,
        artifact_uri=row.artifact_uri,
        text=row.text,
        created_at=to_utc(row.created_at),
    )


def _to_event(row: CaseEventTable) -> CaseEvent:
    return CaseEvent(
        id=row.id,
        case_id=row.case_id,
        seq=row.seq,
        event_type=row.event_type,
        payload=row.payload or {},
        created_at=to_utc(row.created_at),
    )


def _to_report(row: CaseReportTable) -> CaseReport:
    return CaseReport(
        case_id=row.case_id,
        status=row.status,
        algorithms=row.algorithms_json or [],
        decision=row.decision_json or {},
        report=row.report_json or {},
        generated_at=to_utc(row.generated_at),
    )


class PostgresEvidenceRepository:
    """证据只追加不更新，保证可回放。"""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(
        self,
        *,
        case_id: str,
        media_id: str,
        source: str,
        type: str,
        metric: str,
        value_num: float | None,
        value_text: str | None,
        value_type: str,
        unit: str | None,
        threshold: float | None,
        region: str | None,
        window_start: float | None,
        window_end: float | None,
        frame_ts_ms: int | None,
        artifact_uri: str | None,
        text: str,
        evidence_id: str | None = None,
    ) -> Evidence:
        row = EvidenceTable(
            id=evidence_id or f"ev_{secrets.token_hex(8)}",
            case_id=case_id,
            media_id=media_id,
            source=source,
            type=type,
            metric=metric,
            value_num=value_num,
            value_text=value_text,
            value_type=value_type,
            unit=unit,
            threshold=threshold,
            region=region,
            window_start=window_start,
            window_end=window_end,
            frame_ts_ms=frame_ts_ms,
            artifact_uri=artifact_uri,
            text=text,
            created_at=datetime.now(timezone.utc),
        )
        self._session.add(row)
        self._session.flush()
        return _to_evidence(row)

    def list_for_case(self, case_id: str) -> list[Evidence]:
        statement = (
            select(EvidenceTable)
            .where(EvidenceTable.case_id == case_id)
            .order_by(EvidenceTable.created_at.asc(), EvidenceTable.id.asc())
        )
        return [_to_evidence(row) for row in self._session.exec(statement).all()]

    def get_for_user(self, evidence_id: str, user_id: str) -> Evidence | None:
        statement = (
            select(EvidenceTable)
            .join(CaseTable, CaseTable.id == EvidenceTable.case_id)
            .where(
                EvidenceTable.id == evidence_id,
                CaseTable.user_id == user_id,
            )
        )
        row = self._session.exec(statement).first()
        return _to_evidence(row) if row else None


class PostgresCaseEventRepository:
    """事件按 case 递增 seq 存储，重连时按 afterSeq 补发。"""

    def __init__(self, session: Session) -> None:
        self._session = session

    def append(self, case_id: str, *, event_type: str, payload: dict) -> CaseEvent:
        next_seq = self.latest_seq(case_id) + 1
        row = CaseEventTable(
            id=f"cev_{secrets.token_hex(8)}",
            case_id=case_id,
            seq=next_seq,
            event_type=event_type,
            payload=payload,
            created_at=datetime.now(timezone.utc),
        )
        self._session.add(row)
        self._session.flush()
        return _to_event(row)

    def list_after(
        self, case_id: str, *, after_seq: int, limit: int = 200
    ) -> list[CaseEvent]:
        statement = (
            select(CaseEventTable)
            .where(
                CaseEventTable.case_id == case_id,
                CaseEventTable.seq > after_seq,
            )
            .order_by(CaseEventTable.seq.asc())
            .limit(limit)
        )
        return [_to_event(row) for row in self._session.exec(statement).all()]

    def latest_seq(self, case_id: str) -> int:
        statement = select(func.max(CaseEventTable.seq)).where(
            CaseEventTable.case_id == case_id
        )
        value = self._session.exec(statement).one()
        return int(value or 0)

    def get_latest(self, case_id: str) -> CaseEvent | None:
        statement = (
            select(CaseEventTable)
            .where(CaseEventTable.case_id == case_id)
            .order_by(CaseEventTable.seq.desc())
            .limit(1)
        )
        row = self._session.exec(statement).first()
        return _to_event(row) if row else None


class PostgresCaseReportRepository:
    """报告快照按 case 覆盖写，保留最近一次的结论与阈值。"""

    def __init__(self, session: Session) -> None:
        self._session = session

    def upsert(
        self,
        case_id: str,
        *,
        status: str,
        algorithms: list,
        decision: dict,
        report: dict,
    ) -> CaseReport:
        row = self._session.get(CaseReportTable, case_id)
        if row is None:
            row = CaseReportTable(
                case_id=case_id,
                status=status,
                algorithms_json=algorithms,
                decision_json=decision,
                report_json=report,
                generated_at=datetime.now(timezone.utc),
            )
        else:
            row.status = status
            row.algorithms_json = algorithms
            row.decision_json = decision
            row.report_json = report
            row.generated_at = datetime.now(timezone.utc)
        self._session.add(row)
        self._session.flush()
        return _to_report(row)

    def get(self, case_id: str) -> CaseReport | None:
        row = self._session.get(CaseReportTable, case_id)
        return _to_report(row) if row else None
