"""证据详情的响应模型与数据转换。"""

from datetime import datetime
from typing import Any

from app.repositories.evidence import Evidence
from app.schemas.auth import CamelModel


class EvidenceOut(CamelModel):
    id: str
    case_id: str
    media_id: str
    source: str
    type: str
    metric: str
    value: Any
    value_type: str
    unit: str | None = None
    threshold: float | None = None
    region: str | None = None
    window: list[float] | None = None
    frame_ts_ms: int | None = None
    text: str
    created_at: datetime


def _evidence_value(evidence: Evidence) -> Any:
    if evidence.value_type == "number":
        return evidence.value_num
    if evidence.value_type == "boolean":
        return evidence.value_text == "true"
    return evidence.value_text


def evidence_to_out(evidence: Evidence) -> EvidenceOut:
    window = None
    if evidence.window_start is not None and evidence.window_end is not None:
        window = [evidence.window_start, evidence.window_end]
    return EvidenceOut(
        id=evidence.id,
        case_id=evidence.case_id,
        media_id=evidence.media_id,
        source=evidence.source,
        type=evidence.type,
        metric=evidence.metric,
        value=_evidence_value(evidence),
        value_type=evidence.value_type,
        unit=evidence.unit,
        threshold=evidence.threshold,
        region=evidence.region,
        window=window,
        frame_ts_ms=evidence.frame_ts_ms,
        text=evidence.text,
        created_at=evidence.created_at,
    )
