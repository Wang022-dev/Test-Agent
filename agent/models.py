from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class DocumentBundle:
    requirement: str
    history: str
    defects: str


@dataclass
class BusinessBrief:
    summary: str
    modules: list[str]
    core_flows: list[str]
    high_risks: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class TestPoint:
    point_id: str
    module: str
    title: str
    category: str
    priority: str
    scenario: str
    expected_focus: str
    sources: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ReviewFinding:
    severity: str
    title: str
    detail: str
    suggestion: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ReviewReport:
    stage: str
    score: int
    summary: str
    findings: list[ReviewFinding]
    recommendations: list[str]
    missing_categories: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "stage": self.stage,
            "score": self.score,
            "summary": self.summary,
            "findings": [finding.to_dict() for finding in self.findings],
            "recommendations": self.recommendations,
            "missing_categories": self.missing_categories,
        }


@dataclass
class TestCase:
    case_id: str
    module: str
    title: str
    priority: str
    preconditions: list[str]
    steps: list[str]
    expected_results: list[str]
    source_point_id: str
    tags: list[str] = field(default_factory=list)
    review_status: str = "draft"
    review_comment: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
