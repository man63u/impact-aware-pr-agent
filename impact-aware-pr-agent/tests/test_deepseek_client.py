from __future__ import annotations

import json
import asyncio

import httpx

from app.config import AppConfig
from impact.deepseek_client import DeepSeekReviewerClient


def test_complete_sends_messages_and_tools_to_deepseek_format():
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "tool_calls": [
                                {
                                    "function": {
                                        "name": "make_comment",
                                        "arguments": "{\"body\": \"check this\"}",
                                    }
                                }
                            ]
                        }
                    }
                ]
            },
        )

    client = DeepSeekReviewerClient(
        AppConfig(deepseek_api_key="test-key", deepseek_base_url="https://deepseek.test"),
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )

    asyncio.run(
        client.complete(
            [{"role": "user", "content": "review this"}],
            tools=[{"type": "function", "function": {"name": "make_comment"}}],
        )
    )

    assert len(requests) == 1
    assert requests[0].url == "https://deepseek.test/chat/completions"
    assert requests[0].headers["Authorization"] == "Bearer test-key"
    body = json.loads(requests[0].content)
    assert body["messages"] == [{"role": "user", "content": "review this"}]
    assert body["tools"] == [{"type": "function", "function": {"name": "make_comment"}}]


def test_complete_parses_tool_call_response():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "tool_calls": [
                                {
                                    "function": {
                                        "name": "emit_review",
                                        "arguments": "{\"severity\": \"high\"}",
                                    }
                                }
                            ]
                        }
                    }
                ]
            },
        )

    client = DeepSeekReviewerClient(
        AppConfig(deepseek_api_key="test-key"),
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )

    response = asyncio.run(client.complete([], tools=[]))

    assert response.tool_name == "emit_review"
    assert response.tool_input == {"severity": "high"}


def test_complete_wraps_plain_text_response_as_final_answer():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "plain review text"}}]},
        )

    client = DeepSeekReviewerClient(
        AppConfig(deepseek_api_key="test-key"),
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )

    response = asyncio.run(client.complete([], tools=[]))

    assert response.tool_name == "final_answer"
    assert response.tool_input == {"content": "plain review text"}


def test_complete_requires_api_key_when_called():
    client = DeepSeekReviewerClient(
        AppConfig(deepseek_api_key=None),
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(lambda request: httpx.Response(200))),
    )

    try:
        asyncio.run(client.complete([], tools=[]))
    except ValueError as exc:
        assert "DEEPSEEK_API_KEY" in str(exc)
    else:
        raise AssertionError("Expected ValueError")
