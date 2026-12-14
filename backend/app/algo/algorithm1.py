"""算法 1 适配器：通过推理服务调用，权重与预处理都在算法侧完成。"""

import base64
import json
from collections import OrderedDict

from app.algo.base import AlgoOutput
from app.algo.client import AlgoHttpClient
from app.algo.errors import AlgoFaceNotFound, AlgoUnavailable
from app.core.config import Settings

CACHE_SIZE = 128


class Algorithm1Adapter:
    """只依赖 /infer 契约，不在后端引入 torch / face_alignment。"""

    algorithm_id = "algo_a"
    name = "算法 1"
    supports_heatmap = True

    def __init__(self, settings: Settings) -> None:
        self.version = settings.algo_a_version
        self._client = AlgoHttpClient(settings)
        self._cache: OrderedDict[str, AlgoOutput] = OrderedDict()

    def infer(
        self,
        image: bytes,
        *,
        sha256: str,
        image_size: tuple[int, int] | None,
        params: dict,
    ) -> AlgoOutput:
        cache_key = _cache_key(sha256, self.version, params)
        cached = self._cache.get(cache_key)
        if cached is not None:
            self._cache.move_to_end(cache_key)
            return cached

        payload = {
            "image_b64": base64.b64encode(image).decode("ascii"),
            "params": params,
        }
        data = self._client.post_infer(payload)
        output = _parse_output(data, self.version)
        self._cache[cache_key] = output
        if len(self._cache) > CACHE_SIZE:
            self._cache.popitem(last=False)
        return output


def _cache_key(sha256: str, version: str, params: dict) -> str:
    serialized = json.dumps(params, sort_keys=True, separators=(",", ":"))
    return f"{sha256}:{version}:{serialized}"


def _parse_output(data: dict, fallback_version: str) -> AlgoOutput:
    if not isinstance(data, dict):
        raise AlgoUnavailable()
    error = data.get("error")
    if isinstance(error, dict):
        if error.get("code") == "FACE_NOT_FOUND":
            raise AlgoFaceNotFound()
        raise AlgoUnavailable()

    try:
        prob = float(data["prob"])
    except (KeyError, TypeError, ValueError) as exc:
        raise AlgoUnavailable() from exc
    if not 0.0 <= prob <= 1.0:
        raise AlgoUnavailable()

    logits = data.get("logits")
    if not isinstance(logits, list):
        logits = None
    heatmap_stats = data.get("heatmap_stats")
    if not isinstance(heatmap_stats, dict):
        heatmap_stats = None
    heads = data.get("heads")
    if not isinstance(heads, dict):
        heads = None
    flip_prob = data.get("flip_prob")
    if not isinstance(flip_prob, int | float) or not 0.0 <= float(flip_prob) <= 1.0:
        flip_prob = None

    return AlgoOutput(
        algorithm_id=str(data.get("algorithm_id") or "algo_a"),
        name=str(data.get("name") or "算法 1"),
        version=str(data.get("version") or fallback_version),
        prob=prob,
        logits=[float(item) for item in logits] if logits else None,
        heatmap_stats=(
            {str(key): float(value) for key, value in heatmap_stats.items()}
            if heatmap_stats
            else None
        ),
        heatmap_png_b64=data.get("heatmap_png_b64"),
        face_crop_png_b64=data.get("face_crop_png_b64"),
        face_crop=data.get("face_crop"),
        heads=heads,
        flip_prob=float(flip_prob) if flip_prob is not None else None,
        latency_ms=float(data.get("latency_ms") or 0.0),
    )
