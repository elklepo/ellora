#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path


def parse(path: Path) -> tuple[int, int]:
    data = json.loads(path.read_text())
    violations = data.get("violations", [])
    unconnected = data.get("unconnected_items", [])
    return len(violations), len(unconnected)


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: drc_compare.py <baseline.json> <candidate.json>", file=sys.stderr)
        return 2

    baseline = Path(sys.argv[1])
    candidate = Path(sys.argv[2])
    if not baseline.exists() or not candidate.exists():
        print("ERROR: both input files must exist", file=sys.stderr)
        return 1

    b_v, b_u = parse(baseline)
    c_v, c_u = parse(candidate)

    result = {
        "baseline": {"violations": b_v, "unconnected_items": b_u},
        "candidate": {"violations": c_v, "unconnected_items": c_u},
        "delta": {
            "violations": c_v - b_v,
            "unconnected_items": c_u - b_u,
        },
    }
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
