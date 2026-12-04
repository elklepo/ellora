#!/usr/bin/env python3
"""Coalesce short collinear router tapers without reducing their minimum width.

Candidate only; supplied native copper geometry must match the board. Native
DRC must follow, including connectivity and same-net physical clearances.
"""
import argparse
import json
import math
import re
import uuid
from collections import defaultdict
from pathlib import Path
from shapely.geometry import Polygon, LineString
from shapely.ops import unary_union

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('board',type=Path)
p.add_argument('geometry',type=Path)
p.add_argument('backup',type=Path)
a=p.parse_args()
text=a.board.read_text()
if a.backup.exists():raise ValueError('Backup exists')
a.backup.write_text(text)
items=json.loads(a.geometry.read_text())
groups=defaultdict(list)
for m in re.finditer(r'^\t\(segment\n.*?^\t\)',text,re.M|re.S):
    def field(k):return re.search(r'\('+k+r' ([^\n]+)\)',m.group()).group(1)
    net,layer=json.loads(field('net')),json.loads(field('layer'))
    if net.startswith('/USB_D') or net=='GND':continue
    groups[net,layer].append((m,tuple(map(float,field('start').split())),tuple(map(float,field('end').split())),float(field('width'))))
changes=[]
for (net,layer),entries in groups.items():
    foreign=unary_union([Polygon(s['exterior'],s['holes']).buffer(0)
                        for i in items if i['net']!=net and not i.get('zone') and not i.get('keepout')
                        for s in i['layers'].get(layer,[])])
    adjacency=defaultdict(list)
    for i,(_,start,end,w) in enumerate(entries):
        adjacency[start].append(i);adjacency[end].append(i)
    visited=set()
    for i,(_,start,end,w) in enumerate(entries):
        if i in visited:continue
        ids=[i];points=[start,end]
        for reverse in [False,True]:
            if reverse:points.reverse();ids.reverse()
            while len(adjacency[points[-1]])==2:
                j=next(j for j in adjacency[points[-1]] if j!=ids[-1])
                if j in ids or j in visited:break
                _,s,e,_=entries[j];nxt=e if s==points[-1] else s
                vx,vy=points[-1][0]-points[0][0],points[-1][1]-points[0][1]
                ux,uy=nxt[0]-points[-1][0],nxt[1]-points[-1][1]
                if abs(vx*uy-vy*ux)>1e-6 or vx*ux+vy*uy<=0:break
                points.append(nxt);ids.append(j)
        visited.update(ids)
        widths=[entries[j][3] for j in ids]
        line=LineString([points[0],points[-1]])
        if len(set(widths))<2 or line.length>1.5:continue
        width=min(max(widths),math.floor((line.distance(foreign)-.201)*200)/100)
        if width<min(widths):continue
        block=('\t(segment\n'
               f'\t\t(start {points[0][0]:.6f} {points[0][1]:.6f})\n'
               f'\t\t(end {points[-1][0]:.6f} {points[-1][1]:.6f})\n'
               f'\t\t(width {width})\n\t\t(layer "{layer}")\n'
               f'\t\t(net {json.dumps(net)})\n\t\t(uuid "{uuid.uuid4()}")\n\t)')
        for k,j in enumerate(ids):changes.append((entries[j][0].start(),entries[j][0].end(),block if k==0 else ''))
        print(net,layer,len(ids),'taper pieces ->',width,'mm',round(line.length,3),'mm long')
for start,end,block in sorted(changes,reverse=True):text=text[:start]+block+text[end:]
a.board.write_text(text)
