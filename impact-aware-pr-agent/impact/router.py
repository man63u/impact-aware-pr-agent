from __future__ import annotations

from dataclasses import dataclass, field

from schema import ChangedFile


@dataclass(frozen=True)
class AnalysisRoute:
    run_entity_extractor: bool
    run_reference_finder: bool
    run_related_file_finder: bool
    run_call_graph: bool
    run_evidence_builder: bool
    run_risk_scorer: bool
    reasons: list[str] = field(default_factory=list)


def route_collectors(changed_files: list[ChangedFile]) -> AnalysisRoute:
    """Choose collectors from diff metadata without running analysis itself."""
    has_changed_lines = any(changed_file.changed_lines for changed_file in changed_files)
    python_files = [changed_file for changed_file in changed_files if changed_file.path.endswith(".py")]

    if not changed_files:
        return _skip_all("No changed files found in diff.")

    if not has_changed_lines:
        return _skip_all("No added or modified lines found in diff.")

    if not python_files:
        return _skip_all("No Python files changed; Python AST collectors skipped.")

    return AnalysisRoute(
        run_entity_extractor=True,
        run_reference_finder=True,
        run_related_file_finder=True,
        run_call_graph=True,
        run_evidence_builder=True,
        run_risk_scorer=True,
        reasons=[f"Python files changed: {len(python_files)}"],
    )


def _skip_all(reason: str) -> AnalysisRoute:
    return AnalysisRoute(
        run_entity_extractor=False,
        run_reference_finder=False,
        run_related_file_finder=False,
        run_call_graph=False,
        run_evidence_builder=False,
        run_risk_scorer=False,
        reasons=[reason],
    )
