"""报告组装：结构化 JSON + 固定模板文案，不接 LLM。

展示分层：
- 用户可见：insight / fingerprint / suggestedQuestions 等“人话”字段；
- 仅 Agent：technical 子对象，前端禁止渲染，追问时由系统提示词引用。
"""

from datetime import datetime, timezone

from app.algo.base import AlgoOutput
from app.algo.decision.base import Decision
from app.repositories.media import MediaAsset

CONFIDENCE_NOTE = (
    "单一模型判断；人脸由算法 1 自动检测并裁剪后送入模型，"
    "概率与热力图均来自算法 1 的真实推理输出"
)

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

# 翻转前后概率差在阈值内视为结论稳定
STABILITY_DELTA_THRESHOLD = 0.05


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
        fake_threshold: float,
        real_threshold: float,
    ) -> tuple[dict, list[dict], dict]:
        primary = outputs[0]
        generated_at = datetime.now(timezone.utc)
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
            "threshold": fake_threshold,
            "realThreshold": real_threshold,
            "verdict": decision.verdict,
            "agreement": decision.agreement,
            "algorithmIds": decision.algorithm_ids,
        }

        heat_stats = primary.heatmap_stats or None
        heat_level = _heat_focus_level(
            heat_stats.get("heat_area_ratio") if heat_stats else None
        )
        report = {
            "caseId": case_id,
            "status": "ready",
            "algorithms": algorithms,
            "decision": decision_payload,
            "timeline": [],
            "confidenceNote": CONFIDENCE_NOTE,
            "limitations": LIMITATIONS,
            "generatedAt": generated_at.isoformat(),
            "insight": _build_insight(
                prob=decision.prob,
                verdict=decision.verdict,
                fake_threshold=fake_threshold,
                real_threshold=real_threshold,
            ),
            "heatFocusLevel": heat_level,
            "suggestedQuestions": _suggested_questions(
                verdict=decision.verdict,
                has_heatmap=heat_stats is not None,
                has_software=bool((media.probe or {}).get("software")),
            ),
            "fingerprint": {
                "caseId": case_id,
                "sha256": media.sha256,
                "fileSizeBytes": media.size_bytes,
                "width": media.width,
                "height": media.height,
                "faceAreaRatio": _face_area_ratio(primary, media),
                "software": (media.probe or {}).get("software"),
                "make": (media.probe or {}).get("make"),
                "model": (media.probe or {}).get("model"),
                "fileFormat": (media.probe or {}).get("format"),
                "algorithms": [
                    {
                        "id": item["id"],
                        "name": item["name"],
                        "version": item["version"],
                        "latencyMs": item["latencyMs"],
                    }
                    for item in algorithms
                ],
                "generatedAt": generated_at.isoformat(),
            },
            "consistency": _consistency(primary),
            "stability": _stability(primary),
            "technical": _technical(primary, media),
        }
        return report, algorithms, decision_payload


def _heat_focus_level(area_ratio: float | None) -> str | None:
    """把热力图高响应面积占比转成用户能理解的档位。"""
    if area_ratio is None:
        return None
    if area_ratio < 0.10:
        return "scattered"
    if area_ratio <= 0.35:
        return "focused"
    return "widespread"


def _margin(
    prob: float, verdict: str, fake_threshold: float, real_threshold: float
) -> tuple[float, str]:
    """返回余量绝对值与方向：above / below / inside。"""
    if verdict == "fake":
        return max(0.0, prob - fake_threshold), "above"
    if verdict == "real":
        return max(0.0, real_threshold - prob), "below"
    return min(abs(prob - fake_threshold), abs(prob - real_threshold)), "inside"


