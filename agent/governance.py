from __future__ import annotations

from dataclasses import asdict, dataclass

from .models import ReviewReport


@dataclass
class GateDecision:
    stage: str
    status: str
    score: int
    threshold: int
    high_severity_count: int
    reasons: list[str]

    def to_dict(self) -> dict:
        return asdict(self)


def evaluate_gate(
    review: ReviewReport,
    threshold: int,
    block_on_high_severity: bool,
) -> GateDecision:
    high_count = sum(1 for item in review.findings if item.severity == "high")
    reasons: list[str] = []

    if review.score < threshold:
        reasons.append(f"score_below_threshold:{review.score}<{threshold}")
    if review.missing_categories:
        reasons.append(
            "missing_categories:" + ",".join(review.missing_categories)
        )
    if block_on_high_severity and high_count > 0:
        reasons.append(f"high_severity_findings:{high_count}")

    status = "passed" if not reasons else "manual_review_required"
    return GateDecision(
        stage=review.stage,
        status=status,
        score=review.score,
        threshold=threshold,
        high_severity_count=high_count,
        reasons=reasons,
    )
