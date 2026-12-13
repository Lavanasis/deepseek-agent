"""报告组装：结构化 JSON + 固定模板文案，不接 LLM。"""

from datetime import datetime, timezone

from app.algo.base import AlgoOutput
from app.algo.decision.base import Decision
from app.repositories.media import MediaAsset

CONFIDENCE_NOTE = "单一模型判断，输入假设为已裁剪人脸；概率来自算法 1 的输出"

LIMITATIONS = [
    "仅算法 1 参与判断，未做多模型交叉验证",
    "检测结果不构成身份认定或法律结论",
    "报告仅供技术分析，不作为司法证据",
]

VERDICT_LABELS = {
    "fake": "高度疑似伪造",
    "real": "未发现明显伪造迹象",
    "inconclusive": "证据不足，建议人工复核",
}


def build_chat_summary(report: dict) -> str:
    """把报告压缩成一条适合出现在对话里的结论。"""
    decision = report.get("decision") or {}
    try:
        prob = float(decision.get("prob") or 0.0)
    except (TypeError, ValueError):
        prob = 0.0
    verdict = str(decision.get("verdict") or "inconclusive")
    label = VERDICT_LABELS.get(verdict, "证据不足，建议人工复核")
    return (
        f"检测完成：伪造概率 {prob:.4f}，判定为「{label}」。"
        "点击「查看报告」查看证据链与局限性。"
    )


class ReportService:
    """报告结构与措辞都在代码里，模型版本、阈值全部可追溯。"""

    def build(
        self,
        *,
        case_id: str,
        media: MediaAsset,
        outputs: list[AlgoOutput],
        decision: Decision,
        evidence_ids: list[str],
        fake_threshold: float,
    ) -> tuple[dict, list[dict], dict]:
        algorithms = [
            {
                "id": output.algorithm_id,
                "name": output.name,
                "version": output.version,
                "fakeProbability": round(output.prob, 6),
                "threshold": fake_threshold,
                "latencyMs": round(output.latency_ms, 2),
            }
            for output in outputs
        ]
        decision_payload = {
            "mode": decision.mode,
            "prob": round(decision.prob, 6),
            "threshold": decision.threshold,
            "verdict": decision.verdict,
            "agreement": decision.agreement,
            "algorithmIds": decision.algorithm_ids,
        }
        report = {
            "caseId": case_id,
            "mediaId": media.id,
            "status": "ready",
            "algorithms": algorithms,
            "decision": decision_payload,
            "timeline": [],
            "evidenceIds": evidence_ids,
            "confidenceNote": CONFIDENCE_NOTE,
            "limitations": LIMITATIONS,
            "generatedAt": datetime.now(timezone.utc).isoformat(),
        }
        return report, algorithms, decision_payload
