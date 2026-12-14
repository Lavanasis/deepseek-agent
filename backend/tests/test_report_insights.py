"""报告新增字段：人话解读、依据顺序、热力图档位、指纹与技术字段。"""

from datetime import datetime, timezone

from app.algo.base import AlgoOutput
from app.algo.decision.base import Decision
from app.repositories.media import MediaAsset
from app.schemas.case import ReportOut
from app.services.report_service import ReportService


def _media(probe: dict | None = None) -> MediaAsset:
    return MediaAsset(
        id="m_test",
        user_id="u_test",
        sha256="a" * 64,
        kind="image",
        source="upload",
        storage_uri="aa/aa.jpg",
        mime="image/jpeg",
        size_bytes=1000,
        width=1000,
        height=1000,
        duration_ms=None,
        fps=None,
        probe=probe or {},
        status="ready",
        error_code=None,
        error_message=None,
        created_at=datetime.now(timezone.utc),
        expires_at=None,
    )


def _output(**overrides) -> AlgoOutput:
    base = dict(
        algorithm_id="algo_a",
        name="算法 1",
        version="v1.0.0",
        prob=0.92,
        logits=[-1.15, 1.6],
        heatmap_stats={
            "heat_mean": 0.25,
            "heat_max": 1.0,
            "heat_area_ratio": 0.19,
        },
        face_crop={"box": [100, 100, 500, 500], "scale": 1.5},
        heads={
            "baseline_prob": 0.9,
            "local_probs": [0.8, 0.9, 0.95, 0.85],
            "head_count": 6,
            "agree_count": 6,
            "heads_agree": True,
            "head_spread": 0.15,
        },
        flip_prob=0.91,
        latency_ms=1000.0,
    )
    base.update(overrides)
    return AlgoOutput(**base)


def _build(output: AlgoOutput, media: MediaAsset):
    decision = Decision(
        mode="single",
        prob=output.prob,
        threshold=0.8,
        verdict="fake",
        agreement=None,
        algorithm_ids=[output.algorithm_id],
    )
    report, _, _ = ReportService().build(
        case_id="c_test",
        media=media,
        outputs=[output],
        decision=decision,
        fake_threshold=0.8,
        real_threshold=0.3,
    )
    return report


def test_insight_is_user_facing() -> None:
    report = _build(_output(), _media({"software": "Photoshop 25.0"}))

    assert report["decision"]["realThreshold"] == 0.3
    assert report["insight"]["marginDirection"] == "above"
    # 百分比展示，保留两位小数；不再输出“百分点余量”
    assert "92.00%" in report["insight"]["marginText"]
    assert "80%" in report["insight"]["marginText"]
    assert "个百分点" not in report["insight"]["marginText"]
    # 人话解读里不出现四位小数的原始概率
    assert "0.9216" not in report["insight"]["marginText"]


def test_heat_focus_level_and_suggested_questions() -> None:
    report = _build(_output(), _media())
    assert report["heatFocusLevel"] == "focused"
    assert "这个概率算高吗？" in report["suggestedQuestions"]


def test_fingerprint_and_technical_fields() -> None:
    report = _build(_output(), _media())
    fingerprint = report["fingerprint"]
    assert fingerprint["sha256"] == "a" * 64
    # (500-100) * (500-100) / (1000 * 1000)
    assert fingerprint["faceAreaRatio"] == 0.16
    assert fingerprint["algorithms"][0]["version"] == "v1.0.0"

    technical = report["technical"]
    assert technical["heatmapStats"]["heatAreaRatio"] == 0.19
    assert technical["heads"]["heads_agree"] is True
    assert technical["stability"]["stable"] is True

    assert report["consistency"] == {"headsAgree": True}
    assert report["stability"] == {"stable": True}


def test_report_out_backward_compatible() -> None:
    """历史报告没有新增字段时，ReportOut 必须按默认值通过校验。"""
    old = {
        "caseId": "c_old",
        "mediaId": "m_old",
        "status": "ready",
        "algorithms": [],
        "decision": {
            "mode": "single",
            "prob": 0.9,
            "threshold": 0.8,
            "verdict": "fake",
            "agreement": None,
            "algorithmIds": ["algo_a"],
        },
        "timeline": [],
        "confidenceNote": "旧报告",
        "limitations": [],
        "generatedAt": "2026-12-14T00:00:00Z",
    }
    parsed = ReportOut.model_validate(old)
    assert parsed.decision.real_threshold == 0.3
    assert parsed.fingerprint is None
