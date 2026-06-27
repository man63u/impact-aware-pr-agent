from __future__ import annotations

from impact.deep_dive_tools import execute_get_code_snippet


def test_get_code_snippet_rejects_when_external_sharing_disabled(tmp_path):
    path = tmp_path / "module.py"
    path.write_text("secret = 'nope'\n", encoding="utf-8")

    result = execute_get_code_snippet(
        repo_root=tmp_path,
        file_path="module.py",
        start_line=1,
        end_line=1,
        allow_external_sharing=False,
    )

    assert result == {"error": "外部代码分享未开启，已拒绝"}


def test_get_code_snippet_does_not_read_file_when_external_sharing_disabled(tmp_path, monkeypatch):
    path = tmp_path / "module.py"
    path.write_text("secret = 'nope'\n", encoding="utf-8")
    read_calls = 0

    def fail_if_read(*args, **kwargs):
        nonlocal read_calls
        read_calls += 1
        raise AssertionError("file should not be read")

    monkeypatch.setattr("pathlib.Path.read_text", fail_if_read)

    result = execute_get_code_snippet(
        repo_root=tmp_path,
        file_path="module.py",
        start_line=1,
        end_line=1,
        allow_external_sharing=False,
    )

    assert result == {"error": "外部代码分享未开启，已拒绝"}
    assert read_calls == 0


def test_get_code_snippet_reads_content_when_external_sharing_enabled(tmp_path):
    path = tmp_path / "module.py"
    path.write_text("one\nkeep\nthree\n", encoding="utf-8")

    result = execute_get_code_snippet(
        repo_root=tmp_path,
        file_path="module.py",
        start_line=2,
        end_line=2,
        allow_external_sharing=True,
    )

    assert result == {"file_path": "module.py", "start_line": 2, "end_line": 2, "code": "keep"}


def test_get_code_snippet_blocks_path_escape_when_external_sharing_enabled(tmp_path):
    outside = tmp_path.parent / "outside.py"
    outside.write_text("outside\n", encoding="utf-8")

    result = execute_get_code_snippet(
        repo_root=tmp_path,
        file_path="../outside.py",
        start_line=1,
        end_line=1,
        allow_external_sharing=True,
    )

    assert "error" in result
