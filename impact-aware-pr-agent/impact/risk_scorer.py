from __future__ import annotations

from report.report_schema import RiskResult
from schema import ChangedEntity, Evidence


SEVERITY_WEIGHTS = {"high": 50, "medium": 25, "low": 10}


def score_entities(evidence_items: list[Evidence]) -> list[RiskResult]:
    """Score each changed entity once by aggregating all evidence for it."""
    results: list[RiskResult] = []

    for entity, entity_evidence in _group_by_entity(evidence_items).items():
        score = _score_entity_evidence(entity_evidence)
        results.append(
            RiskResult(
                changed_entity=entity,
                risk_score=score,
                risk_level=_risk_level(score),
            )
        )

    return results


def _group_by_entity(evidence_items: list[Evidence]) -> dict[ChangedEntity, list[Evidence]]:
    grouped: dict[ChangedEntity, list[Evidence]] = {}

    for evidence in evidence_items:
        grouped.setdefault(evidence.changed_entity, []).append(evidence)

    return grouped


def _score_entity_evidence(evidence_items: list[Evidence]) -> int:
    total = 0.0
    legacy_evidence = next(
        (evidence for evidence in evidence_items if evidence.source == "legacy"),
        None,
    )

    if legacy_evidence is not None:
        referenced_file_count = len(
            {reference.file_path for reference in legacy_evidence.referenced_by}
        )
        total += min(referenced_file_count * 10, 40)
        if legacy_evidence.missing_test_warning:
            total += 20

    for evidence in evidence_items:
        if evidence.source == "legacy":
            continue
        total += SEVERITY_WEIGHTS.get(evidence.severity, 0) * evidence.confidence

    return min(round(total), 100)


def _risk_level(score: int) -> str:
    if score <= 39:
        return "low"
    if score <= 69:
        return "medium"
    return "high"
