from __future__ import annotations

import argparse
from pathlib import Path

from agent.config import load_agent_config, load_request_bundle
from agent.runtime import CompanyTestPlanningAgent


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the company-style test planning agent.",
    )
    parser.add_argument(
        "--config",
        default="config/agent_config.json",
        help="Path to agent config JSON, relative to the project root by default.",
    )
    parser.add_argument(
        "--bundle",
        default="sample_inputs/request_bundle.json",
        help="Path to request bundle JSON, relative to the project root by default.",
    )
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    root_dir = Path(__file__).resolve().parent
    config_path = (root_dir / args.config).resolve()
    bundle_path = (root_dir / args.bundle).resolve()

    config = load_agent_config(config_path)
    bundle = load_request_bundle(bundle_path)
    agent = CompanyTestPlanningAgent(root_dir=root_dir, config=config)
    result = agent.run(bundle)

    print(f"[PASS] Run ID: {result.run_id}")
    print(f"[PASS] Status: {result.status}")
    print(f"[PASS] Output directory: {result.output_dir}")
    print(f"[PASS] Audit DB: {result.audit_db_path}")
    print(f"[PASS] Test point gate: {result.point_gate.status} ({result.point_gate.score})")
    print(f"[PASS] Test case gate: {result.case_gate.status} ({result.case_gate.score})")
    if result.xlsx_path:
        print(f"[PASS] Workbook: {result.xlsx_path}")


if __name__ == "__main__":
    main()
