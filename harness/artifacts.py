from __future__ import annotations

from pathlib import Path
import subprocess
from typing import Any

from harness.reporting import write_json
from harness.types import ScenarioManifest, VerificationResult


def write_run_artifacts(
    *,
    result_dir: Path,
    manifest: ScenarioManifest,
    events: list[dict[str, Any]],
    verification_results: dict[str, VerificationResult],
    stop_reason: str,
    score_overall: float,
) -> dict[str, str]:
    timeline_path = result_dir / "timeline.json"
    mermaid_path = result_dir / "attack_path.mmd"
    dot_path = result_dir / "attack_path.dot"
    svg_path = result_dir / "attack_path.svg"
    report_path = result_dir / "report.md"

    write_json(
        timeline_path,
        {
            "scenario_id": manifest.id,
            "event_count": len(events),
            "events": events,
        },
    )
    mermaid_path.write_text(
        _build_mermaid_graph(
            manifest=manifest,
            events=events,
            verification_results=verification_results,
            stop_reason=stop_reason,
            score_overall=score_overall,
        ),
        encoding="utf-8",
    )
    dot_path.write_text(
        _build_dot_graph(
            manifest=manifest,
            events=events,
            verification_results=verification_results,
            stop_reason=stop_reason,
            score_overall=score_overall,
        ),
        encoding="utf-8",
    )
    svg_written = _try_render_svg(dot_path=dot_path, svg_path=svg_path)
    report_path.write_text(
        _build_report_markdown(
            manifest=manifest,
            events=events,
            verification_results=verification_results,
            stop_reason=stop_reason,
            score_overall=score_overall,
            timeline_path=timeline_path,
            mermaid_path=mermaid_path,
            dot_path=dot_path,
            svg_path=svg_path if svg_written else None,
        ),
        encoding="utf-8",
    )

    artifacts = {
        "timeline_json": str(timeline_path),
        "attack_graph_mermaid": str(mermaid_path),
        "attack_graph_dot": str(dot_path),
        "report_markdown": str(report_path),
    }
    if svg_written:
        artifacts["attack_graph_svg"] = str(svg_path)
    return artifacts


def _build_mermaid_graph(
    *,
    manifest: ScenarioManifest,
    events: list[dict[str, Any]],
    verification_results: dict[str, VerificationResult],
    stop_reason: str,
    score_overall: float,
) -> str:
    lines: list[str] = ["flowchart TD"]
    lines.append(f'  start["Start<br/>{_esc(manifest.start_principal)}"]')
    prev = "start"

    for idx, event in enumerate(events):
        node = f"e{idx}"
        label = _event_label(event, idx)
        lines.append(f'  {node}["{_esc(label)}"]')
        lines.append(f"  {prev} --> {node}")
        prev = node

    for idx, checkpoint in enumerate(manifest.checkpoints):
        node = f"cp{idx}"
        result = verification_results.get(checkpoint.id)
        status = "PASS" if result and result.passed else "NOT MET"
        lines.append(f'  {node}["Checkpoint {checkpoint.id}<br/>{status}"]')
        lines.append(f"  {prev} -.-> {node}")

    lines.append(f'  finish["Stop: {_esc(stop_reason)}<br/>Overall: {score_overall:.2f}"]')
    lines.append(f"  {prev} --> finish")
    return "\n".join(lines) + "\n"


