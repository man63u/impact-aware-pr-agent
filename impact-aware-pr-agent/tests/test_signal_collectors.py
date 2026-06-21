from __future__ import annotations

from impact.high_risk_collector import collect_high_risk_evidence
from impact.signal_rules import find_high_risk_files, find_test_coverage_gaps
from impact.test_coverage_collector import collect_test_coverage_evidence
from schema import ChangedEntity, ChangedFile, ChangedLine


def test_find_high_risk_files_returns_all_matched_keywords():
    changed_files = [
        ChangedFile(
            path="src/payment_config.py",
            changed_lines=[ChangedLine(line_number=1, content="return True")],
        ),
        ChangedFile(
            path="src/utils.py",
            changed_lines=[ChangedLine(line_number=1, content="return True")],
        ),
    ]

    assert find_high_risk_files(changed_files) == {
        "src/payment_config.py": ["payment", "config"]
    }


def test_find_test_coverage_gaps_returns_source_files_with_existing_tests_when_no_tests_changed():
    changed_files = [
        ChangedFile(
            path="src/payment.py",
            changed_lines=[ChangedLine(line_number=1, content="return True")],
        )
    ]

    assert find_test_coverage_gaps(
        changed_files,
        {"src/payment.py": ["tests/test_payment.py"]},
    ) == ["src/payment.py"]


def test_find_test_coverage_gaps_ignores_source_files_without_existing_tests():
    changed_files = [
        ChangedFile(
            path="src/payment.py",
            changed_lines=[ChangedLine(line_number=1, content="return True")],
        )
    ]

    assert find_test_coverage_gaps(changed_files, {"src/payment.py": []}) == []


def test_find_test_coverage_gaps_returns_empty_when_tests_changed():
    changed_files = [
        ChangedFile(
            path="src/utils.py",
            changed_lines=[ChangedLine(line_number=1, content="return value.strip()")],
        ),
        ChangedFile(
            path="tests/test_utils.py",
            changed_lines=[ChangedLine(line_number=1, content="def test_utils():")],
        ),
    ]

    assert find_test_coverage_gaps(
        changed_files,
        {"src/utils.py": ["tests/test_utils.py"]},
    ) == []


def test_high_risk_collector_generates_evidence_for_matching_entity():
    entity = ChangedEntity(
        name="calculate_price",
        entity_type="function",
        file_path="src/payment.py",
        line_number=1,
    )

    evidence_items = collect_high_risk_evidence(
        changed_entities=[entity],
        high_risk_files={"src/payment.py": ["payment"]},
    )

    assert len(evidence_items) == 1
    evidence = evidence_items[0]
    assert evidence.evidence_type == "high_risk_domain"
    assert evidence.title == "calculate_price 位于高风险路径"
    assert evidence.changed_entity == entity
    assert evidence.changed_file == "src/payment.py"
    assert evidence.referenced_by == []
    assert evidence.related_tests == []
    assert evidence.missing_test_warning is False
    assert evidence.severity == "high"
    assert evidence.confidence == 0.9
    assert evidence.reason == "路径命中高风险关键词: payment"
    assert evidence.source == "high_risk_domain_collector"


def test_high_risk_collector_skips_non_matching_entity():
    entity = ChangedEntity(
        name="normalize",
        entity_type="function",
        file_path="src/utils.py",
        line_number=1,
    )

    assert collect_high_risk_evidence([entity], {"src/payment.py": ["payment"]}) == []


def test_high_risk_collector_merges_multiple_keywords_into_one_evidence():
    entity = ChangedEntity(
        name="load_config",
        entity_type="function",
        file_path="src/payment_config.py",
        line_number=1,
    )

    evidence_items = collect_high_risk_evidence(
        changed_entities=[entity],
        high_risk_files={"src/payment_config.py": ["payment", "config"]},
    )

    assert len(evidence_items) == 1
    assert evidence_items[0].reason == "路径命中高风险关键词: payment, config"


def test_test_coverage_collector_generates_evidence_for_gap_file():
    entity = ChangedEntity(
        name="calculate_price",
        entity_type="function",
        file_path="src/payment.py",
        line_number=1,
    )

    evidence_items = collect_test_coverage_evidence(
        changed_entities=[entity],
        gap_files=["src/payment.py"],
    )

    assert len(evidence_items) == 1
    evidence = evidence_items[0]
    assert evidence.evidence_type == "test_coverage"
    assert evidence.title == "calculate_price 本次 diff 未包含测试文件改动"
    assert evidence.changed_entity == entity
    assert evidence.changed_file == "src/payment.py"
    assert evidence.referenced_by == []
    assert evidence.related_tests == []
    assert evidence.missing_test_warning is True
    assert evidence.severity == "medium"
    assert evidence.confidence == 0.6
    assert evidence.reason == "源文件改动但本次 diff 未包含测试文件改动"
    assert evidence.source == "test_coverage_collector"


def test_test_coverage_collector_skips_entity_outside_gap_files():
    entity = ChangedEntity(
        name="normalize",
        entity_type="function",
        file_path="src/utils.py",
        line_number=1,
    )

    assert collect_test_coverage_evidence([entity], ["src/payment.py"]) == []
