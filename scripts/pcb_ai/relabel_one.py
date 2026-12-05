#!/usr/bin/env python3
"""Re-solve one reference's silkscreen label against current obstacles.

Usage: kicad-python relabel_one.py <board> <ref>
Reads the latest silk/geometry exports if present, else exports fresh.
Moves only the named footprint's reference text; prints the target.
"""
import json
import math
import sys
from pathlib import Path

import pcbnew as pcb

BOARD = Path(sys.argv[1]).resolve()
REF = sys.argv[2]
D = BOARD.parent

# refresh exports
sub = f"{sys.executable if False else '/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3'}"
import subprocess
subprocess.run([sub, 'scripts/pcb_ai/silkscreen_geometry.py', str(BOARD), str(D / 'geo-relabel.json')],
               check=True, capture_output=True)
subprocess.run([sub, 'scripts/pcb_ai/placement_geometry.py', str(BOARD), str(D / 'geo-relabel-pads.json')],
               check=True, capture_output=True)

data = json.load(open(D / 'geo-relabel.json'))
geo = json.load(open(D / 'geo-relabel-pads.json'))
texts = [t for t in data['texts'] if t.get('reference')]
by_ref = {t['ref']: t for t in texts}


def inflate(b, m):
    return (b[0] - m, b[1] - m, b[2] + m, b[3] + m)


def overlap(a, b):
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


pads = [inflate(p['bbox'], 0.2) for f in geo['footprints'] for p in f['pads'] if not p['npth']]
npth = [inflate(p['bbox'], 0.7) for f in geo['footprints'] for p in f['pads'] if p['npth']]
silkboxes = []
for g in data['graphics']:
    if 'Silk' in g['layer']:
        pts = [p for ring in g['polygons'] for p in ring['exterior']]
        silkboxes.append(inflate([min(p[0] for p in pts), min(p[1] for p in pts),
                                  max(p[0] for p in pts), max(p[1] for p in pts)], 0.3))
out_pts = data['outline'][0]['exterior']
OBB = (min(p[0] for p in out_pts) + 0.3, min(p[1] for p in out_pts) + 0.3,
       max(p[0] for p in out_pts) - 0.3, max(p[1] for p in out_pts) - 0.3)

placed_boxes = {}
for t in texts:
    if t['ref'] == REF:
        continue
    x = t['position'][0]
    if not (OBB[0] - 0.5 <= x <= OBB[2] + 0.5):
        continue
    placed_boxes[t['ref']] = inflate(t['bbox'], 0.2)

t = by_ref[REF]
x0, y0 = t['position']
w = t['bbox'][2] - t['bbox'][0]
h = t['bbox'][3] - t['bbox'][1]
best = None
for delta in (0, 90):
    bw, bh = (w, h) if delta == 0 else (h, w)
    for dyy in [i * 0.25 for i in range(-80, 81)]:
        for dxx in [i * 0.25 for i in range(-80, 81)]:
            nb = (x0 + dxx - bw / 2, y0 + dyy - bh / 2, x0 + dxx + bw / 2, y0 + dyy + bh / 2)
            if nb[0] < OBB[0] or nb[1] < OBB[1] or nb[2] > OBB[2] or nb[3] > OBB[3]:
                continue
            if any(overlap(nb, o) for o in pads + npth + silkboxes):
                continue
            if any(overlap(inflate(nb, 0.2), ob) for ob in placed_boxes.values()):
                continue
            score = math.hypot(dxx, dyy) + (0.5 if delta else 0)
            if best is None or score < best[0]:
                best = (score, x0 + dxx, y0 + dyy, delta)
    if best and best[0] < 3.0:
        break
assert best is not None, 'no legal label spot for ' + REF
print(REF, 'label ->', [round(best[1], 2), round(best[2], 2)], 'rot', best[3])
plan = {t['uuid']: dict(position=[round(best[1], 3), round(best[2], 3)], angle=best[3])}
json.dump(plan, open(D / 'relabel-plan.json', 'w'), indent=1)
subprocess.run([sub, 'scripts/pcb_ai/silkscreen_geometry.py', str(BOARD), str(D / 'geo-relabel2.json'),
                '--plan', str(D / 'relabel-plan.json')], check=True, capture_output=True)
print('applied')
