from __future__ import annotations

import ast
from pathlib import Path

from schema import ChangedEntity, ChangedFile


def extract_changed_entities(
    changed_files: list[ChangedFile],
    repo_root: Path | None = None,
) -> list[ChangedEntity]:
    """Extract changed Python entities by mapping diff lines onto AST node ranges."""
    repo_root = repo_root or Path.cwd()
    entities: list[ChangedEntity] = []

    for changed_file in changed_files:
        if not changed_file.path.endswith(".py"):
            continue

        source_path = repo_root / changed_file.path
        if not source_path.exists():
            continue

        source = _read_source(source_path)
        if source is None:
            continue

        tree = _parse_source(source)
        if tree is None:
            continue

        changed_line_numbers = {line.line_number for line in changed_file.changed_lines}
        file_entities = _extract_file_entities(tree, changed_file.path)
        entities.extend(_select_changed_entities(file_entities, changed_line_numbers))

    return _dedupe_entities(entities)


def _read_source(source_path: Path) -> str | None:
    try:
        return source_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def _parse_source(source: str) -> ast.Module | None:
    try:
        return ast.parse(source)
    except SyntaxError:
        return None


def _extract_file_entities(tree: ast.Module, file_path: str) -> list[ChangedEntity]:
    entities: list[ChangedEntity] = []

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            entities.append(_entity_from_node(node, "function", node.name, file_path))
        elif isinstance(node, ast.ClassDef):
            entities.append(_entity_from_node(node, "class", node.name, file_path))
            entities.extend(_extract_methods(node, file_path))

    return entities


def _extract_methods(class_node: ast.ClassDef, file_path: str) -> list[ChangedEntity]:
    methods: list[ChangedEntity] = []

    for node in class_node.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            methods.append(
                _entity_from_node(
                    node=node,
                    entity_type="method",
                    name=f"{class_node.name}.{node.name}",
                    file_path=file_path,
                )
            )

    return methods


def _entity_from_node(
    node: ast.AST,
    entity_type: str,
    name: str,
    file_path: str,
) -> ChangedEntity:
    return ChangedEntity(
        name=name,
        entity_type=entity_type,
        file_path=file_path,
        line_number=node.lineno,
        end_line_number=getattr(node, "end_lineno", None),
    )


def _select_changed_entities(
    entities: list[ChangedEntity],
    changed_line_numbers: set[int],
) -> list[ChangedEntity]:
    selected: list[ChangedEntity] = []

    for line_number in changed_line_numbers:
        matches = [entity for entity in entities if _contains_line(entity, line_number)]
        if not matches:
            continue

        # A method line is also inside its class range; keep the most specific hit.
        selected.append(min(matches, key=_entity_span))

    return selected


def _contains_line(entity: ChangedEntity, line_number: int) -> bool:
    end_line_number = entity.end_line_number or entity.line_number
    return entity.line_number <= line_number <= end_line_number


def _entity_span(entity: ChangedEntity) -> int:
    end_line_number = entity.end_line_number or entity.line_number
    return end_line_number - entity.line_number


def _dedupe_entities(entities: list[ChangedEntity]) -> list[ChangedEntity]:
    deduped: list[ChangedEntity] = []
    seen: set[tuple[str, str, str, int]] = set()

    for entity in entities:
        key = (entity.file_path, entity.entity_type, entity.name, entity.line_number)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(entity)

    return deduped
