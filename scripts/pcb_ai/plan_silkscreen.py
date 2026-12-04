#!/usr/bin/env python3
"""Clip decorative silk lines and place legible labels using native geometry."""
import argparse
import json
import math
from pathlib import Path
from shapely.affinity import rotate, translate
from shapely.geometry import Polygon, LineString, Point
from shapely.ops import unary_union, nearest_points


def shape(polygons):
    return unary_union([Polygon(p['exterior'], p['holes']).buffer(0) for p in polygons])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('geometry', type=Path)
    parser.add_argument('plan', type=Path)
    parser.add_argument('--clearance', type=float, default=.17)
    args = parser.parse_args()
    data = json.loads(args.geometry.read_text())
    outline = shape(data['outline'])
    layers = sorted({g['layer'] for g in data['graphics']})
    mask = {l: unary_union([shape(g['polygons']) for g in data['masks'] if g['layer'] == l]) for l in layers}
    plan = {}
    accepted = {l: [] for l in layers}
    for g in sorted(data['graphics'], key=lambda v: v['kind'] == 'Line'):
        layer, ref, width = g['layer'], g['ref'], g['width']
        poly = shape(g['polygons'])
        if g['kind'] != 'Line':
            accepted[layer].append((ref, poly))
            continue
        line = LineString([g['start'], g['end']])
        foreign = unary_union([p for r, p in accepted[layer] if r != ref])
        legal = line.intersection(outline.buffer(-.16-width/2)).difference(
            unary_union([mask[layer], foreign]).buffer(.16+width/2))
        parts = list(legal.geoms) if hasattr(legal, 'geoms') else [legal]
        parts = [p for p in parts if p.geom_type == 'LineString' and p.length >= .25]
        if sum(p.length for p in parts) < line.length-.00001:
            plan[g['uuid']] = dict(lines=[[list(p.coords[0]), list(p.coords[-1])] for p in parts])
            poly = unary_union([p.buffer(width/2) for p in parts])
        accepted[layer].append((ref, poly))
    clearance = args.clearance
    obstacles = {l: unary_union([mask[l]] + [p for _, p in accepted[l]]).buffer(clearance) for l in layers}
    placed = {l: [] for l in layers}
    def valid(poly, layer):
        return (outline.buffer(-clearance).covers(poly) and not poly.intersects(obstacles[layer])
                and all(poly.distance(other) >= clearance for other in placed[layer]))
    pending = []
    for t in data['texts']:
        poly = shape(t['polygons']).envelope
        if valid(poly, t['layer']):
            placed[t['layer']].append(poly)
        else:
            pending.append(t)
    # Keep labels close to their components, searching both readable rotations.
    offsets = [(x*.25, y*.25) for x in range(-32, 33) for y in range(-32, 33)]
    offsets.sort(key=lambda p: math.hypot(*p))
    for t in sorted(pending, key=lambda t: (t['origin'][1], t['origin'][0])):
        base = shape(t['polygons']).envelope
        x, y = t['position']
        center = nearest_points(Point(x, y), outline.buffer(-2))[1]
        ox, oy = (center.x-x, center.y-y) if not outline.covers(Point(x, y)) else (0, 0)
        candidates = []
        for delta in [0, 90]:
            poly = rotate(base, -delta, origin=(x, y))
            for dx, dy in offsets:
                dx, dy = dx+ox, dy+oy
                score = math.hypot(dx, dy) + (.4 if delta else 0)
                candidates.append((score, dx, dy, delta, poly))
        candidates.sort(key=lambda c: c[0])
        for score, dx, dy, delta, poly in candidates:
            moved = translate(poly, dx, dy)
            if not valid(moved, t['layer']):
                continue
            plan[t['uuid']] = dict(position=[round(x+dx, 6), round(y+dy, 6)],
                                   angle=(t['angle']+delta) % 360, ref=t['ref'])
            placed[t['layer']].append(moved)
            print(t['ref'], 'move', round(math.hypot(dx, dy), 2), 'mm', 'angle', (t['angle']+delta) % 360)
            break
        else:
            raise ValueError('No legal label position: '+t['ref'])
    args.plan.write_text(json.dumps(plan, indent=2)+'\n')
    print('Modified', len(plan), 'silk items')


if __name__ == '__main__':
    main()
