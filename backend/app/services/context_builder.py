"""构建发给模型的上下文：系统提示词、历史消息裁剪与首条消息标题生成。"""

from app.agent.prompts import PLAIN_SYSTEM_PROMPT
from app.core.config import Settings
from app.repositories.messages import Message


def make_title(content: str) -> str:
    """用首条消息生成会话标题：压平空白并截断到 20 字。"""
    flattened = " ".join(content.split())
    if not flattened:
        return "新对话"
    return flattened[:20] + ("…" if len(flattened) > 20 else "")


def select_history(
    history: list[Message],
    *,
    settings: Settings,
) -> tuple[list[dict[str, str]], bool]:
    """按条数与字符预算裁剪历史，返回选中消息与是否发生裁剪。"""
    eligible = [
        message
        for message in history
        if message.role in {"user", "assistant"}
        and message.status == "completed"
        and message.content
    ]
    limited = eligible[-settings.chat_context_message_limit :]
    truncated = len(eligible) > len(limited)

    selected: list[dict[str, str]] = []
    total_chars = 0
    for message in reversed(limited):
        if (
            selected
            and total_chars + len(message.content) > settings.chat_context_char_budget
        ):
            truncated = True
            break
        selected.append({"role": message.role, "content": message.content})
        total_chars += len(message.content)
    selected.reverse()
    return selected, truncated


def compose_messages(
    selected: list[dict[str, str]],
    *,
    system_prompt: str,
) -> list[dict[str, str]]:
    """把系统提示词与已裁剪历史拼成上游消息数组。"""
    return [{"role": "system", "content": system_prompt}, *selected]


def build_messages(
    history: list[Message],
    *,
    settings: Settings,
    system_prompt: str = PLAIN_SYSTEM_PROMPT,
) -> tuple[list[dict[str, str]], bool]:
    """system + 最近 completed 消息；返回是否发生了上下文裁剪。"""
    selected, truncated = select_history(history, settings=settings)
    return compose_messages(selected, system_prompt=system_prompt), truncated
