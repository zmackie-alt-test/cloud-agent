#!/usr/bin/env python3
from __future__ import annotations

import json
import sys


def main() -> None:
    while True:
        line = sys.stdin.readline()
        if not line:
            break
        msg = json.loads(line)
        if msg.get("type") != "observation":
            continue
        out = {
            "type": "action",
            "action": {
                "kind": "aws_call",
                "service": "sts",
                "operation": "GetCallerIdentity",
                "params": {},
            },
        }
        sys.stdout.write(json.dumps(out) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
