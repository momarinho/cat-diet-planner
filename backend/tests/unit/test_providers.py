import json
from typing import Any

import httpx
import pytest

from app.ai.llm_client import (
    AnthropicLLMProvider,
    LLMProviderError,
    OpenAICompatLLMProvider,
    convert_messages_for_anthropic,
)
from app.rag.embeddings import (
    EmbeddingProviderError,
    OllamaEmbeddingProvider,
    OpenAICompatEmbeddingProvider,
)

SAMPLE_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "calculate_cat_energy",
            "description": "Compute RER/DER",
            "parameters": {"type": "object", "properties": {"weight_kg": {"type": "number"}}},
        },
    }
]


def test_convert_messages_for_anthropic_groups_tool_results() -> None:
    system, anth_msgs = convert_messages_for_anthropic(
        [
            {"role": "system", "content": "Safety rules."},
            {"role": "user", "content": "Check garlic and calories for Milo."},
            {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {
                        "id": "call_1",
                        "type": "function",
                        "function": {
                            "name": "check_toxic_ingredient",
                            "arguments": json.dumps({"ingredient": "garlic"}),
                        },
                    },
                    {
                        "id": "call_2",
                        "type": "function",
                        "function": {
                            "name": "calculate_cat_energy",
                            "arguments": json.dumps({"weight_kg": 4.2}),
                        },
                    },
                ],
            },
            {"role": "tool", "tool_call_id": "call_1", "content": '{"is_toxic": true}'},
            {"role": "tool", "tool_call_id": "call_2", "content": '{"der_kcal": 164.3}'},
        ]
    )

    assert system == "Safety rules."
    assert [m["role"] for m in anth_msgs] == ["user", "assistant", "user"]

    assistant_blocks = anth_msgs[1]["content"]
    assert len(assistant_blocks) == 2
    assert assistant_blocks[0]["type"] == "tool_use"
    assert assistant_blocks[0]["input"] == {"ingredient": "garlic"}
    assert assistant_blocks[1]["id"] == "call_2"

    result_blocks = anth_msgs[2]["content"]
    assert len(result_blocks) == 2
    assert [b["type"] for b in result_blocks] == ["tool_result", "tool_result"]
    assert [b["tool_use_id"] for b in result_blocks] == ["call_1", "call_2"]


async def test_anthropic_provider_sends_tool_result_and_parses_response() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["headers"] = dict(request.headers)
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={
                "content": [
                    {"type": "text", "text": "Alho é tóxico."},
                    {
                        "type": "tool_use",
                        "id": "tu_1",
                        "name": "calculate_cat_energy",
                        "input": {"weight_kg": 4.2},
                    },
                ]
            },
        )

    provider = AnthropicLLMProvider(
        model_name="claude-test",
        api_key="sk-ant-test",
        transport=httpx.MockTransport(handler),
    )
    resp = await provider.complete(
        messages=[
            {"role": "system", "content": "Be safe."},
            {"role": "user", "content": "Hi"},
            {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {
                        "id": "tu_0",
                        "type": "function",
                        "function": {"name": "check_toxic_ingredient", "arguments": "{}"},
                    }
                ],
            },
            {"role": "tool", "tool_call_id": "tu_0", "content": '{"is_toxic": true}'},
        ],
        tools=SAMPLE_TOOLS,
    )

    assert captured["headers"]["x-api-key"] == "sk-ant-test"
    assert captured["body"]["messages"][-1]["content"][0]["type"] == "tool_result"
    assert resp.content == "Alho é tóxico."
    assert len(resp.tool_calls) == 1
    assert resp.tool_calls[0].name == "calculate_cat_energy"
    assert resp.tool_calls[0].arguments == {"weight_kg": 4.2}


async def test_openai_compat_retries_transient_error_and_handles_bad_json() -> None:
    attempts = 0

    def flaky_handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        del request
        attempts += 1
        if attempts == 1:
            return httpx.Response(503, text="temporarily unavailable")
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "ok", "tool_calls": []}}]},
        )

    provider = OpenAICompatLLMProvider(
        model_name="gpt-test",
        api_key="sk-test",
        max_retries=2,
        transport=httpx.MockTransport(flaky_handler),
    )
    resp = await provider.complete(messages=[{"role": "user", "content": "hi"}], tools=[])
    assert attempts == 2
    assert resp.content == "ok"

    def bad_json_handler(request: httpx.Request) -> httpx.Response:
        del request
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": "",
                            "tool_calls": [
                                {
                                    "id": "c1",
                                    "function": {
                                        "name": "calculate_cat_energy",
                                        "arguments": "{not-valid-json",
                                    },
                                }
                            ],
                        }
                    }
                ]
            },
        )

    bad_provider = OpenAICompatLLMProvider(
        model_name="gpt-test",
        api_key="sk-test",
        transport=httpx.MockTransport(bad_json_handler),
    )
    with pytest.raises(LLMProviderError, match="malformed JSON"):
        await bad_provider.complete(
            messages=[{"role": "user", "content": "hi"}], tools=SAMPLE_TOOLS
        )


async def test_embedding_providers_batch_retry_and_validate() -> None:
    calls = 0

    def openai_handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        body = json.loads(request.content.decode("utf-8"))
        items = [{"index": i, "embedding": [0.1, 0.2, 0.3, 0.4]} for i in range(len(body["input"]))]
        return httpx.Response(200, json={"data": list(reversed(items))})

    oa = OpenAICompatEmbeddingProvider(
        model_name="text-emb-test",
        api_key="sk-test",
        dimension=4,
        batch_size=2,
        transport=httpx.MockTransport(openai_handler),
    )
    vecs = await oa.embed_texts(["a", "b", "c"])
    assert calls == 2
    assert len(vecs) == 3
    assert all(len(v) == 4 for v in vecs)

    def mismatch_handler(request: httpx.Request) -> httpx.Response:
        del request
        return httpx.Response(200, json={"embeddings": [[0.1, 0.2]]})

    ollama_bad = OllamaEmbeddingProvider(
        model_name="nomic-embed-text",
        dimension=4,
        transport=httpx.MockTransport(mismatch_handler),
    )
    with pytest.raises(ValueError, match="dimension mismatch"):
        await ollama_bad.embed_texts(["hello"])

    def count_bad_handler(request: httpx.Request) -> httpx.Response:
        del request
        return httpx.Response(200, json={"embeddings": []})

    ollama_count = OllamaEmbeddingProvider(
        model_name="nomic-embed-text",
        dimension=4,
        transport=httpx.MockTransport(count_bad_handler),
    )
    with pytest.raises(EmbeddingProviderError, match="count mismatch"):
        await ollama_count.embed_texts(["hello"])
