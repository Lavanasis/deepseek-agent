"""开发期 Fake 算法适配器：权重接入前先跑通契约与前端链路。

输出由 sha256 决定，同一媒体重复分析结果稳定，便于测试与回放。
"""

from app.algo.base import AlgoOutput


class FakeAlgoAdapter:
    """确定性假算法：不读像素，只按媒体指纹生成稳定概率。"""

    algorithm_id = "algo_a"
    name = "算法 1"
    supports_heatmap = False

    def __init__(self, version: str) -> None:
        self.version = version

    def infer(
        self,
        image: bytes,
        *,
        sha256: str,
        image_size: tuple[int, int] | None,
        params: dict,
    ) -> AlgoOutput:
        # 取指纹前 8 位映射到 [0, 1]，保证同一媒体结果稳定
        prob = int(sha256[:8], 16) / 0xFFFFFFFF
        width, height = image_size or (0, 0)
        return AlgoOutput(
            algorithm_id=self.algorithm_id,
            name=self.name,
            version=self.version,
            prob=round(min(max(prob, 0.0), 1.0), 6),
            logits=[round(prob, 6), round(1 - prob, 6)],
            face_crop={
                "box": [0, 0, width, height],
                "scale": 1.0,
                "output_size": [224, 224],
            },
            latency_ms=0.0,
        )
