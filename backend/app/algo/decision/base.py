"""判定策略契约：算法只出分，判定统一由策略层负责。"""

from dataclasses import dataclass
from typing import Protocol

from app.algo.base import AlgoOutput


@dataclass(frozen=True)
class DecisionConfig:
    fake_threshold: float
    real_threshold: float


@dataclass(frozen=True)
class Decision:
    mode: str
    prob: float
    threshold: float
    verdict: str
    agreement: float | None
    algorithm_ids: list[str]


class DecisionPolicy(Protocol):
    def decide(
        self, results: list[AlgoOutput], config: DecisionConfig
    ) -> Decision: ...
