#!/usr/bin/env bash
set -euo pipefail

source "$(dirname "$0")/common.sh"

INPUT="${1:-kicad/ellora.kicad_pcb}"
OUTPUT="${2:-}"

if [[ -z "$OUTPUT" ]]; then
  base="$(basename "$INPUT" .kicad_pcb)"
  OUTPUT="$PCB_OUTPUT_DIR/${base}-drc.json"
fi

ensure_exists "$KICAD_CLI" "KiCad CLI"
ensure_exists "$INPUT" "input board"

mkdir -p "$(dirname "$OUTPUT")"

"$KICAD_CLI" pcb drc --format json --severity-all --refill-zones -o "$OUTPUT" "$INPUT"
echo "DRC_JSON=$OUTPUT"
