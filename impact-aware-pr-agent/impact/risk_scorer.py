from __future__ import annotations

from app.config import DEFAULT_CONFIG
from report.report_schema import RiskResult
from schema import Evidence


def score_evidence(evidence: Evidence) -> RiskResult:
    score = 0
    score += len({reference.file_path for reference in evidence.referenced_by}) * 10

    if evidence.missing_test_warning:
        score += 30

    path_lower = evidence.changed_file.lower()
    if any(keyword in path_lower for keyword in DEFAULT_CONFIG.high_risk_path_keywords):
        score += 30

    score = min(score, 100)
    return RiskResult(
        changed_entity=evidence.changed_entity,
        risk_score=score,
        risk_level=_risk_level(score),
    )


def _risk_level(score: int) -> str:
    if score <= 39:
        return "low"
    if score <= 69:
        return "medium"
    return "high"
