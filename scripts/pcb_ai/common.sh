#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

KRT_HOME="${KRT_HOME:-$HOME/.local/share/kicad-routing-tools/KiCadRoutingTools}"
KRT_VENV="${KRT_VENV:-$PROJECT_ROOT/.venv-krt}"
KICAD_CLI="${KICAD_CLI:-/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli}"
KICAD_PYTHON="${KICAD_PYTHON:-/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3}"
PCB_OUTPUT_DIR="${PCB_OUTPUT_DIR:-$PROJECT_ROOT/kicad/candidates/reports}"

cd "$PROJECT_ROOT"

ensure_exists() {
  local path="$1"
  local label="$2"
  if [[ ! -e "$path" ]]; then
    echo "ERROR: $label not found: $path" >&2
    exit 1
  fi
}

ensure_cmd() {
  local cmd="$1"
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "ERROR: missing command: $cmd" >&2
    exit 1
  fi
}
