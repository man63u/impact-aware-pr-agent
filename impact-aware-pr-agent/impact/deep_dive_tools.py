from __future__ import annotations

from pathlib import Path
from typing import Any


def execute_get_code_snippet(
    *,
    repo_root: Path,
    file_path: str,
    start_line: int,
    end_line: int,
    allow_external_sharing: bool = False,
) -> dict[str, Any]:
    if not allow_external_sharing:
        return {"error": "外部代码分享未开启，已拒绝"}

    root = repo_root.resolve()
    target = (root / file_path).resolve()
    try:
        target.relative_to(root)
    except ValueError:
        return {"error": "路径越权，已拒绝"}

    if start_line < 1 or end_line < start_line:
        return {"error": "行号范围无效"}

    try:
        lines = target.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return {"error": "文件不存在"}
    except OSError as exc:
        return {"error": f"读取文件失败: {exc}"}

    snippet = "\n".join(lines[start_line - 1 : end_line])
    return {
        "file_path": file_path,
        "start_line": start_line,
        "end_line": end_line,
        "code": snippet,
    }


def execute_get_call_graph_neighbors(*args: Any, **kwargs: Any) -> dict[str, Any]:
    return {"error": "调用图邻居工具尚未实现"}
