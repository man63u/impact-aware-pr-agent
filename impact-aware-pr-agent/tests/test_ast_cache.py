from __future__ import annotations

import ast

from impact.ast_cache import get_parsed_module


def test_get_parsed_module_reuses_cached_parse_for_unchanged_file(tmp_path, monkeypatch):
    path = tmp_path / "module.py"
    path.write_text("value = 1\n", encoding="utf-8")
    original_parse = ast.parse
    calls = 0

    def spy_parse(*args, **kwargs):
        nonlocal calls
        calls += 1
        return original_parse(*args, **kwargs)

    monkeypatch.setattr(ast, "parse", spy_parse)

    first = get_parsed_module(path)
    second = get_parsed_module(path)

    assert first is second
    assert calls == 1


def test_get_parsed_module_invalidates_cache_when_file_changes(tmp_path, monkeypatch):
    path = tmp_path / "module.py"
    path.write_text("value = 1\n", encoding="utf-8")
    original_parse = ast.parse
    calls = 0

    def spy_parse(*args, **kwargs):
        nonlocal calls
        calls += 1
        return original_parse(*args, **kwargs)

    monkeypatch.setattr(ast, "parse", spy_parse)

    first = get_parsed_module(path)
    path.write_text("value = 2\n", encoding="utf-8")
    second = get_parsed_module(path)

    assert first is not second
    assert calls == 2


def test_get_parsed_module_returns_none_for_syntax_error(tmp_path):
    path = tmp_path / "broken.py"
    path.write_text("def nope(:\n", encoding="utf-8")

    assert get_parsed_module(path) is None


def test_get_parsed_module_returns_none_for_missing_file(tmp_path):
    assert get_parsed_module(tmp_path / "missing.py") is None
