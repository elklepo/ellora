#!/usr/bin/env python3
"""Candidate-only copper endpoint router; native DRC required on its output.

Uses exported native copper, outline and rule areas. Does not move components.
JSON jobs specify net, start/end [x,y,layer], width, via diameter and drill.
"""
import argparse
import heapq
import json
import math
from pathlib import Path
import numpy as np
from shapely import contains_xy
from shapely.geometry import Polygon, Point, LineString
from shapely.ops import unary_union

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('geometry', type=Path)
p.add_argument('placement', type=Path)
p.add_argument('jobs', type=Path)
p.add_argument('output', type=Path)
p.add_argument('--step', type=float, default=.05)
args = p.parse_args()
items = json.loads(args.geometry.read_text())
placement = json.loads(args.placement.read_text())
outline = unary_union([Polygon(s['exterior'], s['holes']) for s in placement['outline']])
jobs = json.loads(args.jobs.read_text())
layers = ['F.Cu', 'B.Cu']
step = args.step
x0, y0, x1, y1 = 135., 40., 165., 120.
nx, ny = round((x1-x0)/step)+1, round((y1-y0)/step)+1
xx, yy = np.meshgrid(x0+np.arange(nx)*step, y0+np.arange(ny)*step)
result = {'tracks': [], 'vias': []}

def shape(item, layer=None):
    return unary_union([Polygon(v['exterior'], v['holes']).buffer(0)
                        for l, ps in item['layers'].items() if layer is None or l == layer for v in ps])

def index(pt):
    return (layers.index(pt[2]), round((pt[1]-y0)/step), round((pt[0]-x0)/step))

def xy(node):
    return [round(x0+node[2]*step, 6), round(y0+node[1]*step, 6)]

for job in jobs:
    net, width = job['net'], job.get('width', .2)
    diameter, drill = job.get('size', .5), job.get('drill', .25)
    # An extra half-cell diagonal clearance makes all grid edges conservative.
    margin = step / math.sqrt(2) + .002
    foreign = [i for i in items if not i.get('zone') and not i.get('keepout') and i['net'] != net]
    copper = [unary_union([shape(i, layer) for i in foreign]) for layer in layers]
    holes = unary_union([Point(i['position']).buffer(max(i['drill'])/2+.25)
                         for i in items if 'drill' in i and max(i['drill']) > 0 and i['net'] != net])
    allowed = outline.buffer(-(.2+width/2+margin))
    free = []
    obstacles = []
    for l, layer in enumerate(layers):
        keepout = unary_union([shape(i, layer) for i in items if i.get('keepout') and i['tracks']])
        obstacle = unary_union([copper[l].buffer(.2+width/2+margin), holes.buffer(width/2+margin),
                                keepout.buffer(width/2+margin)])
        obstacles.append(obstacle)
        free.append(contains_xy(allowed, xx, yy) & ~contains_xy(obstacle, xx, yy))
    free = np.array(free)
    via_obstacles = [shape(i).buffer(.2+diameter/2+margin) for i in foreign]
    for i in items:
        if i.get('keepout') and i['vias']:
            via_obstacles.append(shape(i).buffer(diameter/2+margin))
        if 'ref' in i:
            via_obstacles.append(shape(i).buffer(.2+diameter/2+margin))
        if 'drill' in i and max(i['drill']) > 0:
            via_obstacles.append(Point(i['position']).buffer(max(i['drill'])/2+drill/2+
                                 (.45 if 'ref' in i else .2)+margin))
    via_free = contains_xy(outline.buffer(-(.2+diameter/2+margin)), xx, yy) & ~contains_xy(unary_union(via_obstacles), xx, yy)
    start, end = index(job['start']), index(job['end'])
    print(net, 'terminals free', bool(free[start]), bool(free[end]), flush=True)
    if not free[start] or not free[end]:
        raise ValueError('Blocked endpoint ' + net)
    def heuristic(n):
        dx, dy = abs(n[1]-end[1]), abs(n[2]-end[2])
        return max(dx,dy)+(math.sqrt(2)-1)*min(dx,dy)+(8 if n[0]!=end[0] else 0)
    queue = [(heuristic(start), 0., start)]
    costs, previous = {start: 0.}, {}
    while queue:
        _, cost, node = heapq.heappop(queue)
        if cost != costs[node]: continue
        if node == end: break
        l,y,x = node
        neighbors = []
        for dy,dx in [(0,1),(1,0),(0,-1),(-1,0),(1,1),(1,-1),(-1,1),(-1,-1)]:
            if 0<=y+dy<ny and 0<=x+dx<nx and free[l,y+dy,x+dx]:
                if dy and dx and not (free[l,y+dy,x] and free[l,y,x+dx]):continue
                neighbors.append(((l,y+dy,x+dx),math.sqrt(2) if dy and dx else 1.))
        if via_free[y,x] and free[1-l,y,x]:neighbors.append(((1-l,y,x),20.))
        for nxt, distance in neighbors:
            newcost=cost+distance
            if newcost<costs.get(nxt, float('inf')):
                costs[nxt]=newcost;previous[nxt]=node
                heapq.heappush(queue,(newcost+heuristic(nxt),newcost,nxt))
    else:
        print('Reachable bounds', [(l, min((n[2] for n in costs if n[0]==l),default=-1)*step+x0,
                                    max((n[2] for n in costs if n[0]==l),default=-1)*step+x0,
                                    min((n[1] for n in costs if n[0]==l),default=-1)*step+y0,
                                    max((n[1] for n in costs if n[0]==l),default=-1)*step+y0)
                                   for l in range(2)], flush=True)
        raise ValueError('No route for '+net)
    path=[end]
    while path[-1]!=start:path.append(previous[path[-1]])
    path.reverse()
    runs=[];run=[path[0]]
    for node in path[1:]:
        if node[0]!=run[-1][0]:
            runs.append(run);run=[node]
            via=dict(net=net, position=xy(node), size=diameter, drill=drill)
            result['vias'].append(via)
            circle=Point(via['position']).buffer(diameter/2)
            items.append(dict(net=net, via=True, position=via['position'], drill=[drill,drill],
                              layers={l:[dict(exterior=list(circle.exterior.coords), holes=[])] for l in layers}))
        else:run.append(node)
    runs.append(run)
    for run in runs:
        if len(run)<2:continue
        line=LineString([xy(n) for n in run])
        # Remove grid stair steps only when the entire replacement is clear.
        for tolerance in [.15,.1,.05,.0000001]:
            trial=line.simplify(tolerance)
            if not trial.intersects(obstacles[run[0][0]]) and allowed.covers(trial):
                line=trial;break
        points=list(line.coords)
        points[0]=job['start'][:2] if run[0]==start else points[0]
        points[-1]=job['end'][:2] if run[-1]==end else points[-1]
        layer=layers[run[0][0]]
        result['tracks'].append(dict(net=net, layer=layer, width=width, points=points))
        polygon=LineString(points).buffer(width/2)
        items.append(dict(net=net, layers={layer:[dict(exterior=list(polygon.exterior.coords), holes=[])]}))
    print(net, 'routed', len(path), 'grid nodes', flush=True)
    args.output.write_text(json.dumps(result, indent=2)+'\n')
