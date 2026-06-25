from __future__ import annotations

from collections import Counter

from report.report_schema import ReviewReport
from schema import CollectorRoute

COMMENT_SOURCES = ("llm", "fallback", "skipped_low_risk")


def render_markdown_report(report: ReviewReport) -> str:
    lines: list[str] = [
        "# Impact-Aware PR Review Report",
        "",
        "## Summary",
        f"- Changed files: {len(report.changed_files)}",
        f"- Changed entities: {len(report.changed_entities)}",
        f"- Evidence items: {len(report.evidence)}",
    ]
    _append_router_decision(lines, report.router_routes)
    lines.extend(["", "## Changed Entities"])

    if report.changed_entities:
        for entity in report.changed_entities:
            end_line = f"-{entity.end_line_number}" if entity.end_line_number else ""
            lines.append(
                f"- `{entity.entity_type}` `{entity.name}` in `{entity.file_path}:{entity.line_number}{end_line}`"
            )
    else:
        lines.append("- No Python functions/classes detected in changed lines.")

    lines.extend(["", "## Impact Scope"])
    for evidence in report.evidence:
        reference_files = sorted({reference.file_path for reference in evidence.referenced_by})
        if reference_files:
            lines.append(f"- `{evidence.changed_entity.name}` referenced by: {', '.join(reference_files)}")
        else:
            lines.append(f"- `{evidence.changed_entity.name}` has no references found in repository text search.")

    lines.extend(["", "## Call Graph"])
    if report.call_graph:
        for result in report.call_graph:
            lines.append(f"### `{result.changed_entity.name}`")
            lines.append("")
            lines.append("Called by:")
            if result.callers:
                for edge in result.callers:
                    lines.append(f"- `{edge.caller}` in `{edge.caller_file}:{edge.line_number}`")
            else:
                lines.append("- No direct callers found.")

            lines.append("")
            lines.append("Calls:")
            if result.callees:
                for edge in result.callees:
                    callee_file = f" in `{edge.callee_file}`" if edge.callee_file else ""
                    lines.append(f"- `{edge.callee}`{callee_file} from `{edge.caller_file}:{edge.line_number}`")
            else:
                lines.append("- No direct callees found.")
    else:
        lines.append("- No call graph information available.")

    lines.extend(["", "## Evidence"])
    for evidence in report.evidence:
        lines.append(f"### `{evidence.changed_entity.name}`")
        lines.append(f"- Changed file: `{evidence.changed_file}` (source: `{evidence.source}`)")
        if evidence.referenced_by:
            lines.append("- References:")
            for reference in evidence.referenced_by[:10]:
                lines.append(
                    f"  - `{reference.file_path}:{reference.line_number}` `{reference.line}`"
                )
        else:
            lines.append("- References: none found")

        if evidence.related_tests:
            lines.append(f"- Related tests: {', '.join(f'`{test}`' for test in evidence.related_tests)}")
        else:
            lines.append("- Related tests: none found")

        if evidence.missing_test_warning:
            lines.append("- Warning: missing related test coverage.")

    lines.extend(["", "## Risk Assessment"])
    if report.risks:
        for risk in report.risks:
            lines.append(
                f"- `{risk.changed_entity.name}`: {risk.risk_score}/100 ({risk.risk_level})"
            )
    else:
        lines.append("- No changed entities to score.")

    lines.extend(["", "## Suggestions"])
    if any(evidence.missing_test_warning for evidence in report.evidence):
        lines.append("- Add or update related tests for changed entities without test coverage.")
    if any(risk.risk_level in {"medium", "high"} for risk in report.risks):
        lines.append("- Review referenced files to confirm callers still satisfy the changed contract.")
    if not report.evidence:
        lines.append("- Expand diff/entity extraction when non-Python or non-symbol changes need review.")

    _append_review_comment_source_distribution(lines, report)

    return "\n".join(lines).rstrip() + "\n"


def _append_router_decision(lines: list[str], routes: list[CollectorRoute]) -> None:
    lines.extend(["", "## Router Decision"])

    if not routes:
        lines.append("- No router decision available.")
        return

    for route in routes:
        status = "enabled" if route.enabled else "disabled"
        lines.append(f"- `{route.collector_name}`: {status}")

        if route.enabled:
            for signal in route.matched_signals[:10]:
                lines.append(f"  - {signal}")
            extra_count = len(route.matched_signals) - 10
            if extra_count > 0:
                lines.append(f"  - ... and {extra_count} more signals")
        else:
            lines.append(f"  - skip reason: {route.skip_reason}")


def _append_review_comment_source_distribution(lines: list[str], report: ReviewReport) -> None:
    source_counts = Counter(
        comment.source
        for comment in getattr(report, "review_comments", [])
    )

    lines.extend(["", "## LLM Comment Source Distribution"])
    for source in COMMENT_SOURCES:
        lines.append(f"- {source}: {source_counts[source]}")
