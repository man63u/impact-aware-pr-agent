from __future__ import annotations

import re

from report.report_schema import ChangedFile, ChangedLine


HUNK_RE = re.compile(r"@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def parse_diff(diff_text: str) -> list[ChangedFile]:
    """Parse a unified git diff into changed files and added-side changed lines."""
    changed_files: list[ChangedFile] = []
    current_file: ChangedFile | None = None
    new_line_number: int | None = None

    for raw_line in diff_text.splitlines():
        if raw_line.startswith("diff --git "):
            current_file = None
            new_line_number = None
            continue

        if raw_line.startswith("+++ "):
            path = _normalize_diff_path(raw_line[4:])
            if path != "/dev/null":
                current_file = ChangedFile(path=path)
                changed_files.append(current_file)
            continue

        hunk_match = HUNK_RE.match(raw_line)
        if hunk_match:
            new_line_number = int(hunk_match.group(1))
            continue

        if current_file is None or new_line_number is None:
            continue

        if raw_line.startswith("+") and not raw_line.startswith("+++"):
            current_file.changed_lines.append(
                ChangedLine(line_number=new_line_number, content=raw_line[1:])
            )
            new_line_number += 1
        elif raw_line.startswith("-") and not raw_line.startswith("---"):
            # Removed lines do not advance the new-file line number.
            continue
        else:
            new_line_number += 1

    return changed_files


def _normalize_diff_path(path: str) -> str:
    path = path.strip()
    if path.startswith("b/") or path.startswith("a/"):
        return path[2:]
    return path
