from __future__ import annotations

import argparse
import ast
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.config import DEFAULT_CONFIG
from impact.call_graph_builder import build_call_graph, find_call_graph_for_entity
from impact.reference_finder import find_references
from report.report_schema import CallGraphEdge
from schema import ChangedEntity


REPO_TARGETS = {
    "django": ("https://github.com/django/django.git", "django"),
    "requests": ("https://github.com/psf/requests.git", "requests"),
}
DEFAULT_TARGET = "django"
DEFAULT_SAMPLE_SIZE = 8
DEFAULT_CALL_GRAPH_ENTITY_SAMPLE_SIZE = 5
DESIGN_ESTIMATE_FILES = 2000
DESIGN_ESTIMATE_SECONDS = 10.0
SMALL_SAMPLE_NOTE = "Previous small-sample probe: psf/requests, 37 Python files, combined measured time 2.308s."


@dataclass(frozen=True)
class RepoScan:
    python_files: list[Path]
    parsed_files: int
    skipped_files: list[str]
    entities: list[ChangedEntity]


@dataclass(frozen=True)
class ReferenceTiming:
    entity: ChangedEntity
    elapsed_seconds: float
    reference_count: int


@dataclass(frozen=True)
class CallGraphEntityTiming:
    entity: ChangedEntity
    elapsed_seconds: float
    caller_count: int
    callee_count: int
    cross_file_caller_count: int


@dataclass(frozen=True)
class CloneTiming:
    performed: bool
    elapsed_seconds: float


def main() -> int:
    args = _parse_args()
    repo_url, repo_name = _resolve_target(args)
    repo_root = args.repo_root or _default_scratch_repo(repo_name)
    report_path = args.output

    clone_timing = _ensure_probe_repo(repo_root, repo_url, args.fresh_clone)

    scan = _scan_repo(repo_root)
    if not scan.entities:
        raise RuntimeError(f"No Python functions or methods found under {repo_root}")

    sampled_entities = _sample_entities(scan.entities, args.sample_size)

    call_graph_start = time.perf_counter()
    call_graph_edges = build_call_graph(repo_root)
    call_graph_seconds = time.perf_counter() - call_graph_start

    call_graph_entities = _select_cross_file_call_graph_entities(
        entities=scan.entities,
        edges=call_graph_edges,
        sample_size=args.call_graph_entity_sample_size,
    )
    call_graph_entity_timings = []
    for entity in call_graph_entities:
        entity_call_graph_start = time.perf_counter()
        result = find_call_graph_for_entity(entity, repo_root)
        elapsed_seconds = time.perf_counter() - entity_call_graph_start
        call_graph_entity_timings.append(
            CallGraphEntityTiming(
                entity=entity,
                elapsed_seconds=elapsed_seconds,
                caller_count=len(result.callers),
                callee_count=len(result.callees),
                cross_file_caller_count=sum(
                    1
                    for caller in result.callers
                    if caller.caller_file != entity.file_path
                ),
            )
        )

    reference_timings = []
    for entity in sampled_entities:
        reference_start = time.perf_counter()
        references = find_references(entity, repo_root)
        elapsed_seconds = time.perf_counter() - reference_start
        reference_timings.append(
            ReferenceTiming(
                entity=entity,
                elapsed_seconds=elapsed_seconds,
                reference_count=len(references),
            )
        )

    report = _render_report(
        repo_root=repo_root,
        repo_url=repo_url,
        clone_timing=clone_timing,
        scan=scan,
        call_graph_seconds=call_graph_seconds,
        call_graph_edge_count=len(call_graph_edges),
        call_graph_entity_timings=call_graph_entity_timings,
        reference_timings=reference_timings,
    )
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(report, encoding="utf-8")

    print(f"Wrote {report_path}")
    return 0


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run a real-world performance probe for call graph and reference analysis.",
    )
    parser.add_argument(
        "--target",
        choices=sorted(REPO_TARGETS),
        default=DEFAULT_TARGET,
        help="Named repository target. Defaults to django; requests is retained for small-sample comparison.",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=None,
        help="Existing local Python repository checkout to analyze.",
    )
    parser.add_argument(
        "--repo-url",
        default=None,
        help="Git URL to clone when --repo-root is not supplied. Overrides --target URL.",
    )
    parser.add_argument(
        "--repo-name",
        default=None,
        help="Scratch directory name to use with --repo-url. Defaults to the selected target name.",
    )
    parser.add_argument(
        "--sample-size",
        type=int,
        default=DEFAULT_SAMPLE_SIZE,
        help="Number of discovered entities to probe with find_references.",
    )
    parser.add_argument(
        "--call-graph-entity-sample-size",
        type=int,
        default=DEFAULT_CALL_GRAPH_ENTITY_SAMPLE_SIZE,
        help="Number of cross-file entities to probe with find_call_graph_for_entity.",
    )
    parser.add_argument(
        "--fresh-clone",
        action="store_true",
        help="Delete and recreate the default scratch checkout before measuring clone time.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "benchmark" / "results" / "perf_probe_report.md",
        help="Markdown report output path.",
    )
    return parser.parse_args()


