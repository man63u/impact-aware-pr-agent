from __future__ import annotations

from report.report_schema import ChangedEntity, Evidence, Reference


def build_evidence(
    changed_entities: list[ChangedEntity],
    references_by_entity: dict[str, list[Reference]],
    related_tests_by_file: dict[str, list[str]],
) -> list[Evidence]:
    evidence_items: list[Evidence] = []

    for entity in changed_entities:
        related_tests = related_tests_by_file.get(entity.file_path, [])
        evidence_items.append(
            Evidence(
                changed_entity=entity,
                changed_file=entity.file_path,
                referenced_by=references_by_entity.get(entity.name, []),
                related_tests=related_tests,
                missing_test_warning=len(related_tests) == 0,
            )
        )

    return evidence_items
