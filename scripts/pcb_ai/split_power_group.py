#!/usr/bin/env python3
"""Split the POWER_SUPPLY group into three functional groups.

Run with KiCad's Python. User decision 2026-12-05: one power group becomes
USB_MANAGEMENT (ESD + CC controller front end), CHARGER (BQ25628 block plus
the battery measurement path) and BUCK_BOOST (TPS638221 block). All groups
stay unlocked. Group membership moves; nothing else changes.
"""
import hashlib
import json
import sys
from pathlib import Path

import pcbnew

CAND = Path(sys.argv[1]).resolve()
assert 'candidates' in CAND.parts, 'Edit a complete candidate project first.'

before = CAND.read_text()
board = pcbnew.LoadBoard(str(CAND))

GROUPS = {
    'USB_MANAGEMENT': ['U1', 'U2', 'R3', 'R4', 'C2'],
    'CHARGER': ['U3', 'L1', 'C1', 'C3', 'C4', 'C5', 'C6', 'C7', 'C8', 'C24',
                'R5', 'R6', 'R7', 'R8', 'C9', 'SW1',
                'JP1', 'TP1', 'TP2', 'TP3'],
    'BUCK_BOOST': ['U4', 'L2', 'C10', 'C11', 'C12', 'C30', 'JP2', 'R39', 'TP6'],
}

groups = {g.GetName(): g for g in board.Groups()}
assert 'POWER_SUPPLY' in groups, 'POWER_SUPPLY group not found'
assert not any(n in groups for n in GROUPS), 'target groups already exist'

old = groups['POWER_SUPPLY']
members = sorted(f.GetReference() for f in old.GetItems() if isinstance(f, pcbnew.FOOTPRINT))
expected = sorted(r for rls in GROUPS.values() for r in rls)
assert members == expected, (members, expected)

refs = {f.GetReference(): f for f in board.GetFootprints()}
for name, rls in GROUPS.items():
    g = pcbnew.PCB_GROUP(board)
    g.SetName(name)
    g.SetLocked(False)
    board.Add(g)
    for r in rls:
        g.AddItem(refs[r])
board.Remove(old)
assert board.GroupsSanityCheck() == ''
assert pcbnew.SaveBoard(str(CAND), board), 'KiCad save failed'

check = pcbnew.LoadBoard(str(CAND))
out = {}
for g in check.Groups():
    if g.GetName() in GROUPS or g.GetName() == 'POWER_SUPPLY':
        out[g.GetName()] = dict(members=len(g.GetItems()), locked=g.IsLocked())
assert 'POWER_SUPPLY' not in out, 'old group must be gone'
for name in GROUPS:
    assert out[name]['members'] == len(GROUPS[name]), name
    assert not out[name]['locked'], name

report = {
    'decision': 'POWER_SUPPLY split into USB_MANAGEMENT / CHARGER / BUCK_BOOST; '
                'all unlocked; user-approved 2026-12-05',
    'groups': out,
    'source_sha256': hashlib.sha256(before.encode()).hexdigest(),
    'candidate_sha256': hashlib.sha256(CAND.read_text().encode()).hexdigest(),
}
(CAND.parent / 'power-group-split-check.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