def _build_insight(
    *,
    prob: float,
    verdict: str,
    fake_threshold: float,
    real_threshold: float,
) -> dict:
    margin, direction = _margin(
        prob, verdict, fake_threshold, real_threshold
    )
    # 用百分比展示，保留两位小数，避免与首屏四舍五入后的百分比重复
    prob_pct = f"{prob * 100:.2f}%"
    fake_pct = f"{fake_threshold * 100:.0f}%"
    real_pct = f"{real_threshold * 100:.0f}%"
    if verdict == "fake":
        if margin >= 0.10:
            degree = "明显高于"
        elif margin >= 0.02:
            degree = "高于"
        else:
            degree = "刚刚超过"
        margin_text = f"伪造概率 {prob_pct}，{degree}判定线 {fake_pct}。"
        summary = "这张图被判为「高度疑似伪造」"
    elif verdict == "real":
        margin_text = f"伪造概率 {prob_pct}，低于真实判定线 {real_pct}。"
        summary = "这张图未发现明显伪造迹象"
    else:
        margin_text = (
            f"伪造概率 {prob_pct}，落在 {real_pct} – {fake_pct} 的灰区。"
        )
        summary = "当前证据不足，建议人工复核"
    return {
        "summary": summary,
        "marginText": margin_text,
        "marginDirection": direction,
    }


def _suggested_questions(
    *,
    verdict: str,
    has_heatmap: bool,
    has_software: bool,
) -> list[str]:
    questions = ["为什么是这个结论？"]
    if verdict == "fake":
        questions.append("这个概率算高吗？")
    elif verdict == "real":
        questions.append("没发现伪造就一定安全吗？")
    else:
        questions.append("灰区是什么意思？")
    if has_heatmap:
        questions.append("红色区域代表什么？")
    if has_software:
        questions.append("图片被编辑过会影响结论吗？")
    questions.append("这个结果能当证据吗？")
    return questions[:4]


def _face_area_ratio(primary: AlgoOutput, media: MediaAsset) -> float | None:
    box = (primary.face_crop or {}).get("box")
    if (
        not box
        or len(box) != 4
        or not media.width
        or not media.height
    ):
        return None
    width = max(0, int(box[2]) - int(box[0]))
    height = max(0, int(box[3]) - int(box[1]))
    total = media.width * media.height
    if total <= 0:
        return None
    return round((width * height) / total, 4)


def _consistency(primary: AlgoOutput) -> dict | None:
    heads = primary.heads or {}
    if "heads_agree" not in heads:
        return None
    return {"headsAgree": bool(heads["heads_agree"])}


def _stability(primary: AlgoOutput) -> dict | None:
    if primary.flip_prob is None:
        return None
    delta = abs(primary.prob - primary.flip_prob)
    return {"stable": delta <= STABILITY_DELTA_THRESHOLD}


def _technical(primary: AlgoOutput, media: MediaAsset) -> dict | None:
    """只给 Agent 追问使用的技术字段，前端不得渲染。"""
    technical: dict = {}
    if primary.heatmap_stats:
        stats = primary.heatmap_stats
        technical["heatmapStats"] = {
            "heatMean": round(float(stats.get("heat_mean", 0.0)), 6),
            "heatMax": round(float(stats.get("heat_max", 0.0)), 6),
            "heatAreaRatio": round(
                float(stats.get("heat_area_ratio", 0.0)), 6
            ),
            "areaThreshold": 0.5,
        }
    if primary.logits:
        technical["logits"] = [round(float(item), 6) for item in primary.logits]
    if primary.heads:
        technical["heads"] = primary.heads
    if primary.flip_prob is not None:
        delta = abs(primary.prob - primary.flip_prob)
        technical["stability"] = {
            "method": "horizontal_flip",
            "prob": round(primary.prob, 6),
            "probFlip": round(primary.flip_prob, 6),
            "delta": round(delta, 6),
            "stable": delta <= STABILITY_DELTA_THRESHOLD,
            "deltaThreshold": STABILITY_DELTA_THRESHOLD,
        }
    jpeg = (media.probe or {}).get("jpeg")
    if jpeg:
        technical["jpeg"] = jpeg
    return technical or None
