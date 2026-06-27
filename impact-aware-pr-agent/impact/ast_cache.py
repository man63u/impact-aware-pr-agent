from __future__ import annotations

import ast
import hashlib
from pathlib import Path


_CACHE: dict[Path, tuple[str, ast.Module]] = {}


def get_parsed_module(path: Path) -> ast.Module | None:
    """Return a cached AST module for an unchanged Python file."""
    try:
        content = path.read_text(encoding="utf-8")
    except (FileNotFoundError, OSError, UnicodeDecodeError):
        return None

    cache_key = hashlib.sha256(content.encode("utf-8")).hexdigest()
    resolved_path = path.resolve()
    cached = _CACHE.get(resolved_path)
    if cached is not None and cached[0] == cache_key:
        return cached[1]

    try:
        module = ast.parse(content, filename=str(path))
    except SyntaxError:
        _CACHE.pop(resolved_path, None)
        return None

    _CACHE[resolved_path] = (cache_key, module)
    return module
