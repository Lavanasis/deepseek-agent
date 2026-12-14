"""把 case、报告与证据渲染成追问用的系统提示词。"""

from app.agent.prompts import CASE_SYSTEM_PROMPT
from app.repositories.cases import Case
from app.repositories.evidence import CaseReport, Evidence

MAX_EVIDENCE_ITEMS = 30
MAX_EVIDENCE_TEXT_CHARS = 240

# 热力图统计只给 Agent 定性描述，原始数值统一放在【技术细节】段
HEATMAP_METRIC_LABELS = {
    "heat_mean": "整脸热力图整体响应",
    "heat_max": "整脸热力图峰值响应",
    "heat_area_ratio": "高响应区域占比",
}


def build_case_system_prompt(
    *,
    case: Case,
    report: CaseReport | None,
    evidences: list[Evidence],
    include_technical: bool = False,
) -> str:
    """生成受证据约束的系统提示词；证据不足时明确要求弃权。

    include_technical 仅在用户明确追问具体数值时为 True，
    默认不把原始统计值交给模型，避免它在普通回答里泄露。
    """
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
        report_data = report.report or {}
        lines.extend(
            [
                f"verdict: {decision.get('verdict')}",
                f"prob: {_format_number(decision.get('prob'))}",
                f"threshold: {_format_number(decision.get('threshold'))}",
                f"mode: {decision.get('mode')}",
                f"heat_focus_level: {report_data.get('heatFocusLevel')}",
            ]
        )
        consistency = report_data.get("consistency") or {}
        if "headsAgree" in consistency:
            lines.append(f"heads_agree: {consistency.get('headsAgree')}")
        stability = report_data.get("stability") or {}
        if "stable" in stability:
            lines.append(f"flip_stable: {stability.get('stable')}")
        insight = report_data.get("insight") or {}
        if insight.get("marginText"):
            lines.append(f"insight: {insight['marginText']}")
        confidence_note = report_data.get("confidenceNote")
        if confidence_note:
            lines.append(f"confidence_note: {confidence_note}")

    lines.extend(["", "【证据集】"])
    if not evidences:
        lines.append("- 当前没有可用证据，只能回答“当前证据无法判断”。")
    for evidence in evidences[:MAX_EVIDENCE_ITEMS]:
        lines.append(f"- {_format_evidence(evidence)}")
    if len(evidences) > MAX_EVIDENCE_ITEMS:
        lines.append(f"- 其余 {len(evidences) - MAX_EVIDENCE_ITEMS} 条证据未展开")

    technical_lines = _format_technical(report) if include_technical else []
    if technical_lines:
        lines.extend(
            [
                "",
                "【技术细节（默认禁止引用原始数值，仅当用户明确问具体数字时使用）】",
                *technical_lines,
            ]
        )

    return "\n".join(lines)


def _format_technical(report: CaseReport | None) -> list[str]:
    """把 report.technical 渲染成 Agent 可引用的技术细节行。"""
    if report is None:
        return []
    technical = (report.report or {}).get("technical")
    if not isinstance(technical, dict):
        return []

    lines: list[str] = []
    stats = technical.get("heatmapStats")
    if isinstance(stats, dict):
        lines.append(
            "- heatmap: "
            f"mean={_format_number(stats.get('heatMean'))} "
            f"max={_format_number(stats.get('heatMax'))} "
            f"area_ratio={_format_number(stats.get('heatAreaRatio'))} "
            "(整脸, CAM>=0.5)"
        )
    logits = technical.get("logits")
    if isinstance(logits, list) and logits:
        lines.append(
            "- logits: ["
            + ", ".join(_format_number(item) for item in logits)
            + "]"
        )
    heads = technical.get("heads")
    if isinstance(heads, dict):
        local = heads.get("local_probs")
        local_text = (
            "[" + ", ".join(_format_number(item) for item in local) + "]"
            if isinstance(local, list)
            else "[]"
        )
        lines.append(
            "- heads: "
            f"baseline={_format_number(heads.get('baseline_prob'))} "
            f"local={local_text} "
            f"agree={heads.get('heads_agree')} "
            f"spread={_format_number(heads.get('head_spread'))}"
        )
    stability = technical.get("stability")
    if isinstance(stability, dict):
        lines.append(
            "- flip: "
            f"prob={_format_number(stability.get('prob'))} "
            f"flip={_format_number(stability.get('probFlip'))} "
            f"delta={_format_number(stability.get('delta'))} "
            f"stable={stability.get('stable')}"
        )
    jpeg = technical.get("jpeg")
    if isinstance(jpeg, dict):
        lines.append(
            "- jpeg: "
            f"quant_tables={jpeg.get('quant_table_count')} "
            f"estimated_quality={jpeg.get('estimated_quality')}"
        )
    return lines


def _format_evidence(evidence: Evidence) -> str:
    if evidence.type == "heatmap_metric":
        label = HEATMAP_METRIC_LABELS.get(evidence.metric, evidence.metric)
        region = f" | region={evidence.region}" if evidence.region else ""
        return (
            f"{evidence.id} | heatmap_metric | {label} | "
            f"原始数值见技术细节，默认不要引用{region}"
        )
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
