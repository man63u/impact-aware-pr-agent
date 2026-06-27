from __future__ import annotations

import json
from typing import Any

import httpx

from app.config import AppConfig, DEFAULT_CONFIG
from impact.llm_reviewer import ReviewerResponse


class DeepSeekReviewerClient:
    def __init__(
        self,
        config: AppConfig = DEFAULT_CONFIG,
        *,
        http_client: httpx.AsyncClient | None = None,
        model: str = "deepseek-chat",
    ) -> None:
        self._config = config
        self._http_client = http_client
        self._model = model

    async def complete(self, messages: list[Any], *, tools: list[dict[str, Any]]) -> ReviewerResponse:
        if not self._config.deepseek_api_key:
            raise ValueError("DEEPSEEK_API_KEY is required to call DeepSeek.")

        if self._http_client is None:
            async with httpx.AsyncClient() as client:
                response = await self._post_completion(client, messages, tools)
        else:
            response = await self._post_completion(self._http_client, messages, tools)
        response.raise_for_status()
        return _parse_response(response.json())

    async def _post_completion(
        self,
        client: httpx.AsyncClient,
        messages: list[Any],
        tools: list[dict[str, Any]],
    ) -> httpx.Response:
        return await client.post(
            f"{self._config.deepseek_base_url.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {self._config.deepseek_api_key}"},
            json={
                "model": self._model,
                "messages": messages,
                "tools": tools,
            },
        )


def _parse_response(payload: dict[str, Any]) -> ReviewerResponse:
    choices = payload.get("choices") or []
    message = (choices[0].get("message") if choices else {}) or {}
    tool_calls = message.get("tool_calls") or []
    if tool_calls:
        function = tool_calls[0].get("function") or {}
        raw_arguments = function.get("arguments") or "{}"
        try:
            arguments = json.loads(raw_arguments)
        except json.JSONDecodeError:
            arguments = {"raw_arguments": raw_arguments}
        if not isinstance(arguments, dict):
            arguments = {"value": arguments}
        return ReviewerResponse(
            tool_name=str(function.get("name") or ""),
            tool_input=arguments,
        )

    return ReviewerResponse(
        tool_name="final_answer",
        tool_input={"content": message.get("content") or ""},
    )
