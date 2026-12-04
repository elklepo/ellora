#!/usr/bin/env bash
set -euo pipefail

source "$(dirname "$0")/common.sh"

echo "== Host =="
uname -a
echo

echo "== Python =="
ensure_exists "$KRT_VENV/bin/python" "KRT Python venv (run scripts/pcb_ai/setup_env.sh)"
"$KRT_VENV/bin/python" --version
"$KRT_VENV/bin/python" -c 'import numpy, scipy, shapely, PIL, ortools; print("KRT dependencies: OK")'
echo

echo "== KiCad CLI =="
ensure_exists "$KICAD_CLI" "KiCad CLI"
"$KICAD_CLI" --version
ensure_exists "$KICAD_PYTHON" "KiCad Python"
"$KICAD_PYTHON" -c 'import pcbnew; print("pcbnew:", pcbnew.Version())'
echo

echo "== KiCadRoutingTools =="
ensure_exists "$KRT_HOME/py_router/route.py" "route.py"
echo "KRT_HOME=$KRT_HOME"
echo "KRT_VENV=$KRT_VENV"
git -C "$KRT_HOME" describe --tags --always
"$KRT_VENV/bin/python" "$KRT_HOME/py_router/route.py" --help >/dev/null
echo "route.py: OK"
