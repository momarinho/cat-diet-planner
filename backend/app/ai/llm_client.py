import json
from dataclasses import dataclass
from typing import Any, Protocol

import httpx

from app.core.config import Settings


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


class OpenAICompatLLMProvider:
    """OpenAI-compatible /chat/completions adapter (OpenAI, Gemini compat, Groq, Ollama)."""

    def __init__(
        self,
        *,
        model_name: str,
        api_key: str,
        base_url: str | None = None,
        timeout_seconds: float = 45.0,
    ) -> None:
        self._model_name = model_name
        self._api_key = api_key
        self._base_url = (base_url or "https://api.openai.com/v1").rstrip("/")
        self._timeout = timeout_seconds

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

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            response = await client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()

        msg = data["choices"][0]["message"]
        calls: list[LLMToolCall] = []
        for raw_call in msg.get("tool_calls") or []:
            raw_args = raw_call["function"].get("arguments", "{}")
            parsed = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
            calls.append(
                LLMToolCall(
                    id=str(raw_call.get("id", "call")),
                    name=str(raw_call["function"]["name"]),
                    arguments=parsed,
                )
            )
        return LLMResponse(content=str(msg.get("content") or ""), tool_calls=tuple(calls))


class AnthropicLLMProvider:
    """Anthropic Messages API adapter with tool_use support."""

    def __init__(
        self,
        *,
        model_name: str,
        api_key: str,
        base_url: str | None = None,
        timeout_seconds: float = 45.0,
    ) -> None:
        self._model_name = model_name
        self._api_key = api_key
        self._base_url = (base_url or "https://api.anthropic.com").rstrip("/")
        self._timeout = timeout_seconds

    @property
    def model_name(self) -> str:
        return self._model_name

    async def complete(
        self,
        *,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> LLMResponse:
        system_parts = [m["content"] for m in messages if m.get("role") == "system"]
        anth_messages = [
            {"role": m["role"], "content": m["content"]}
            for m in messages
            if m.get("role") in {"user", "assistant"}
        ]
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
            "system": "\n\n".join(system_parts),
            "messages": anth_messages,
        }
        if anth_tools:
            payload["tools"] = anth_tools

        headers = {
            "x-api-key": self._api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            response = await client.post(
                f"{self._base_url}/v1/messages", headers=headers, json=payload
            )
            response.raise_for_status()
            data = response.json()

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
