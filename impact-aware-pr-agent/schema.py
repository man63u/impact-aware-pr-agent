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
    end_line_number: int | None = None


@dataclass(frozen=True)
class Reference:
    file_path: str
    line_number: int
    line: str


@dataclass
class Evidence:
    evidence_type: str
    title: str
    changed_entity: ChangedEntity
    changed_file: str
    referenced_by: list[Reference]
    related_tests: list[str]
    missing_test_warning: bool
    severity: str
    confidence: float
    reason: str
    source: str


@dataclass(frozen=True)
class CollectorRoute:
    collector_name: str
    enabled: bool
    matched_signals: list[str] = field(default_factory=list)
    skip_reason: str = ""


@dataclass(frozen=True)
class RouterDecision:
    routes: list[CollectorRoute]

    @property
    def collectors_to_run(self) -> list[str]:
        return [route.collector_name for route in self.routes if route.enabled]
