from __future__ import annotations

import re

from app.config import DEFAULT_CONFIG
from schema import ChangedFile


TEST_FILE_RE = re.compile(r"(^|/)(test_[^/]+\.py|[^/]+_test\.py)$")


def find_high_risk_files(changed_files: list[ChangedFile]) -> dict[str, list[str]]:
    """Return changed files mapped to all matched high-risk path keywords."""
    high_risk_files: dict[str, list[str]] = {}

    for changed_file in changed_files:
        path_lower = changed_file.path.lower()
        matched_keywords = [
            keyword
            for keyword in DEFAULT_CONFIG.high_risk_path_keywords
            if keyword in path_lower
        ]
        if matched_keywords:
            high_risk_files[changed_file.path] = matched_keywords

    return high_risk_files


def find_test_coverage_gaps(
    changed_files: list[ChangedFile],
    related_tests_by_file: dict[str, list[str]],
) -> list[str]:
    """Return changed Python source files with existing tests omitted from this diff."""
    source_files = [
        changed_file.path
        for changed_file in changed_files
        if _is_changed_python_file(changed_file) and not is_test_file(changed_file.path)
    ]
    has_test_change = any(is_test_file(changed_file.path) for changed_file in changed_files)

    if source_files and not has_test_change:
        return [
            path
            for path in source_files
            if related_tests_by_file.get(path)
        ]
    return []


def is_test_file(path: str) -> bool:
    return TEST_FILE_RE.search(path) is not None


def _is_changed_python_file(changed_file: ChangedFile) -> bool:
    return changed_file.path.endswith(".py") and bool(changed_file.changed_lines)
