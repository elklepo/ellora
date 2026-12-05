#!/usr/bin/env python3
"""Split SENSORS into accelerometer and temperature groups; center BMA400.

Run with KiCad's Python. User decision 2026-12-05: the BMA400 gets its own
group, separate from the TMP117; U10 moves to the exact board middle
(110, 95) - the geometric center of the (75, 45)-(145, 145) outline - and
only U10 is locked. The groups themselves stay unlocked.
"""
import hashlib
import json
import sys
from pathlib import Path

import pcbnew as pcb

CAND = Path(sys.argv[1]).resolve()
assert 'candidates' in CAND.parts, 'Edit a complete candidate project first.'

before = CAND.read_text()
board = pcb.LoadBoard(str(CAND))

GROUPS = {
    'BMA400': ['U10', 'C26', 'C27', 'R41', 'JP7', 'TP7'],
    'TEMP_SENSOR': ['U9', 'C25', 'R42', 'JP6'],
}

groups = {g.GetName(): g for g in board.Groups()}
assert 'SENSORS' in groups, 'SENSORS group not found'
assert not any(n in groups for n in GROUPS), 'target groups already exist'

old = groups['SENSORS']
members = sorted(f.GetReference() for f in old.GetItems() if isinstance(f, pcb.FOOTPRINT))
expected = sorted(r for rls in GROUPS.values() for r in rls)
assert members == expected, (members, expected)

refs = {f.GetReference(): f for f in board.GetFootprints()}
u10 = refs['U10']
assert not u10.IsLocked(), 'U10 must be movable to its new position'
u10.SetPosition(pcb.VECTOR2I(pcb.FromMM(110.0), pcb.FromMM(95.0)))
u10.SetLocked(True)

for name, rls in GROUPS.items():
    g = pcb.PCB_GROUP(board)
    g.SetName(name)
    g.SetLocked(False)
    board.Add(g)
    for r in rls:
        g.AddItem(refs[r])
board.Remove(old)
assert board.GroupsSanityCheck() == ''
assert pcb.SaveBoard(str(CAND), board), 'KiCad save failed'

check = pcb.LoadBoard(str(CAND))
cu10 = check.FindFootprintByReference('U10')
pos = (round(pcb.ToMM(cu10.GetPosition().x), 3), round(pcb.ToMM(cu10.GetPosition().y), 3))
out = {}
for g in check.Groups():
    if g.GetName() in GROUPS or g.GetName() == 'SENSORS':
        out[g.GetName()] = dict(members=len(g.GetItems()), locked=g.IsLocked())
assert 'SENSORS' not in out, 'old group must be gone'
for name in GROUPS:
    assert out[name]['members'] == len(GROUPS[name]), name
    assert not out[name]['locked'], name
assert pos == (110.0, 95.0), pos
assert cu10.IsLocked(), 'U10 must be locked'

report = {
    'decision': 'BMA400 grouped separately from the TMP117; U10 locked at the '
                'exact board middle (110, 95); user-approved 2026-12-05',
    'U10': dict(position_mm=list(pos), locked=cu10.IsLocked()),
    'groups': out,
    'source_sha256': hashlib.sha256(before.encode()).hexdigest(),
    'candidate_sha256': hashlib.sha256(CAND.read_text().encode()).hexdigest(),
}
(CAND.parent / 'bma-center-check.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
