---
name: PCB Routing Workflow
description: Route KiCad PCB candidates with KiCadRoutingTools, then verify with native KiCad DRC against baseline.
---

Use this skill for Ellora PCB inspection, placement and routing tasks.

Paths below are relative to the repository root. Read `docs/HARDWARE.md`,
`README.md` and `docs/PCB_AI_ROUTING_SETUP.md` for the current phase and tools.
The initial board contains the locked J3/H1 assembly and has no host-board
outline. Complete component import, outline and placement before routing.

For placement, inspect native footprint courtyards, pad extents, mounting
hardware and opposite-face access, not just footprint origins. Use
`scripts/pcb_ai/placement_geometry.py` with KiCad's Python and
`scripts/pcb_ai/placement_review.py` with the KRT venv. A count-only DRC comparison
does not prove that no new individual violations were introduced.

## Required local tools

- `scripts/pcb_ai/check_env.sh`
- `scripts/pcb_ai/make_candidate.sh`
- `scripts/pcb_ai/inspect_board.py`
- `scripts/pcb_ai/render_board.sh`
- `scripts/pcb_ai/route_candidate.sh`
- `scripts/pcb_ai/run_drc.sh`
- `scripts/pcb_ai/drc_compare.py`

## Workflow

1. Run `/pcb/check-env`.
2. Create a candidate copy with `/pcb/make-candidate`.
3. Run `/pcb/inspect` on the board you will modify.
4. Record baseline DRC with `/pcb/drc`.
5. Route only a selected net scope with `/pcb/route-candidate` to a candidate board copy.
6. Render candidate using `/pcb/render`.
7. Run `/pcb/drc` on the candidate.
8. Compare baseline/candidate with `/pcb/drc-compare`.

## Guardrails

- Default to candidate copies of `kicad/ellora.kicad_pcb` for changes.
- Preserve the locked socket/latch assembly and its locating-hole spacing.
- Keep the matching `.kicad_pro`, optional `.kicad_dru`, schematic, library
  tables and local asset directories alongside the candidate for correct
  constraints, schematic parity and project-relative model resolution.
- Treat existing placement and routing as authored work; avoid broad reroutes.
- Report net scope and DRC delta after each candidate run.
