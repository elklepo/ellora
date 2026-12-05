#!/usr/bin/env python3
"""Seat the pushed-in microSD card 1 mm inboard of the west edge; notch it.

Run with KiCad's Python. User decisions 2026-12-04: the Hirose DM3AT-SF-PEJM5
is push-push (push insertion, push ejection; it ejects the card 4.0 mm for
easy hold and removal), so the footprint fab card outline is the eject
position and the pushed-in (lock) card sits 4.0 mm deeper. The pushed-in card
front edge must sit 1 mm inboard of the board's west edge (tolerance for
larger cards), and the west edge receives a rounded finger cutout 4 mm
shallower than the first attempt, reaching the socket body, 1 mm wider than
the card on each side.

Geometry: with the socket body front at 77.4 mm the pushed-in card front
lands at 76.0 mm and the eject tail at 72.0 mm (3 mm proud of the edge). The
cutout runs to 76.9 mm: 0.5 mm before the socket body and 0.55 mm before the
front shell-latch pads at 77.45 mm (hard 0.5 mm copper-to-edge rule). Cutout
height is the card's 11.1 mm body plus 1 mm per side. The 1.9 mm depth cannot
host a second r=1 fillet pair per wall, so the opening corners are lead-in
fillets (r=1 arc centers in the board material, arcs bulging into the notch):
the cutout flares at the board edge, symmetric about the card center line,
and the inner corners get small r=0.5 fillets (arc centers inside the notch,
arcs filling the corners, still 0.55 mm clear of the latch pads).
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


def mm_vec(v):
    p = pcbnew.ToMM(v)
    return (round(p[0], 6), round(p[1], 6))


def mm(v):
    return round(pcbnew.ToMM(v), 6)


J4_NEW_ORIGIN = (85.775, 94.970)   # socket body front 77.4, lock card 76.0
EJECT_FRONT_TARGET = 72.0          # fab outline = eject position (lock + 4.0)
LOCK_FRONT_TARGET = 76.0           # pushed-in card, 1 mm inboard of x=75
NOTCH_X0, NOTCH_X1 = 75.0, 76.9    # board edge to 0.55 mm before the pads
NOTCH_Y0, NOTCH_Y1 = 87.995, 101.095  # card 89.0..100.095 plus 1 mm per side
R = 1.0                            # opening-corner fillets
Y_NORTH, Y_SOUTH = 50.75, 139.25   # west edge endpoints (between corner fillets)

j4 = board.FindFootprintByReference('J4')
assert not j4.IsLocked(), 'J4 must stay editable'
assert mm_vec(j4.GetPosition()) in ((89.775, 94.970), J4_NEW_ORIGIN), mm_vec(j4.GetPosition())
assert j4.GetOrientationDegrees() == -90

# --- Move the socket so the pushed-in card edge lands 1 mm inboard. ---
j4.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(J4_NEW_ORIGIN[0]),
                               pcbnew.FromMM(J4_NEW_ORIGIN[1])))
assert mm_vec(j4.GetPosition()) == J4_NEW_ORIGIN
assert j4.GetOrientationDegrees() == -90

fab_boxes = [g.GetBoundingBox() for g in j4.GraphicalItems()
             if isinstance(g, pcbnew.PCB_SHAPE) and g.GetLayer() == pcbnew.F_Fab]
eject_front = min(mm(b.GetX()) for b in fab_boxes)
assert abs(eject_front - EJECT_FRONT_TARGET) < 0.01, eject_front
assert abs((eject_front + 4.0) - LOCK_FRONT_TARGET) < 0.01

pad_front = min(mm(p.GetBoundingBox().GetX()) for p in j4.Pads())
assert abs(pad_front - 77.45) < 0.01, pad_front

# --- Rebuild the west edge with the finger cutout. ---
# Whatever the current west-edge state (bare line or a previous cutout),
# remove every outline shape in the west strip between the two corner
# fillets, then build the new path. The r=5.75 corner arcs and the north,
# east and south edges stay.
old_edges = [g for g in board.GetDrawings()
             if isinstance(g, pcbnew.PCB_SHAPE) and g.GetLayer() == pcbnew.Edge_Cuts]


def in_west_strip(g):
    b = g.GetBoundingBox()
    return (mm(b.GetX()) <= 81.5 and 60.0 < mm(b.GetCenter().y) < 130.0)


west_shapes = [g for g in old_edges if in_west_strip(g)]
west_lines = [g for g in west_shapes
              if g.GetShape() == pcbnew.SHAPE_T_SEGMENT
              and mm(g.GetStart().x) == 75.0 and mm(g.GetEnd().x) == 75.0]
assert west_lines, 'West edge segments must exist'
for g in old_edges:
    assert g.IsLocked(), 'All outline shapes are locked'
remaining = len(old_edges) - len(west_shapes)
assert remaining == 7, (remaining, 'expected 2 west segments + 5 cutout shapes at most')


def poly_pt(p):
    return pcbnew.VECTOR2I(pcbnew.FromMM(p[0]), pcbnew.FromMM(p[1]))


def quarter(center, start, end, radius):
    """Exact 45-degree midpoint of the quarter arc between start and end."""
    bis = ((start[0] + end[0]) / 2 - center[0], (start[1] + end[1]) / 2 - center[1])
    norm = math.hypot(*bis)
    return (center[0] + bis[0] / norm * radius, center[1] + bis[1] / norm * radius)


# Clockwise path from the north-west corner fillet end to the south-west one.
# Both opening corners are lead-in fillets: arc centers sit in the board
# material outside the notch, so each arc bulges into the notch and the
# cutout flares at the board edge (15.1 mm opening tapering to the 13.1 mm
# interior), symmetric about the card center line. The inner corners get
# small r=0.5 fillets (centers inside the notch, arcs filling the corners).
RI = 0.5
path = [
    ('line', (75.0, Y_NORTH), (75.0, NOTCH_Y0 - R)),
    ('arc', (NOTCH_X0 + R, NOTCH_Y0 - R), (75.0, NOTCH_Y0 - R), (NOTCH_X0 + R, NOTCH_Y0), R),
    ('line', (NOTCH_X0 + R, NOTCH_Y0), (NOTCH_X1 - RI, NOTCH_Y0)),
    ('arc', (NOTCH_X1 - RI, NOTCH_Y0 + RI), (NOTCH_X1 - RI, NOTCH_Y0), (NOTCH_X1, NOTCH_Y0 + RI), RI),
    ('line', (NOTCH_X1, NOTCH_Y0 + RI), (NOTCH_X1, NOTCH_Y1 - RI)),
    ('arc', (NOTCH_X1 - RI, NOTCH_Y1 - RI), (NOTCH_X1, NOTCH_Y1 - RI), (NOTCH_X1 - RI, NOTCH_Y1), RI),
    ('line', (NOTCH_X1 - RI, NOTCH_Y1), (NOTCH_X0 + R, NOTCH_Y1)),
    ('arc', (NOTCH_X0 + R, NOTCH_Y1 + R), (NOTCH_X0 + R, NOTCH_Y1), (75.0, NOTCH_Y1 + R), R),
    ('line', (75.0, NOTCH_Y1 + R), (75.0, Y_SOUTH)),
]

for g in west_shapes:
    board.Delete(g)

for item in path:
    shape = pcbnew.PCB_SHAPE(board)
    shape.SetLayer(pcbnew.Edge_Cuts)
    shape.SetWidth(pcbnew.FromMM(0.1))
    shape.SetLocked(True)
    if item[0] == 'line':
        shape.SetShape(pcbnew.SHAPE_T_SEGMENT)
        shape.SetStart(poly_pt(item[1]))
        shape.SetEnd(poly_pt(item[2]))
    else:
        shape.SetShape(pcbnew.SHAPE_T_ARC)
        mid = quarter(item[1], item[2], item[3], item[4])
        shape.SetArcGeometry(poly_pt(item[2]), poly_pt(mid), poly_pt(item[3]))
    board.Add(shape)

# --- Verify the rebuilt outline before saving. ---
outline = pcbnew.SHAPE_POLY_SET()
assert board.GetBoardPolygonOutlines(outline, False), 'Outline must still build'
assert outline.OutlineCount() == 1, outline.OutlineCount()
exterior = outline.Outline(0)


def shoelace_mm2(ring):
    pts = [(mm(ring.CPoint(i).x), mm(ring.CPoint(i).y)) for i in range(ring.PointCount())]
    area = 0.0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        area += x0 * y1 - x1 * y0
    return abs(area) / 2


def inside(x, y):
    """Even-odd crossing test against the polygonized exterior ring."""
    pts = [(mm(exterior.CPoint(i).x), mm(exterior.CPoint(i).y))
           for i in range(exterior.PointCount())]
    crossings = 0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        if (y0 > y) != (y1 > y):
            xc = x0 + (y - y0) * (x1 - x0) / (y1 - y0)
            if xc > x:
                crossings += 1
    return crossings % 2 == 1


area = shoelace_mm2(exterior)
# Corner fillets are r=5.75, concentric with the M3 mounting holes.
full = 70 * 100 - 4 * 5.75 ** 2 * (1 - math.pi / 4)
corner = 1 - math.pi / 4
notch = ((NOTCH_X1 - NOTCH_X0) * (NOTCH_Y1 - NOTCH_Y0)
         - 2 * R ** 2 * corner      # lead-in fillets remove notch area
         + 2 * RI ** 2 * corner)    # inner fillets add material back
assert abs(area - (full - notch)) < 1.0, (area, full - notch)

assert not inside(76.0, 94.5), 'Cutout must be open board material'
assert not inside(74.0, 95.0), 'West of the board must stay outside'
assert inside(75.3, 87.5), 'North of the lead-in arc must remain material'
assert not inside(75.3, 87.8), 'North lead-in flare must open the notch'
assert inside(75.3, 101.5), 'South of the lead-in arc must remain material'
assert not inside(75.3, 101.2), 'South lead-in flare must open the notch'
assert inside(76.75, 88.1), 'North inner fillet must fill the corner with material'
assert inside(76.75, 100.99), 'South inner fillet must fill the corner with material'
assert not inside(76.6, 94.5), 'Cutout interior must stay open'
assert inside(77.0, 84.0), 'North of the cutout must remain board'
assert inside(77.0, 104.0), 'South of the cutout must remain board'
assert inside(77.5, 94.5), 'Strip between cutout and socket must remain board'
assert inside(100.0, 95.0), 'Board interior must remain board'
assert inside(100.0, 60.0), 'North interior must remain board'

# Front shell-latch pads must clear the cutout edge by the 0.5 mm rule.
assert pad_front - NOTCH_X1 >= 0.5, (pad_front, NOTCH_X1)

assert pcbnew.SaveBoard(str(CAND), board), 'KiCad save failed'

# --- Reload and verify the persisted state. ---
check = pcbnew.LoadBoard(str(CAND))
cj4 = check.FindFootprintByReference('J4')
edges = [g for g in check.GetDrawings()
         if isinstance(g, pcbnew.PCB_SHAPE) and g.GetLayer() == pcbnew.Edge_Cuts]
cfab = [g.GetBoundingBox() for g in cj4.GraphicalItems()
        if isinstance(g, pcbnew.PCB_SHAPE) and g.GetLayer() == pcbnew.F_Fab]
cpad_front = min(mm(p.GetBoundingBox().GetX()) for p in cj4.Pads())

report = {
    'decision': 'microSD pushed-in (lock) card edge 1 mm inboard of the west '
                'board edge; fab outline is the 4.0 mm eject position; rounded '
                'finger cutout to the socket body, 1 mm per side, lead-in '
                'opening fillets, r=0.5 inner corner fillets; '
                'user-approved 2026-12-04',
    'J4': dict(origin_mm=list(mm_vec(cj4.GetPosition())),
               rotation_deg=cj4.GetOrientationDegrees(),
               locked=cj4.IsLocked(),
               eject_card_front_mm=min(mm(b.GetX()) for b in cfab),
               lock_card_front_mm=min(mm(b.GetX()) for b in cfab) + 4.0,
               front_pad_west_mm=cpad_front),
    'cutout': dict(x_range_mm=[NOTCH_X0, NOTCH_X1], y_range_mm=[NOTCH_Y0, NOTCH_Y1],
                   opening_leadin_radius_mm=R, opening_mm=[NOTCH_Y0 - R, NOTCH_Y1 + R],
                   inner_corner_radius_mm=RI,
                   edge_shapes=len(edges)),
    'outline_area_mm2': round(shoelace_mm2(outline.Outline(0)), 3),
    'source_sha256': hashlib.sha256(before.encode()).hexdigest(),
    'candidate_sha256': hashlib.sha256(CAND.read_text().encode()).hexdigest(),
}
assert report['J4']['origin_mm'] == list(J4_NEW_ORIGIN)
assert report['J4']['rotation_deg'] == -90
assert not report['J4']['locked']
assert abs(report['J4']['lock_card_front_mm'] - LOCK_FRONT_TARGET) < 0.01
assert len(edges) == 16, len(edges)

(CAND.parent / 'sd-edge-cutout-check.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
