from __future__ import annotations

from collections import Counter

from .models import BusinessBrief, ReviewFinding, ReviewReport, TestCase, TestPoint


REQUIRED_POINT_CATEGORIES = [
    "main_flow",
    "input_validation",
    "error_handling",
    "regression",
]


def review_test_points(points: list[TestPoint], brief: BusinessBrief) -> ReviewReport:
    category_counter = Counter(point.category for point in points)
    findings: list[ReviewFinding] = []
    missing_categories = [
        category
        for category in REQUIRED_POINT_CATEGORIES
        if category_counter.get(category, 0) == 0
    ]

    if not any(point.priority == "P0" for point in points):
        findings.append(
            ReviewFinding(
                severity="high",
                title="缺少 P0 场景",
                detail="当前测试点未覆盖明确的高优先级主链路或回归场景。",
                suggestion="至少为主业务流程和历史高风险问题补充 P0 级测试点。",
            )
        )

    if missing_categories:
        findings.append(
            ReviewFinding(
                severity="high",
                title="测试点类别不完整",
                detail=f"缺少的关键类别: {', '.join(missing_categories)}。",
                suggestion="补充主流程、输入校验、异常处理和历史缺陷回归等关键类型。",
            )
        )

    if len(points) < max(6, len(brief.modules) * 3):
        findings.append(
            ReviewFinding(
                severity="medium",
                title="测试点数量偏少",
                detail="当前测试点总量偏少，可能无法支撑较完整的用例设计。",
                suggestion="按模块补充主流程、异常流和历史风险相关测试点。",
            )
        )

    summary = (
        f"共审查 {len(points)} 条测试点，覆盖 {len(category_counter)} 类测试视角。"
    )
    score = max(60, 100 - len(findings) * 12 - len(missing_categories) * 5)

    recommendations = [
        "优先核对核心业务链路是否都有主流程与回归场景。",
        "对历史缺陷高发模块补充状态流转和数据一致性测试点。",
        "对需要登录、权限或角色区分的功能补充鉴权视角。",
    ]

    return ReviewReport(
        stage="test_points",
        score=score,
        summary=summary,
        findings=findings,
        recommendations=recommendations,
        missing_categories=missing_categories,
    )


def revise_test_points(
    points: list[TestPoint],
    review: ReviewReport,
    brief: BusinessBrief,
) -> list[TestPoint]:
    revised = list(points)
    next_index = len(revised) + 1
    anchor_module = brief.modules[0] if brief.modules else "General"

    for category in review.missing_categories:
        revised.append(
            TestPoint(
                point_id=f"TP-{next_index:03d}",
                module=anchor_module,
                title=f"[{anchor_module}] 补充测试点 - {category}",
                category=category,
                priority="P0" if category in {"main_flow", "regression"} else "P1",
                scenario=f"根据评审意见补充 {category} 相关的关键测试点。",
                expected_focus="通过评审补点补齐原有覆盖空缺，确保主链路和风险场景完整。",
                sources=["review_feedback"],
                tags=[anchor_module, "review_patch", category],
            )
        )
        next_index += 1

    return revised


def review_test_cases(cases: list[TestCase], points: list[TestPoint]) -> ReviewReport:
    findings: list[ReviewFinding] = []
    missing_categories: list[str] = []

    point_ids = {point.point_id for point in points}
    if len(cases) < len(points):
        findings.append(
            ReviewFinding(
                severity="high",
                title="详细用例未完全覆盖测试点",
                detail="测试用例数量少于测试点数量，说明存在未展开的测试点。",
                suggestion="确保每个测试点至少生成一条可执行详细用例。",
            )
        )

    for case in cases:
        if not case.title or len(case.title) < 8:
            findings.append(
                ReviewFinding(
                    severity="medium",
                    title=f"{case.case_id} 标题不够清晰",
                    detail="用例标题过短，难以快速识别业务目标。",
                    suggestion="在标题中体现功能、场景和验证重点。",
                )
            )

        if len(case.steps) < 3 or len(case.expected_results) < 2:
            findings.append(
                ReviewFinding(
                    severity="high",
                    title=f"{case.case_id} 内容不完整",
                    detail="步骤或预期结果偏少，执行时容易出现理解偏差。",
                    suggestion="补充前置条件、关键操作和可验证预期。",
                )
            )

        if case.source_point_id not in point_ids:
            findings.append(
                ReviewFinding(
                    severity="high",
                    title=f"{case.case_id} 缺少追溯关系",
                    detail="详细用例无法回溯到测试点。",
                    suggestion="补齐 source_point_id 字段并确保引用有效。",
                )
            )

    score = max(65, 100 - len(findings) * 8)
    summary = f"共审查 {len(cases)} 条详细用例，发现 {len(findings)} 个待优化项。"
    recommendations = [
        "补充更贴近业务规则的前置条件和预期结果。",
        "确保每条详细用例都能回溯到测试点，方便评审与回归。",
        "对 P0 场景优先增加数据结果或状态结果的明确验证描述。",
    ]

    return ReviewReport(
        stage="test_cases",
        score=score,
        summary=summary,
        findings=findings,
        recommendations=recommendations,
        missing_categories=missing_categories,
    )


def revise_test_cases(cases: list[TestCase]) -> list[TestCase]:
    revised: list[TestCase] = []
    for case in cases:
        updated = TestCase(
            case_id=case.case_id,
            module=case.module,
            title=case.title,
            priority=case.priority,
            preconditions=case.preconditions.copy(),
            steps=case.steps.copy(),
            expected_results=case.expected_results.copy(),
            source_point_id=case.source_point_id,
            tags=case.tags.copy(),
            review_status="reviewed",
            review_comment="Agent completed a first-pass completeness and clarity review.",
        )

        if len(updated.preconditions) < 2:
            updated.preconditions.append("业务前置状态满足执行要求。")
        if len(updated.expected_results) < 2:
            updated.expected_results.append("结果具备可观测、可追溯的验证证据。")

        revised.append(updated)

    return revised
