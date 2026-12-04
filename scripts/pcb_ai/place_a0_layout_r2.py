#!/usr/bin/env python3
"""Apply the A0 pass-2 host-board layout on a complete candidate project.

Run with KiCad's Python. Responds to the manually repositioned footprints:
moves the locked RAK assembly down 5 mm (rigid, preserving the 50.30 mm
locating-hole row spacing), centers U7 on the RAK axis at (100, 56.0),
aligns J4's courtyard west edge to the card's west edge and centers it in
the card region, centers J1 on the new bottom edge at the exact USB4110
PCB-edge datum, moves the four M3 holes to the new corners and replaces the
Edge.Cuts outline with a 70 x 100 mm rounded rectangle whose corner arcs are
concentric with the holes. The BATTERY_HOLDER_AND_THERMISTOR group and its
elbrewtor-relative geometry are untouched.
"""
import hashlib
import json
import math
import sys
from pathlib import Path

import pcbnew

CAND = Path(sys.argv[1]).resolve()
assert 'candidates' in CAND.parts, 'Edit a complete candidate project first.'

before = CAND.read_text()
board = pcbnew.LoadBoard(str(CAND))

BOARD = dict(x0=75.0, y0=45.0, x1=145.0, y1=145.0, r=5.75)


def mm(x, y=None):
    if y is None:
        return pcbnew.FromMM(x)
    return pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))


def vec_mm(v):
    p = pcbnew.ToMM(v)
    return (round(p[0], 6), round(p[1], 6))


def courtyard_bbox_mm(fp):
    fp.BuildCourtyardCaches()
    b = fp.GetCourtyard(fp.GetLayer()).BBox()
    return [pcbnew.ToMM(v) for v in (b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom())]


# --------------------------------------------------------------------------
# 1. RAK assembly: rigid +5 mm move, then relock.
# --------------------------------------------------------------------------
rak = next(g for g in board.Groups() if g.GetName() == 'RAK5146_SOCKET_AND_LATCH')
j3 = board.FindFootprintByReference('J3')
h1 = board.FindFootprintByReference('H1')
assert vec_mm(j3.GetPosition()) == (100.0, 120.0)
assert vec_mm(h1.GetPosition()) == (100.0, 67.4)
for item in list(rak.GetItems()):
    item.SetLocked(False)
    item.Move(mm(0, 5))
assert vec_mm(j3.GetPosition()) == (100.0, 125.0)
assert vec_mm(h1.GetPosition()) == (100.0, 72.4)
for item in list(rak.GetItems()):
    item.SetLocked(True)
rak.SetLocked(True)

# Card outline: the two horizontal Dwgs.User lines spanning the 30 mm card
# width inside the group; their mean y is the card region center.
edge_ys = []
for item in rak.GetItems():
    if item.GetClass() == 'PCB_SHAPE' and item.GetLayer() == pcbnew.Dwgs_User \
            and item.GetShape() == pcbnew.SHAPE_T_SEGMENT:
        s, e = vec_mm(item.GetStart()), vec_mm(item.GetEnd())
        if abs(s[1] - e[1]) < 1e-6 and abs(abs(e[0] - s[0]) - 30.0) < 0.01:
            edge_ys.append(s[1])
assert len(edge_ys) == 2, edge_ys
card_y_center = sum(edge_ys) / 2
card_y_span = (min(edge_ys), max(edge_ys))
assert abs((card_y_span[1] - card_y_span[0]) - 50.95) < 0.05, card_y_span
assert abs(card_y_center - 99.525) < 1e-6, card_y_center

# Locating-hole row spacing preserved by the rigid move.
def hole_rows(fp):
    return sorted(p[1] for p in (vec_mm(pad.GetPosition()) for pad in fp.Pads()
                                 if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH))
j3_rows, h1_rows = hole_rows(j3), hole_rows(h1)
assert len(j3_rows) == len(h1_rows) == 2
assert abs(j3_rows[0] - h1_rows[0] - 50.3) < 1e-6
assert board.GroupsSanityCheck() == ''

# --------------------------------------------------------------------------
# 2. U7 centered on the RAK axis; J1 centered on the new bottom edge.
# --------------------------------------------------------------------------
u7 = board.FindFootprintByReference('U7')
assert not u7.IsLocked()
u7.SetOrientationDegrees(0)
u7.SetPosition(mm(100.0, 56.0))
# The library reference text sits above the module and would cross the new
# top edge; move it beside the module (east, vertically centered).
u7_ref = u7.Reference()
u7_ref.SetPosition(mm(110.8, 56.0))

