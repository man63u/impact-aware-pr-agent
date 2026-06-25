"""Run small, deterministic end-to-end benchmark cases for the review pipeline."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.main import generate_review_report


CASES_DIR = Path(__file__).resolve().parent / "cases"
RESULTS_DIR = Path(__file__).resolve().parent / "results"


def load_cases(cases_dir: Path = CASES_DIR) -> list[tuple[Path, dict[str, Any]]]:
    """Load every case definition in stable directory order."""
    return [
        (case_dir, json.loads((case_dir / "expected.json").read_text(encoding="utf-8")))
        for case_dir in sorted(cases_dir.iterdir())
        if case_dir.is_dir() and (case_dir / "expected.json").exists()
    ]


def run_case(case_dir: Path, expected: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run one fixture repo through the existing pipeline and compare expectations."""
    expected = expected or json.loads((case_dir / "expected.json").read_text(encoding="utf-8"))
    started = time.perf_counter()
    report = generate_review_report(
        (case_dir / "change.diff").read_text(encoding="utf-8"),
        repo_root=case_dir / "repo",
    )
    runtime_ms = round((time.perf_counter() - started) * 1000, 2)
    actual = _actual_result(report)
    failures = _compare(expected, actual)

    return {
        "case_id": expected["case_id"],
        "passed": not failures,
        "allow_failure": expected.get("allow_failure", False),
        "expected": expected,
        "actual": actual,
        "failures": failures,
        "runtime_ms": runtime_ms,
    }


def run_benchmark(cases_dir: Path = CASES_DIR, results_dir: Path = RESULTS_DIR) -> dict[str, Any]:
    """Run all cases and write machine- and human-readable benchmark results."""
    results = [run_case(case_dir, expected) for case_dir, expected in load_cases(cases_dir)]
    payload = {"cases": results, "summary": _summary(results)}
    results_dir.mkdir(parents=True, exist_ok=True)
    (results_dir / "latest.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (results_dir / "latest.md").write_text(_render_markdown(results), encoding="utf-8")
    return payload


def _actual_result(report: Any) -> dict[str, Any]:
    risk_levels = sorted({risk.risk_level for risk in report.risks})
    return {
        "entities": [
            {"name": entity.name, "type": entity.entity_type, "file": entity.file_path}
            for entity in report.changed_entities
        ],
        "routes_enabled": [route.collector_name for route in report.router_routes if route.enabled],
        "evidence_sources": sorted({evidence.source for evidence in report.evidence}),
        "risk_level": risk_levels[0] if len(risk_levels) == 1 else ("none" if not risk_levels else "mixed"),
        "direct_callers": [
            {"caller": edge.caller, "file": edge.caller_file, "line": edge.line_number}
            for call_graph in report.call_graph
            for edge in call_graph.callers
        ],
        "direct_callees": [
            {"callee": edge.callee, "file": edge.callee_file, "line": edge.line_number}
            for call_graph in report.call_graph
            for edge in call_graph.callees
        ],
    }


def _compare(expected: dict[str, Any], actual: dict[str, Any]) -> list[str]:
    failures: list[str] = []
    _expect_contains("expected_entities", expected.get("expected_entities", []), actual["entities"], failures)
    _expect_contains("expected_routes_enabled", expected.get("expected_routes_enabled", []), actual["routes_enabled"], failures)
    _expect_contains("expected_evidence_sources", expected.get("expected_evidence_sources", []), actual["evidence_sources"], failures)
    if "expected_risk_level" in expected and expected["expected_risk_level"] != actual["risk_level"]:
        failures.append(f"risk level: expected {expected['expected_risk_level']!r}, got {actual['risk_level']!r}")
    _expect_exact("expected_direct_callers", expected.get("expected_direct_callers"), actual["direct_callers"], failures)
    _expect_exact("expected_direct_callees", expected.get("expected_direct_callees"), actual["direct_callees"], failures)
    return failures


def _expect_contains(label: str, expected: list[Any], actual: list[Any], failures: list[str]) -> None:
    missing = [item for item in expected if not any(_matches(item, candidate) for candidate in actual)]
    if missing:
        failures.append(f"{label}: missing {missing!r}; actual {actual!r}")


def _expect_exact(label: str, expected: list[Any] | None, actual: list[Any], failures: list[str]) -> None:
    """Compare optional call-graph assertions as an exact, order-insensitive set."""
    if expected is None:
        return
    missing = [item for item in expected if not any(_matches(item, candidate) for candidate in actual)]
    unexpected = [item for item in actual if not any(_matches(candidate, item) for candidate in expected)]
    if missing or unexpected:
        failures.append(f"{label}: missing {missing!r}, unexpected {unexpected!r}")


def _matches(expected: Any, actual: Any) -> bool:
    if isinstance(expected, dict):
        return isinstance(actual, dict) and all(actual.get(key) == value for key, value in expected.items())
    if isinstance(actual, dict):
        return expected in actual.values()
    return expected == actual


def _summary(results: list[dict[str, Any]]) -> dict[str, int]:
    return {
        "total": len(results),
        "passed": sum(result["passed"] for result in results),
        "failed": sum(not result["passed"] for result in results),
        "allowed_failures": sum(not result["passed"] and result["allow_failure"] for result in results),
    }


def _render_markdown(results: list[dict[str, Any]]) -> str:
    lines = [
        "# Benchmark Results",
        "",
        "| case_id | passed | entity result | router result | evidence result | risk result | notes / failures |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for result in results:
        actual = result["actual"]
        notes = "; ".join(result["failures"]) or "ok"
        if result["allow_failure"] and result["failures"]:
            notes = f"allowed failure: {notes}"
        lines.append(
            "| {case} | {passed} | {entities} | {routes} | {evidence} | {risk} | {notes} |".format(
                case=result["case_id"],
                passed=str(result["passed"]).lower(),
                entities=", ".join(entity["name"] for entity in actual["entities"]) or "none",
                routes=", ".join(actual["routes_enabled"]) or "none",
                evidence=", ".join(actual["evidence_sources"]) or "none",
                risk=actual["risk_level"],
                notes=notes.replace("|", "\\|"),
            )
        )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    payload = run_benchmark()
    print(f"Benchmark complete: {payload['summary']}")
