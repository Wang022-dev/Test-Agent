from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass

from .analyzer import build_business_brief, generate_test_cases, generate_test_points
from .config import LLMConfig
from .models import BusinessBrief, DocumentBundle, TestCase, TestPoint


VALID_CATEGORIES = {
    "main_flow",
    "input_validation",
    "error_handling",
    "permission",
    "state_transition",
    "data_consistency",
    "regression",
}

VALID_PRIORITIES = {"P0", "P1", "P2"}


class RuleBasedPlanningProvider:
    def build_business_brief(self, bundle: DocumentBundle) -> BusinessBrief:
        return build_business_brief(bundle)

    def generate_test_points(
        self,
        bundle: DocumentBundle,
        brief: BusinessBrief,
    ) -> list[TestPoint]:
        return generate_test_points(bundle, brief)

    def generate_test_cases(self, test_points: list[TestPoint]) -> list[TestCase]:
        return generate_test_cases(test_points)


@dataclass
class DeepSeekClient:
    base_url: str
    api_key_env: str
    model: str
    timeout_seconds: int
    thinking_enabled: bool
    reasoning_effort: str

    def chat_json(self, system_prompt: str, user_prompt: str) -> dict:
        api_key = os.environ.get(self.api_key_env, "").strip()
        if not api_key:
            raise RuntimeError(f"Missing API key env: {self.api_key_env}")

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "response_format": {"type": "json_object"},
            "stream": False,
        }
        if self.thinking_enabled:
            payload["thinking"] = {"type": "enabled"}
            payload["reasoning_effort"] = self.reasoning_effort

        request = urllib.request.Request(
            url=self.base_url.rstrip("/") + "/chat/completions",
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                raw = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"DeepSeek HTTP error: {exc.code} {detail}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"DeepSeek network error: {exc}") from exc

        parsed = json.loads(raw)
        content = parsed["choices"][0]["message"]["content"]
        return json.loads(content)


class DeepSeekPlanningProvider:
    def __init__(self, client: DeepSeekClient) -> None:
        self.client = client

    def build_business_brief(self, bundle: DocumentBundle) -> BusinessBrief:
        response = self.client.chat_json(
            system_prompt=BUSINESS_BRIEF_SYSTEM_PROMPT,
            user_prompt=build_business_brief_prompt(bundle),
        )
        return BusinessBrief(
            summary=str(response["summary"]).strip(),
            modules=_clean_string_list(response.get("modules", [])),
            core_flows=_clean_string_list(response.get("core_flows", [])),
            high_risks=_clean_string_list(response.get("high_risks", [])),
        )

    def generate_test_points(
        self,
        bundle: DocumentBundle,
        brief: BusinessBrief,
    ) -> list[TestPoint]:
        response = self.client.chat_json(
            system_prompt=TEST_POINTS_SYSTEM_PROMPT,
            user_prompt=build_test_points_prompt(bundle, brief),
        )
        items = response.get("test_points", [])
        points: list[TestPoint] = []
        for index, item in enumerate(items, start=1):
            category = str(item.get("category", "main_flow")).strip()
            if category not in VALID_CATEGORIES:
                category = "main_flow"

            priority = str(item.get("priority", "P1")).strip()
            if priority not in VALID_PRIORITIES:
                priority = "P1"

            points.append(
                TestPoint(
                    point_id=f"TP-{index:03d}",
                    module=str(item.get("module", "General")).strip() or "General",
                    title=str(item.get("title", f"Test Point {index}")).strip(),
                    category=category,
                    priority=priority,
                    scenario=str(item.get("scenario", "")).strip(),
                    expected_focus=str(item.get("expected_focus", "")).strip(),
                    sources=_clean_string_list(item.get("sources", [])),
                    tags=_clean_string_list(item.get("tags", [])),
                )
            )
        return points

    def generate_test_cases(self, test_points: list[TestPoint]) -> list[TestCase]:
        response = self.client.chat_json(
            system_prompt=TEST_CASES_SYSTEM_PROMPT,
            user_prompt=build_test_cases_prompt(test_points),
        )
        items = response.get("test_cases", [])
        cases: list[TestCase] = []
        for index, item in enumerate(items, start=1):
            priority = str(item.get("priority", "P1")).strip()
            if priority not in VALID_PRIORITIES:
                priority = "P1"

            cases.append(
                TestCase(
                    case_id=f"TC-{index:03d}",
                    module=str(item.get("module", "General")).strip() or "General",
                    title=str(item.get("title", f"Test Case {index}")).strip(),
                    priority=priority,
                    preconditions=_clean_string_list(item.get("preconditions", [])),
                    steps=_clean_string_list(item.get("steps", [])),
                    expected_results=_clean_string_list(
                        item.get("expected_results", [])
                    ),
                    source_point_id=str(item.get("source_point_id", "")).strip(),
                    tags=_clean_string_list(item.get("tags", [])),
                )
            )
        return cases


class HybridPlanningProvider:
    def __init__(self, llm_config: LLMConfig) -> None:
        self.rule_provider = RuleBasedPlanningProvider()
        self.deepseek_provider = self._build_deepseek_provider(llm_config)
        self.provider_name = (
            "deepseek_hybrid" if self.deepseek_provider else "rule_only"
        )
        self.last_call_source = "rule_only"

    def _build_deepseek_provider(
        self,
        llm_config: LLMConfig,
    ) -> DeepSeekPlanningProvider | None:
        if not llm_config.enabled or llm_config.provider != "deepseek":
            return None
        return DeepSeekPlanningProvider(
            DeepSeekClient(
                base_url=llm_config.base_url,
                api_key_env=llm_config.api_key_env,
                model=llm_config.model,
                timeout_seconds=llm_config.timeout_seconds,
                thinking_enabled=llm_config.thinking_enabled,
                reasoning_effort=llm_config.reasoning_effort,
            )
        )

    def build_business_brief(self, bundle: DocumentBundle) -> BusinessBrief:
        if self.deepseek_provider:
            try:
                result = self.deepseek_provider.build_business_brief(bundle)
                self.last_call_source = "deepseek"
                return result
            except Exception:
                pass
        self.last_call_source = "rule_fallback"
        return self.rule_provider.build_business_brief(bundle)

    def generate_test_points(
        self,
        bundle: DocumentBundle,
        brief: BusinessBrief,
    ) -> list[TestPoint]:
        if self.deepseek_provider:
            try:
                points = self.deepseek_provider.generate_test_points(bundle, brief)
                if points:
                    self.last_call_source = "deepseek"
                    return points
            except Exception:
                pass
        self.last_call_source = "rule_fallback"
        return self.rule_provider.generate_test_points(bundle, brief)

    def generate_test_cases(self, test_points: list[TestPoint]) -> list[TestCase]:
        if self.deepseek_provider:
            try:
                cases = self.deepseek_provider.generate_test_cases(test_points)
                if cases:
                    self.last_call_source = "deepseek"
                    return cases
            except Exception:
                pass
        self.last_call_source = "rule_fallback"
        return self.rule_provider.generate_test_cases(test_points)


def _clean_string_list(items) -> list[str]:
    result: list[str] = []
    for item in items:
        text = str(item).strip()
        if text:
            result.append(text)
    return result


BUSINESS_BRIEF_SYSTEM_PROMPT = """
You are a senior QA analyst. Output json only.
Summarize the requirement, business modules, core flows, and high risks.
Return a JSON object with keys:
summary, modules, core_flows, high_risks.
""".strip()


TEST_POINTS_SYSTEM_PROMPT = """
You are a senior test architect. Output json only.
Generate structured API/business test points from the provided requirement context.
Each test point must include:
module, title, category, priority, scenario, expected_focus, sources, tags.
Allowed category values:
main_flow, input_validation, error_handling, permission, state_transition,
data_consistency, regression.
Allowed priority values:
P0, P1, P2.
Return a JSON object with key test_points.
""".strip()


TEST_CASES_SYSTEM_PROMPT = """
You are a senior QA engineer. Output json only.
Expand test points into executable detailed test cases.
Each test case must include:
module, title, priority, preconditions, steps, expected_results, source_point_id, tags.
Return a JSON object with key test_cases.
""".strip()


def build_business_brief_prompt(bundle: DocumentBundle) -> str:
    return (
        "Please read the following requirement package and produce json.\n\n"
        f"[Requirement]\n{bundle.requirement}\n\n"
        f"[History]\n{bundle.history}\n\n"
        f"[Defects]\n{bundle.defects}\n"
    )


def build_test_points_prompt(bundle: DocumentBundle, brief: BusinessBrief) -> str:
    return (
        "Please generate json test_points based on the requirement package and business brief.\n\n"
        f"[Business Brief]\n{json.dumps(brief.to_dict(), ensure_ascii=False, indent=2)}\n\n"
        f"[Requirement]\n{bundle.requirement}\n\n"
        f"[History]\n{bundle.history}\n\n"
        f"[Defects]\n{bundle.defects}\n"
    )


def build_test_cases_prompt(test_points: list[TestPoint]) -> str:
    payload = [point.to_dict() for point in test_points]
    return (
        "Please expand the following test points into executable test cases in json.\n\n"
        f"[Test Points]\n{json.dumps(payload, ensure_ascii=False, indent=2)}\n"
    )