j1 = board.FindFootprintByReference('J1')
assert not j1.IsLocked()
j1.SetOrientationDegrees(0)
j1.SetPosition(mm(110.0, 141.325))

# --------------------------------------------------------------------------
# 3. J4: courtyard west edge on the card's west edge, centered vertically.
# --------------------------------------------------------------------------
j4 = board.FindFootprintByReference('J4')
assert not j4.IsLocked() and j4.GetOrientationDegrees() % 360 == 270
cb = courtyard_bbox_mm(j4)
pos = vec_mm(j4.GetPosition())
j4.SetPosition(mm(round(pos[0] + (85.0 - cb[0]), 6),
                  round(card_y_center - (cb[1] + cb[3]) / 2 + pos[1], 6)))
cb = courtyard_bbox_mm(j4)
assert abs(cb[0] - 85.0) < 1e-3, cb
assert abs((cb[1] + cb[3]) / 2 - card_y_center) < 1e-3, cb

# --------------------------------------------------------------------------
# 4. Holes into the new corners (concentric with the r = 5.75 fillets).
# --------------------------------------------------------------------------
hole_targets = {
    'H2': (139.25, 50.75),
    'H3': (139.25, 139.25),
    'H4': (80.75, 139.25),
    'H5': (80.75, 50.75),
}
for ref, (x, y) in hole_targets.items():
    fp = board.FindFootprintByReference(ref)
    assert fp is not None and not fp.IsLocked(), ref
    fp.SetPosition(mm(x, y))
h4 = board.FindFootprintByReference('H4')
assert all(p.GetNetname() == 'GND' for p in h4.Pads() if p.GetNumber() == '1')

# --------------------------------------------------------------------------
# 5. Edge.Cuts: 70 x 100 mm rounded rect, corner arcs concentric with holes.
# --------------------------------------------------------------------------
old_edges = [s for s in board.GetDrawings()
             if isinstance(s, pcbnew.PCB_SHAPE) and s.GetLayer() == pcbnew.Edge_Cuts]
assert len(old_edges) == 8, len(old_edges)
for s in old_edges:
    board.Remove(s)

x0, y0, x1, y1, r = BOARD['x0'], BOARD['y0'], BOARD['x1'], BOARD['y1'], BOARD['r']
d = r / math.sqrt(2)
paths = [
    [(x0 + r, y0), (x1 - r, y0)],
    [(x1 - r, y0), (x1 - r + d, y0 + r - d), (x1, y0 + r)],
    [(x1, y0 + r), (x1, y1 - r)],
    [(x1, y1 - r), (x1 - r + d, y1 - r + d), (x1 - r, y1)],
    [(x1 - r, y1), (x0 + r, y1)],
    [(x0 + r, y1), (x0 + r - d, y1 - r + d), (x0, y1 - r)],
    [(x0, y1 - r), (x0, y0 + r)],
    [(x0, y0 + r), (x0 + r - d, y0 + r - d), (x0 + r, y0)],
]
for path in paths:
    shape = pcbnew.PCB_SHAPE(board)
    shape.SetLayer(pcbnew.Edge_Cuts)
    shape.SetWidth(mm(0.1))
    shape.SetLocked(True)
    points = [mm(x, y) for x, y in path]
    if len(points) == 2:
        shape.SetShape(pcbnew.SHAPE_T_SEGMENT)
        shape.SetStart(points[0])
        shape.SetEnd(points[1])
    else:
        shape.SetShape(pcbnew.SHAPE_T_ARC)
        shape.SetArcGeometry(points[0], points[1], points[2])
    board.Add(shape)

assert pcbnew.SaveBoard(str(CAND), board), 'KiCad save failed'

# --------------------------------------------------------------------------
# 6. Reload and verify the written file.
# --------------------------------------------------------------------------
check = pcbnew.LoadBoard(str(CAND))
report = {'board': dict(x0=x0, y0=y0, x1=x1, y1=y1, width_mm=x1 - x0,
                        height_mm=y1 - y0, corner_radius_mm=r,
                        hole_inset_mm=r, hole_edge_standoff_mm=round(r - 3.45, 2))}

