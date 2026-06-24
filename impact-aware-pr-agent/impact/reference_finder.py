from __future__ import annotations

import asyncio
import ast
from pathlib import Path

from app.config import DEFAULT_CONFIG
from schema import ChangedEntity, Reference


def find_references(entity: ChangedEntity, repo_root: Path) -> list[Reference]:
    """Find real usages of a changed entity via AST identifier matching.

    Limited to Python source so docs, diffs, and other prose can't inflate
    impact, and the entity's own definition line is excluded so it isn't
    counted as a reference to itself.
    """
    references: list[Reference] = []
    simple_name = entity.name.rsplit(".", 1)[-1]

    for path in _iter_python_files(repo_root):
        source = _read_source(path)
        if source is None:
            continue

        tree = _parse_source(source)
        if tree is None:
            continue

        rel_path = path.relative_to(repo_root).as_posix()
        lines = source.splitlines()
        is_defining_file = rel_path == entity.file_path
        imported_names = _extract_from_imports(tree)

        for node in ast.walk(tree):
            line_number = _matched_usage_line(node, simple_name)
            if line_number is None:
                continue
            if not _matches_entity_binding(node, simple_name, entity.file_path, imported_names):
                continue
            if is_defining_file and _within_definition(entity, line_number):
                continue

            references.append(
                Reference(
                    file_path=rel_path,
                    line_number=line_number,
                    line=lines[line_number - 1].strip() if line_number <= len(lines) else "",
                )
            )

    return references


async def find_references_async(
    entity: ChangedEntity,
    repo_root: Path,
) -> list[Reference]:
    return await asyncio.to_thread(find_references, entity, repo_root)


def _extract_from_imports(tree: ast.Module) -> dict[str, tuple[str, str]]:
    """Map local names from ``from module import name`` to a likely file path."""
    imports: dict[str, tuple[str, str]] = {}
    for node in tree.body:
        if not isinstance(node, ast.ImportFrom) or node.level or not node.module:
            continue
        module_path = f"{node.module.replace('.', '/')}.py"
        for alias in node.names:
            if alias.name != "*":
                imports[alias.asname or alias.name] = (module_path, alias.name)
    return imports


def _matches_entity_binding(
    node: ast.AST,
    simple_name: str,
    entity_file_path: str,
    imported_names: dict[str, tuple[str, str]],
) -> bool:
    """Exclude a name usage that is explicitly imported from another file."""
    if not isinstance(node, ast.Name) or node.id != simple_name:
        return True
    imported_target = imported_names.get(node.id)
    return imported_target is None or imported_target == (entity_file_path, simple_name)


def _matched_usage_line(node: ast.AST, simple_name: str) -> int | None:
    if isinstance(node, ast.Name) and node.id == simple_name:
        return node.lineno
    if isinstance(node, ast.Attribute) and node.attr == simple_name:
        return node.lineno
    return None


def _within_definition(entity: ChangedEntity, line_number: int) -> bool:
    end_line_number = entity.end_line_number or entity.line_number
    return entity.line_number <= line_number <= end_line_number


def _iter_python_files(repo_root: Path) -> list[Path]:
    files: list[Path] = []

    for path in repo_root.rglob("*.py"):
        if any(part in DEFAULT_CONFIG.ignored_dirs for part in path.parts):
            continue
        files.append(path)

    return files


def _read_source(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def _parse_source(source: str) -> ast.Module | None:
    try:
        return ast.parse(source)
    except SyntaxError:
        return None
