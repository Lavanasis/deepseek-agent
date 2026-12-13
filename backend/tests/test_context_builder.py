"""上下文构建：普通提示词不得再声称“没有接入检测算法”。"""

from app.core.config import Settings
from app.services.context_builder import build_messages


def test_plain_prompt_points_to_detect_entry() -> None:
    settings = Settings(_env_file=None, app_env="dev")

    context, truncated = build_messages([], settings=settings)

    system = context[0]["content"]
    assert truncated is False
    assert "新建检测" in system
    assert "没有接入检测算法" not in system
