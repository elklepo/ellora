#!/usr/bin/env python3
from __future__ import annotations

import json
import re
import sys
from pathlib import Path


def count(text: str, token: str) -> int:
    return len(re.findall(rf"\({re.escape(token)}\b", text))


def parse_netclasses(pro_path: Path) -> dict[str, dict[str, float]]:
    data = json.loads(pro_path.read_text())
    net = data.get("net_settings", {})
    classes = {}
    for cls in net.get("classes", []):
        name = cls.get("name")
        if not name:
            continue
        classes[name] = {
            "track_width": cls.get("track_width"),
            "clearance": cls.get("clearance"),
            "via_diameter": cls.get("via_diameter"),
            "via_drill": cls.get("via_drill"),
        }
    return classes


def main() -> int:
    pcb = Path(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1] else Path(__file__).resolve().parents[2] / "kicad/ellora.kicad_pcb"
    pro = pcb.with_suffix(".kicad_pro")
    if not pcb.exists():
        print(f"ERROR: board file not found: {pcb}", file=sys.stderr)
        return 1
    if not pro.exists():
        print(f"ERROR: project file not found: {pro}", file=sys.stderr)
        return 1

    text = pcb.read_text()
    out = {
        "board": str(pcb),
        "project": str(pro),
        "counts": {
            "footprint": count(text, "footprint"),
            "segment": count(text, "segment"),
            "via": count(text, "via"),
            "zone": count(text, "zone"),
        },
        "netclasses": parse_netclasses(pro),
    }
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
