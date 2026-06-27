from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Protocol

from app.config import AppConfig, DEFAULT_CONFIG
from impact.deep_dive_tools import execute_get_call_graph_neighbors, execute_get_code_snippet


@dataclass(frozen=True)
class ReviewerResponse:
    tool_name: str
    tool_input: dict[str, Any]


class ReviewerClient(Protocol):
    async def complete(self, messages: list[Any], *, tools: list[dict[str, Any]]) -> ReviewerResponse:
        ...


def _execute_tool(
    tool_name: str,
    tool_input: dict[str, Any],
    *,
    repo_root: Path,
    config: AppConfig = DEFAULT_CONFIG,
) -> dict[str, Any]:
    if tool_name == "get_code_snippet":
        return execute_get_code_snippet(
            repo_root=repo_root,
            file_path=str(tool_input.get("file_path", "")),
            start_line=int(tool_input.get("start_line", 1)),
            end_line=int(tool_input.get("end_line", tool_input.get("start_line", 1))),
            allow_external_sharing=config.allow_external_code_sharing,
        )
    if tool_name == "get_call_graph_neighbors":
        return execute_get_call_graph_neighbors(**tool_input)
    return {"error": f"未知工具: {tool_name}"}


def review_entity(
    entity: Any,
    evidence_items: list[Any],
    risk_result: Any,
    client: Any,
    *,
    max_retries: int,
    repo_root: Path,
    known_call_graph_names: set[str] | None,
) -> Any:
    return SimpleNamespace(
        source="llm_unavailable",
        changed_entity=entity,
        risk_result=risk_result,
        evidence_items=evidence_items,
    )
