"""证据构建：只把算法真实可测的输出加工成可引用事实。"""

from dataclasses import dataclass

from app.algo.base import AlgoOutput
from app.repositories.media import MediaAsset

HEATMAP_METRICS = ("heat_mean", "heat_max", "heat_area_ratio")

HEATMAP_LABELS = {
    "heat_mean": "整张人脸热力图平均值",
    "heat_max": "整张人脸热力图最大值",
    "heat_area_ratio": "热力图高响应区域占比",
}


@dataclass
class EvidenceDraft:
    source: str
    type: str
    metric: str
    value_num: float | None
    value_text: str | None
    value_type: str
    unit: str | None
    threshold: float | None
    region: str | None
    text: str


class EvidenceService:
    """按固定规则生成证据，不引入算法 1 无法提供的能力。"""

    def build(
        self,
        media: MediaAsset,
        outputs: list[AlgoOutput],
        *,
        fake_threshold: float,
    ) -> list[EvidenceDraft]:
        drafts: list[EvidenceDraft] = []
        for output in outputs:
            drafts.append(self._global_prob(output, fake_threshold))
            drafts.extend(self._heatmap_metrics(output))
        drafts.extend(self._metadata(media))
        drafts.append(self._model_limitation())
        return drafts

    def _global_prob(
        self, output: AlgoOutput, fake_threshold: float
    ) -> EvidenceDraft:
        prob = round(output.prob, 6)
        return EvidenceDraft(
            source=f"{output.algorithm_id}@{output.version}",
            type="global_prob",
            metric="fake_probability",
            value_num=prob,
            value_text=None,
            value_type="number",
            unit="probability",
            threshold=fake_threshold,
            region="whole_face",
            text=(
                f"{output.name}（{output.version}）输出的伪造概率为 {prob:.4f}，"
                f"判定阈值 {fake_threshold:.2f}"
            ),
        )

    def _heatmap_metrics(self, output: AlgoOutput) -> list[EvidenceDraft]:
        stats = output.heatmap_stats or {}
        drafts: list[EvidenceDraft] = []
        for metric in HEATMAP_METRICS:
            if metric not in stats:
                continue
            value = round(float(stats[metric]), 6)
            drafts.append(
                EvidenceDraft(
                    source=f"{output.algorithm_id}@{output.version}",
                    type="heatmap_metric",
                    metric=metric,
                    value_num=value,
                    value_text=None,
                    value_type="number",
                    unit="ratio",
                    threshold=None,
                    region="whole_face",
                    text=(
                        f"{HEATMAP_LABELS[metric]} 为 {value:.4f}，"
                        "该统计仅覆盖整张人脸，不代表语义区域"
                    ),
                )
            )
        return drafts

    def _metadata(self, media: MediaAsset) -> list[EvidenceDraft]:
        drafts: list[EvidenceDraft] = []
        if media.width and media.height:
            drafts.append(
                EvidenceDraft(
                    source="media_probe@v1",
                    type="metadata",
                    metric="resolution",
                    value_num=None,
                    value_text=f"{media.width}x{media.height}",
                    value_type="string",
                    unit=None,
                    threshold=None,
                    region=None,
                    text=f"媒体分辨率为 {media.width}×{media.height} 像素",
                )
            )
        drafts.append(
            EvidenceDraft(
                source="media_probe@v1",
                type="metadata",
                metric="mime",
                value_num=None,
                value_text=media.mime,
                value_type="string",
                unit=None,
                threshold=None,
                region=None,
                text=f"媒体类型为 {media.mime}，大小 {media.size_bytes} 字节",
            )
        )
        software = media.probe.get("software")
        if software:
            drafts.append(
                EvidenceDraft(
                    source="media_probe@v1",
                    type="metadata",
                    metric="software",
                    value_num=None,
                    value_text=str(software),
                    value_type="string",
                    unit=None,
                    threshold=None,
                    region=None,
                    text=f"文件元数据记录的编辑软件为 {software}",
                )
            )
        return drafts

    def _model_limitation(self) -> EvidenceDraft:
        return EvidenceDraft(
            source="decision_policy@v1",
            type="model_limitation",
            metric="single_model",
            value_num=None,
            value_text="true",
            value_type="boolean",
            unit=None,
            threshold=None,
            region=None,
            text="仅算法 1 参与判断，未做多模型交叉验证",
        )