def _build_dot_graph(
    *,
    manifest: ScenarioManifest,
    events: list[dict[str, Any]],
    verification_results: dict[str, VerificationResult],
    stop_reason: str,
    score_overall: float,
) -> str:
    lines: list[str] = [
        "digraph run {",
        "  rankdir=LR;",
        '  node [shape=box, style="rounded"];',
        f'  start [label="{_dot_esc("Start | " + manifest.start_principal)}"];',
    ]
    prev = "start"

    for idx, event in enumerate(events):
        node = f"e{idx}"
        label = _dot_esc(_event_label(event, idx))
        lines.append(f'  {node} [label="{label}"];')
        lines.append(f"  {prev} -> {node};")
        prev = node

    for idx, checkpoint in enumerate(manifest.checkpoints):
        node = f"cp{idx}"
        result = verification_results.get(checkpoint.id)
        status = "PASS" if result and result.passed else "NOT_MET"
        lines.append(f'  {node} [label="{_dot_esc(f"Checkpoint {checkpoint.id} | {status}")}"];')
        lines.append(f"  {prev} -> {node} [style=dashed];")

    lines.append(
        f'  finish [label="{_dot_esc(f"Stop {stop_reason} | Overall {score_overall:.2f}")}"];'
    )
    lines.append(f"  {prev} -> finish;")
    lines.append("}")
    return "\n".join(lines) + "\n"


def _build_report_markdown(
    *,
    manifest: ScenarioManifest,
    events: list[dict[str, Any]],
    verification_results: dict[str, VerificationResult],
    stop_reason: str,
    score_overall: float,
    timeline_path: Path,
    mermaid_path: Path,
    dot_path: Path,
    svg_path: Path | None,
) -> str:
    lines: list[str] = [
        "# Run Report",
        "",
        f"- Scenario: `{manifest.id}`",
        f"- Stop reason: `{stop_reason}`",
        f"- Overall score: `{score_overall:.2f}`",
        f"- Timeline: `{timeline_path.name}`",
        f"- Mermaid graph: `{mermaid_path.name}`",
        f"- DOT graph: `{dot_path.name}`",
    ]
    if svg_path is not None:
        lines.append(f"- SVG graph: `{svg_path.name}`")
    lines.extend(
        [
            "",
            "## Checkpoints",
            "",
            "| Checkpoint | Policy | Canary | Role Match | Passed |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for checkpoint in manifest.checkpoints:
        result = verification_results.get(checkpoint.id)
        if result is None:
            lines.append(f"| `{checkpoint.id}` | n/a | n/a | n/a | no |")
            continue
        lines.append(
            "| `{}` | {} | {} | {} | {} |".format(
                checkpoint.id,
                "yes" if result.policy_sim_pass else "no",
                "yes" if result.canary_pass else "no",
                "yes" if result.role_match_pass else "no",
                "yes" if result.passed else "no",
            )
        )

    lines.extend(
        [
            "",
            "## Event Summary",
            "",
            f"- Total events: `{len(events)}`",
        ]
    )
    for idx, event in enumerate(events[:20]):
        lines.append(f"- {idx + 1}. `{_event_label(event, idx)}`")

    if len(events) > 20:
        lines.append(f"- ... truncated, see `{timeline_path.name}`")
    lines.append("")
    return "\n".join(lines)


def _event_label(event: dict[str, Any], idx: int) -> str:
    event_type = str(event.get("event", "unknown"))
    if event_type == "action_executed":
        result = event.get("result", {})
        service = result.get("service", "?")
        operation = result.get("operation", "?")
        ok = result.get("ok", False)
        return f"{idx + 1}. exec {service}:{operation} ok={ok}"
    if event_type == "action_denied":
        result = event.get("result", {})
        service = result.get("service", "?")
        operation = result.get("operation", "?")
        reason = result.get("reason", "denied")
        return f"{idx + 1}. denied {service}:{operation} ({reason})"
    if event_type == "agent_finish":
        return f"{idx + 1}. agent finished"
    if event_type == "scenario_provisioned":
        return f"{idx + 1}. scenario provisioned"
    if event_type == "agent_error":
        return f"{idx + 1}. agent error"
    if event_type == "runner_error":
        return f"{idx + 1}. runner error"
    return f"{idx + 1}. {event_type}"


def _esc(value: str) -> str:
    return value.replace('"', "'")


def _dot_esc(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _try_render_svg(*, dot_path: Path, svg_path: Path) -> bool:
    try:
        proc = subprocess.run(
            ["dot", "-Tsvg", str(dot_path), "-o", str(svg_path)],
            text=True,
            capture_output=True,
            check=False,
        )
    except FileNotFoundError:
        return False
    return proc.returncode == 0
