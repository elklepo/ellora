#!/usr/bin/env bash
set -euo pipefail

source "$(dirname "$0")/common.sh"
PYTHON="${PYTHON:-python3.12}"
ensure_cmd "$PYTHON"
ensure_exists "$KRT_HOME/py_router/route.py" "KiCadRoutingTools v0.24.3 checkout (see docs/PCB_AI_ROUTING_SETUP.md)"
"$PYTHON" -m venv "$KRT_VENV"
"$KRT_VENV/bin/python" -m pip install -r "$PROJECT_ROOT/scripts/pcb_ai/requirements.txt"
"$PROJECT_ROOT/scripts/pcb_ai/check_env.sh"
