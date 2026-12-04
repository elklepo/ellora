#!/usr/bin/env python3
"""Place the Ellora A0 host board on a complete candidate project.

Run with KiCad's Python. Adds the 90x100 mm rounded Edge.Cuts outline, moves
the interface footprints (U7, J1, J4), replicates elbrewtor's battery-holder
assembly (BT1 + TH1 on B.Cu, TH1 as R_0402_1005Metric_elBrewtor_Silk in the
exact relative position) by duplicating the baked elbrewtor instances, adds
the four M3 mounting holes (H4 grounded) and creates the locked
BATTERY_HOLDER_AND_THERMISTOR group. Locked J3/H1 assembly is untouched.

3D model paths of the duplicated instances are repointed to the candidate's
own my_3d_models by a text pass after the native save.
"""
import hashlib
import json
import math
import sys
from pathlib import Path

import pcbnew

CAND = Path(sys.argv[1]).resolve()
assert 'candidates' in CAND.parts, 'Edit a complete candidate project first.'
EB = Path('/Users/jklepack/repos/elbrewtor/kicad/elBrewtor.kicad_pcb')
assert CAND.parts[0] != str(EB)

before = CAND.read_text()
board = pcbnew.LoadBoard(str(CAND))
eb_board = pcbnew.LoadBoard(str(EB))
pretty = CAND.parent / 'my_footprints.pretty'


def mm(x, y=None):
    if y is None:
        return pcbnew.FromMM(x)
    return pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))


def vec_mm(v):
    p = pcbnew.ToMM(v)
    return (round(p[0], 6), round(p[1], 6))


def rel_pads(fp):
    origin = fp.GetPosition()
    items = []
    for pad in fp.Pads():
        d = pad.GetPosition() - origin
        p = pcbnew.ToMM(d)
        items.append((round(p[0], 3), round(p[1], 3)))
    return sorted(items)


def copy_instance_fields(new_fp, old_fp):
    keep = ['Value', 'Datasheet', 'Description', 'Manufacturer',
            'Part Number', 'MPN']
    for name in keep:
        if old_fp.HasField(name):
            new_fp.SetField(name, old_fp.GetFieldText(name))


# --------------------------------------------------------------------------
# 1. Battery holder + thermistor: duplicate the baked elbrewtor instances.
# --------------------------------------------------------------------------
old_bt = board.FindFootprintByReference('BT1')
old_th = board.FindFootprintByReference('TH1')
assert old_bt is not None and old_th is not None
assert not old_bt.IsLocked() and not old_th.IsLocked()
old_bt_fields = {name: old_bt.GetFieldText(name) for name in
                 ('Value', 'Datasheet', 'Description', 'Manufacturer',
                  'Part Number', 'MPN') if old_bt.HasField(name)}
old_th_fields = {name: old_th.GetFieldText(name) for name in
                 ('Value', 'Datasheet', 'Description', 'Manufacturer',
                  'Part Number', 'MPN') if old_th.HasField(name)}
old_bt_ref_visible = old_bt.Reference().IsVisible()
old_th_ref_visible = old_th.Reference().IsVisible()

eb_bt = eb_board.FindFootprintByReference('BT1')
eb_th = eb_board.FindFootprintByReference('TH1')
assert eb_bt is not None and eb_th is not None
eb_bt_pos = vec_mm(eb_bt.GetPosition())
eb_th_pos = vec_mm(eb_th.GetPosition())
eb_bt_rot = eb_bt.GetOrientationDegrees() % 360
eb_th_rot = eb_th.GetOrientationDegrees() % 360
assert eb_bt.GetLayer() == pcbnew.B_Cu and eb_th.GetLayer() == pcbnew.B_Cu

# Targets decided in the placement plan (both translate by (-19.01, -15)).
new_bt_pos = (131.0, 95.0)
new_th_pos = (127.16, 127.21)
d_bt = (round(new_bt_pos[0] - eb_bt_pos[0], 6), round(new_bt_pos[1] - eb_bt_pos[1], 6))
d_th = (round(new_th_pos[0] - eb_th_pos[0], 6), round(new_th_pos[1] - eb_th_pos[1], 6))
assert d_bt == d_th, f'Non-rigid assembly translation: {d_bt} vs {d_th}'

