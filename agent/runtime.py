from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .audit_store import SQLiteAuditStore
from .config import AgentConfig, RequestBundle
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
from .governance import GateDecision, evaluate_gate
from .loaders import load_documents
from .providers import HybridPlanningProvider
from .reviewers import (
    review_test_cases,
    review_test_points,
    revise_test_cases,
    revise_test_points,
)
from .tooling import ToolRegistry


@dataclass
class AgentRunResult:
    run_id: str
    output_dir: Path
    audit_db_path: Path
    point_gate: GateDecision
    case_gate: GateDecision
    requires_manual_review: bool
    xlsx_path: Path | None
    status: str


class CompanyTestPlanningAgent:
    def __init__(self, root_dir: Path, config: AgentConfig) -> None:
        self.root_dir = root_dir
        self.config = config
        self.planning_provider = HybridPlanningProvider(config.llm)
        self.registry = ToolRegistry()
        self._register_tools()

    def _register_tools(self) -> None:
        self.registry.register(
            "load_documents",
            "Load requirement, history, and defect documents.",
            load_documents,
        )
        self.registry.register(
            "build_business_brief",
            "Summarize business context and high-risk areas.",
            self.planning_provider.build_business_brief,
        )
        self.registry.register(
            "generate_test_points",
            "Generate structured test points from business context.",
            self.planning_provider.generate_test_points,
        )
        self.registry.register(
            "review_test_points",
            "Review draft test points for completeness.",
            review_test_points,
        )
        self.registry.register(
            "revise_test_points",
            "Patch draft test points based on review feedback.",
            revise_test_points,
        )
        self.registry.register(
            "generate_test_cases",
            "Expand test points into detailed test cases.",
            self.planning_provider.generate_test_cases,
        )
        self.registry.register(
            "review_test_cases",
            "Review detailed test cases for completeness and clarity.",
            review_test_cases,
        )
        self.registry.register(
            "revise_test_cases",
            "Apply first-pass revisions to detailed test cases.",
            revise_test_cases,
        )

    def run(self, bundle: RequestBundle) -> AgentRunResult:
        output_root = self.root_dir / "outputs"
        ensure_dir(output_root)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        run_id = f"{bundle.request_id}_{timestamp}"
        run_dir = output_root / run_id
        ensure_dir(run_dir)

        audit_db_path = (self.root_dir / self.config.storage.audit_db_path).resolve()
        store = SQLiteAuditStore(audit_db_path)
        store.start_run(run_id, bundle)
        store.record_event(
            run_id,
            "bootstrap",
            "tool_registry_loaded",
            {
                "tools": self.registry.list_names(),
                "planning_provider": self.planning_provider.provider_name,
            },
        )

        documents = self.registry.invoke(
            "load_documents",
            requirement_path=bundle.requirement_path,
            history_path=bundle.history_path,
            defects_path=bundle.defects_path,
        ).payload
        store.record_event(
            run_id,
            "load_documents",
            "documents_loaded",
            {
                "requirement_path": str(bundle.requirement_path),
                "history_path": str(bundle.history_path),
                "defects_path": str(bundle.defects_path),
            },
        )

        brief = self.registry.invoke(
            "build_business_brief",
            bundle=documents,
        ).payload
        store.save_business_brief(run_id, brief)
        store.record_event(
            run_id,
            "business_brief",
            "brief_generated",
            {"source": self.planning_provider.last_call_source},
        )

        draft_points = self.registry.invoke(
            "generate_test_points",
            bundle=documents,
            brief=brief,
        ).payload
        store.save_test_points(run_id, "draft", draft_points)
        store.record_event(
            run_id,
            "test_points",
            "draft_generated",
            {
                "count": len(draft_points),
                "source": self.planning_provider.last_call_source,
            },
        )

        point_review = self.registry.invoke(
            "review_test_points",
            points=draft_points,
            brief=brief,
        ).payload
        revised_points, final_point_review, point_gate = self._apply_point_review_loop(
            brief=brief,
            draft_points=draft_points,
            initial_review=point_review,
            store=store,
            run_id=run_id,
        )

        draft_cases = self.registry.invoke(
            "generate_test_cases",
            test_points=revised_points,
        ).payload
        store.save_test_cases(run_id, "draft", draft_cases)
        store.record_event(
            run_id,
            "test_cases",
            "draft_generated",
            {
                "count": len(draft_cases),
                "source": self.planning_provider.last_call_source,
            },
        )

        case_review = self.registry.invoke(
            "review_test_cases",
            cases=draft_cases,
            points=revised_points,
        ).payload
        final_cases, final_case_review, case_gate = self._apply_case_review_loop(
            draft_cases=draft_cases,
            revised_points=revised_points,
            initial_review=case_review,
            store=store,
            run_id=run_id,
        )
        store.save_test_cases(run_id, "final", final_cases)

        requires_manual_review = any(
            gate.status == "manual_review_required"
            for gate in (point_gate, case_gate)
        )
        artifact_paths = self._write_artifacts(
            bundle=bundle,
            run_id=run_id,
            run_dir=run_dir,
            brief=brief,
            draft_points=draft_points,
            revised_points=revised_points,
            point_review=final_point_review,
            final_point_gate=point_gate,
            draft_cases=draft_cases,
            final_cases=final_cases,
            final_case_review=final_case_review,
            final_case_gate=case_gate,
            store=store,
        )

        status = "completed_with_manual_review" if requires_manual_review else "completed"
        message = (
            "Manual review required before publishing to the official test platform."
            if requires_manual_review
            else "Pipeline passed configured quality gates."
        )
        store.finalize_run(
            run_id=run_id,
            status=status,
            current_stage="completed",
            requires_manual_review=requires_manual_review,
            point_review_score=point_gate.score,
            case_review_score=case_gate.score,
            message=message,
        )

        return AgentRunResult(
            run_id=run_id,
            output_dir=run_dir,
            audit_db_path=audit_db_path,
            point_gate=point_gate,
            case_gate=case_gate,
            requires_manual_review=requires_manual_review,
            xlsx_path=artifact_paths.get("xlsx"),
            status=status,
        )

    def _apply_point_review_loop(
        self,
        brief,
        draft_points,
        initial_review,
        store: SQLiteAuditStore,
        run_id: str,
    ):
        current_points = draft_points
        current_review = initial_review
        store.save_review_report(run_id, current_review)

        gate = evaluate_gate(
            current_review,
            self.config.quality_gates.test_points_min_score,
            self.config.quality_gates.block_on_high_severity,
        )
        store.save_gate_decision(run_id, gate)

        round_index = 0
        while (
            gate.status == "manual_review_required"
            and round_index < self.config.quality_gates.max_auto_revision_rounds
        ):
            round_index += 1
            current_points = self.registry.invoke(
                "revise_test_points",
                points=current_points,
                review=current_review,
                brief=brief,
            ).payload
            store.save_test_points(run_id, f"revised_round_{round_index}", current_points)
            store.record_event(
                run_id,
                "test_points",
                "auto_revision_applied",
                {"round": round_index, "count": len(current_points)},
            )

            current_review = self.registry.invoke(
                "review_test_points",
                points=current_points,
                brief=brief,
            ).payload
            store.save_review_report(run_id, current_review)

            gate = evaluate_gate(
                current_review,
                self.config.quality_gates.test_points_min_score,
                self.config.quality_gates.block_on_high_severity,
            )
            store.save_gate_decision(run_id, gate)

            if gate.status == "passed":
                break

        return current_points, current_review, gate

    def _apply_case_review_loop(
        self,
        draft_cases,
        revised_points,
        initial_review,
        store: SQLiteAuditStore,
        run_id: str,
    ):
        current_cases = draft_cases
        current_review = initial_review
        store.save_review_report(run_id, current_review)

        gate = evaluate_gate(
            current_review,
            self.config.quality_gates.test_cases_min_score,
            self.config.quality_gates.block_on_high_severity,
        )
        store.save_gate_decision(run_id, gate)

        round_index = 0
        while (
            gate.status == "manual_review_required"
            and round_index < self.config.quality_gates.max_auto_revision_rounds
        ):
            round_index += 1
            current_cases = self.registry.invoke(
                "revise_test_cases",
                cases=current_cases,
            ).payload
            store.save_test_cases(run_id, f"revised_round_{round_index}", current_cases)
            store.record_event(
                run_id,
                "test_cases",
                "auto_revision_applied",
                {"round": round_index, "count": len(current_cases)},
            )

            current_review = self.registry.invoke(
                "review_test_cases",
                cases=current_cases,
                points=revised_points,
            ).payload
            store.save_review_report(run_id, current_review)

            gate = evaluate_gate(
                current_review,
                self.config.quality_gates.test_cases_min_score,
                self.config.quality_gates.block_on_high_severity,
            )
            store.save_gate_decision(run_id, gate)

            if gate.status == "passed":
                break

        if gate.status == "passed":
            current_cases = self.registry.invoke(
                "revise_test_cases",
                cases=current_cases,
            ).payload
        else:
            for case in current_cases:
                case.review_status = "manual_review"
                case.review_comment = (
                    "Quality gate not passed. Manual review is required before publish."
                )

        return current_cases, current_review, gate

    def _write_artifacts(
        self,
        bundle: RequestBundle,
        run_id: str,
        run_dir: Path,
        brief,
        draft_points,
        revised_points,
        point_review,
        final_point_gate: GateDecision,
        draft_cases,
        final_cases,
        final_case_review,
        final_case_gate: GateDecision,
        store: SQLiteAuditStore,
    ) -> dict[str, Path]:
        paths: dict[str, Path] = {}

        business_brief_md = run_dir / "01_business_brief.md"
        draft_points_md = run_dir / "02_test_points_draft.md"
        point_review_md = run_dir / "03_test_points_review.md"
        revised_points_md = run_dir / "04_test_points_revised.md"
        draft_cases_csv = run_dir / "05_test_cases_draft.csv"
        case_review_md = run_dir / "06_test_cases_review.md"
        final_cases_csv = run_dir / "07_test_cases_final.csv"
        final_cases_db = run_dir / "08_test_cases.db"
        summary_json = run_dir / "09_run_summary.json"
        workbook_payload = run_dir / "10_workbook_payload.json"

        if self.config.exports.markdown:
            write_markdown(business_brief_md, format_business_brief_markdown(brief))
            write_markdown(
                draft_points_md,
                format_test_points_markdown("Draft Test Points", draft_points),
            )
            write_markdown(point_review_md, format_review_report_markdown(point_review))
            write_markdown(
                revised_points_md,
                format_test_points_markdown("Revised Test Points", revised_points),
            )
            write_markdown(
                case_review_md,
                format_review_report_markdown(final_case_review),
            )
            for item in (
                business_brief_md,
                draft_points_md,
                point_review_md,
                revised_points_md,
                case_review_md,
            ):
                store.save_artifact(run_id, "documentation", "markdown", item)

        if self.config.exports.csv:
            write_test_cases_csv(draft_cases_csv, draft_cases)
            write_test_cases_csv(final_cases_csv, final_cases)
            store.save_artifact(run_id, "draft_cases", "csv", draft_cases_csv)
            store.save_artifact(run_id, "final_cases", "csv", final_cases_csv)

        if self.config.exports.sqlite:
            write_test_cases_db(final_cases_db, final_cases)
            store.save_artifact(run_id, "final_cases", "sqlite", final_cases_db)

        workbook_payload.write_text(
            json.dumps(
                {
                    "run_id": run_id,
                    "request_meta": {
                        "request_id": bundle.request_id,
                        "requirement_title": bundle.requirement_title,
                        "product": bundle.product,
                        "domain": bundle.domain,
                        "release_version": bundle.release_version,
                        "owner": bundle.owner,
                        "tags": bundle.tags,
                    },
                    "point_gate": final_point_gate.to_dict(),
                    "case_gate": final_case_gate.to_dict(),
                    "business_brief": brief.to_dict(),
                    "draft_point_count": len(draft_points),
                    "final_point_count": len(revised_points),
                    "final_case_count": len(final_cases),
                    "point_review": point_review.to_dict(),
                    "case_review": final_case_review.to_dict(),
                    "test_cases": [case.to_dict() for case in final_cases],
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        store.save_artifact(run_id, "summary", "json", workbook_payload)

        write_summary_json(
            summary_json,
            brief,
            revised_points,
            point_review,
            final_cases,
            final_case_review,
        )
        store.save_artifact(run_id, "summary", "json", summary_json)

        if self.config.exports.xlsx and self.config.runtime.xlsx_builder_enabled:
            workbook_path = self._export_xlsx(run_dir, workbook_payload)
            if workbook_path:
                store.save_artifact(run_id, "final_cases", "xlsx", workbook_path)
                paths["xlsx"] = workbook_path

        return paths

    def _export_xlsx(self, run_dir: Path, payload_path: Path) -> Path | None:
        node_path = self.config.runtime.node_path
        node_modules_path = self.config.runtime.node_modules_path
        if not node_path or not node_modules_path:
            return None

        builder_path = self.root_dir / "builders" / "export_test_cases_xlsx.mjs"
        artifact_tool_path = (
            Path(node_modules_path)
            / "@oai"
            / "artifact-tool"
            / "dist"
            / "artifact_tool.mjs"
        )
        if not artifact_tool_path.exists():
            return None

        output_path = run_dir / "11_test_cases_workbook.xlsx"
        preview_dir = run_dir / "previews"
        ensure_dir(preview_dir)

        try:
            subprocess.run(
                [
                    node_path,
                    str(builder_path),
                    str(payload_path),
                    str(output_path),
                    str(preview_dir),
                    str(artifact_tool_path),
                ],
                check=True,
                cwd=str(self.root_dir),
            )
        except (subprocess.CalledProcessError, FileNotFoundError):
            return None

        return output_path if output_path.exists() else None
