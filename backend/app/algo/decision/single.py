"""单算法阈值判定：本期唯一实现，阈值必须可审计、可配置。"""

from app.algo.base import AlgoOutput
from app.algo.decision.base import Decision, DecisionConfig


class SingleAlgorithmPolicy:
    """单模型模式：概率 >= fake 阈值判 fake，<= real 阈值判 real，其余证据不足。"""

    def decide(
        self, results: list[AlgoOutput], config: DecisionConfig
    ) -> Decision:
        if not results:
            raise ValueError("缺少算法输出，无法判定")
        primary = results[0]
        prob = primary.prob
        if prob >= config.fake_threshold:
            verdict = "fake"
        elif prob <= config.real_threshold:
            verdict = "real"
        else:
            verdict = "inconclusive"
        return Decision(
            mode="single",
            prob=prob,
            threshold=config.fake_threshold,
            verdict=verdict,
            agreement=None,
            algorithm_ids=[item.algorithm_id for item in results],
        )
