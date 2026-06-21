from __future__ import annotations

from app.main import generate_review_report
from impact.diff_parser import parse_diff
from impact.router import route_collectors


def test_payment_source_without_tests_enables_all_routes():
    diff = """diff --git a/src/payment.py b/src/payment.py
--- a/src/payment.py
+++ b/src/payment.py
@@ -1,2 +1,2 @@
 def calculate_price(amount):
-    return amount
+    return amount * 2
"""

    decision = route_collectors(parse_diff(diff))

    assert decision.collectors_to_run == [
        "legacy_python_analysis",
        "call_graph",
        "test_coverage",
        "high_risk_domain",
    ]
    assert _route(decision, "legacy_python_analysis").matched_signals == [
        "src/payment.py 是 Python 文件且包含改动"
    ]
    assert _route(decision, "call_graph").matched_signals == [
        "src/payment.py 检测到函数/类定义相关改动"
    ]
    assert _route(decision, "test_coverage").matched_signals == [
        "src/payment.py 是源文件改动但本次 diff 未包含测试文件改动"
    ]
    assert _route(decision, "high_risk_domain").matched_signals == [
        "src/payment.py 命中高风险关键词: payment"
    ]


def test_readme_only_disables_all_routes(tmp_path):
    diff = """diff --git a/README.md b/README.md
--- a/README.md
+++ b/README.md
@@ -1 +1 @@
-old
+new
"""

    decision = route_collectors(parse_diff(diff))
    report = generate_review_report(diff, repo_root=tmp_path)

    assert decision.collectors_to_run == []
    assert all(not route.enabled and route.skip_reason for route in decision.routes)
    assert report.changed_files[0].path == "README.md"
    assert report.changed_entities == []
    assert report.evidence == []
    assert report.risks == []
    assert report.call_graph == []
    assert report.router_routes == decision.routes


def test_source_with_test_change_disables_test_coverage_and_high_risk_domain():
    diff = """diff --git a/src/utils.py b/src/utils.py
--- a/src/utils.py
+++ b/src/utils.py
@@ -1,2 +1,2 @@
 def normalize(value):
-    return value
+    return value.strip()
diff --git a/tests/test_utils.py b/tests/test_utils.py
--- a/tests/test_utils.py
+++ b/tests/test_utils.py
@@ -1 +1 @@
-def test_old():
+def test_normalize():
"""

    decision = route_collectors(parse_diff(diff))

    assert decision.collectors_to_run == [
        "legacy_python_analysis",
        "call_graph",
    ]
    assert _route(decision, "test_coverage").enabled is False
    assert _route(decision, "test_coverage").skip_reason == "本次 diff 已包含测试文件改动。"
    assert _route(decision, "high_risk_domain").enabled is False
    assert _route(decision, "high_risk_domain").skip_reason == "未命中高风险路径关键词。"


def test_function_call_only_change_does_not_enable_call_graph():
    diff = """diff --git a/src/utils.py b/src/utils.py
--- a/src/utils.py
+++ b/src/utils.py
@@ -1 +1 @@
-value = x
+print(x)
"""

    decision = route_collectors(parse_diff(diff))

    assert "legacy_python_analysis" in decision.collectors_to_run
    assert "call_graph" not in decision.collectors_to_run
    assert _route(decision, "call_graph").skip_reason == (
        "Python 改动中未检测到 def/class/return/函数调用相关信号。"
    )


def _route(decision, collector_name):
    return next(route for route in decision.routes if route.collector_name == collector_name)
