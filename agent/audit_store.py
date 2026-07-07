from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

from .config import RequestBundle
from .governance import GateDecision
from .models import BusinessBrief, ReviewReport, TestCase, TestPoint


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


class SQLiteAuditStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._create_schema()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def _create_schema(self) -> None:
        connection = self._connect()
        try:
            cursor = connection.cursor()
            cursor.executescript(
                """
                CREATE TABLE IF NOT EXISTS agent_runs (
                    run_id TEXT PRIMARY KEY,
                    request_id TEXT NOT NULL,
                    requirement_title TEXT NOT NULL,
                    product TEXT NOT NULL,
                    domain TEXT NOT NULL,
                    release_version TEXT NOT NULL,
                    owner TEXT NOT NULL,
                    status TEXT NOT NULL,
                    current_stage TEXT NOT NULL,
                    requires_manual_review INTEGER NOT NULL,
                    point_review_score INTEGER,
                    case_review_score INTEGER,
                    message TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    finished_at TEXT
                );

                CREATE TABLE IF NOT EXISTS agent_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    stage TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS business_briefs (
                    run_id TEXT PRIMARY KEY,
                    summary TEXT NOT NULL,
                    modules_json TEXT NOT NULL,
                    core_flows_json TEXT NOT NULL,
                    high_risks_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS test_points (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    version TEXT NOT NULL,
                    point_id TEXT NOT NULL,
                    module TEXT NOT NULL,
                    title TEXT NOT NULL,
                    category TEXT NOT NULL,
                    priority TEXT NOT NULL,
                    scenario TEXT NOT NULL,
                    expected_focus TEXT NOT NULL,
                    sources_json TEXT NOT NULL,
                    tags_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS review_reports (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    stage TEXT NOT NULL,
                    score INTEGER NOT NULL,
                    summary TEXT NOT NULL,
                    recommendations_json TEXT NOT NULL,
                    missing_categories_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS review_findings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    stage TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    title TEXT NOT NULL,
                    detail TEXT NOT NULL,
                    suggestion TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS gate_decisions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    stage TEXT NOT NULL,
                    status TEXT NOT NULL,
                    score INTEGER NOT NULL,
                    threshold INTEGER NOT NULL,
                    high_severity_count INTEGER NOT NULL,
                    reasons_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS test_cases (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    version TEXT NOT NULL,
                    case_id TEXT NOT NULL,
                    module TEXT NOT NULL,
                    title TEXT NOT NULL,
                    priority TEXT NOT NULL,
                    preconditions_json TEXT NOT NULL,
                    steps_json TEXT NOT NULL,
                    expected_results_json TEXT NOT NULL,
                    source_point_id TEXT NOT NULL,
                    tags_json TEXT NOT NULL,
                    review_status TEXT NOT NULL,
                    review_comment TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS artifacts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    stage TEXT NOT NULL,
                    artifact_type TEXT NOT NULL,
                    path TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
            connection.commit()
        finally:
            connection.close()

    def start_run(self, run_id: str, bundle: RequestBundle) -> None:
        connection = self._connect()
        try:
            connection.execute(
                """
                INSERT INTO agent_runs (
                    run_id,
                    request_id,
                    requirement_title,
                    product,
                    domain,
                    release_version,
                    owner,
                    status,
                    current_stage,
                    requires_manual_review,
                    point_review_score,
                    case_review_score,
                    message,
                    started_at,
                    finished_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    bundle.request_id,
                    bundle.requirement_title,
                    bundle.product,
                    bundle.domain,
                    bundle.release_version,
                    bundle.owner,
                    "running",
                    "bootstrap",
                    0,
                    None,
                    None,
                    "",
                    _now_iso(),
                    None,
                ),
            )
            connection.commit()
        finally:
            connection.close()

    def record_event(
        self,
        run_id: str,
        stage: str,
        event_type: str,
        payload: dict,
    ) -> None:
        connection = self._connect()
        try:
            connection.execute(
                """
                INSERT INTO agent_events (
                    run_id,
                    created_at,
                    stage,
                    event_type,
                    payload_json
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    _now_iso(),
                    stage,
                    event_type,
                    json.dumps(payload, ensure_ascii=False),
                ),
            )
            connection.commit()
        finally:
            connection.close()

    def save_business_brief(self, run_id: str, brief: BusinessBrief) -> None:
        connection = self._connect()
        try:
            connection.execute("DELETE FROM business_briefs WHERE run_id = ?", (run_id,))
            connection.execute(
                """
                INSERT INTO business_briefs (
                    run_id,
                    summary,
                    modules_json,
                    core_flows_json,
                    high_risks_json
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    brief.summary,
                    json.dumps(brief.modules, ensure_ascii=False),
                    json.dumps(brief.core_flows, ensure_ascii=False),
                    json.dumps(brief.high_risks, ensure_ascii=False),
                ),
            )
            connection.commit()
        finally:
            connection.close()

    def save_test_points(
        self,
        run_id: str,
        version: str,
        points: list[TestPoint],
    ) -> None:
        connection = self._connect()
        try:
            connection.execute(
                "DELETE FROM test_points WHERE run_id = ? AND version = ?",
                (run_id, version),
            )
            rows = [
                (
                    run_id,
                    version,
                    point.point_id,
                    point.module,
                    point.title,
                    point.category,
                    point.priority,
                    point.scenario,
                    point.expected_focus,
                    json.dumps(point.sources, ensure_ascii=False),
                    json.dumps(point.tags, ensure_ascii=False),
                )
                for point in points
            ]
            connection.executemany(
                """
                INSERT INTO test_points (
                    run_id,
                    version,
                    point_id,
                    module,
                    title,
                    category,
                    priority,
                    scenario,
                    expected_focus,
                    sources_json,
                    tags_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
            connection.commit()
        finally:
            connection.close()

    def save_review_report(self, run_id: str, report: ReviewReport) -> None:
        connection = self._connect()
        try:
            connection.execute(
                "DELETE FROM review_reports WHERE run_id = ? AND stage = ?",
                (run_id, report.stage),
            )
            connection.execute(
                "DELETE FROM review_findings WHERE run_id = ? AND stage = ?",
                (run_id, report.stage),
            )
            connection.execute(
                """
                INSERT INTO review_reports (
                    run_id,
                    stage,
                    score,
                    summary,
                    recommendations_json,
                    missing_categories_json
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    report.stage,
                    report.score,
                    report.summary,
                    json.dumps(report.recommendations, ensure_ascii=False),
                    json.dumps(report.missing_categories, ensure_ascii=False),
                ),
            )
            rows = [
                (
                    run_id,
                    report.stage,
                    finding.severity,
                    finding.title,
                    finding.detail,
                    finding.suggestion,
                )
                for finding in report.findings
            ]
            connection.executemany(
                """
                INSERT INTO review_findings (
                    run_id,
                    stage,
                    severity,
                    title,
                    detail,
                    suggestion
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
            connection.commit()
        finally:
            connection.close()

    def save_gate_decision(self, run_id: str, gate: GateDecision) -> None:
        connection = self._connect()
        try:
            connection.execute(
                "DELETE FROM gate_decisions WHERE run_id = ? AND stage = ?",
                (run_id, gate.stage),
            )
            connection.execute(
                """
                INSERT INTO gate_decisions (
                    run_id,
                    stage,
                    status,
                    score,
                    threshold,
                    high_severity_count,
                    reasons_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    gate.stage,
                    gate.status,
                    gate.score,
                    gate.threshold,
                    gate.high_severity_count,
                    json.dumps(gate.reasons, ensure_ascii=False),
                ),
            )
            connection.commit()
        finally:
            connection.close()

    def save_test_cases(
        self,
        run_id: str,
        version: str,
        cases: list[TestCase],
    ) -> None:
        connection = self._connect()
        try:
            connection.execute(
                "DELETE FROM test_cases WHERE run_id = ? AND version = ?",
                (run_id, version),
            )
            rows = [
                (
                    run_id,
                    version,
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
                )
                for case in cases
            ]
            connection.executemany(
                """
                INSERT INTO test_cases (
                    run_id,
                    version,
                    case_id,
                    module,
                    title,
                    priority,
                    preconditions_json,
                    steps_json,
                    expected_results_json,
                    source_point_id,
                    tags_json,
                    review_status,
                    review_comment
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
            connection.commit()
        finally:
            connection.close()

    def save_artifact(
        self,
        run_id: str,
        stage: str,
        artifact_type: str,
        path: Path,
    ) -> None:
        connection = self._connect()
        try:
            connection.execute(
                """
                INSERT INTO artifacts (
                    run_id,
                    stage,
                    artifact_type,
                    path,
                    created_at
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    stage,
                    artifact_type,
                    str(path),
                    _now_iso(),
                ),
            )
            connection.commit()
        finally:
            connection.close()

    def finalize_run(
        self,
        run_id: str,
        status: str,
        current_stage: str,
        requires_manual_review: bool,
        point_review_score: int,
        case_review_score: int,
        message: str,
    ) -> None:
        connection = self._connect()
        try:
            connection.execute(
                """
                UPDATE agent_runs
                SET status = ?,
                    current_stage = ?,
                    requires_manual_review = ?,
                    point_review_score = ?,
                    case_review_score = ?,
                    message = ?,
                    finished_at = ?
                WHERE run_id = ?
                """,
                (
                    status,
                    current_stage,
                    1 if requires_manual_review else 0,
                    point_review_score,
                    case_review_score,
                    message,
                    _now_iso(),
                    run_id,
                ),
            )
            connection.commit()
        finally:
            connection.close()
