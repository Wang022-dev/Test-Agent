from __future__ import annotations

import re
from collections import OrderedDict

from .models import BusinessBrief, DocumentBundle, TestCase, TestPoint


DEFAULT_MODULE = "General"

CATEGORY_LABELS = OrderedDict(
    [
        ("main_flow", "正常流程"),
        ("input_validation", "参数校验"),
        ("error_handling", "异常处理"),
        ("permission", "权限鉴权"),
        ("state_transition", "状态流转"),
        ("data_consistency", "数据一致性"),
        ("regression", "缺陷回归"),
    ]
)

STATE_KEYWORDS = (
    "创建",
    "提交",
    "审核",
    "审批",
    "取消",
    "支付",
    "领取",
    "使用",
    "退回",
    "失效",
    "激活",
    "关闭",
)

PERMISSION_KEYWORDS = (
    "登录",
    "鉴权",
    "权限",
    "角色",
    "用户",
    "管理员",
    "token",
)

DATA_KEYWORDS = (
    "库存",
    "金额",
    "数量",
    "状态",
    "订单",
    "优惠券",
    "记录",
    "同步",
    "数据",
)

HIGH_RISK_KEYWORDS = (
    "重复",
    "失败",
    "超时",
    "过期",
    "取消",
    "回退",
    "未生效",
    "未退回",
    "异常",
)


def _clean_line(line: str) -> str:
    stripped = line.strip()
    stripped = re.sub(r"^[-*+]\s*", "", stripped)
    stripped = re.sub(r"^\d+[\.\)、]\s*", "", stripped)
    return stripped.strip()


def parse_sections(text: str, fallback_title: str) -> OrderedDict[str, list[str]]:
    sections: OrderedDict[str, list[str]] = OrderedDict()
    current_title = fallback_title
    sections[current_title] = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        if line.startswith("#"):
            current_title = line.lstrip("#").strip() or fallback_title
            sections.setdefault(current_title, [])
            continue

        cleaned = _clean_line(line)
        if cleaned:
            sections.setdefault(current_title, []).append(cleaned)

    return sections


def _extract_modules(requirement_sections: OrderedDict[str, list[str]]) -> list[str]:
    modules: list[str] = []
    for title, lines in requirement_sections.items():
        if title == DEFAULT_MODULE and not lines:
            continue
        if title not in modules:
            modules.append(title)
    return modules or [DEFAULT_MODULE]


def _extract_risks(defect_sections: OrderedDict[str, list[str]]) -> list[str]:
    risks: list[str] = []
    for lines in defect_sections.values():
        for line in lines:
            if any(keyword in line for keyword in HIGH_RISK_KEYWORDS):
                risks.append(line)
    return risks[:6]


def build_business_brief(bundle: DocumentBundle) -> BusinessBrief:
    requirement_sections = parse_sections(bundle.requirement, DEFAULT_MODULE)
    history_sections = parse_sections(bundle.history, "History")
    defect_sections = parse_sections(bundle.defects, "Defects")

    modules = _extract_modules(requirement_sections)
    core_flows: list[str] = []
    for lines in requirement_sections.values():
        for line in lines:
            if len(core_flows) >= 6:
                break
            core_flows.append(line)
        if len(core_flows) >= 6:
            break

    high_risks = _extract_risks(defect_sections)
    if not high_risks:
        for lines in history_sections.values():
            for line in lines[:3]:
                high_risks.append(f"历史变更关注: {line}")

    summary_parts = [
        f"当前需求涉及 {len(modules)} 个模块。",
        f"提炼出 {len(core_flows)} 条核心业务流程。",
        f"结合历史缺陷整理出 {len(high_risks)} 个高风险关注点。",
    ]
    summary = " ".join(summary_parts)

    return BusinessBrief(
        summary=summary,
        modules=modules,
        core_flows=core_flows,
        high_risks=high_risks,
    )


