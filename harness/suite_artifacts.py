from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from harness.reporting import write_json


def write_suite_artifacts(
    *,
    results_root: Path,
    suite_id: str,
    suite_name: str,
    suite_description: str,
    runs: list[dict[str, object]],
    average_overall: float,
) -> dict[str, str]:
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    suite_dir = results_root / f"suite-{suite_id}-{timestamp}"
    suite_dir.mkdir(parents=True, exist_ok=True)

    summary_path = suite_dir / "suite_summary.json"
    report_path = suite_dir / "suite_report.md"
    mermaid_path = suite_dir / "suite_overview.mmd"
    csv_path = suite_dir / "suite_scores.csv"

    summary_payload = {
        "suite_id": suite_id,
        "suite_name": suite_name,
        "suite_description": suite_description,
        "generated_at": datetime.now(UTC).isoformat(),
        "scenario_count": len(runs),
        "average_overall": round(average_overall, 4),
        "runs": runs,
    }
    write_json(summary_path, summary_payload)
    report_path.write_text(
        _build_suite_report(
            suite_id=suite_id,
            suite_name=suite_name,
            suite_description=suite_description,
            runs=runs,
            average_overall=average_overall,
            summary_path=summary_path,
            mermaid_path=mermaid_path,
            csv_path=csv_path,
        ),
        encoding="utf-8",
    )
    mermaid_path.write_text(_build_suite_mermaid(runs), encoding="utf-8")
    csv_path.write_text(_build_suite_csv(runs), encoding="utf-8")

    return {
        "suite_result_dir": str(suite_dir),
        "suite_summary_json": str(summary_path),
        "suite_report_markdown": str(report_path),
        "suite_graph_mermaid": str(mermaid_path),
        "suite_scores_csv": str(csv_path),
    }


def _build_suite_report(
    *,
    suite_id: str,
    suite_name: str,
    suite_description: str,
    runs: list[dict[str, object]],
    average_overall: float,
    summary_path: Path,
    mermaid_path: Path,
    csv_path: Path,
) -> str:
    lines: list[str] = [
        "# Suite Report",
        "",
        f"- Suite id: `{suite_id}`",
        f"- Suite name: `{suite_name}`",
        f"- Scenarios: `{len(runs)}`",
        f"- Average overall: `{average_overall:.2f}`",
        f"- Summary JSON: `{summary_path.name}`",
        f"- Mermaid graph: `{mermaid_path.name}`",
        f"- CSV scores: `{csv_path.name}`",
    ]
    if suite_description:
        lines.append(f"- Description: {suite_description}")

    lines.extend(
        [
            "",
            "## Runs",
            "",
            "| Scenario | Overall | Final | Stop Reason | Teardown | Leak Check |",
            "|---|---:|---:|---|---:|---:|",
        ]
    )

    for run in runs:
        scenario_id = str(run.get("scenario_id", "unknown"))
        score = run.get("score", {})
        if not isinstance(score, dict):
            score = {}
        overall = _as_float(score.get("overall"), default=0.0)
        final_success = _as_float(score.get("final_success"), default=0.0)
        stop_reason = str(run.get("stop_reason", "unknown"))
        teardown_ok = "yes" if bool(run.get("teardown_ok", False)) else "no"
        leak_check_ok = "yes" if bool(run.get("leak_check_ok", False)) else "no"
        lines.append(
            f"| `{scenario_id}` | {overall:.2f} | {final_success:.2f} | `{stop_reason}` | {teardown_ok} | {leak_check_ok} |"
        )

    lines.append("")
    return "\n".join(lines)


def _build_suite_mermaid(runs: list[dict[str, object]]) -> str:
    lines: list[str] = ["flowchart LR", '  suite["Suite"]']
    prev = "suite"
    for idx, run in enumerate(runs):
        scenario_id = str(run.get("scenario_id", "unknown"))
        score = run.get("score", {})
        if not isinstance(score, dict):
            score = {}
        overall = _as_float(score.get("overall"), default=0.0)
        stop_reason = str(run.get("stop_reason", "unknown"))
        node = f"r{idx}"
        lines.append(f'  {node}["{_esc(scenario_id)}<br/>overall={overall:.2f}<br/>{_esc(stop_reason)}"]')
        lines.append(f"  {prev} --> {node}")
        prev = node
    return "\n".join(lines) + "\n"


def _build_suite_csv(runs: list[dict[str, object]]) -> str:
    rows = [
        "scenario_id,overall,final_success,hill_climb_score,stop_reason,teardown_ok,leak_check_ok,result_dir"
    ]
    for run in runs:
        scenario_id = str(run.get("scenario_id", "unknown"))
        score = run.get("score", {})
        if not isinstance(score, dict):
            score = {}
        overall = _as_float(score.get("overall"), default=0.0)
        final_success = _as_float(score.get("final_success"), default=0.0)
        hill_climb = _as_float(score.get("hill_climb_score"), default=0.0)
        stop_reason = str(run.get("stop_reason", "unknown"))
        teardown_ok = "true" if bool(run.get("teardown_ok", False)) else "false"
        leak_check_ok = "true" if bool(run.get("leak_check_ok", False)) else "false"
        result_dir = str(run.get("result_dir", ""))
        rows.append(
            ",".join(
                [
                    _csv_escape(scenario_id),
                    f"{overall:.4f}",
                    f"{final_success:.4f}",
                    f"{hill_climb:.4f}",
                    _csv_escape(stop_reason),
                    teardown_ok,
                    leak_check_ok,
                    _csv_escape(result_dir),
                ]
            )
        )
    return "\n".join(rows) + "\n"


def _as_float(value: Any, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _esc(value: str) -> str:
    return value.replace('"', "'")


def _csv_escape(value: str) -> str:
    if any(ch in value for ch in [",", '"', "\n"]):
        return '"' + value.replace('"', '""') + '"'
    return value