new_bt = pcbnew.FOOTPRINT.Cast(eb_bt.Duplicate(False))
new_th = pcbnew.FOOTPRINT.Cast(eb_th.Duplicate(False))
board.Add(new_bt)
board.Add(new_th)
new_bt.SetFPID(pcbnew.LIB_ID('my_footprints', 'BatteryHolder_Keystone_1042_1x18650'))
new_th.SetFPID(pcbnew.LIB_ID('my_footprints', 'R_0402_1005Metric_elBrewtor_Silk'))

# Fields that did not exist in elbrewtor's instances (e.g. MPN) are created
# by SetField with front-side defaults; put them on the hidden back fab layer
# like the sibling fields.
def normalize_added_fields(fp, existed_before):
    for name in ('Value', 'Datasheet', 'Description', 'Manufacturer',
                 'Part Number', 'MPN'):
        if name in existed_before or not fp.HasField(name):
            continue
        field = fp.GetField(name)
        field.SetLayer(pcbnew.B_Fab)
        field.SetMirrored(True)
        field.SetVisible(False)
for fp, ref, pos, fields in ((new_bt, 'BT1', new_bt_pos, old_bt_fields),
                             (new_th, 'TH1', new_th_pos, old_th_fields)):
    existed_before = {f.GetName() for f in fp.GetFields()}
    fp.SetReference(ref)
    for name, value in fields.items():
        fp.SetField(name, value)
    normalize_added_fields(fp, existed_before)
    fp.Reference().SetVisible(True)
    fp.Value().SetVisible(False)
    fp.SetPosition(mm(*pos))
assert new_bt.GetLayer() == pcbnew.B_Cu and new_th.GetLayer() == pcbnew.B_Cu
assert new_bt.GetOrientationDegrees() % 360 == eb_bt_rot
assert new_th.GetOrientationDegrees() % 360 == eb_th_rot

for pad_num, net_name in [('1', 'BAT_CELL'), ('2', 'GND')]:
    net = board.FindNet(net_name)
    assert net is not None, net_name
    for pad in new_bt.Pads():
        if pad.GetNumber() == pad_num:
            pad.SetNet(net)
for pad_num, net_name in [('1', '/BAT_TS'), ('2', 'GND')]:
    net = board.FindNet(net_name)
    assert net is not None, net_name
    for pad in new_th.Pads():
        if pad.GetNumber() == pad_num:
            pad.SetNet(net)

board.Remove(old_bt)
board.Remove(old_th)
assert board.FindFootprintByReference('BT1').m_Uuid.AsString() == new_bt.m_Uuid.AsString()
assert board.FindFootprintByReference('TH1').m_Uuid.AsString() == new_th.m_Uuid.AsString()

# Exact elbrewtor-relative geometry: same world rotation/layer per part, and
# the same origin-to-origin offset.
rel_eb = (round(eb_th_pos[0] - eb_bt_pos[0], 6), round(eb_th_pos[1] - eb_bt_pos[1], 6))
rel_new = (round(new_th_pos[0] - new_bt_pos[0], 6), round(new_th_pos[1] - new_bt_pos[1], 6))
assert rel_eb == rel_new == (-3.84, 32.21), (rel_eb, rel_new)
assert rel_pads(new_bt) == rel_pads(eb_bt), 'BT1 pad pattern differs from elbrewtor'
assert rel_pads(new_th) == rel_pads(eb_th), 'TH1 pad pattern differs from elbrewtor'

# --------------------------------------------------------------------------
# 2. Interface footprint moves.
# --------------------------------------------------------------------------
moves = {
    'U7': (70.0, 90.0, 0.0, False),
    'J1': (74.0, 141.325, 0.0, False),
    'J4': (64.88, 64.0, -90.0, False),
}
for ref, (x, y, angle, _back) in moves.items():
    fp = board.FindFootprintByReference(ref)
    assert fp is not None and not fp.IsLocked(), ref
    fp.SetOrientationDegrees(angle)
    fp.SetPosition(mm(x, y))

