from __future__ import annotations

from schema import ChangedEntity, Evidence


def collect_test_coverage_evidence(
    changed_entities: list[ChangedEntity],
    gap_files: list[str],
) -> list[Evidence]:
    gap_file_set = set(gap_files)
    evidence_items: list[Evidence] = []

    for entity in changed_entities:
        if entity.file_path not in gap_file_set:
            continue

        evidence_items.append(
            Evidence(
                evidence_type="test_coverage",
                title=f"{entity.name} 本次 diff 未包含测试文件改动",
                changed_entity=entity,
                changed_file=entity.file_path,
                referenced_by=[],
                related_tests=[],
                missing_test_warning=True,
                severity="medium",
                confidence=0.6,
                reason="源文件改动但本次 diff 未包含测试文件改动",
                source="test_coverage_collector",
            )
        )

    return evidence_items
