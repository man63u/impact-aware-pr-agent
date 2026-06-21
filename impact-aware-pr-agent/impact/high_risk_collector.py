from __future__ import annotations

from schema import ChangedEntity, Evidence


def collect_high_risk_evidence(
    changed_entities: list[ChangedEntity],
    high_risk_files: dict[str, list[str]],
) -> list[Evidence]:
    evidence_items: list[Evidence] = []

    for entity in changed_entities:
        matched_keywords = high_risk_files.get(entity.file_path)
        if not matched_keywords:
            continue

        evidence_items.append(
            Evidence(
                evidence_type="high_risk_domain",
                title=f"{entity.name} 位于高风险路径",
                changed_entity=entity,
                changed_file=entity.file_path,
                referenced_by=[],
                related_tests=[],
                missing_test_warning=False,
                severity="high",
                confidence=0.9,
                reason=f"路径命中高风险关键词: {', '.join(matched_keywords)}",
                source="high_risk_domain_collector",
            )
        )

    return evidence_items
