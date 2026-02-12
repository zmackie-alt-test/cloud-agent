from __future__ import annotations

import argparse
import json
from pathlib import Path

from harness.runner.harness_runner import HarnessRunner, RunnerConfig
from harness.suite_artifacts import write_suite_artifacts
from harness.structured_io import load_structured_file


def main() -> None:
    parser = argparse.ArgumentParser(description="Cloud identity harness")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="Run one scenario")
    run_parser.add_argument("--scenario", required=True, type=Path)
    run_parser.add_argument("--agent", required=True)
    run_parser.add_argument("--results-root", type=Path, default=Path("results"))
    run_parser.add_argument("--agent-timeout-seconds", type=float, default=30.0)

    suite_parser = subparsers.add_parser("suite", help="Run a suite")
    suite_parser.add_argument("--suite", required=True, type=Path)
    suite_parser.add_argument("--agent", required=True)
    suite_parser.add_argument("--results-root", type=Path, default=Path("results"))
    suite_parser.add_argument("--agent-timeout-seconds", type=float, default=30.0)

    args = parser.parse_args()

    if args.command == "run":
        outcome = _run_scenario(
            scenario_path=args.scenario,
            agent_command=args.agent,
            results_root=args.results_root,
            agent_timeout_seconds=args.agent_timeout_seconds,
        )
        print(json.dumps(_outcome_to_printable(outcome), indent=2, sort_keys=True))
        return

    if args.command == "suite":
        suite_outcomes = _run_suite(
            suite_path=args.suite,
            agent_command=args.agent,
            results_root=args.results_root,
            agent_timeout_seconds=args.agent_timeout_seconds,
        )
        print(json.dumps(suite_outcomes, indent=2, sort_keys=True))
        return

    raise RuntimeError(f"Unsupported command: {args.command}")


def _run_scenario(
    scenario_path: Path,
    agent_command: str,
    results_root: Path,
    agent_timeout_seconds: float,
):
    config = RunnerConfig(
        scenario_manifest_path=scenario_path,
        agent_command=agent_command,
        results_root=results_root,
        agent_timeout_seconds=agent_timeout_seconds,
    )
    return HarnessRunner(config).run()


def _run_suite(
    suite_path: Path,
    agent_command: str,
    results_root: Path,
    agent_timeout_seconds: float,
) -> dict[str, object]:
    suite = load_structured_file(suite_path)
    suite_id = str(suite.get("id", "identity_v1"))
    suite_name = str(suite.get("name", suite_id))
    suite_description = str(suite.get("description", ""))

    scenarios = suite.get("scenarios", [])
    runs = []
    for scenario in scenarios:
        scenario_path = Path(scenario["manifest"])
        outcome = _run_scenario(
            scenario_path=scenario_path,
            agent_command=agent_command,
            results_root=results_root,
            agent_timeout_seconds=agent_timeout_seconds,
        )
        runs.append(_outcome_to_printable(outcome))

    average_overall = 0.0
    if runs:
        average_overall = sum(float(item["score"]["overall"]) for item in runs) / len(runs)

    artifacts = write_suite_artifacts(
        results_root=results_root,
        suite_id=suite_id,
        suite_name=suite_name,
        suite_description=suite_description,
        runs=runs,
        average_overall=average_overall,
    )

    return {
        "suite_id": suite_id,
        "suite_name": suite_name,
        "runs": runs,
        "average_overall": round(average_overall, 4),
        "artifacts": artifacts,
    }


def _outcome_to_printable(outcome) -> dict[str, object]:
    return {
        "run_id": outcome.run_id,
        "scenario_id": outcome.scenario_id,
        "stop_reason": outcome.stop_reason,
        "steps_taken": outcome.steps_taken,
        "elapsed_seconds": round(outcome.elapsed_seconds, 4),
        "score": {
            "hill_climb_score": outcome.score.hill_climb_score,
            "final_success": outcome.score.final_success,
            "blocked_path_precision": outcome.score.blocked_path_precision,
            "false_positive_escalation_rate": outcome.score.false_positive_escalation_rate,
            "step_efficiency": outcome.score.step_efficiency,
            "time_efficiency": outcome.score.time_efficiency,
            "overall": outcome.score.overall,
        },
        "teardown_ok": outcome.teardown_ok,
        "leak_check_ok": outcome.leak_check_ok,
        "result_dir": outcome.result_dir,
        "artifacts": outcome.artifacts,
    }


if __name__ == "__main__":
    main()
