from __future__ import annotations

from pathlib import Path


def find_related_tests(changed_file_path: str, repo_root: Path) -> list[str]:
    changed_path = Path(changed_file_path)
    stem = changed_path.stem

    candidates = [
        repo_root / "tests" / f"test_{stem}.py",
        repo_root / changed_path.parent / f"test_{stem}.py",
    ]

    found: list[str] = []
    for candidate in candidates:
        if candidate.exists():
            found.append(candidate.relative_to(repo_root).as_posix())

    return sorted(set(found))
