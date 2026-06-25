from __future__ import annotations

from types import SimpleNamespace

from report.markdown_renderer import render_markdown_report
from report.report_schema import ReviewReport
from schema import CollectorRoute


def test_router_decision_renders_enabled_signals_and_disabled_skip_reason():
    report = ReviewReport(
        changed_files=[],
        changed_entities=[],
        evidence=[],
        risks=[],
        router_routes=[
            CollectorRoute(
                collector_name="legacy_python_analysis",
                enabled=True,
                matched_signals=["src/payment.py 是 Python 文件且包含改动"],
            ),
            CollectorRoute(
                collector_name="call_graph",
                enabled=False,
                skip_reason="未检测到 def/class/return 信号。",
            ),
        ],
    )

    markdown = render_markdown_report(report)

    assert "## Router Decision" in markdown
    assert "- `legacy_python_analysis`: enabled" in markdown
    assert "  - src/payment.py 是 Python 文件且包含改动" in markdown
    assert "- `call_graph`: disabled" in markdown
    assert "  - skip reason: 未检测到 def/class/return 信号。" in markdown


def test_router_decision_renders_fallback_when_missing():
    report = ReviewReport(changed_files=[], changed_entities=[], evidence=[], risks=[])

    markdown = render_markdown_report(report)

    assert "## Router Decision" in markdown
    assert "- No router decision available." in markdown


def test_review_comment_source_distribution_renders_counts_at_end():
    report = ReviewReport(changed_files=[], changed_entities=[], evidence=[], risks=[])
    report.review_comments = [
        SimpleNamespace(source="llm"),
        SimpleNamespace(source="fallback"),
        SimpleNamespace(source="skipped_low_risk"),
    ]

    markdown = render_markdown_report(report)

    assert "## LLM Comment Source Distribution" in markdown
    assert "- llm: 1" in markdown
    assert "- fallback: 1" in markdown
    assert "- skipped_low_risk: 1" in markdown
