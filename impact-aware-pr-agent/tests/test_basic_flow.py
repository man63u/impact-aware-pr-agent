from __future__ import annotations

from app.main import generate_review_report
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
    assert report.evidence[0].missing_test_warning is True
    assert report.risks[0].risk_score >= 40
