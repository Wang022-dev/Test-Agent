from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class QualityGateConfig:
    test_points_min_score: int = 85
    test_cases_min_score: int = 90
    max_auto_revision_rounds: int = 1
    block_on_high_severity: bool = True


@dataclass
class ExportConfig:
    markdown: bool = True
    csv: bool = True
    sqlite: bool = True
    xlsx: bool = True


@dataclass
class RuntimeConfig:
    node_path: str = ""
    node_modules_path: str = ""
    xlsx_builder_enabled: bool = True


@dataclass
class LLMConfig:
    enabled: bool = False
    provider: str = "rule_only"
    base_url: str = "https://api.deepseek.com"
    model: str = "deepseek-v4-pro"
    api_key_env: str = "DEEPSEEK_API_KEY"
    timeout_seconds: int = 60
    thinking_enabled: bool = True
    reasoning_effort: str = "high"


@dataclass
class StorageConfig:
    audit_db_path: str = "outputs/agent_runs.db"


@dataclass
class AgentConfig:
    quality_gates: QualityGateConfig = field(default_factory=QualityGateConfig)
    exports: ExportConfig = field(default_factory=ExportConfig)
    runtime: RuntimeConfig = field(default_factory=RuntimeConfig)
    llm: LLMConfig = field(default_factory=LLMConfig)
    storage: StorageConfig = field(default_factory=StorageConfig)


@dataclass
class RequestBundle:
    request_id: str
    requirement_title: str
    product: str
    domain: str
    release_version: str
    owner: str
    tags: list[str]
    requirement_path: Path
    history_path: Path
    defects_path: Path


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _resolve_path(base_dir: Path, raw_path: str) -> Path:
    candidate = Path(raw_path)
    if candidate.is_absolute():
        return candidate
    return (base_dir / candidate).resolve()


def _resolve_runtime_value(raw_value: str, env_name: str) -> str:
    env_value = os.environ.get(env_name, "").strip()
    return env_value or raw_value


def load_agent_config(config_path: Path) -> AgentConfig:
    payload = _read_json(config_path)

    quality_payload = payload.get("quality_gates", {})
    export_payload = payload.get("exports", {})
    runtime_payload = payload.get("runtime", {})
    llm_payload = payload.get("llm", {})
    storage_payload = payload.get("storage", {})

    return AgentConfig(
        quality_gates=QualityGateConfig(
            test_points_min_score=quality_payload.get("test_points_min_score", 85),
            test_cases_min_score=quality_payload.get("test_cases_min_score", 90),
            max_auto_revision_rounds=quality_payload.get(
                "max_auto_revision_rounds",
                1,
            ),
            block_on_high_severity=quality_payload.get(
                "block_on_high_severity",
                True,
            ),
        ),
        exports=ExportConfig(
            markdown=export_payload.get("markdown", True),
            csv=export_payload.get("csv", True),
            sqlite=export_payload.get("sqlite", True),
            xlsx=export_payload.get("xlsx", True),
        ),
        runtime=RuntimeConfig(
            node_path=_resolve_runtime_value(
                runtime_payload.get("node_path", ""),
                "TEST_AGENT_NODE_PATH",
            ),
            node_modules_path=_resolve_runtime_value(
                runtime_payload.get("node_modules_path", ""),
                "TEST_AGENT_NODE_MODULES_PATH",
            ),
            xlsx_builder_enabled=runtime_payload.get("xlsx_builder_enabled", True),
        ),
        llm=LLMConfig(
            enabled=llm_payload.get("enabled", False),
            provider=llm_payload.get("provider", "rule_only"),
            base_url=llm_payload.get("base_url", "https://api.deepseek.com"),
            model=llm_payload.get("model", "deepseek-v4-pro"),
            api_key_env=llm_payload.get("api_key_env", "DEEPSEEK_API_KEY"),
            timeout_seconds=llm_payload.get("timeout_seconds", 60),
            thinking_enabled=llm_payload.get("thinking_enabled", True),
            reasoning_effort=llm_payload.get("reasoning_effort", "high"),
        ),
        storage=StorageConfig(
            audit_db_path=storage_payload.get(
                "audit_db_path",
                "outputs/agent_runs.db",
            )
        ),
    )


def load_request_bundle(bundle_path: Path) -> RequestBundle:
    payload = _read_json(bundle_path)
    base_dir = bundle_path.parent
    documents = payload["documents"]

    return RequestBundle(
        request_id=payload["request_id"],
        requirement_title=payload["requirement_title"],
        product=payload["product"],
        domain=payload["domain"],
        release_version=payload["release_version"],
        owner=payload["owner"],
        tags=payload.get("tags", []),
        requirement_path=_resolve_path(base_dir, documents["requirement"]),
        history_path=_resolve_path(base_dir, documents["history"]),
        defects_path=_resolve_path(base_dir, documents["defects"]),
    )
