from __future__ import annotations

from app.config import AppConfig
from impact.llm_reviewer import _execute_tool


def test_execute_tool_passes_external_sharing_config_to_code_snippet(tmp_path):
    path = tmp_path / "module.py"
    path.write_text("visible\n", encoding="utf-8")

    denied = _execute_tool(
        "get_code_snippet",
        {"file_path": "module.py", "start_line": 1, "end_line": 1},
        repo_root=tmp_path,
        config=AppConfig(allow_external_code_sharing=False),
    )
    allowed = _execute_tool(
        "get_code_snippet",
        {"file_path": "module.py", "start_line": 1, "end_line": 1},
        repo_root=tmp_path,
        config=AppConfig(allow_external_code_sharing=True),
    )

    assert denied == {"error": "外部代码分享未开启，已拒绝"}
    assert allowed["code"] == "visible"