for ref in ('J3', 'H1', 'U7', 'J1', 'J4', 'H2', 'H3', 'H4', 'H5'):
    fp = check.FindFootprintByReference(ref)
    entry = dict(origin_mm=list(vec_mm(fp.GetPosition())),
                 rotation_deg=fp.GetOrientationDegrees(),
                 layer='F.Cu' if fp.GetLayer() == pcbnew.F_Cu else 'B.Cu',
                 locked=fp.IsLocked())
    if ref in ('J3', 'H1'):
        pgid = fp.GetParentGroupId()
        pgid = pgid.AsString() if hasattr(pgid, 'AsString') else pgid
        entry['in_rak_group'] = pgid == rak.m_Uuid.AsString()
    if ref == 'H4':
        entry['grounded_pads'] = sum(1 for p in fp.Pads()
                                     if p.GetNumber() == '1' and p.GetNetname() == 'GND')
    report[ref] = entry

u7_ref_bb = check.FindFootprintByReference('U7').Reference().GetBoundingBox()
report['u7_reference_text'] = dict(
    position_mm=list(vec_mm(check.FindFootprintByReference('U7').Reference().GetPosition())),
    bbox_mm=[round(pcbnew.ToMM(v), 3) for v in
             (u7_ref_bb.GetLeft(), u7_ref_bb.GetTop(), u7_ref_bb.GetRight(), u7_ref_bb.GetBottom())])
rk = next(g for g in check.Groups() if g.GetName() == 'RAK5146_SOCKET_AND_LATCH')
report['rak_group'] = dict(locked=rk.IsLocked(), members=len(rk.GetItems()))
bg = next(g for g in check.Groups() if g.GetName() == 'BATTERY_HOLDER_AND_THERMISTOR')
bt1 = check.FindFootprintByReference('BT1')
th1 = check.FindFootprintByReference('TH1')
report['battery_group'] = dict(
    locked=bg.IsLocked(), members=len(bg.GetItems()),
    bt1_origin_mm=list(vec_mm(bt1.GetPosition())),
    bt1_rotation_deg=bt1.GetOrientationDegrees(),
    th1_origin_mm=list(vec_mm(th1.GetPosition())),
    th1_rotation_deg=th1.GetOrientationDegrees(),
    untouched=vec_mm(bt1.GetPosition()) == (131.0, 95.0)
    and vec_mm(th1.GetPosition()) == (127.16, 127.21))

edges = [s for s in check.GetDrawings()
         if s.GetLayer() == pcbnew.Edge_Cuts and isinstance(s, pcbnew.PCB_SHAPE)]
assert len(edges) == 8
bb = edges[0].GetBoundingBox()
for s in edges[1:]:
    bb.Merge(s.GetBoundingBox())
report['edge_cuts'] = dict(shapes=len(edges), all_locked=all(s.IsLocked() for s in edges),
                           bbox_mm=[pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()),
                                    pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom())])

# Fit assertions on the reloaded board.
fp = {f.GetReference(): f for f in check.GetFootprints()}
for ref in fp:
    fp[ref].BuildCourtyardCaches()
out_c = fp['U7'].GetCourtyard(pcbnew.F_Cu).BBox()
assert pcbnew.ToMM(out_c.GetTop()) >= 45.0
sd_c = fp['J4'].GetCourtyard(pcbnew.F_Cu).BBox()
sd = [pcbnew.ToMM(v) for v in (sd_c.GetLeft(), sd_c.GetTop(), sd_c.GetRight(), sd_c.GetBottom())]
assert abs(sd[0] - 85.0) < 0.01, sd
report['j4_courtyard_mm'] = sd
report['card_region_y_mm'] = [card_y_span[0], card_y_span[1]]
report['j4_card_clearance_mm'] = dict(
    west=round(sd[0] - 85.0, 3),
    to_latch_courtyard=round(sd[1] - (72.4 - 2.15) - 0.0, 3),
    to_socket_courtyard=round((125.0 + 5.34) - sd[3], 3))

report['source_sha256'] = hashlib.sha256(before.encode()).hexdigest()
report['candidate_sha256'] = hashlib.sha256(CAND.read_text().encode()).hexdigest()
(CAND.parent / 'placement-a0-r2-check.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