def _resolve_target(args: argparse.Namespace) -> tuple[str, str]:
    target_url, target_name = REPO_TARGETS[args.target]
    return args.repo_url or target_url, args.repo_name or target_name


def _default_scratch_repo(repo_name: str) -> Path:
    return Path(tempfile.gettempdir()) / "impact-aware-pr-agent-perf" / repo_name


def _ensure_probe_repo(repo_root: Path, repo_url: str, fresh_clone: bool) -> CloneTiming:
    if fresh_clone and (repo_root / ".git").exists():
        shutil.rmtree(repo_root)

    if (repo_root / ".git").exists():
        return CloneTiming(performed=False, elapsed_seconds=0.0)
    if repo_root.exists() and any(repo_root.iterdir()):
        raise RuntimeError(f"{repo_root} exists but is not a git checkout")

    repo_root.parent.mkdir(parents=True, exist_ok=True)
    clone_start = time.perf_counter()
    subprocess.run(
        ["git", "clone", "--depth=1", repo_url, str(repo_root)],
        check=True,
    )
    return CloneTiming(
        performed=True,
        elapsed_seconds=time.perf_counter() - clone_start,
    )


def _scan_repo(repo_root: Path) -> RepoScan:
    python_files = list(_iter_python_files(repo_root))
    parsed_files = 0
    skipped_files: list[str] = []
    entities: list[ChangedEntity] = []

    for path in python_files:
        rel_path = path.relative_to(repo_root).as_posix()
        try:
            source = path.read_text(encoding="utf-8")
            tree = ast.parse(source)
        except (OSError, UnicodeDecodeError, SyntaxError) as exc:
            skipped_files.append(f"{rel_path}: {type(exc).__name__}")
            continue

        parsed_files += 1
        entities.extend(_extract_entities(tree, rel_path))

    return RepoScan(
        python_files=python_files,
        parsed_files=parsed_files,
        skipped_files=skipped_files,
        entities=entities,
    )


def _iter_python_files(repo_root: Path) -> list[Path]:
    return [
        path
        for path in repo_root.rglob("*.py")
        if not any(part in DEFAULT_CONFIG.ignored_dirs for part in path.parts)
    ]


def _extract_entities(tree: ast.Module, file_path: str) -> list[ChangedEntity]:
    entities: list[ChangedEntity] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            entities.append(
                ChangedEntity(
                    name=node.name,
                    entity_type="function",
                    file_path=file_path,
                    line_number=node.lineno,
                    end_line_number=node.end_lineno,
                )
            )
        elif isinstance(node, ast.ClassDef):
            for child in node.body:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    entities.append(
                        ChangedEntity(
                            name=f"{node.name}.{child.name}",
                            entity_type="method",
                            file_path=file_path,
                            line_number=child.lineno,
                            end_line_number=child.end_lineno,
                        )
                    )
    return entities


