#!/usr/bin/env python3
"""Locate disconnected GND copper components using native filled polygons."""
import json
import sys
from collections import defaultdict
from shapely.geometry import Polygon
from shapely.ops import unary_union
from shapely.strtree import STRtree

items = [i for i in json.load(open(sys.argv[1])) if i['net'] == 'GND']
parent = list(range(len(items)))


def root(i):
    while parent[i] != i:
        parent[i] = parent[parent[i]]
        i = parent[i]
    return i


for layer in sorted({layer for item in items for layer in item['layers']}):
    ids, shapes = [], []
    for i, item in enumerate(items):
        if layer in item['layers']:
            ids.append(i)
            shapes.append(unary_union([Polygon(p['exterior'], p['holes']).buffer(0)
                                       for p in item['layers'][layer]]))
    tree = STRtree(shapes)
    for i, shape in enumerate(shapes):
        for j in tree.query(shape.buffer(.002)):
            if shape.distance(shapes[j]) < .002:
                parent[root(ids[i])] = root(ids[j])
groups = defaultdict(list)
for i, item in enumerate(items):
    groups[root(i)].append(item)
for n, group in enumerate(sorted(groups.values(), key=len, reverse=True)):
    print('COMPONENT', n, 'items', len(group))
    if n == 0:
        continue
    for item in group:
        print(item.get('ref', item['uuid']), item.get('position'),
              [(layer, unary_union([Polygon(p['exterior'], p['holes']).buffer(0)
                                   for p in ps]).bounds) for layer, ps in item['layers'].items()])
json.dump(sorted(groups.values(), key=len, reverse=True), open(sys.argv[2], 'w'))
