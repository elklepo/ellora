---
description: Compare baseline vs candidate DRC JSON summaries
agent: build
---

Compare DRC reports.

Usage: `/pcb/drc-compare <baseline.json> <candidate.json>`

!`scripts/pcb_ai/drc_compare.py "$1" "$2"`

!`scripts/pcb_ai/routing_drc_summary.py "$1" "$2"`

Report added violation identities as well as count deltas. Equal counts alone
do not establish that the same violations remain.
