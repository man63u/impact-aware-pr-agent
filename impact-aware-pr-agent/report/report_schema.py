from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ChangedLine:
    line_number: int
    content: str


@dataclass
class ChangedFile:
    path: str
    changed_lines: list[ChangedLine] = field(default_factory=list)


@dataclass(frozen=True)
class ChangedEntity:
    name: str
    entity_type: str
    file_path: str
    line_number: int


@dataclass(frozen=True)
class Reference:
    file_path: str
    line_number: int
    line: str


@dataclass
class Evidence:
    changed_entity: ChangedEntity
    changed_file: str
    referenced_by: list[Reference]
    related_tests: list[str]
    missing_test_warning: bool


@dataclass(frozen=True)
class RiskResult:
    changed_entity: ChangedEntity
    risk_score: int
    risk_level: str


@dataclass
class ReviewReport:
    changed_files: list[ChangedFile]
    changed_entities: list[ChangedEntity]
    evidence: list[Evidence]
    risks: list[RiskResult]
