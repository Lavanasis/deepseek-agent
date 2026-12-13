"""分析流水线协议：按 Media.kind 分发，本期只有图片流水线。"""

from typing import Protocol

from app.algo.base import AlgoAdapter, AlgoOutput
from app.core.storage import LocalStorage
from app.repositories.media import MediaAsset


class Pipeline(Protocol):
    kind: str

    def infer(
        self, media: MediaAsset, storage: LocalStorage, adapter: AlgoAdapter
    ) -> list[AlgoOutput]: ...
