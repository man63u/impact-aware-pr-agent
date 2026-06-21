from __future__ import annotations

from app.main import generate_review_report
from impact.diff_parser import parse_diff
from impact.entity_extractor import extract_changed_entities
from report.markdown_renderer import render_markdown_report


SAMPLE_DIFF = """diff --git a/src/payment.py b/src/payment.py
index 1111111..2222222 100644
--- a/src/payment.py
+++ b/src/payment.py
@@ -1,3 +1,7 @@
+def calculate_price(amount):
+    return amount * 2
+
 def existing():
     return True
"""


def test_basic_flow_generates_report_and_missing_test_risk(tmp_path):
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    (src_dir / "payment.py").write_text("def calculate_price(amount):\n    return amount * 2\n")
    (src_dir / "checkout.py").write_text("from src.payment import calculate_price\n")

    report = generate_review_report(SAMPLE_DIFF, repo_root=tmp_path)
    markdown = render_markdown_report(report)

    assert "Impact-Aware PR Review Report" in markdown
    assert report.changed_entities[0].name == "calculate_price"
    assert report.changed_entities[0].entity_type == "function"
    assert report.changed_entities[0].end_line_number == 2
    assert report.call_graph[0].changed_entity.name == "calculate_price"
    assert report.evidence[0].missing_test_warning is True
    assert [evidence.source for evidence in report.evidence] == [
        "legacy",
        "high_risk_domain_collector",
    ]
    assert [risk.changed_entity.name for risk in report.risks] == ["calculate_price"]
    assert report.risks[0].risk_score == 65


def test_ast_extractor_identifies_top_level_function_from_body_change(tmp_path):
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    (src_dir / "pricing.py").write_text(
        "def calculate_price(amount):\n"
        "    discount = 1\n"
        "    return amount - discount\n"
    )
    diff = """diff --git a/src/pricing.py b/src/pricing.py
--- a/src/pricing.py
+++ b/src/pricing.py
@@ -1,3 +1,3 @@
 def calculate_price(amount):
-    discount = 0
+    discount = 1
     return amount - discount
"""

    entities = extract_changed_entities(parse_diff(diff), repo_root=tmp_path)

    assert [(entity.entity_type, entity.name) for entity in entities] == [
        ("function", "calculate_price")
    ]
    assert entities[0].line_number == 1
    assert entities[0].end_line_number == 3


def test_ast_extractor_identifies_class_when_class_line_changes(tmp_path):
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    (src_dir / "payment.py").write_text(
        "class PaymentService:\n"
        "    def calculate_price(self, amount):\n"
        "        return amount * 2\n"
    )
    diff = """diff --git a/src/payment.py b/src/payment.py
--- a/src/payment.py
+++ b/src/payment.py
@@ -1,3 +1,3 @@
-class OldPaymentService:
+class PaymentService:
     def calculate_price(self, amount):
         return amount * 2
"""

    entities = extract_changed_entities(parse_diff(diff), repo_root=tmp_path)

    assert [(entity.entity_type, entity.name) for entity in entities] == [
        ("class", "PaymentService")
    ]


def test_ast_extractor_prefers_method_for_changed_line_inside_method(tmp_path):
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    (src_dir / "payment.py").write_text(
        "class PaymentService:\n"
        "    def calculate_price(self, amount):\n"
        "        return amount * 2\n"
    )
    diff = """diff --git a/src/payment.py b/src/payment.py
--- a/src/payment.py
+++ b/src/payment.py
@@ -1,3 +1,3 @@
 class PaymentService:
     def calculate_price(self, amount):
-        return amount
+        return amount * 2
"""

    entities = extract_changed_entities(parse_diff(diff), repo_root=tmp_path)

    assert [(entity.entity_type, entity.name) for entity in entities] == [
        ("method", "PaymentService.calculate_price")
    ]
    assert entities[0].line_number == 2
    assert entities[0].end_line_number == 3


def test_ast_extractor_skips_non_python_files(tmp_path):
    (tmp_path / "README.md").write_text("# docs\n")
    diff = """diff --git a/README.md b/README.md
--- a/README.md
+++ b/README.md
@@ -1 +1 @@
-# old
+# docs
"""

    assert extract_changed_entities(parse_diff(diff), repo_root=tmp_path) == []


def test_ast_extractor_skips_syntax_errors_without_failing(tmp_path):
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    (src_dir / "broken.py").write_text("def broken(:\n    pass\n")
    diff = """diff --git a/src/broken.py b/src/broken.py
--- a/src/broken.py
+++ b/src/broken.py
@@ -1,2 +1,2 @@
-def old(:
+def broken(:
     pass
"""

    assert extract_changed_entities(parse_diff(diff), repo_root=tmp_path) == []
