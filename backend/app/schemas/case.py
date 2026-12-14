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
    # 真实判定线：旧报告没有该字段时回退 0.30
    real_threshold: float = 0.30
    verdict: str
    agreement: float | None = None
    algorithm_ids: list[str]


class InsightOut(CamelModel):
    """结论解读：只放用户能看懂的话，不放原始统计值。"""

    summary: str
    margin_text: str
    margin_direction: str


class FingerprintAlgorithmOut(CamelModel):
    id: str
    name: str
    version: str
    latency_ms: float


class FingerprintOut(CamelModel):
    """可复现信息：文件指纹与算法版本，供页脚展示。"""

    case_id: str
    sha256: str
    file_size_bytes: int
    width: int | None = None
    height: int | None = None
    face_area_ratio: float | None = None
    software: str | None = None
    make: str | None = None
    model: str | None = None
    file_format: str | None = None
    algorithms: list[FingerprintAlgorithmOut] = Field(default_factory=list)
    generated_at: datetime


class TechnicalOut(CamelModel):
    """技术细节：只给 Agent 追问使用，前端禁止渲染。"""

    heatmap_stats: dict | None = None
    logits: list[float] | None = None
    heads: dict | None = None
    stability: dict | None = None
    jpeg: dict | None = None


class TimelineSegmentOut(CamelModel):
    start: float
    end: float
    score: float
    verdict: str


class ReportOut(CamelModel):
    case_id: str
    status: str
    algorithms: list[AlgorithmResultOut]
    decision: DecisionOut
    timeline: list[TimelineSegmentOut] = Field(default_factory=list)
    confidence_note: str
    limitations: list[str]
    generated_at: datetime
    # 新增字段全部可选：历史报告缺字段时按默认值降级
    insight: InsightOut | None = None
    heat_focus_level: str | None = None
    consistency: dict | None = None
    stability: dict | None = None
    suggested_questions: list[str] = Field(default_factory=list)
    fingerprint: FingerprintOut | None = None
    technical: TechnicalOut | None = None


class CaseDetailOut(CamelModel):
    case: CaseOut
    report: ReportOut | None = None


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


def done_event(
    case_id: str, *, status: str, verdict: str | None = None
) -> dict:
    payload: dict = {"caseId": case_id, "status": status}
    if verdict:
        payload["verdict"] = verdict
    return payload


def error_event(code: str, message: str) -> dict:
    return {"error": {"code": code, "message": message}}
