"""把 case、报告与证据渲染成追问用的系统提示词。"""

from app.agent.prompts import CASE_SYSTEM_PROMPT
from app.repositories.cases import Case
from app.repositories.evidence import CaseReport, Evidence

MAX_EVIDENCE_ITEMS = 30
MAX_EVIDENCE_TEXT_CHARS = 240


def build_case_system_prompt(
    *,
    case: Case,
    report: CaseReport | None,
    evidences: list[Evidence],
) -> str:
    """生成受证据约束的系统提示词；证据不足时明确要求弃权。"""
    lines: list[str] = [
        CASE_SYSTEM_PROMPT,
        "",
        "【当前 case】",
        f"case_id: {case.id}",
        f"media_id: {case.media_id}",
        f"status: {case.status}",
    ]
    if case.focus_window:
        lines.append(f"focus_window: {case.focus_window}")

    if report is not None:
        decision = report.decision or {}
        lines.extend(
            [
                f"verdict: {decision.get('verdict')}",
                f"prob: {_format_number(decision.get('prob'))}",
                f"threshold: {_format_number(decision.get('threshold'))}",
                f"mode: {decision.get('mode')}",
            ]
        )
        confidence_note = (report.report or {}).get("confidenceNote")
        if confidence_note:
            lines.append(f"confidence_note: {confidence_note}")

    lines.extend(["", "【证据集】"])
    if not evidences:
        lines.append("- 当前没有可用证据，只能回答“当前证据无法判断”。")
    for evidence in evidences[:MAX_EVIDENCE_ITEMS]:
        lines.append(f"- {_format_evidence(evidence)}")
    if len(evidences) > MAX_EVIDENCE_ITEMS:
        lines.append(f"- 其余 {len(evidences) - MAX_EVIDENCE_ITEMS} 条证据未展开")

    return "\n".join(lines)


def _format_evidence(evidence: Evidence) -> str:
    parts = [
        evidence.id,
        evidence.type,
        f"{evidence.metric}={_format_value(evidence)}",
    ]
    if evidence.threshold is not None:
        parts.append(f"threshold={_format_number(evidence.threshold)}")
    if evidence.region:
        parts.append(f"region={evidence.region}")
    if evidence.window_start is not None and evidence.window_end is not None:
        parts.append(f"window={evidence.window_start}-{evidence.window_end}s")
    text = " ".join(evidence.text.split())[:MAX_EVIDENCE_TEXT_CHARS]
    parts.append(text)
    return " | ".join(parts)


def _format_value(evidence: Evidence) -> str:
    if evidence.value_type == "number":
        return _format_number(evidence.value_num)
    if evidence.value_type == "boolean":
        return "true" if evidence.value_text == "true" else "false"
    return evidence.value_text or "null"


def _format_number(value: object) -> str:
    if isinstance(value, int | float):
        return f"{float(value):.4f}"
    return str(value)
