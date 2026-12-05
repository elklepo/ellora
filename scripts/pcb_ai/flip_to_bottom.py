#!/usr/bin/env python3
"""Move all small components to the bottom side (B.Cu).

Run with KiCad's Python. User decision 2026-12-04: the top side carries only
the large placed parts (J3/H1 socket and latch, BT1/TH1 battery assembly,
U7 module, J1 USB-C, J4 microSD, mounting holes); every other component
lives on B.Cu. Flips all other footprints in place (staging parts stay
staged, now mirrored) and repositions the power/USB cluster onto the bottom
layout. Reference silkscreen flips with each footprint.

Bottom-side mechanical keep-outs honoured by the cluster coordinates: the
four M3 hole courtyards and BT1's three NPTH boss holes at (123, 67.38),
(123, 131.13) and (139, 122.62) mm, whose plastic bosses protrude through
the board. Everything else is untouched.
"""
import hashlib
import json
import math
import sys
from pathlib import Path

import pcbnew

CAND = Path(sys.argv[1]).resolve()
assert 'candidates' in CAND.parts, 'Edit a complete candidate project first.'
MOVES = Path(sys.argv[2]).resolve()

before = CAND.read_text()
board = pcbnew.LoadBoard(str(CAND))

TOP_KEEP = {'J3', 'H1', 'BT1', 'TH1', 'U7', 'J1', 'J4', 'H2', 'H3', 'H4', 'H5'}
moves = json.loads(MOVES.read_text())
assert not (moves.keys() & TOP_KEEP), 'Top-side parts must not move'


def mm_vec(v):
    p = pcbnew.ToMM(v)
    return (round(p[0], 3), round(p[1], 3))


flipped = 0
for f in board.GetFootprints():
    ref = f.GetReference()
    if ref in TOP_KEEP:
        assert f.GetLayer() == pcbnew.F_Cu, ref
        continue
    if f.GetLayer() == pcbnew.F_Cu:
        f.Flip(f.GetPosition(), True)
        flipped += 1
    if ref in moves:
        x, y, angle = moves[ref]
        f.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)))
        f.SetOrientationDegrees(angle)

assert pcbnew.SaveBoard(str(CAND), board), 'KiCad save failed'

# --- Verify persisted state. ---
check = pcbnew.LoadBoard(str(CAND))
wrong_side = []
for f in check.GetFootprints():
    ref = f.GetReference()
    on_bottom = f.GetLayer() == pcbnew.B_Cu
    if ref in TOP_KEEP and on_bottom:
        wrong_side.append(ref)
    if ref not in TOP_KEEP and not on_bottom:
        wrong_side.append(ref)
assert not wrong_side, wrong_side
moved = {r: mm_vec(check.FindFootprintByReference(r).GetPosition()) for r in moves}
for r, (x, y, _) in moves.items():
    assert abs(moved[r][0] - x) < 0.01 and abs(moved[r][1] - y) < 0.01, (r, moved[r])

report = {
    'decision': 'All small components moved to B.Cu; top side keeps only the '
                'large placed parts; user-approved 2026-12-04',
    'flipped_count': flipped,
    'repositioned': {r: list(v) for r, v in moved.items()},
    'top_side_keep': sorted(TOP_KEEP),
    'source_sha256': hashlib.sha256(before.encode()).hexdigest(),
    'candidate_sha256': hashlib.sha256(CAND.read_text().encode()).hexdigest(),
}
(CAND.parent / 'flip-to-bottom-check.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({k: report[k] for k in ('decision', 'flipped_count', 'top_side_keep')}, indent=2))
print('repositioned:', len(moved))
