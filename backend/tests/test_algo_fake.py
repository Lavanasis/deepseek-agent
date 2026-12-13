"""Fake 算法适配器：输出稳定、范围合法，便于契约联调。"""

from app.algo.fake import FakeAlgoAdapter


def test_fake_output_is_deterministic() -> None:
    adapter = FakeAlgoAdapter("v1.0.0")
    sha = "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"

    first = adapter.infer(b"raw", sha256=sha, image_size=(100, 200), params={})
    second = adapter.infer(b"raw", sha256=sha, image_size=(100, 200), params={})

    assert first.prob == second.prob
    assert 0.0 <= first.prob <= 1.0
    assert first.face_crop == {
        "box": [0, 0, 100, 200],
        "scale": 1.0,
        "output_size": [224, 224],
    }
    assert first.algorithm_id == "algo_a"
    assert first.version == "v1.0.0"
