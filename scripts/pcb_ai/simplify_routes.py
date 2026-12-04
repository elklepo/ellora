#!/usr/bin/env python3
"""Simplify router stair-steps only where foreign-copper clearance is preserved.

Requires native export_copper_geometry.py output for the same input candidate.
USB and GND routes are retained. Native DRC is still required after this study.
"""
import argparse
import json
import re
import uuid
from collections import defaultdict
from pathlib import Path
from shapely import set_precision
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union, linemerge

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('board', type=Path)
p.add_argument('geometry', type=Path)
p.add_argument('backup', type=Path)
p.add_argument('--placement', type=Path, required=True, help='Native placement geometry with board outline')
args = p.parse_args()
text = args.board.read_text()
if args.backup.exists():
    raise ValueError('Backup already exists')
args.backup.write_text(text)
items = json.loads(args.geometry.read_text())
placement = json.loads(args.placement.read_text())
board_inset = unary_union([Polygon(s['exterior'], s['holes']) for s in placement['outline']]).buffer(-.2005)
keepouts = {layer: unary_union([Polygon(s['exterior'], s['holes'])
                              for item in items if item.get('keepout') and item['tracks']
                              for s in item['layers'].get(layer, [])]) for layer in ['F.Cu', 'B.Cu']}
fixed = defaultdict(list)
for item in items:
    if item.get('zone'):
        continue
    if not ('ref' in item or item.get('via')):
        continue
    for layer, polygons in item['layers'].items():
        fixed[item['net'], layer].extend(Polygon(v['exterior'], v['holes']).buffer(0) for v in polygons)
groups = defaultdict(list)
matches = list(re.finditer(r'^\t\(segment\n.*?^\t\)', text, re.M | re.S))
segment_ids = {re.search(r'\(uuid "([^"]+)"\)', m.group()).group(1) for m in matches}
for item in items:
    if item.get('zone') or item.get('keepout') or 'ref' in item or item.get('via') or item['uuid'] in segment_ids:
        continue
    for layer, polygons in item['layers'].items():
        fixed[item['net'], layer].extend(Polygon(v['exterior'], v['holes']).buffer(0) for v in polygons)
for match in matches:
    s = match.group()
    def field(key):
        return re.search(r'\(' + key + r' ([^\n]+)\)', s).group(1)
    key = json.loads(field('net')), json.loads(field('layer')), float(field('width'))
    a, b = [tuple(map(float, field(k).split())) for k in ['start', 'end']]
    if a != b:
        groups[key].append((match, LineString([a, b])))
track_shapes = defaultdict(list)
for (net, layer, width), entries in groups.items():
    track_shapes[net, layer].extend(line.buffer(width / 2, quad_segs=16) for _, line in entries)
obstacle_by_net = {key: unary_union(fixed[key] + track_shapes[key])
                   for key in fixed.keys() | track_shapes.keys()}
