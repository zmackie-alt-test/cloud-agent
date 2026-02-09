from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any


class StructuredDataError(ValueError):
    pass


def load_structured_file(path: str | Path) -> dict[str, Any]:
    file_path = Path(path)
    content = file_path.read_text(encoding="utf-8")
    data = parse_structured_text(content, source_name=str(file_path))
    if not isinstance(data, dict):
        raise StructuredDataError(f"{file_path}: expected mapping at document root")
    return data


def parse_structured_text(content: str, source_name: str = "<memory>") -> Any:
    # JSON first because it is deterministic and dependency free.
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        pass

    # If PyYAML is installed, use it.
    try:
        import yaml  # type: ignore

        data = yaml.safe_load(content)
        return data
    except ModuleNotFoundError:
        pass
    except Exception as exc:
        raise StructuredDataError(f"{source_name}: failed YAML parse via PyYAML: {exc}") from exc

    # Fall back to Ruby psych which is commonly present on macOS environments.
    # This keeps the harness runnable in offline sandboxes without pip dependencies.
    try:
        proc = subprocess.run(
            [
                "ruby",
                "-rjson",
                "-ryaml",
                "-e",
                "print JSON.generate(YAML.safe_load(ARGF.read, aliases: true))",
            ],
            input=content,
            text=True,
            capture_output=True,
            check=False,
        )
    except FileNotFoundError as exc:
        raise StructuredDataError(
            f"{source_name}: cannot parse YAML (PyYAML unavailable and ruby missing)"
        ) from exc

    if proc.returncode != 0:
        raise StructuredDataError(
            f"{source_name}: failed YAML parse via ruby psych: {proc.stderr.strip()}"
        )

    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise StructuredDataError(
            f"{source_name}: ruby parser returned invalid JSON: {exc}"
        ) from exc


def dump_structured_text(data: Any) -> str:
    return json.dumps(data, indent=2, sort_keys=False) + "\n"
