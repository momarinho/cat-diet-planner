import asyncio
import json
from dataclasses import dataclass
from typing import Any, Protocol

import httpx

from app.core.config import Settings

_RETRYABLE_STATUS_CODES = frozenset({429, 500, 502, 503, 504})


class LLMProviderError(RuntimeError):
    """Sanitized error raised when an external LLM provider call fails."""


@dataclass(frozen=True)
class LLMToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class LLMResponse:
    content: str
    tool_calls: tuple[LLMToolCall, ...] = ()


class LLMProvider(Protocol):
    @property
    def model_name(self) -> str: ...

    async def complete(
        self,
        *,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> LLMResponse: ...


async def _post_json_with_retry(
    *,
    provider_label: str,
    url: str,
    headers: dict[str, str],
    payload: dict[str, Any],
    timeout_seconds: float,
    max_retries: int = 2,
    base_backoff_seconds: float = 0.25,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    last_error: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            async with httpx.AsyncClient(timeout=timeout_seconds, transport=transport) as client:
                response = await client.post(url, headers=headers, json=payload)
            if response.status_code in _RETRYABLE_STATUS_CODES and attempt < max_retries:
                await asyncio.sleep(base_backoff_seconds * (3**attempt))
                continue
            if response.status_code >= 400:
                snippet = response.text.strip().replace("\n", " ")[:240]
                raise LLMProviderError(
                    f"{provider_label} returned HTTP {response.status_code}: {snippet}"
                )
            parsed = response.json()
            if not isinstance(parsed, dict):
                raise LLMProviderError(f"{provider_label} returned unexpected JSON root type")
            return parsed
        except (httpx.TimeoutException, httpx.ConnectError, httpx.ReadError) as exc:
            last_error = exc
            if attempt < max_retries:
                await asyncio.sleep(base_backoff_seconds * (3**attempt))
                continue
            raise LLMProviderError(
                f"{provider_label} network failure after {max_retries + 1} attempts: {exc}"
            ) from exc
    raise LLMProviderError(f"{provider_label} failed unexpectedly: {last_error}")


def _parse_tool_arguments(
    raw_args: object, *, provider_label: str, tool_name: str
) -> dict[str, Any]:
    if isinstance(raw_args, dict):
        return dict(raw_args)
    if isinstance(raw_args, str):
        text = raw_args.strip() or "{}"
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError as exc:
            raise LLMProviderError(
                f"{provider_label} emitted malformed JSON arguments for tool '{tool_name}'"
            ) from exc
        if not isinstance(parsed, dict):
            raise LLMProviderError(
                f"{provider_label} emitted non-object arguments for tool '{tool_name}'"
            )
        return dict(parsed)
    raise LLMProviderError(
        f"{provider_label} emitted unsupported arguments type for tool '{tool_name}'"
    )


def convert_messages_for_anthropic(
    messages: list[dict[str, Any]],
) -> tuple[str, list[dict[str, Any]]]:
    """Translate OpenAI-style chat/tool messages into valid Anthropic Messages API blocks.

    Ensures:
    - System prompts are extracted into the top-level `system` string.
    - Assistant `tool_calls` become `tool_use` content blocks with parsed `input` dicts.
    - Consecutive `role == "tool"` messages are grouped into a single `user` message
      containing `tool_result` blocks (preserving strict user/assistant alternation).
    """
    system_parts: list[str] = []
    anth_messages: list[dict[str, Any]] = []

    def append_user_blocks(blocks: list[dict[str, Any]]) -> None:
        if anth_messages and anth_messages[-1]["role"] == "user":
            prev = anth_messages[-1]["content"]
            if isinstance(prev, str):
                anth_messages[-1]["content"] = [{"type": "text", "text": prev}, *blocks]
            else:
                anth_messages[-1]["content"] = [*prev, *blocks]
        else:
            anth_messages.append({"role": "user", "content": blocks})

    for msg in messages:
        role = msg.get("role")
        if role == "system":
            text = str(msg.get("content") or "").strip()
            if text:
                system_parts.append(text)
        elif role == "user":
            content = str(msg.get("content") or "")
            append_user_blocks([{"type": "text", "text": content}])
        elif role == "assistant":
            blocks: list[dict[str, Any]] = []
            text = str(msg.get("content") or "")
            if text.strip():
                blocks.append({"type": "text", "text": text})
            for raw_call in msg.get("tool_calls") or []:
                fn = raw_call.get("function") or {}
                tool_name = str(fn.get("name", ""))
                tool_input = _parse_tool_arguments(
                    fn.get("arguments", "{}"),
                    provider_label="Anthropic",
                    tool_name=tool_name,
                )
                blocks.append(
                    {
                        "type": "tool_use",
                        "id": str(raw_call.get("id", "call")),
                        "name": tool_name,
                        "input": tool_input,
                    }
                )
            if blocks:
                anth_messages.append({"role": "assistant", "content": blocks})
        elif role == "tool":
            tool_use_id = str(msg.get("tool_call_id") or "")
            result_content = msg.get("content", "")
            if not isinstance(result_content, str):
                result_content = json.dumps(result_content, ensure_ascii=False)
            append_user_blocks(
                [
                    {
                        "type": "tool_result",
                        "tool_use_id": tool_use_id,
                        "content": result_content,
                    }
                ]
            )

    return "\n\n".join(system_parts), anth_messages


class OpenAICompatLLMProvider:
    """OpenAI-compatible /chat/completions adapter (OpenAI, Gemini compat, Groq, Ollama)."""

    def __init__(
        self,
        *,
        model_name: str,
        api_key: str,
        base_url: str | None = None,
        timeout_seconds: float = 45.0,
        max_retries: int = 2,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._model_name = model_name
        self._api_key = api_key
        self._base_url = (base_url or "https://api.openai.com/v1").rstrip("/")
        self._timeout = timeout_seconds
        self._max_retries = max_retries
        self._transport = transport

    @property
    def model_name(self) -> str:
        return self._model_name

    async def complete(
        self,
        *,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> LLMResponse:
        url = f"{self._base_url}/chat/completions"
        headers = {"Authorization": f"Bearer {self._api_key}"}
        payload: dict[str, Any] = {
            "model": self._model_name,
            "messages": messages,
            "temperature": 0.1,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        data = await _post_json_with_retry(
            provider_label="OpenAI-compat",
            url=url,
            headers=headers,
            payload=payload,
            timeout_seconds=self._timeout,
            max_retries=self._max_retries,
            transport=self._transport,
        )

        choices = data.get("choices") or []
        if not choices or not isinstance(choices[0], dict):
            raise LLMProviderError("OpenAI-compat returned empty choices")
        msg = choices[0].get("message") or {}
        calls: list[LLMToolCall] = []
        for raw_call in msg.get("tool_calls") or []:
            fn = raw_call.get("function") or {}
            tool_name = str(fn.get("name", ""))
            parsed = _parse_tool_arguments(
                fn.get("arguments", "{}"),
                provider_label="OpenAI-compat",
                tool_name=tool_name,
            )
            calls.append(
                LLMToolCall(
                    id=str(raw_call.get("id", "call")),
                    name=tool_name,
                    arguments=parsed,
                )
            )
        return LLMResponse(content=str(msg.get("content") or ""), tool_calls=tuple(calls))


class AnthropicLLMProvider:
    """Anthropic Messages API adapter with full multi-step tool_use / tool_result support."""

    def __init__(
        self,
        *,
        model_name: str,
        api_key: str,
        base_url: str | None = None,
        timeout_seconds: float = 45.0,
        max_retries: int = 2,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._model_name = model_name
        self._api_key = api_key
        self._base_url = (base_url or "https://api.anthropic.com").rstrip("/")
        self._timeout = timeout_seconds
        self._max_retries = max_retries
        self._transport = transport

    @property
    def model_name(self) -> str:
        return self._model_name

    async def complete(
        self,
        *,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> LLMResponse:
        system_prompt, anth_messages = convert_messages_for_anthropic(messages)
        anth_tools = [
            {
                "name": t["function"]["name"],
                "description": t["function"]["description"],
                "input_schema": t["function"]["parameters"],
            }
            for t in tools
        ]
        payload: dict[str, Any] = {
            "model": self._model_name,
            "max_tokens": 1024,
            "system": system_prompt,
            "messages": anth_messages,
        }
        if anth_tools:
            payload["tools"] = anth_tools

        headers = {
            "x-api-key": self._api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        data = await _post_json_with_retry(
            provider_label="Anthropic",
            url=f"{self._base_url}/v1/messages",
            headers=headers,
            payload=payload,
            timeout_seconds=self._timeout,
            max_retries=self._max_retries,
            transport=self._transport,
        )

        texts: list[str] = []
        calls: list[LLMToolCall] = []
        for block in data.get("content") or []:
            if block.get("type") == "text":
                texts.append(str(block.get("text", "")))
            elif block.get("type") == "tool_use":
                calls.append(
                    LLMToolCall(
                        id=str(block.get("id", "call")),
                        name=str(block["name"]),
                        arguments=dict(block.get("input") or {}),
                    )
                )
        return LLMResponse(content="\n".join(texts).strip(), tool_calls=tuple(calls))


def get_external_llm_provider(settings: Settings) -> LLMProvider | None:
    """Return configured remote LLM provider, or None when using deterministic fake mode."""
    if settings.llm_provider == "fake":
        return None
    if settings.llm_api_key is None or not settings.llm_api_key.get_secret_value().strip():
        raise ValueError(f"LLM_API_KEY is required when LLM_PROVIDER={settings.llm_provider}")
    api_key = settings.llm_api_key.get_secret_value()
    if settings.llm_provider == "anthropic":
        return AnthropicLLMProvider(
            model_name=settings.llm_model,
            api_key=api_key,
            base_url=settings.llm_base_url,
        )
    return OpenAICompatLLMProvider(
        model_name=settings.llm_model,
        api_key=api_key,
        base_url=settings.llm_base_url,
    )
