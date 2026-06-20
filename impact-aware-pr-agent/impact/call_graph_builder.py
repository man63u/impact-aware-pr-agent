from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path

from app.config import DEFAULT_CONFIG
from report.report_schema import CallGraphEdge, CallGraphResult
from schema import ChangedEntity


@dataclass(frozen=True)
class _Definition:
    name: str
    simple_name: str
    file_path: str
    node: ast.AST
    class_name: str | None = None


def build_call_graph(repo_root: Path) -> list[CallGraphEdge]:
    definitions = _collect_definitions(repo_root)
    by_name = _group_definitions_by_name(definitions)
    by_simple_name = _group_definitions_by_simple_name(definitions)
    edges: list[CallGraphEdge] = []

    for definition in definitions:
        for call in _iter_calls(definition.node):
            callee_name, is_unresolved_attribute = _extract_callee_name(call, definition)
            if callee_name is None:
                continue

            callee_file, confidence = _resolve_callee(
                callee_name=callee_name,
                is_unresolved_attribute=is_unresolved_attribute,
                by_name=by_name,
                by_simple_name=by_simple_name,
            )
            edges.append(
                CallGraphEdge(
                    caller=definition.name,
                    callee=callee_name,
                    caller_file=definition.file_path,
                    callee_file=callee_file,
                    line_number=call.lineno,
                    confidence=confidence,
                )
            )

    return edges


def find_call_graph_for_entity(entity: ChangedEntity, repo_root: Path) -> CallGraphResult:
    edges = build_call_graph(repo_root)
    entity_simple_name = entity.name.rsplit(".", 1)[-1]

    callers = [
        edge
        for edge in edges
        if edge.callee == entity.name or edge.callee == entity_simple_name
    ]
    callees = [edge for edge in edges if edge.caller == entity.name]

    return CallGraphResult(changed_entity=entity, callers=callers, callees=callees)


def _collect_definitions(repo_root: Path) -> list[_Definition]:
    definitions: list[_Definition] = []

    for path in _iter_python_files(repo_root):
        source = _read_source(path)
        if source is None:
            continue

        tree = _parse_source(source)
        if tree is None:
            continue

        rel_path = path.relative_to(repo_root).as_posix()
        definitions.extend(_extract_definitions_from_tree(tree, rel_path))

    return definitions


def _extract_definitions_from_tree(tree: ast.Module, file_path: str) -> list[_Definition]:
    definitions: list[_Definition] = []

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            definitions.append(
                _Definition(
                    name=node.name,
                    simple_name=node.name,
                    file_path=file_path,
                    node=node,
                )
            )
        elif isinstance(node, ast.ClassDef):
            definitions.extend(_extract_method_definitions(node, file_path))

    return definitions


def _extract_method_definitions(class_node: ast.ClassDef, file_path: str) -> list[_Definition]:
    definitions: list[_Definition] = []

    for node in class_node.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            definitions.append(
                _Definition(
                    name=f"{class_node.name}.{node.name}",
                    simple_name=node.name,
                    file_path=file_path,
                    node=node,
                    class_name=class_node.name,
                )
            )

    return definitions


def _iter_calls(node: ast.AST) -> list[ast.Call]:
    calls: list[ast.Call] = []

    class CallVisitor(ast.NodeVisitor):
        def visit_Call(self, call_node: ast.Call) -> None:
            calls.append(call_node)
            self.generic_visit(call_node)

        def visit_FunctionDef(self, nested_node: ast.FunctionDef) -> None:
            if nested_node is not node:
                return
            self.generic_visit(nested_node)

        def visit_AsyncFunctionDef(self, nested_node: ast.AsyncFunctionDef) -> None:
            if nested_node is not node:
                return
            self.generic_visit(nested_node)

        def visit_ClassDef(self, nested_node: ast.ClassDef) -> None:
            return

    CallVisitor().visit(node)
    return calls


def _extract_callee_name(
    call: ast.Call,
    current_definition: _Definition,
) -> tuple[str | None, bool]:
    func = call.func

    if isinstance(func, ast.Name):
        return func.id, False

    if isinstance(func, ast.Attribute):
        if _is_self_attribute(func) and current_definition.class_name is not None:
            return f"{current_definition.class_name}.{func.attr}", False
        return func.attr, True

    return None, False


def _is_self_attribute(func: ast.Attribute) -> bool:
    return isinstance(func.value, ast.Name) and func.value.id == "self"


def _resolve_callee(
    callee_name: str,
    is_unresolved_attribute: bool,
    by_name: dict[str, list[_Definition]],
    by_simple_name: dict[str, list[_Definition]],
) -> tuple[str | None, float]:
    exact_matches = by_name.get(callee_name, [])
    if len(exact_matches) == 1:
        return exact_matches[0].file_path, 1.0
    if len(exact_matches) > 1:
        return None, 0.7

    simple_matches = by_simple_name.get(callee_name.rsplit(".", 1)[-1], [])
    if len(simple_matches) == 1:
        return simple_matches[0].file_path, 1.0
    if len(simple_matches) > 1:
        return None, 0.7

    if is_unresolved_attribute:
        return None, 0.5
    return None, 0.7


def _group_definitions_by_name(definitions: list[_Definition]) -> dict[str, list[_Definition]]:
    grouped: dict[str, list[_Definition]] = {}
    for definition in definitions:
        grouped.setdefault(definition.name, []).append(definition)
    return grouped


def _group_definitions_by_simple_name(
    definitions: list[_Definition],
) -> dict[str, list[_Definition]]:
    grouped: dict[str, list[_Definition]] = {}
    for definition in definitions:
        grouped.setdefault(definition.simple_name, []).append(definition)
    return grouped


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
