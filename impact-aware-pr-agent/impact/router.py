from __future__ import annotations

import re

from impact.signal_rules import find_high_risk_files, find_test_coverage_gaps, is_test_file
from schema import ChangedFile, CollectorRoute, RouterDecision


LEGACY_PYTHON_ANALYSIS = "legacy_python_analysis"
CALL_GRAPH = "call_graph"
TEST_COVERAGE = "test_coverage"
HIGH_RISK_DOMAIN = "high_risk_domain"

CALL_GRAPH_SIGNAL_RE = re.compile(r"^\s*(def|class)\s+\w+|^\s*return\b")


def route_collectors(changed_files: list[ChangedFile]) -> RouterDecision:
    """Choose collectors from parsed diff metadata only."""
    return RouterDecision(
        routes=[
            _route_legacy_python_analysis(changed_files),
            _route_call_graph(changed_files),
            _route_test_coverage(changed_files),
            _route_high_risk_domain(changed_files),
        ]
    )


def _route_legacy_python_analysis(changed_files: list[ChangedFile]) -> CollectorRoute:
    signals = [
        f"{changed_file.path} 是 Python 文件且包含改动"
        for changed_file in changed_files
        if _is_changed_python_file(changed_file)
    ]

    if signals:
        return CollectorRoute(
            collector_name=LEGACY_PYTHON_ANALYSIS,
            enabled=True,
            matched_signals=signals,
        )

    return CollectorRoute(
        collector_name=LEGACY_PYTHON_ANALYSIS,
        enabled=False,
        skip_reason="未发现包含改动的 Python 文件。",
    )


def _route_call_graph(changed_files: list[ChangedFile]) -> CollectorRoute:
    if not any(_is_changed_python_file(changed_file) for changed_file in changed_files):
        return CollectorRoute(
            collector_name=CALL_GRAPH,
            enabled=False,
            skip_reason="未发现包含改动的 Python 文件，跳过调用图分析。",
        )

    signals = [
        f"{changed_file.path} 检测到函数/类定义相关改动"
        for changed_file in changed_files
        if _is_changed_python_file(changed_file) and _has_call_graph_signal(changed_file)
    ]

    if signals:
        return CollectorRoute(
            collector_name=CALL_GRAPH,
            enabled=True,
            matched_signals=signals,
        )

    return CollectorRoute(
        collector_name=CALL_GRAPH,
        enabled=False,
        skip_reason="Python 改动中未检测到 def/class/return/函数调用相关信号。",
    )


def _route_test_coverage(changed_files: list[ChangedFile]) -> CollectorRoute:
    # Router is an I/O-free prefilter, so it intentionally treats source files
    # as having possible tests; the collector later receives the real mapping.
    route_related_tests = {
        changed_file.path: ["__router_prescreen__"]
        for changed_file in changed_files
        if _is_changed_python_file(changed_file) and not is_test_file(changed_file.path)
    }
    gap_files = find_test_coverage_gaps(changed_files, route_related_tests)

    if gap_files:
        return CollectorRoute(
            collector_name=TEST_COVERAGE,
            enabled=True,
            matched_signals=[
                f"{path} 是源文件改动但本次 diff 未包含测试文件改动"
                for path in gap_files
            ],
        )

    has_source_change = any(
        _is_changed_python_file(changed_file) and not is_test_file(changed_file.path)
        for changed_file in changed_files
    )
    if not has_source_change:
        skip_reason = "未发现 Python 源文件改动。"
    else:
        skip_reason = "本次 diff 已包含测试文件改动。"

    return CollectorRoute(
        collector_name=TEST_COVERAGE,
        enabled=False,
        skip_reason=skip_reason,
    )


def _route_high_risk_domain(changed_files: list[ChangedFile]) -> CollectorRoute:
    high_risk_files = find_high_risk_files(changed_files)
    signals = [
        f"{path} 命中高风险关键词: {keyword}"
        for path, keywords in high_risk_files.items()
        for keyword in keywords
    ]

    if signals:
        return CollectorRoute(
            collector_name=HIGH_RISK_DOMAIN,
            enabled=True,
            matched_signals=signals,
        )

    return CollectorRoute(
        collector_name=HIGH_RISK_DOMAIN,
        enabled=False,
        skip_reason="未命中高风险路径关键词。",
    )


def _is_changed_python_file(changed_file: ChangedFile) -> bool:
    return changed_file.path.endswith(".py") and bool(changed_file.changed_lines)


def _has_call_graph_signal(changed_file: ChangedFile) -> bool:
    return any(CALL_GRAPH_SIGNAL_RE.search(line.content) for line in changed_file.changed_lines)
