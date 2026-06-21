from __future__ import annotations

from dataclasses import dataclass, field

from schema import ChangedEntity, ChangedFile, CollectorRoute, Evidence


@dataclass(frozen=True)
class RiskResult:
    changed_entity: ChangedEntity
    risk_score: int
    risk_level: str


@dataclass(frozen=True)
class CallGraphEdge:
    caller: str
    callee: str
    caller_file: str
    callee_file: str | None
    line_number: int
    confidence: float
    relation_type: str = "call"


@dataclass
class CallGraphResult:
    changed_entity: ChangedEntity
    callers: list[CallGraphEdge]
    callees: list[CallGraphEdge]


@dataclass
class ReviewReport:
    changed_files: list[ChangedFile]
    changed_entities: list[ChangedEntity]
    evidence: list[Evidence]
    risks: list[RiskResult]
    call_graph: list[CallGraphResult] = field(default_factory=list)
    router_routes: list[CollectorRoute] = field(default_factory=list)
