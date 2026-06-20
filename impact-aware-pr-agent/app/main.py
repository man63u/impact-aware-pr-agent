from __future__ import annotations

import argparse
from pathlib import Path

from impact.call_graph_builder import find_call_graph_for_entity
from impact.diff_parser import parse_diff
from impact.entity_extractor import extract_changed_entities
from impact.evidence_builder import build_evidence
from impact.reference_finder import find_references
from impact.related_file_finder import find_related_tests
from impact.router import route_collectors
from impact.risk_scorer import score_evidence
from report.markdown_renderer import render_markdown_report
from report.report_schema import ReviewReport


def generate_review_report(diff_text: str, repo_root: Path | None = None) -> ReviewReport:
    repo_root = repo_root or Path.cwd()

    changed_files = parse_diff(diff_text)
    route = route_collectors(changed_files)
    changed_entities = (
        extract_changed_entities(changed_files, repo_root=repo_root)
        if route.run_entity_extractor
        else []
    )

    references_by_entity = {
        entity.name: find_references(entity, repo_root) for entity in changed_entities
    } if route.run_reference_finder else {}
    related_tests_by_file = {
        changed_file.path: find_related_tests(changed_file.path, repo_root)
        for changed_file in changed_files
    } if route.run_related_file_finder else {}

    evidence_items = (
        build_evidence(
            changed_entities=changed_entities,
            references_by_entity=references_by_entity,
            related_tests_by_file=related_tests_by_file,
        )
        if route.run_evidence_builder
        else []
    )
    risk_results = (
        [score_evidence(evidence) for evidence in evidence_items]
        if route.run_risk_scorer
        else []
    )
    call_graph_results = [
        find_call_graph_for_entity(entity, repo_root) for entity in changed_entities
    ] if route.run_call_graph else []

    return ReviewReport(
        changed_files=changed_files,
        changed_entities=changed_entities,
        evidence=evidence_items,
        risks=risk_results,
        call_graph=call_graph_results,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate an impact-aware PR review report.")
    parser.add_argument("--diff-file", required=True, help="Path to a local git diff file.")
    parser.add_argument(
        "--repo-root",
        default=".",
        help="Repository root used for reference and related-test discovery.",
    )
    args = parser.parse_args()

    diff_path = Path(args.diff_file)
    diff_text = diff_path.read_text(encoding="utf-8")
    report = generate_review_report(diff_text=diff_text, repo_root=Path(args.repo_root))
    print(render_markdown_report(report))


if __name__ == "__main__":
    main()