def _infer_categories(feature: str, risk_pool: list[str]) -> list[str]:
    categories = ["main_flow", "input_validation", "error_handling"]

    if any(keyword in feature for keyword in PERMISSION_KEYWORDS):
        categories.append("permission")
    if any(keyword in feature for keyword in STATE_KEYWORDS):
        categories.append("state_transition")
    if any(keyword in feature for keyword in DATA_KEYWORDS):
        categories.append("data_consistency")
    if any(feature_keyword in risk for risk in risk_pool for feature_keyword in feature.split()):
        categories.append("regression")

    normalized: list[str] = []
    for category in categories:
        if category not in normalized:
            normalized.append(category)
    return normalized


def generate_test_points(bundle: DocumentBundle, brief: BusinessBrief) -> list[TestPoint]:
    requirement_sections = parse_sections(bundle.requirement, DEFAULT_MODULE)
    points: list[TestPoint] = []
    counter = 1

    for module, lines in requirement_sections.items():
        if not lines:
            continue

        for feature in lines:
            categories = _infer_categories(feature, brief.high_risks)
            for category in categories:
                label = CATEGORY_LABELS[category]
                priority = "P0" if category in {"main_flow", "regression"} else "P1"
                if category == "error_handling":
                    priority = "P2"

                scenario = f"围绕“{feature}”验证{label}场景是否符合业务预期。"
                expected_focus = _build_expected_focus(feature, category)
                tags = [module, label]
                if category == "regression":
                    tags.append("历史缺陷")

                points.append(
                    TestPoint(
                        point_id=f"TP-{counter:03d}",
                        module=module,
                        title=f"[{module}] {feature} - {label}",
                        category=category,
                        priority=priority,
                        scenario=scenario,
                        expected_focus=expected_focus,
                        sources=[feature],
                        tags=tags,
                    )
                )
                counter += 1

    if "regression" not in {point.category for point in points}:
        for risk in brief.high_risks:
            points.append(
                TestPoint(
                    point_id=f"TP-{counter:03d}",
                    module=brief.modules[0],
                    title=f"[{brief.modules[0]}] 历史缺陷回归 - {risk[:24]}",
                    category="regression",
                    priority="P0",
                    scenario=f"针对历史缺陷“{risk}”补充回归验证。",
                    expected_focus="确认历史问题不再复现，且不会引入相邻业务回归。",
                    sources=[risk],
                    tags=[brief.modules[0], "缺陷回归", "历史缺陷"],
                )
            )
            counter += 1

    return points


def _build_expected_focus(feature: str, category: str) -> str:
    if category == "main_flow":
        return f"确认“{feature}”的主业务链路成功，关键结果和状态正确落地。"
    if category == "input_validation":
        return f"确认“{feature}”相关输入在必填、格式和边界条件下均有明确反馈。"
    if category == "error_handling":
        return f"确认“{feature}”遇到异常依赖或非法状态时返回合理错误并可定位。"
    if category == "permission":
        return f"确认“{feature}”在不同角色和登录态下的访问控制符合预期。"
    if category == "state_transition":
        return f"确认“{feature}”前后状态流转正确，不出现跳态、脏态或回退遗漏。"
    if category == "data_consistency":
        return f"确认“{feature}”涉及的数据写入、回退和关联记录保持一致。"
    return f"确认“{feature}”对应的历史风险已经被覆盖。"


def generate_test_cases(test_points: list[TestPoint]) -> list[TestCase]:
    cases: list[TestCase] = []

    for index, point in enumerate(test_points, start=1):
        steps = [
            "准备符合场景要求的测试数据与账号。",
            f"执行与测试点“{point.title}”对应的业务操作。",
            "观察接口返回、页面表现或数据落库结果。",
        ]
        expected_results = [
            point.expected_focus,
            "结果可被日志、数据库或业务状态进一步验证。",
        ]

        cases.append(
            TestCase(
                case_id=f"TC-{index:03d}",
                module=point.module,
                title=point.title,
                priority=point.priority,
                preconditions=[
                    "测试环境可用。",
                    "相关基础数据已准备完毕。",
                ],
                steps=steps,
                expected_results=expected_results,
                source_point_id=point.point_id,
                tags=point.tags.copy(),
            )
        )

    return cases
