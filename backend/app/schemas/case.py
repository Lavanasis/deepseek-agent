"""Case、报告、判定与 SSE 事件 payload 的响应模型。"""

from datetime import datetime

from pydantic import Field

from app.repositories.cases import Case
from app.schemas.auth import CamelModel


class CreateCaseRequest(CamelModel):
    media_id: str = Field(min_length=1, max_length=32)


class CaseOut(CamelModel):
    id: str
    conversation_id: str
    media_id: str
    status: str
    focus_window: list | None = None
    mentioned_evidence: list
    preprocess: dict
    error_code: str | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime
    ready_at: datetime | None = None


class AlgorithmResultOut(CamelModel):
    id: str
    name: str
    version: str
    fake_probability: float
    threshold: float
    latency_ms: float


class DecisionOut(CamelModel):
    mode: str
    prob: float
    threshold: float
    verdict: str
    agreement: float | None = None
    algorithm_ids: list[str]


class TimelineSegmentOut(CamelModel):
    start: float
    end: float
    score: float
    verdict: str


class ReportOut(CamelModel):
    case_id: str
    media_id: str
    status: str
    algorithms: list[AlgorithmResultOut]
    decision: DecisionOut
    timeline: list[TimelineSegmentOut] = Field(default_factory=list)
    evidence_ids: list[str]
    confidence_note: str
    limitations: list[str]
    generated_at: datetime


class CaseDetailOut(CamelModel):
    case: CaseOut
    report: ReportOut | None = None
    evidence_ids: list[str] = Field(default_factory=list)


def case_to_out(case: Case) -> CaseOut:
    return CaseOut(
        id=case.id,
        conversation_id=case.conversation_id,
        media_id=case.media_id,
        status=case.status,
        focus_window=case.focus_window,
        mentioned_evidence=case.mentioned_evidence,
        preprocess=case.preprocess,
        error_code=case.error_code,
        error_message=case.error_message,
        created_at=case.created_at,
        updated_at=case.updated_at,
        ready_at=case.ready_at,
    )


def progress_event(
    stage: str, *, percent: int | None = None, message: str | None = None
) -> dict:
    payload: dict = {"type": "progress", "stage": stage}
    if percent is not None:
        payload["percent"] = percent
    if message:
        payload["message"] = message
    return payload


def evidence_added_event(evidence_id: str, evidence_type: str) -> dict:
    return {
        "type": "evidence_added",
        "evidenceId": evidence_id,
        "evidenceType": evidence_type,
    }


def done_event(
    case_id: str, *, status: str, verdict: str | None = None
) -> dict:
    payload: dict = {"caseId": case_id, "status": status}
    if verdict:
        payload["verdict"] = verdict
    return payload


def error_event(code: str, message: str) -> dict:
    return {"error": {"code": code, "message": message}}
