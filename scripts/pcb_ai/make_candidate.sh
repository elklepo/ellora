#!/usr/bin/env bash
set -euo pipefail

source "$(dirname "$0")/common.sh"

SRC_DIR="${1:-kicad}"
NAME="${2:-ellora-candidate-$(date +%Y%m%d-%H%M%S)}"
OUT_DIR="$SRC_DIR/candidates/$NAME"

if [[ ! "$NAME" =~ ^[a-zA-Z0-9][a-zA-Z0-9._-]*$ ]]; then
  echo "ERROR: candidate name must be a single directory name" >&2
  exit 2
fi
ensure_exists "$SRC_DIR/ellora.kicad_pcb" "input board"
ensure_exists "$SRC_DIR/ellora.kicad_pro" "input project"
mkdir -p "$SRC_DIR/candidates"
mkdir "$OUT_DIR"

for ext in kicad_pcb kicad_pro kicad_sch kicad_dru kicad_wks; do
  if [[ -f "$SRC_DIR/ellora.$ext" ]]; then
    cp "$SRC_DIR/ellora.$ext" "$OUT_DIR/"
  fi
done
for table in fp-lib-table sym-lib-table; do
  if [[ -f "$SRC_DIR/$table" ]]; then
    cp "$SRC_DIR/$table" "$OUT_DIR/"
  fi
done
for library in my_footprints.pretty my_symbols my_3d_models; do
  if [[ -d "$SRC_DIR/$library" ]]; then
    cp -R "$SRC_DIR/$library" "$OUT_DIR/"
  fi
done

echo "CANDIDATE_DIR=$OUT_DIR"
