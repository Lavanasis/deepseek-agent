"""单算法判定：阈值边界与灰区行为。"""

from app.algo.base import AlgoOutput
from app.algo.decision.base import DecisionConfig
from app.algo.decision.single import SingleAlgorithmPolicy

CONFIG = DecisionConfig(fake_threshold=0.80, real_threshold=0.30)


def make_output(prob: float) -> AlgoOutput:
    return AlgoOutput(
        algorithm_id="algo_a",
        name="算法 1",
        version="v1.0.0",
        prob=prob,
    )


def test_prob_above_threshold_is_fake() -> None:
    decision = SingleAlgorithmPolicy().decide([make_output(0.93)], CONFIG)

    assert decision.verdict == "fake"
    assert decision.mode == "single"
    assert decision.threshold == 0.80
    assert decision.algorithm_ids == ["algo_a"]
    assert decision.agreement is None


def test_threshold_boundary_is_fake() -> None:
    decision = SingleAlgorithmPolicy().decide([make_output(0.80)], CONFIG)

    assert decision.verdict == "fake"


def test_gray_zone_is_inconclusive() -> None:
    decision = SingleAlgorithmPolicy().decide([make_output(0.50)], CONFIG)

    assert decision.verdict == "inconclusive"


def test_real_threshold_boundary_is_real() -> None:
    decision = SingleAlgorithmPolicy().decide([make_output(0.30)], CONFIG)

    assert decision.verdict == "real"


def test_empty_results_is_rejected() -> None:
    try:
        SingleAlgorithmPolicy().decide([], CONFIG)
    except ValueError:
        return
    raise AssertionError("缺少算法输出时必须报错")
