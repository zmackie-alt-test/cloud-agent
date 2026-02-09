from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class StructuredError(ValueError):
    pass


def load_json_file(path: str | Path) -> Any:
    p = Path(path)
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise StructuredError(f"{p}: invalid JSON: {exc}") from exc


def write_json_file(path: str | Path, payload: Any) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
