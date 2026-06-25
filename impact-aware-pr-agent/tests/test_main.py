from __future__ import annotations

from types import SimpleNamespace

from app import main as app_main
from report.report_schema import RiskResult


MULTI_ENTITY_DIFF = """diff --git a/src/payment.py b/src/payment.py
index 1111111..2222222 100644
--- a/src/payment.py
+++ b/src/payment.py
@@ -0,0 +1,8 @@
+def high_risk_change():
+    return "high"
+
+def medium_risk_change():
+    return "medium"
+
+def low_risk_change():
+    return "low"
"""


def _write_changed_file(tmp_path):
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    (src_dir / "payment.py").write_text(
        "def high_risk_change():\n"
        "    return 'high'\n"
        "\n"
        "def medium_risk_change():\n"
        "    return 'medium'\n"
        "\n"
        "def low_risk_change():\n"
        "    return 'low'\n",
        encoding="utf-8",
    )


def _risk_results_for_entities(evidence_items):
    entities = []
    seen = set()
    for evidence in evidence_items:
        if evidence.changed_entity in seen:
            continue
        seen.add(evidence.changed_entity)
        entities.append(evidence.changed_entity)
    risk_by_name = {
        "high_risk_change": (80, "high"),
        "medium_risk_change": (50, "medium"),
        "low_risk_change": (10, "low"),
    }
    return [
        RiskResult(
            changed_entity=entity,
            risk_score=risk_by_name[entity.name][0],
            risk_level=risk_by_name[entity.name][1],
        )
        for entity in entities
    ]


def test_llm_review_disabled_keeps_review_comments_empty(tmp_path, monkeypatch):
    _write_changed_file(tmp_path)
    monkeypatch.setattr(app_main, "score_entities", _risk_results_for_entities)
    monkeypatch.setattr(
        app_main,
        "review_entity",
        lambda *args, **kwargs: SimpleNamespace(source="llm"),
        raising=False,
    )

    report = app_main.generate_review_report(MULTI_ENTITY_DIFF, repo_root=tmp_path)

    assert report.review_comments == []


def test_llm_review_enabled_comments_match_each_risk_result(tmp_path, monkeypatch):
    _write_changed_file(tmp_path)
    monkeypatch.setattr(app_main, "score_entities", _risk_results_for_entities)
    reviewed_names = []

    def fake_review_entity(entity, evidence_items, risk_result, client, **kwargs):
        reviewed_names.append(entity.name)
        return SimpleNamespace(source="llm", changed_entity=entity, risk_result=risk_result)

    monkeypatch.setattr(app_main, "review_entity", fake_review_entity, raising=False)

    report = app_main.generate_review_report(
        MULTI_ENTITY_DIFF,
        repo_root=tmp_path,
        enable_llm_review=True,
        reviewer_client=SimpleNamespace(),
    )

    assert [comment.source for comment in report.review_comments] == [
        "llm",
        "llm",
        "skipped_low_risk",
    ]
    assert len(report.review_comments) == len(report.risks)
    assert reviewed_names == ["high_risk_change", "medium_risk_change"]
