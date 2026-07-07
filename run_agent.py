from __future__ import annotations

from pathlib import Path

from agent.workflow import run_agent_workflow


def main() -> None:
    root_dir = Path(__file__).resolve().parent
    sample_input_dir = root_dir / "sample_inputs"
    output_root = root_dir / "outputs"

    result_dir = run_agent_workflow(
        requirement_path=sample_input_dir / "requirement.md",
        history_path=sample_input_dir / "history.md",
        defects_path=sample_input_dir / "defects.md",
        output_root=output_root,
    )

    print(f"[PASS] Agent workflow finished. Outputs saved to: {result_dir}")


if __name__ == "__main__":
    main()
