from __future__ import annotations

import csv
import json
import sqlite3
from pathlib import Path

from .models import BusinessBrief, ReviewReport, TestCase, TestPoint


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def write_markdown(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")


def format_business_brief_markdown(brief: BusinessBrief) -> str:
    lines = [
        "# Business Brief",
        "",
        "## Summary",
        brief.summary,
        "",
        "## Modules",
    ]
    lines.extend(f"- {module}" for module in brief.modules)
    lines.extend(["", "## Core Flows"])
    lines.extend(f"- {flow}" for flow in brief.core_flows)
    lines.extend(["", "## High Risks"])
    lines.extend(f"- {risk}" for risk in brief.high_risks)
    return "\n".join(lines) + "\n"


def format_test_points_markdown(title: str, points: list[TestPoint]) -> str:
    lines = [f"# {title}", ""]
    for point in points:
        lines.extend(
            [
                f"## {point.point_id} {point.title}",
                f"- Module: {point.module}",
                f"- Category: {point.category}",
                f"- Priority: {point.priority}",
                f"- Scenario: {point.scenario}",
                f"- Expected Focus: {point.expected_focus}",
                f"- Tags: {', '.join(point.tags)}",
                "",
            ]
        )
    return "\n".join(lines)


def format_review_report_markdown(report: ReviewReport) -> str:
    lines = [
        f"# Review Report - {report.stage}",
        "",
        f"- Score: {report.score}",
        f"- Summary: {report.summary}",
        "",
        "## Findings",
    ]

    if not report.findings:
        lines.append("- No blocking issues found in this pass.")
    else:
        for finding in report.findings:
            lines.extend(
                [
                    f"### {finding.severity.upper()} - {finding.title}",
                    f"- Detail: {finding.detail}",
                    f"- Suggestion: {finding.suggestion}",
                    "",
                ]
            )

    lines.append("## Recommendations")
    lines.extend(f"- {item}" for item in report.recommendations)
    return "\n".join(lines) + "\n"


def write_test_cases_csv(path: Path, cases: list[TestCase]) -> None:
    fieldnames = [
        "case_id",
        "module",
        "title",
        "priority",
        "preconditions",
        "steps",
        "expected_results",
        "source_point_id",
        "tags",
        "review_status",
        "review_comment",
    ]

    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for case in cases:
            writer.writerow(
                {
                    "case_id": case.case_id,
                    "module": case.module,
                    "title": case.title,
                    "priority": case.priority,
                    "preconditions": " | ".join(case.preconditions),
                    "steps": " | ".join(case.steps),
                    "expected_results": " | ".join(case.expected_results),
                    "source_point_id": case.source_point_id,
                    "tags": " | ".join(case.tags),
                    "review_status": case.review_status,
                    "review_comment": case.review_comment,
                }
            )


def write_test_cases_db(path: Path, cases: list[TestCase]) -> None:
    connection = sqlite3.connect(path)
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS test_cases (
                case_id TEXT PRIMARY KEY,
                module TEXT NOT NULL,
                title TEXT NOT NULL,
                priority TEXT NOT NULL,
                preconditions TEXT NOT NULL,
                steps TEXT NOT NULL,
                expected_results TEXT NOT NULL,
                source_point_id TEXT NOT NULL,
                tags TEXT NOT NULL,
                review_status TEXT NOT NULL,
                review_comment TEXT NOT NULL
            )
            """
        )
        cursor.execute("DELETE FROM test_cases")

        for case in cases:
            cursor.execute(
                """
                INSERT INTO test_cases (
                    case_id,
                    module,
                    title,
                    priority,
                    preconditions,
                    steps,
                    expected_results,
                    source_point_id,
                    tags,
                    review_status,
                    review_comment
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    case.case_id,
                    case.module,
                    case.title,
                    case.priority,
                    json.dumps(case.preconditions, ensure_ascii=False),
                    json.dumps(case.steps, ensure_ascii=False),
                    json.dumps(case.expected_results, ensure_ascii=False),
                    case.source_point_id,
                    json.dumps(case.tags, ensure_ascii=False),
                    case.review_status,
                    case.review_comment,
                ),
            )

        connection.commit()
    finally:
        connection.close()


def write_summary_json(
    path: Path,
    brief: BusinessBrief,
    test_points: list[TestPoint],
    point_review: ReviewReport,
    test_cases: list[TestCase],
    case_review: ReviewReport,
) -> None:
    payload = {
        "business_brief": brief.to_dict(),
        "test_points_count": len(test_points),
        "test_point_review": point_review.to_dict(),
        "test_cases_count": len(test_cases),
        "test_case_review": case_review.to_dict(),
    }
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