# --------------------------------------------------------------------------
# 3. Mounting holes (M3, 3.2 mm): H2 NE, H3 SE, H4 SW (grounded), H5 NW.
# --------------------------------------------------------------------------
holes = [
    ('H2', 140.25, 50.75, 'MountingHole_3.2mm_M3', None),
    ('H3', 140.25, 139.25, 'MountingHole_3.2mm_M3', None),
    ('H4', 61.75, 139.25, 'MountingHole_3.2mm_M3_Pad_Via', 'GND'),
    ('H5', 61.75, 50.75, 'MountingHole_3.2mm_M3', None),
]
placed_holes = {}
for ref, x, y, name, net_name in holes:
    fp = pcbnew.FootprintLoad(str(pretty), name)
    assert fp is not None, name
    board.Add(fp)
    fp.SetFPID(pcbnew.LIB_ID('my_footprints', name))
    fp.SetReference(ref)
    fp.SetValue('MountingHole_Pad' if net_name else 'MountingHole')
    fp.Reference().SetVisible(True)
    fp.Value().SetVisible(False)
    fp.SetPosition(mm(x, y))
    if net_name:
        net = board.FindNet(net_name)
        assert net is not None
        for pad in fp.Pads():
            if pad.GetNumber() == '1':
                pad.SetNet(net)
    placed_holes[ref] = fp

# --------------------------------------------------------------------------
# 4. Edge.Cuts: 90 x 100 mm rounded rectangle (r = 2 mm), locked.
# --------------------------------------------------------------------------
x0, x1, y0, y1 = 55.0, 145.0, 45.0, 145.0
r = 2.0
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
edge_ids = []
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
    edge_ids.append(shape.m_Uuid.AsString())

# --------------------------------------------------------------------------
# 5. Locked battery group.
# --------------------------------------------------------------------------
group = pcbnew.PCB_GROUP(board)
group.SetName('BATTERY_HOLDER_AND_THERMISTOR')
board.Add(group)
for fp in (new_bt, new_th):
    pgid = fp.GetParentGroupId()
    pgid = pgid.AsString() if hasattr(pgid, 'AsString') else pgid
    assert pgid in (None, '', '00000000-0000-0000-0000-000000000000',
                    group.m_Uuid.AsString()), (pgid,)
    group.AddItem(fp)
    fp.SetLocked(True)
group.SetLocked(True)
assert board.GroupsSanityCheck() == ''

rak_group = next(g for g in board.Groups() if g.GetName() == 'RAK5146_SOCKET_AND_LATCH')
assert rak_group.IsLocked()
for ref in ('J3', 'H1'):
    fp = board.FindFootprintByReference(ref)
    assert fp.IsLocked()
    pgid = fp.GetParentGroupId()
    pgid = pgid.AsString() if hasattr(pgid, 'AsString') else pgid
    assert pgid == rak_group.m_Uuid.AsString(), ref
    assert vec_mm(fp.GetPosition()) == ((100.0, 120.0) if ref == 'J3' else (100.0, 67.4))

assert pcbnew.SaveBoard(str(CAND), board), 'KiCad save failed'

# --------------------------------------------------------------------------
# 6. Text pass: repoint duplicated 3D models at the candidate's own models.
# --------------------------------------------------------------------------
after = CAND.read_text()
repoints = [
    ('${KICAD10_3DMODEL_DIR}/Battery.3dshapes/BatteryHolder_Keystone_1042_1x18650.step',
     '${KIPRJMOD}/my_3d_models/Battery__BatteryHolder_Keystone_1042_1x18650.step'),
    ('${KICAD10_3DMODEL_DIR}/Resistor_SMD.3dshapes/R_0402_1005Metric.step',
     '${KIPRJMOD}/my_3d_models/Resistor_SMD__R_0402_1005Metric.step'),
]
for old_path, new_path in repoints:
    assert after.count(old_path) == 1, (old_path, after.count(old_path))
    after = after.replace(old_path, new_path)
CAND.write_text(after)

# --------------------------------------------------------------------------
# 7. Reload and verify the written file.
# --------------------------------------------------------------------------
check = pcbnew.LoadBoard(str(CAND))
report = {}

