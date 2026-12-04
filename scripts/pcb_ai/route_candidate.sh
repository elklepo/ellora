#!/usr/bin/env bash
set -euo pipefail

source "$(dirname "$0")/common.sh"

INPUT="${1:-kicad/ellora.kicad_pcb}"
OUTPUT="${2:-}"
NETS=("${@:3}")

if [[ -z "$OUTPUT" || ${#NETS[@]} -eq 0 ]]; then
  echo "Usage: route_candidate.sh <input.kicad_pcb> <candidate/output.kicad_pcb> <net1> [net2 ...]" >&2
  exit 2
fi

ensure_exists "$INPUT" "input board"
ensure_exists "$KRT_HOME/py_router/route.py" "route.py"
ensure_exists "$KRT_VENV/bin/python" "KRT Python venv"

"$KRT_VENV/bin/python" - "$PROJECT_ROOT" "$INPUT" "$OUTPUT" <<'PY'
from pathlib import Path
import sys
root, source, output = map(lambda p: Path(p).resolve(), sys.argv[1:])
if not output.is_relative_to(root / 'kicad/candidates') or output == source:
    raise SystemExit('ERROR: route to a distinct board in kicad/candidates/')
if output.exists() and output.read_bytes() != source.read_bytes():
    raise SystemExit('ERROR: output has candidate edits; create a fresh candidate')
if output.suffix != '.kicad_pcb' or not output.with_suffix('.kicad_pro').is_file():
    raise SystemExit('ERROR: output requires a matching candidate .kicad_pro')
if source.with_suffix('.kicad_dru').exists() and not output.with_suffix('.kicad_dru').is_file():
    raise SystemExit('ERROR: copy input custom DRC rules alongside output')
PY

mkdir -p "$(dirname "$OUTPUT")"

echo "Routing nets: ${NETS[*]}"
"$KRT_VENV/bin/python" "$KRT_HOME/py_router/route.py" \
  "$INPUT" "$OUTPUT" --nets "${NETS[@]}" \
  --layers F.Cu B.Cu \
  --escalation off \
  --strict-sizes \
  --no-fix-drc-settings \
  --same-net-pad-clearance 0.2

echo "CANDIDATE_BOARD=$OUTPUT"
