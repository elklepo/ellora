#!/usr/bin/env bash
set -euo pipefail

source "$(dirname "$0")/common.sh"

INPUT="${1:-kicad/ellora.kicad_pcb}"
OUTPUT="${2:-$PCB_OUTPUT_DIR/ellora-render.png}"

ensure_exists "$INPUT" "input board"
ensure_exists "$KRT_HOME/py_router/route_render.py" "route_render.py"
ensure_exists "$KRT_VENV/bin/python" "KRT Python venv"

mkdir -p "$(dirname "$OUTPUT")"

"$KRT_VENV/bin/python" "$KRT_HOME/py_router/route_render.py" "$INPUT" --output "$OUTPUT"
echo "RENDER_PNG=$OUTPUT"