for ref in ('BT1', 'TH1', 'U7', 'J1', 'J4'):
    fp = check.FindFootprintByReference(ref)
    pos = vec_mm(fp.GetPosition())
    layer = 'F.Cu' if fp.GetLayer() == pcbnew.F_Cu else 'B.Cu'
    nets = {p.GetNumber(): p.GetNetname() for p in fp.Pads() if p.GetNumber()}
    assert fp.GetFPID().GetLibNickname() == 'my_footprints', (ref, fp.GetFPID().GetLibNickname())
    report[ref] = dict(origin_mm=list(pos), rotation_deg=fp.GetOrientationDegrees(),
                       layer=layer, locked=fp.IsLocked(),
                       footprint=str(fp.GetFPID().GetLibNickname()) + ':' + str(fp.GetFPID().GetLibItemName()),
                       pads=nets)
    if ref in ('BT1', 'TH1'):
        report[ref]['pads'] = {k: v for k, v in nets.items() if k}
        models = []
        for m in fp.Models():
            name = getattr(m, 'm_Filename', None)
            if name is None and hasattr(m, 'GetFileName'):
                name = m.GetFileName()
            models.append(str(name))
        assert all(m.startswith('${KIPRJMOD}/my_3d_models/') for m in models), models
        report[ref]['models'] = models

holes_report = {}
for ref, x, y, name, net_name in holes:
    fp = check.FindFootprintByReference(ref)
    assert fp is not None and fp.GetFPID().GetLibItemName() == name
    assert fp.GetFPID().GetLibNickname() == 'my_footprints', ref
    assert vec_mm(fp.GetPosition()) == (x, y)
    pads = [p.GetNetname() for p in fp.Pads() if p.GetNumber() == '1']
    if net_name:
        assert pads and all(n == net_name for n in pads), (ref, pads)
    else:
        assert all(not n for n in pads), (ref, pads)
    holes_report[ref] = dict(origin_mm=[x, y], footprint=name,
                             grounded_pads=len(pads) if net_name else 0,
                             net=net_name)
report['mounting_holes'] = holes_report

edges = [s for s in check.GetDrawings() if s.GetLayer() == pcbnew.Edge_Cuts]
assert len(edges) == 8, len(edges)
bb = edges[0].GetBoundingBox()
for s in edges[1:]:
    bb.Merge(s.GetBoundingBox())
report['edge_cuts'] = dict(
    shapes=len(edges), all_locked=all(s.IsLocked() for s in edges),
    bbox_mm=[pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()),
             pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom())],
    width_mm=0.1)

grp = next(g for g in check.Groups() if g.GetName() == 'BATTERY_HOLDER_AND_THERMISTOR')
members = {check.FindFootprintByReference(ref).m_Uuid.AsString() for ref in ('BT1', 'TH1')}
assert grp.IsLocked() and {i.m_Uuid.AsString() for i in grp.GetItems()} == members
assert all(check.FindFootprintByReference(r).IsLocked() for r in ('BT1', 'TH1'))
report['battery_group'] = dict(name=grp.GetName(), locked=True, members=sorted(members))

cbt = check.FindFootprintByReference('BT1')
cth = check.FindFootprintByReference('TH1')
rel_check = (round(vec_mm(cth.GetPosition())[0] - vec_mm(cbt.GetPosition())[0], 6),
             round(vec_mm(cth.GetPosition())[1] - vec_mm(cbt.GetPosition())[1], 6))
assert rel_check == rel_new, (rel_check, rel_new)
assert rel_pads(cbt) == rel_pads(eb_bt) and rel_pads(cth) == rel_pads(eb_th)
report['elbrewtor_relative_geometry'] = dict(
    th1_minus_bt1_mm=rel_new, bt1_rotation_deg=eb_bt_rot, th1_rotation_deg=eb_th_rot,
    pad_patterns_match_elbrewtor=True)

rak = next(g for g in check.Groups() if g.GetName() == 'RAK5146_SOCKET_AND_LATCH')
report['locked_rak_assembly'] = dict(locked=rak.IsLocked(),
                                     members=len(rak.GetItems()))
report['source_sha256'] = hashlib.sha256(before.encode()).hexdigest()
report['candidate_sha256'] = hashlib.sha256(CAND.read_text().encode()).hexdigest()

(CAND.parent / 'battery-placement-check.json').write_text(
    json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
