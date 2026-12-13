"""DeepSeek 流式客户端：解析 SSE、映射上游错误，并在未出字前重试一次。"""

from collections.abc import AsyncIterator
from dataclasses import dataclass

import httpx

from app.core.config import Settings


@dataclass
class LlmDelta:
    text: str


@dataclass
class LlmUsage:
    prompt_tokens: int
    completion_tokens: int


@dataclass
class LlmFinished:
    finish_reason: str


class LlmError(Exception):
    """上游模型错误，携带对前端的业务码与终态信息。"""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        http_status: int,
        finish_reason: str,
        retryable: bool,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status
        self.finish_reason = finish_reason
        self.retryable = retryable


def _error_for_status(status: int) -> LlmError:
    if status in (401, 403):
        return LlmError(
            "LLM_CONFIG_ERROR",
            "模型服务配置异常",
            http_status=500,
            finish_reason="upstream_error",
            retryable=False,
        )
    if status == 429:
        return LlmError(
            "LLM_RATE_LIMITED",
            "模型请求过于频繁，请稍后重试",
            http_status=429,
            finish_reason="upstream_error",
            retryable=True,
        )
    if status in (408, 504):
        return LlmError(
            "LLM_TIMEOUT",
            "模型响应超时，请重试",
            http_status=504,
            finish_reason="timeout",
            retryable=True,
        )
    if status >= 500:
        return LlmError(
            "LLM_UNAVAILABLE",
            "模型服务暂不可用，请稍后重试",
            http_status=503,
            finish_reason="upstream_error",
            retryable=True,
        )
    return LlmError(
        "LLM_CONFIG_ERROR",
        "模型服务配置异常",
        http_status=500,
        finish_reason="upstream_error",
        retryable=False,
    )


class DeepSeekClient:
    """DeepSeek Chat Completions 流式客户端。

    仅依赖 httpx；未产生任何 token 前允许重试 1 次。
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def stream(
        self, messages: list[dict[str, str]]
    ) -> AsyncIterator[LlmDelta | LlmUsage | LlmFinished]:
        emitted = False
        for attempt in (0, 1):
            try:
                async for event in self._stream_once(messages):
                    if isinstance(event, LlmDelta):
                        emitted = True
                    yield event
                return
            except LlmError as exc:
                if not emitted and exc.retryable and attempt == 0:
                    continue
                raise
            except httpx.TimeoutException as exc:
                error = LlmError(
                    "LLM_TIMEOUT",
                    "模型响应超时，请重试",
                    http_status=504,
                    finish_reason="timeout",
                    retryable=True,
                )
                if not emitted and attempt == 0:
                    continue
                raise error from exc
            except httpx.HTTPError as exc:
                error = LlmError(
                    "LLM_UNAVAILABLE",
                    "模型服务暂不可用，请稍后重试",
                    http_status=503,
                    finish_reason="upstream_error",
                    retryable=True,
                )
                if not emitted and attempt == 0:
                    continue
                raise error from exc

    def _payload(self, messages: list[dict[str, str]]) -> dict[str, object]:
        return {
            "model": self._settings.deepseek_chat_model,
            "messages": messages,
            "stream": True,
            "temperature": self._settings.deepseek_temperature,
            "max_tokens": self._settings.chat_max_tokens,
            "stream_options": {"include_usage": True},
        }

    async def _stream_once(
        self, messages: list[dict[str, str]]
    ) -> AsyncIterator[LlmDelta | LlmUsage | LlmFinished]:
        if not self._settings.deepseek_api_key:
            raise LlmError(
                "LLM_CONFIG_ERROR",
                "模型服务未配置，请联系管理员",
                http_status=500,
                finish_reason="upstream_error",
                retryable=False,
            )

        url = self._settings.deepseek_base_url.rstrip("/") + "/chat/completions"
        timeout = httpx.Timeout(
            connect=self._settings.deepseek_connect_timeout,
            read=self._settings.deepseek_read_timeout,
            write=10,
            pool=10,
        )
        headers = {
            "Authorization": f"Bearer {self._settings.deepseek_api_key}",
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
        }

        async with httpx.AsyncClient(timeout=timeout) as client:
            async with client.stream(
                "POST", url, headers=headers, json=self._payload(messages)
            ) as response:
                if response.status_code >= 400:
                    # 不读取/透传上游错误正文，避免泄露内部信息
                    raise _error_for_status(response.status_code)

                async for line in response.aiter_lines():
                    line = line.strip()
                    if not line or line.startswith(":"):
                        continue
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if not data:
                        continue
                    if data == "[DONE]":
                        return
                    try:
                        payload = _parse_json(data)
                    except ValueError:
                        continue

                    usage = payload.get("usage")
                    if isinstance(usage, dict):
                        yield LlmUsage(
                            prompt_tokens=int(usage.get("prompt_tokens") or 0),
                            completion_tokens=int(usage.get("completion_tokens") or 0),
                        )

                    choices = payload.get("choices")
                    if not isinstance(choices, list) or not choices:
                        continue
                    choice = choices[0] or {}
                    delta = choice.get("delta") or {}
                    text = delta.get("content") if isinstance(delta, dict) else None
                    if text:
                        yield LlmDelta(text)
                    finish_reason = choice.get("finish_reason")
                    if finish_reason:
                        yield LlmFinished(str(finish_reason))


def _parse_json(raw: str) -> dict:
    import json

    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("not an object")
    return value
