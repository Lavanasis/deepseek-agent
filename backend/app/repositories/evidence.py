"""证据、事件与报告的仓储契约：证据不可变，事件按 seq 补发。"""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass
class Evidence:
    id: str
    case_id: str
    media_id: str
    source: str
    type: str
    metric: str
    value_num: float | None
    value_text: str | None
    value_type: str
    unit: str | None
    threshold: float | None
    region: str | None
    window_start: float | None
    window_end: float | None
    frame_ts_ms: int | None
    artifact_uri: str | None
    text: str
    created_at: datetime


@dataclass
class CaseEvent:
    id: str
    case_id: str
    seq: int
    event_type: str
    payload: dict
    created_at: datetime


@dataclass
class CaseReport:
    case_id: str
    status: str
    algorithms: list
    decision: dict
    report: dict
    generated_at: datetime


class EvidenceRepository(Protocol):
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
    ) -> Evidence: ...

    def list_for_case(self, case_id: str) -> list[Evidence]: ...

    def get_for_user(self, evidence_id: str, user_id: str) -> Evidence | None: ...


class CaseEventRepository(Protocol):
    def append(
        self, case_id: str, *, event_type: str, payload: dict
    ) -> CaseEvent: ...

    def list_after(
        self, case_id: str, *, after_seq: int, limit: int = 200
    ) -> list[CaseEvent]: ...

    def get_latest(self, case_id: str) -> CaseEvent | None: ...

    def latest_seq(self, case_id: str) -> int: ...


class CaseReportRepository(Protocol):
    def upsert(
        self,
        case_id: str,
        *,
        status: str,
        algorithms: list,
        decision: dict,
        report: dict,
    ) -> CaseReport: ...

    def get(self, case_id: str) -> CaseReport | None: ...
