from __future__ import annotations

from app.main import generate_review_report
from impact.diff_parser import parse_diff
from impact.router import route_collectors


def test_router_runs_python_collectors_for_python_diff():
    diff = """diff --git a/src/pricing.py b/src/pricing.py
--- a/src/pricing.py
+++ b/src/pricing.py
@@ -1 +1 @@
-old = 1
+new = 1
"""

    route = route_collectors(parse_diff(diff))

    assert route.run_entity_extractor is True
    assert route.run_reference_finder is True
    assert route.run_related_file_finder is True
    assert route.run_call_graph is True
    assert route.run_evidence_builder is True
    assert route.run_risk_scorer is True


def test_router_skips_python_collectors_for_non_python_diff(tmp_path):
    diff = """diff --git a/README.md b/README.md
--- a/README.md
+++ b/README.md
@@ -1 +1 @@
-old
+new
"""

    route = route_collectors(parse_diff(diff))
    report = generate_review_report(diff, repo_root=tmp_path)

    assert route.run_entity_extractor is False
    assert route.run_call_graph is False
    assert report.changed_files[0].path == "README.md"
    assert report.changed_entities == []
    assert report.evidence == []
    assert report.risks == []
    assert report.call_graph == []
