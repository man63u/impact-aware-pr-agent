from __future__ import annotations

import re

from report.report_schema import ChangedEntity, ChangedFile


ENTITY_RE = re.compile(r"^\s*(def|class)\s+([A-Za-z_][A-Za-z0-9_]*)")


def extract_changed_entities(changed_files: list[ChangedFile]) -> list[ChangedEntity]:
    """Extract Python functions/classes from changed lines using a small MVP regex."""
    entities: list[ChangedEntity] = []

    for changed_file in changed_files:
        if not changed_file.path.endswith(".py"):
            continue

        for line in changed_file.changed_lines:
            match = ENTITY_RE.match(line.content)
            if not match:
                continue

            kind, name = match.groups()
            entity_type = "function" if kind == "def" else "class"
            entities.append(
                ChangedEntity(
                    name=name,
                    entity_type=entity_type,
                    file_path=changed_file.path,
                    line_number=line.line_number,
                )
            )

    return entities