def _sample_entities(
    entities: list[ChangedEntity],
    sample_size: int,
) -> list[ChangedEntity]:
    if sample_size <= 0:
        return []

    stride = max(1, len(entities) // sample_size)
    sampled = entities[::stride][:sample_size]
    return sampled or entities[:1]


def _select_cross_file_call_graph_entities(
    entities: list[ChangedEntity],
    edges: list[CallGraphEdge],
    sample_size: int,
) -> list[ChangedEntity]:
    if sample_size <= 0:
        return []

    entities_by_file_and_simple_name: dict[tuple[str, str], list[ChangedEntity]] = {}
    for entity in entities:
        simple_name = entity.name.rsplit(".", 1)[-1]
        entities_by_file_and_simple_name.setdefault(
            (entity.file_path, simple_name),
            [],
        ).append(entity)

    cross_file_caller_counts: dict[ChangedEntity, int] = {}
    for edge in edges:
        if edge.callee_file is None or edge.caller_file == edge.callee_file:
            continue
        matches = entities_by_file_and_simple_name.get((edge.callee_file, edge.callee), [])
        if not matches:
            continue
        entity = matches[0]
        cross_file_caller_counts[entity] = cross_file_caller_counts.get(entity, 0) + 1

    ranked_entities = sorted(
        cross_file_caller_counts,
        key=lambda entity: (
            -cross_file_caller_counts[entity],
            entity.file_path,
            entity.name,
        ),
    )
    return ranked_entities[:sample_size]


def _render_report(
    repo_root: Path,
    repo_url: str,
    clone_timing: CloneTiming,
    scan: RepoScan,
    call_graph_seconds: float,
    call_graph_edge_count: int,
    call_graph_entity_timings: list[CallGraphEntityTiming],
    reference_timings: list[ReferenceTiming],
) -> str:
    total_reference_seconds = sum(timing.elapsed_seconds for timing in reference_timings)
    average_reference_seconds = (
        total_reference_seconds / len(reference_timings) if reference_timings else 0.0
    )
    total_entity_call_graph_seconds = sum(
        timing.elapsed_seconds for timing in call_graph_entity_timings
    )
    average_entity_call_graph_seconds = (
        total_entity_call_graph_seconds / len(call_graph_entity_timings)
        if call_graph_entity_timings
        else 0.0
    )
    combined_hot_path_seconds = total_entity_call_graph_seconds + total_reference_seconds
    estimate_conclusion = _estimate_conclusion(combined_hot_path_seconds)
    call_graph_pattern = _call_graph_pattern(call_graph_entity_timings)

    lines = [
        "# Performance Probe Report",
        "",
        "## Repository",
        "",
        f"- Repository: `{repo_root.name}`",
        f"- Source: `{repo_url}`",
        f"- Local path: `{repo_root}`",
        f"- Clone performed this run: {'yes' if clone_timing.performed else 'no, reused existing checkout'}",
        f"- Clone elapsed time: {clone_timing.elapsed_seconds:.3f}s",
        f"- Python files discovered: {len(scan.python_files)}",
        f"- Python files parsed: {scan.parsed_files}",
        f"- Python files skipped by read/parse tolerance: {len(scan.skipped_files)}",
        f"- Entities discovered for sampling: {len(scan.entities)}",
        "",
        "## Build Call Graph Baseline",
        "",
        f"- `build_call_graph(repo_root)`: {call_graph_seconds:.3f}s",
        f"- Call graph edges produced: {call_graph_edge_count}",
        "",
        "## Entity Call Graph Hot Path",
        "",
        f"- `find_call_graph_for_entity(...)` sample count: {len(call_graph_entity_timings)}",
        f"- Total entity call-graph time: {total_entity_call_graph_seconds:.3f}s",
        f"- Average entity call-graph time: {average_entity_call_graph_seconds:.3f}s",
        f"- Observed pattern: {call_graph_pattern}",
        "",
        "| Entity | File | Cross-file callers | Callers | Callees | Time |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]

    for timing in call_graph_entity_timings:
        lines.append(
            "| "
            f"`{timing.entity.name}` | "
            f"`{timing.entity.file_path}` | "
            f"{timing.cross_file_caller_count} | "
            f"{timing.caller_count} | "
            f"{timing.callee_count} | "
            f"{timing.elapsed_seconds:.3f}s |"
        )

    lines.extend(
        [
            "",
            "## Reference Finder Samples",
            "",
            f"- `find_references(...)` sample count: {len(reference_timings)}",
            f"- Total reference-finder time for sample: {total_reference_seconds:.3f}s",
            f"- Average reference-finder time per entity: {average_reference_seconds:.3f}s",
            "",
            "| Entity | File | References | Time |",
            "| --- | --- | ---: | ---: |",
        ]
    )

    for timing in reference_timings:
        lines.append(
            "| "
            f"`{timing.entity.name}` | "
            f"`{timing.entity.file_path}` | "
            f"{timing.reference_count} | "
            f"{timing.elapsed_seconds:.3f}s |"
        )

    lines.extend(
        [
            "",
            "## Design Estimate Check",
            "",
            f"- Design-doc assumption under review: about {DESIGN_ESTIMATE_SECONDS:.0f}s for ~{DESIGN_ESTIMATE_FILES} Python files.",
            f"- This run measured {len(scan.python_files)} Python files with real repository code.",
            f"- Single `build_call_graph(repo_root)` baseline: {call_graph_seconds:.3f}s.",
            f"- Five entity-level `find_call_graph_for_entity(...)` calls: {total_entity_call_graph_seconds:.3f}s total, {average_entity_call_graph_seconds:.3f}s average.",
            f"- Eight `find_references(...)` calls: {total_reference_seconds:.3f}s total, {average_reference_seconds:.3f}s average.",
            f"- Combined hot-path measured time for these samples: {combined_hot_path_seconds:.3f}s.",
            f"- Conclusion: {estimate_conclusion}.",
            "",
            "## Small-Sample Contrast",
            "",
            f"- {SMALL_SAMPLE_NOTE}",
            "- This rerun uses the Django target by default so the result is based on a thousand-file-scale repository rather than the previous small sample.",
        ]
    )

    if scan.skipped_files:
        lines.extend(["", "## Skipped Files", ""])
        lines.extend(f"- `{item}`" for item in scan.skipped_files)

    lines.append("")
    return "\n".join(lines)


def _estimate_conclusion(combined_hot_path_seconds: float) -> str:
    if combined_hot_path_seconds > DESIGN_ESTIMATE_SECONDS * 1.3:
        return "original estimate is optimistic for this measured hot path"
    if combined_hot_path_seconds < DESIGN_ESTIMATE_SECONDS * 0.7:
        return "original estimate is conservative for this measured hot path"
    return "original estimate is reasonable for this measured hot path"


def _call_graph_pattern(timings: list[CallGraphEntityTiming]) -> str:
    if len(timings) < 2:
        return "not enough samples to compare repeated calls"

    elapsed = [timing.elapsed_seconds for timing in timings]
    first = elapsed[0]
    later_average = sum(elapsed[1:]) / (len(elapsed) - 1)
    minimum = min(elapsed)
    maximum = max(elapsed)

    if first > 0 and later_average < first * 0.7:
        return "later calls are materially faster than the first call"
    if minimum > 0 and maximum / minimum <= 1.3:
        return "all sampled calls are similar in cost, consistent with repeated full-repository scans"
    return "sampled calls vary materially; inspect per-entity timings rather than relying on the average"


if __name__ == "__main__":
    raise SystemExit(main())
