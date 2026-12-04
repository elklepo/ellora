#!/usr/bin/env python3
"""Flip the battery holder assembly (BT1 + TH1) to the front side.

Run with KiCad's Python. User decision 2026-12-04: all hand-solderable
components on one side. Flips BT1 and TH1 in place (origins unchanged at
(131, 95) / (127.16, 127.21)), preserving the elbrewtor XY relationship and
all net assignments. The symmetric tab/pad world positions are asserted
unchanged; the holder's NPTH boss holes land at mirrored positions, which is
the correct footprint state for front-side mounting. The BATTERY_HOLDER_AND_
THERMISTOR group is re-locked; everything else is untouched.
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


def mm_vec(v):
    p = pcbnew.ToMM(v)
    return (round(p[0], 6), round(p[1], 6))


def smd_pads(fp):
    return sorted((tuple(mm_vec(p.GetPosition())), round(pcbnew.ToMM(p.GetSize().x), 3))
                  for p in fp.Pads() if p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH)


def npth_pads(fp):
    return sorted(tuple(mm_vec(p.GetPosition())) for p in fp.Pads()
                  if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH)


def net_map(fp):
    return {p.GetNumber(): p.GetNetname() for p in fp.Pads() if p.GetNumber()}


bt1 = board.FindFootprintByReference('BT1')
th1 = board.FindFootprintByReference('TH1')
group = next(g for g in board.Groups() if g.GetName() == 'BATTERY_HOLDER_AND_THERMISTOR')

before_state = {
    'BT1': dict(origin=mm_vec(bt1.GetPosition()), smd=smd_pads(bt1),
                nets=net_map(bt1), rot=bt1.GetOrientationDegrees()),
    'TH1': dict(origin=mm_vec(th1.GetPosition()), smd=smd_pads(th1),
                nets=net_map(th1), rot=th1.GetOrientationDegrees()),
}
assert before_state['BT1']['origin'] == (131.0, 95.0)
assert before_state['TH1']['origin'] == (127.16, 127.21)
assert bt1.GetLayer() == pcbnew.B_Cu and th1.GetLayer() == pcbnew.B_Cu

for item in list(group.GetItems()):
    item.SetLocked(False)
group.SetLocked(False)

for fp in (bt1, th1):
    fp.Flip(fp.GetPosition(), True)

assert mm_vec(bt1.GetPosition()) == (131.0, 95.0)
assert mm_vec(th1.GetPosition()) == (127.16, 127.21)
assert bt1.GetLayer() == pcbnew.F_Cu and th1.GetLayer() == pcbnew.F_Cu

# Symmetric SMD copper must not move; nets must survive the flip.
assert smd_pads(bt1) == before_state['BT1']['smd'], 'BT1 tab positions changed'
assert smd_pads(th1) == before_state['TH1']['smd'], 'TH1 pad positions changed'
assert net_map(bt1) == before_state['BT1']['nets'], 'BT1 nets changed'
assert net_map(th1) == before_state['TH1']['nets'], 'TH1 nets changed'
assert net_map(bt1) == {'1': 'BAT_CELL', '2': 'GND'}
assert net_map(th1) == {'1': '/BAT_TS', '2': 'GND'}
assert len(npth_pads(bt1)) == 3, npth_pads(bt1)
assert all(not n for n in
           (p.GetNetname() for p in bt1.Pads() if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH))

for item in list(group.GetItems()):
    item.SetLocked(True)
group.SetLocked(True)
assert board.GroupsSanityCheck() == ''

assert pcbnew.SaveBoard(str(CAND), board), 'KiCad save failed'

check = pcbnew.LoadBoard(str(CAND))
cbt1 = check.FindFootprintByReference('BT1')
cth1 = check.FindFootprintByReference('TH1')
cgroup = next(g for g in check.Groups() if g.GetName() == 'BATTERY_HOLDER_AND_THERMISTOR')

report = {
    'decision': 'Battery assembly flipped to F.Cu; elbrewtor XY relationship '
                'preserved, handedness mirrored; user-approved 2026-12-04',
    'BT1': dict(origin_mm=list(mm_vec(cbt1.GetPosition())),
                rotation_deg=cbt1.GetOrientationDegrees(),
                layer='F.Cu' if cbt1.GetLayer() == pcbnew.F_Cu else 'B.Cu',
                locked=cbt1.IsLocked(),
                smd_pads_mm=[list(p) for p in smd_pads(cbt1)],
                npth_mm=[list(p) for p in npth_pads(cbt1)],
                nets=net_map(cbt1)),
    'TH1': dict(origin_mm=list(mm_vec(cth1.GetPosition())),
                rotation_deg=cth1.GetOrientationDegrees(),
                layer='F.Cu' if cth1.GetLayer() == pcbnew.F_Cu else 'B.Cu',
                locked=cth1.IsLocked(),
                pads_mm=[list(p) for p in smd_pads(cth1)],
                nets=net_map(cth1)),
    'group': dict(name=cgroup.GetName(), locked=cgroup.IsLocked(),
                  members=len(cgroup.GetItems())),
    'source_sha256': hashlib.sha256(before.encode()).hexdigest(),
    'candidate_sha256': hashlib.sha256(CAND.read_text().encode()).hexdigest(),
}
assert report['BT1']['locked'] and report['TH1']['locked'] and report['group']['locked']
assert report['BT1']['layer'] == 'F.Cu' and report['TH1']['layer'] == 'F.Cu'

(CAND.parent / 'battery-flip-check.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