replacements = {}
before = after = 0
for net in sorted({k[0] for k in groups}):
    if net == 'GND' or net.startswith('/USB_D'):
        continue
    by_layer = {}
    for layer in ['F.Cu', 'B.Cu']:
        by_layer[layer] = unary_union([shape for (n, l), shape in obstacle_by_net.items()
                                      if l == layer and n != net]).buffer(.2005)
    new_shapes = defaultdict(list)
    for (n, layer, width), entries in groups.items():
        if n != net or layer not in by_layer:
            continue
        merged = set_precision(unary_union([set_precision(line, .000001) for _, line in entries]), .000001)
        if merged.geom_type != 'LineString':
            merged = linemerge(merged)
        paths = [merged] if merged.geom_type == 'LineString' else list(merged.geoms)
        output = []
        for path in paths:
            old_copper = path.buffer(width / 2, quad_segs=16)
            contacts = old_copper.intersection(unary_union(fixed[net, layer]))
            chosen = path.simplify(.0000001)
            for tolerance in [1., .5, .25, .12, .075, .04, .02, .005]:
                trial = path.simplify(tolerance)
                if len(trial.coords) >= len(chosen.coords):
                    continue
                added = trial.buffer(width / 2, quad_segs=16).difference(old_copper.buffer(.0005))
                if (not added.intersects(by_layer[layer]) and board_inset.covers(trial.buffer(width / 2))
                        and not trial.buffer(width / 2).intersects(keepouts[layer])):
                    if not contacts.difference(trial.buffer(width / 2 + .00001, quad_segs=16)).is_empty:
                        continue
                    # Do not disconnect a via touched by the original path.
                    if any(item.get('via') and item['net'] == net
                           and path.distance(__import__('shapely').geometry.Point(item['position'])) < .00001
                           and trial.distance(__import__('shapely').geometry.Point(item['position'])) > .01
                           for item in items):
                        continue
                    chosen = trial
                    break
            points = list(chosen.coords)
            # Simplify independent sub-runs even when a tight bend prevents a
            # single whole-path Douglas-Peucker candidate from being accepted.
            def locally_simplify(coords):
                if len(coords) < 3:
                    return coords
                original = LineString(coords)
                trial = LineString([coords[0], coords[-1]])
                old = original.buffer(width / 2, quad_segs=16)
                new = trial.buffer(width / 2, quad_segs=16)
                lost_contacts = old.intersection(unary_union(fixed[net, layer])).difference(new.buffer(.00001))
                if (trial.hausdorff_distance(original) <= 1.
                        and lost_contacts.is_empty
                        and board_inset.covers(new) and not new.intersects(keepouts[layer])
                        and not new.difference(old.buffer(.0005)).intersects(by_layer[layer])):
                    return [coords[0], coords[-1]]
                middle = len(coords) // 2
                return locally_simplify(coords[:middle+1])[:-1] + locally_simplify(coords[middle:])
            points = locally_simplify(points)
            # Replace short bevels by the intersection of their tangents when
            # copper clearance and all pad/via contacts permit that corner.
            changed = True
            while changed:
                changed = False
                for start in range(len(points)-3):
                    for end in range(min(len(points)-1, start+10), start+2, -1):
                        a, b, c, d = points[start], points[start+1], points[end-1], points[end]
                        ux, uy = b[0]-a[0], b[1]-a[1]
                        vx, vy = d[0]-c[0], d[1]-c[1]
                        determinant = ux*vy-uy*vx
                        if abs(determinant)<1e-10:
                            continue
                        t = ((c[0]-a[0])*vy-(c[1]-a[1])*vx)/determinant
                        q = (a[0]+t*ux, a[1]+t*uy)
                        original = LineString(points[start:end+1])
                        trial = LineString([a,q,d])
                        if t <= 0 or trial.length > original.length + .3 or trial.hausdorff_distance(original) > .25:
                            continue
                        old = original.buffer(width/2, quad_segs=16)
                        new = trial.buffer(width/2, quad_segs=16)
                        if (not old.intersection(unary_union(fixed[net, layer])).difference(new.buffer(.00001)).is_empty
                                or not board_inset.covers(new) or new.intersects(keepouts[layer])
                                or new.difference(old.buffer(.0005)).intersects(by_layer[layer])):
                            continue
                        points[start:end+1] = [a,q,d]
                        changed = True
                        break
                    if changed:
                        break
            # A very short bevel makes its two outer track objects violate the
            # same-net gap rule. Lengthen it only where its full new envelope
            # clears other copper, edges and rule areas and keeps pad contacts.
            for start in range(len(points)-3):
                a,b,c,d=points[start:start+4]
                first,third=LineString([a,b]),LineString([c,d])
                gap=first.distance(third)-width
                if not (0 < gap < .25):
                    continue
                old=LineString([a,b,c,d]).buffer(width/2,quad_segs=16)
                for shift in [.025,.05,.075,.1,.15,.2,.25,.35]:
                    if min(first.length,third.length) <= shift + .05:
                        continue
                    q=(b[0]+(a[0]-b[0])*shift/first.length,b[1]+(a[1]-b[1])*shift/first.length)
                    r=(c[0]+(d[0]-c[0])*shift/third.length,c[1]+(d[1]-c[1])*shift/third.length)
                    if LineString([a,q]).distance(LineString([r,d])) < width+.251:
                        continue
                    new=LineString([a,q,r,d]).buffer(width/2,quad_segs=16)
                    if (not old.intersection(unary_union(fixed[net,layer])).difference(new.buffer(.00001)).is_empty
                            or not board_inset.covers(new) or new.intersects(keepouts[layer])
                            or new.difference(old.buffer(.0005)).intersects(by_layer[layer])):
                        continue
                    points[start:start+4]=[a,q,r,d]
                    break
            chosen = LineString(points)
            new_shapes[layer].append(chosen.buffer(width / 2, quad_segs=16))
            for a, b in zip(points, points[1:]):
                if a == b:
                    continue
                output.append('\t(segment\n'
                              f'\t\t(start {a[0]:.6f} {a[1]:.6f})\n'
                              f'\t\t(end {b[0]:.6f} {b[1]:.6f})\n'
                              f'\t\t(width {width})\n\t\t(layer "{layer}")\n'
                              f'\t\t(net {json.dumps(net)})\n\t\t(uuid "{uuid.uuid4()}")\n\t)')
        before += len(entries)
        after += len(output)
        for match, _ in entries:
            replacements[match.start()] = (match.end(), '')
        replacements[entries[0][0].start()] = (entries[0][0].end(), '\n'.join(output))
    for layer, shapes in new_shapes.items():
        obstacle_by_net[net, layer] = unary_union(fixed[net, layer] + shapes)
for start, (end, replacement) in sorted(replacements.items(), reverse=True):
    text = text[:start] + replacement + text[end:]
args.board.write_text(text)
print(f'Simplified {before} segments to {after}; native DRC required')
