from __future__ import annotations

from impact.risk_scorer import score_entities
from schema import ChangedEntity, Evidence, Reference


def test_score_entities_preserves_legacy_only_behavior_without_domain_bonus():
    entity = ChangedEntity(
        name="calculate_price",
        entity_type="function",
        file_path="src/pricing.py",
        line_number=1,
    )
    evidence = _evidence(
        entity=entity,
        source="legacy",
        referenced_by=[
            Reference(file_path="src/checkout.py", line_number=1, line="calculate_price()"),
            Reference(file_path="src/order.py", line_number=1, line="calculate_price()"),
        ],
        missing_test_warning=True,
    )

    risks = score_entities([evidence])

    assert len(risks) == 1
    assert risks[0].changed_entity == entity
    assert risks[0].risk_score == 40
    assert risks[0].risk_level == "medium"


def test_score_entities_includes_high_risk_evidence_contribution():
    entity = ChangedEntity(
        name="calculate_price",
        entity_type="function",
        file_path="src/payment.py",
        line_number=1,
    )
    legacy = _evidence(entity=entity, source="legacy", missing_test_warning=False)
    high_risk = _evidence(
        entity=entity,
        evidence_type="high_risk_domain",
        source="high_risk_domain_collector",
        severity="high",
        confidence=0.9,
    )

    risks = score_entities([legacy, high_risk])

    assert len(risks) == 1
    assert risks[0].risk_score == 45
    assert risks[0].risk_level == "medium"


def test_score_entities_aggregates_three_evidence_items_into_one_result():
    entity = ChangedEntity(
        name="calculate_price",
        entity_type="function",
        file_path="src/payment.py",
        line_number=1,
    )
    legacy = _evidence(entity=entity, source="legacy", missing_test_warning=True)
    high_risk = _evidence(
        entity=entity,
        evidence_type="high_risk_domain",
        source="high_risk_domain_collector",
        severity="high",
        confidence=0.9,
    )
    test_coverage = _evidence(
        entity=entity,
        evidence_type="test_coverage",
        source="test_coverage_collector",
        severity="medium",
        confidence=0.6,
    )

    risks = score_entities([legacy, high_risk, test_coverage])

    assert len(risks) == 1
    assert risks[0].changed_entity == entity
    assert risks[0].risk_score == 80
    assert risks[0].risk_level == "high"


def test_score_entities_no_test_coverage_evidence_when_no_related_tests_exist():
    entity = ChangedEntity(
        name="calculate_price",
        entity_type="function",
        file_path="src/payment.py",
        line_number=1,
    )
    legacy = _evidence(entity=entity, source="legacy", missing_test_warning=True)
    high_risk = _evidence(
        entity=entity,
        evidence_type="high_risk_domain",
        source="high_risk_domain_collector",
        severity="high",
        confidence=0.9,
    )

    risks = score_entities([legacy, high_risk])

    assert len(risks) == 1
    assert risks[0].risk_score == 65
    assert risks[0].risk_level == "medium"


def _evidence(
    entity: ChangedEntity,
    source: str,
    evidence_type: str = "legacy",
    severity: str = "medium",
    confidence: float = 0.5,
    referenced_by: list[Reference] | None = None,
    missing_test_warning: bool = False,
) -> Evidence:
    return Evidence(
        evidence_type=evidence_type,
        title=f"Evidence for {entity.name}",
        changed_entity=entity,
        changed_file=entity.file_path,
        referenced_by=referenced_by or [],
        related_tests=[],
        missing_test_warning=missing_test_warning,
        severity=severity,
        confidence=confidence,
        reason="",
        source=source,
    )
