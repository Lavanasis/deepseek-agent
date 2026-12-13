"""算法注册表：本期只注册算法 1，后续算法 2 只追加不改结构。"""

from app.algo.algorithm1 import Algorithm1Adapter
from app.algo.base import AlgoAdapter
from app.algo.fake import FakeAlgoAdapter
from app.core.config import Settings


def build_algo_adapter(settings: Settings) -> AlgoAdapter:
    if settings.algo_a_mode == "http":
        return Algorithm1Adapter(settings)
    return FakeAlgoAdapter(settings.algo_a_version)
