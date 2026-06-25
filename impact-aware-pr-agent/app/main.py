from __future__ import annotations

import argparse
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from impact.call_graph_builder import find_call_graph_for_entity
from impact.diff_parser import parse_diff
from impact.entity_extractor import extract_changed_entities
from impact.evidence_builder import build_evidence
from impact.high_risk_collector import collect_high_risk_evidence
from impact.reference_finder import find_references
from impact.related_file_finder import find_related_tests
from impact.router import route_collectors
from impact.risk_scorer import score_entities
from impact.signal_rules import find_high_risk_files, find_test_coverage_gaps
from impact.test_coverage_collector import collect_test_coverage_evidence
from report.markdown_renderer import render_markdown_report
from report.report_schema import ReviewReport, RiskResult

try:
    from impact.llm_reviewer import review_entity
except ImportError:
    review_entity = None


class NullReviewerClient:
    """Placeholder client that lets reviewer code use its fallback path."""

    def review(self, *args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("LLM review client is not configured.")


def generate_review_report(
    diff_text: str,
    repo_root: Path | None = None,
    *,
    enable_llm_review: bool = False,
    reviewer_client: Any | None = None,
) -> ReviewReport:
    repo_root = repo_root or Path.cwd()

    changed_files = parse_diff(diff_text)
    decision = route_collectors(changed_files)
    collectors_to_run = decision.collectors_to_run
    run_legacy_python_analysis = "legacy_python_analysis" in collectors_to_run
    changed_entities = (
        extract_changed_entities(changed_files, repo_root=repo_root)
        if run_legacy_python_analysis
        else []
    )

    references_by_entity = {
        entity.name: find_references(entity, repo_root) for entity in changed_entities
    } if run_legacy_python_analysis else {}
    related_tests_by_file = {
        changed_file.path: find_related_tests(changed_file.path, repo_root)
        for changed_file in changed_files
    } if run_legacy_python_analysis else {}

    legacy_evidence_items = (
        build_evidence(
            changed_entities=changed_entities,
            references_by_entity=references_by_entity,
            related_tests_by_file=related_tests_by_file,
        )
        if run_legacy_python_analysis
        else []
    )
    high_risk_evidence_items = (
        collect_high_risk_evidence(
            changed_entities=changed_entities,
            high_risk_files=find_high_risk_files(changed_files),
        )
        if "high_risk_domain" in collectors_to_run
        else []
    )
    test_coverage_evidence_items = (
        collect_test_coverage_evidence(
            changed_entities=changed_entities,
            gap_files=find_test_coverage_gaps(changed_files, related_tests_by_file),
        )
        if "test_coverage" in collectors_to_run
        else []
    )
    evidence_items = sorted(
        legacy_evidence_items + high_risk_evidence_items + test_coverage_evidence_items,
        key=lambda evidence: (
            evidence.changed_entity.file_path,
            evidence.changed_entity.line_number,
        ),
    )
    risk_results = score_entities(evidence_items)
    call_graph_results = [
        find_call_graph_for_entity(entity, repo_root) for entity in changed_entities
    ] if "call_graph" in collectors_to_run else []
    review_comments = (
        _build_review_comments(
            risk_results=risk_results,
            evidence_items=evidence_items,
            client=reviewer_client or NullReviewerClient(),
            repo_root=repo_root,
        )
        if enable_llm_review
        else []
    )

    report = ReviewReport(
        changed_files=changed_files,
        changed_entities=changed_entities,
        evidence=evidence_items,
        risks=risk_results,
        call_graph=call_graph_results,
        router_routes=decision.routes,
    )
    report.review_comments = review_comments
    return report


def _build_review_comments(
    *,
    risk_results: list[RiskResult],
    evidence_items: list[Any],
    client: Any,
    repo_root: Path,
) -> list[Any]:
    review_comments: list[Any] = []

    for risk_result in risk_results:
        entity = risk_result.changed_entity
        entity_evidence = [
            evidence for evidence in evidence_items if evidence.changed_entity == entity
        ]
        if risk_result.risk_level == "low":
            review_comments.append(_make_review_comment("skipped_low_risk", risk_result))
            continue

        if review_entity is None:
            review_comments.append(_make_review_comment("fallback", risk_result))
            continue

        try:
            comment = review_entity(
                entity,
                entity_evidence,
                risk_result,
                client,
                max_retries=1,
                repo_root=repo_root,
                known_call_graph_names=None,
            )
        except Exception:
            comment = _make_review_comment("fallback", risk_result)
        review_comments.append(comment)

    return review_comments


def _make_review_comment(source: str, risk_result: RiskResult) -> Any:
    return SimpleNamespace(
        source=source,
        changed_entity=risk_result.changed_entity,
        risk_result=risk_result,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate an impact-aware PR review report.")
    parser.add_argument("--diff-file", required=True, help="Path to a local git diff file.")
    parser.add_argument(
        "--repo-root",
        default=".",
        help="Repository root used for reference and related-test discovery.",
    )
    parser.add_argument(
        "--enable-llm-review",
        action="store_true",
        help="Enable LLM-backed review comments. Disabled by default to avoid API calls.",
    )
    args = parser.parse_args()

    diff_path = Path(args.diff_file)
    diff_text = diff_path.read_text(encoding="utf-8")
    report = generate_review_report(
        diff_text=diff_text,
        repo_root=Path(args.repo_root),
        enable_llm_review=args.enable_llm_review,
    )
    print(render_markdown_report(report))


if __name__ == "__main__":
    main()
