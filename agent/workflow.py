from __future__ import annotations

from datetime import datetime
from pathlib import Path

from .analyzer import build_business_brief, generate_test_cases, generate_test_points
from .exporters import (
    ensure_dir,
    format_business_brief_markdown,
    format_review_report_markdown,
    format_test_points_markdown,
    write_markdown,
    write_summary_json,
    write_test_cases_csv,
    write_test_cases_db,
)
from .loaders import load_documents
from .reviewers import (
    review_test_cases,
    review_test_points,
    revise_test_cases,
    revise_test_points,
)


def run_agent_workflow(
    requirement_path: Path,
    history_path: Path,
    defects_path: Path,
    output_root: Path,
) -> Path:
    documents = load_documents(requirement_path, history_path, defects_path)
    brief = build_business_brief(documents)
    draft_points = generate_test_points(documents, brief)
    point_review = review_test_points(draft_points, brief)
    revised_points = revise_test_points(draft_points, point_review, brief)

    draft_cases = generate_test_cases(revised_points)
    case_review = review_test_cases(draft_cases, revised_points)
    final_cases = revise_test_cases(draft_cases)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    result_dir = output_root / timestamp
    ensure_dir(result_dir)

    write_markdown(
        result_dir / "01_business_brief.md",
        format_business_brief_markdown(brief),
    )
    write_markdown(
        result_dir / "02_test_points_draft.md",
        format_test_points_markdown("Draft Test Points", draft_points),
    )
    write_markdown(
        result_dir / "03_test_points_review.md",
        format_review_report_markdown(point_review),
    )
    write_markdown(
        result_dir / "04_test_points_revised.md",
        format_test_points_markdown("Revised Test Points", revised_points),
    )
    write_test_cases_csv(result_dir / "05_test_cases_draft.csv", draft_cases)
    write_markdown(
        result_dir / "06_test_cases_review.md",
        format_review_report_markdown(case_review),
    )
    write_test_cases_csv(result_dir / "07_test_cases_final.csv", final_cases)
    write_test_cases_db(result_dir / "08_test_cases.db", final_cases)
    write_summary_json(
        result_dir / "09_run_summary.json",
        brief,
        revised_points,
        point_review,
        final_cases,
        case_review,
    )

    return result_dir
