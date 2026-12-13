"""证据构建：只生成算法 1 能支撑的证据类型。"""

from datetime import datetime, timezone

from app.algo.base import AlgoOutput
from app.repositories.media import MediaAsset
from app.services.evidence_service import EvidenceService


def make_media() -> MediaAsset:
    return MediaAsset(
        id="m_test",
        user_id="u_test",
        sha256="a" * 64,
        kind="image",
        source="upload",
        storage_uri="aa/a.jpg",
        mime="image/jpeg",
        size_bytes=1024,
        width=1080,
        height=1350,
        duration_ms=None,
        fps=None,
        probe={"software": "Photoshop 25.0"},
        status="ready",
        error_code=None,
        error_message=None,
        created_at=datetime.now(timezone.utc),
        expires_at=None,
    )


def make_output(heatmap: bool = False) -> AlgoOutput:
    return AlgoOutput(
        algorithm_id="algo_a",
        name="算法 1",
        version="v1.0.0",
        prob=0.93,
        logits=[2.31, -2.07],
        heatmap_stats={"heat_mean": 0.41} if heatmap else None,
        face_crop={"box": [0, 0, 10, 10], "scale": 1.5, "output_size": [224, 224]},
        latency_ms=12.5,
    )


def test_builds_required_evidence_types() -> None:
    drafts = EvidenceService().build(
        make_media(), [make_output()], fake_threshold=0.80
    )

    types = {draft.type for draft in drafts}
    assert "global_prob" in types
    assert "metadata" in types
    assert "model_limitation" in types
    assert "heatmap_metric" not in types

    global_prob = next(item for item in drafts if item.type == "global_prob")
    assert global_prob.threshold == 0.80
    assert global_prob.unit == "probability"
    assert global_prob.region == "whole_face"
    assert global_prob.value_num == 0.93


def test_heatmap_metrics_only_when_available() -> None:
    drafts = EvidenceService().build(
        make_media(), [make_output(heatmap=True)], fake_threshold=0.80
    )

    heatmap = [item for item in drafts if item.type == "heatmap_metric"]
    assert len(heatmap) == 1
    assert heatmap[0].metric == "heat_mean"
    assert heatmap[0].threshold is None


def test_no_semantic_region_evidence() -> None:
    drafts = EvidenceService().build(
        make_media(), [make_output()], fake_threshold=0.80
    )

    assert all(
        draft.region in (None, "whole_face") for draft in drafts
    )
