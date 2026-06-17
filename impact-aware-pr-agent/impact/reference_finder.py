from __future__ import annotations

from pathlib import Path

from app.config import DEFAULT_CONFIG
from report.report_schema import Reference


def find_references(entity_name: str, repo_root: Path) -> list[Reference]:
    references: list[Reference] = []

    for path in _iter_searchable_files(repo_root):
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except UnicodeDecodeError:
            continue

        for index, line in enumerate(lines, start=1):
            if entity_name in line:
                references.append(
                    Reference(
                        file_path=path.relative_to(repo_root).as_posix(),
                        line_number=index,
                        line=line.strip(),
                    )
                )

    return references


def _iter_searchable_files(repo_root: Path) -> list[Path]:
    files: list[Path] = []

    for path in repo_root.rglob("*"):
        if path.is_dir():
            continue
        if any(part in DEFAULT_CONFIG.ignored_dirs for part in path.parts):
            continue
        if path.suffix in {".pyc", ".png", ".jpg", ".jpeg", ".gif", ".zip"}:
            continue
        files.append(path)

    return files
