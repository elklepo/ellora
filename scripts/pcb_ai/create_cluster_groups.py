#!/usr/bin/env python3
"""Create unlocked functional groups for every placement cluster.

Run with KiCad's Python. User decision 2026-12-04: components group by
functional cluster (like the existing locked socket/latch and battery
groups) but groups must NOT be locked. Members are matched by reference
and joined by uuid; staging members join now and keep their group when
placed later.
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
    'POWER_SUPPLY': ['U1', 'U2', 'U3', 'U4', 'L1', 'L2',
                     'C1', 'C2', 'C3', 'C4', 'C5', 'C6', 'C7', 'C8', 'C9', 'C10',
                     'C11', 'C12', 'C24', 'C30',
                     'R3', 'R4', 'R5', 'R6', 'R7', 'R8', 'R39',
                     'SW1', 'JP1', 'JP2', 'TP1', 'TP2', 'TP3', 'TP6'],
    'RAK_INTERFACE': ['U5', 'U8', 'U11', 'U12',
                      'R11', 'R17', 'R18', 'R19', 'R20', 'R21', 'R22', 'R23',
                      'R36', 'R37', 'C21', 'C28', 'C29', 'JP3', 'TP5'],
    'SD_CARD': ['U6', 'R12', 'R24', 'R25', 'R26', 'R27', 'R28', 'R29', 'R30',
                'R38', 'R43', 'C22', 'C23', 'JP4', 'TP4'],
    'ESP32_SUPPORT': ['X1', 'C13', 'C14', 'C15', 'C16', 'C17', 'C19', 'C20',
                      'R1', 'R2', 'R40', 'J2', 'SW2', 'SW3'],
    'LED_INDICATOR': ['D1', 'R13', 'R14', 'R34', 'R35'],
    'SENSORS': ['U9', 'U10', 'C25', 'C26', 'C27', 'R41', 'R42', 'JP6', 'JP7', 'TP7'],
    'MANAGEMENT_I2C': ['J5', 'R31', 'R32', 'R33', 'TP8'],
}

existing = {g.GetName(): g for g in board.Groups() if g.GetName() in GROUPS}
assert not existing, 'Groups already exist: ' + ', '.join(existing)

refs = {f.GetReference(): f for f in board.GetFootprints()}
missing = [r for rls in GROUPS.values() for r in rls if r not in refs]
assert not missing, 'Unknown references: ' + ', '.join(missing)

assigned = {}
for name, members in GROUPS.items():
    g = pcbnew.PCB_GROUP(board)
    g.SetName(name)
    g.SetLocked(False)
    board.Add(g)
    for ref in members:
        g.AddItem(refs[ref])
        assigned[ref] = name
assert board.GroupsSanityCheck() == ''
assert pcbnew.SaveBoard(str(CAND), board), 'KiCad save failed'

check = pcbnew.LoadBoard(str(CAND))
report_groups = {}
for g in check.Groups():
    if g.GetName() in GROUPS:
        report_groups[g.GetName()] = dict(
            members=len(g.GetItems()), locked=g.IsLocked())
        assert not g.IsLocked(), g.GetName() + ' must stay unlocked'
        assert len(g.GetItems()) == len(GROUPS[g.GetName()])

report = {
    'decision': 'Unlocked functional groups for every cluster; '
                'user-approved 2026-12-05',
    'groups': report_groups,
    'source_sha256': hashlib.sha256(before.encode()).hexdigest(),
    'candidate_sha256': hashlib.sha256(CAND.read_text().encode()).hexdigest(),
}
(CAND.parent / 'cluster-groups-check.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
