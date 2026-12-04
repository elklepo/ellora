#!/usr/bin/env python3
"""Report straight-track angles, lengths and non-branching sharp corners."""
import argparse
import json
import math
import re
from collections import defaultdict,Counter
from pathlib import Path

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('board',type=Path);p.add_argument('output',type=Path)
a=p.parse_args();text=a.board.read_text();nodes=defaultdict(list);bad=[];length=0;count=0
for m in re.finditer(r'^\t?\(segment\n.*?^\t?\)',text,re.M|re.S):
    def f(k):return re.search(r'\('+k+r' ([^\n]+)\)',m.group()).group(1)
    start,end=[tuple(map(float,f(k).split())) for k in ['start','end']]
    net,layer,uid=json.loads(f('net')),json.loads(f('layer')),json.loads(f('uuid'))
    dx,dy=abs(start[0]-end[0]),abs(start[1]-end[1]);length+=math.hypot(dx,dy);count+=1
    if min(dx,dy,abs(dx-dy))>.000002:
        bad.append(dict(uuid=uid,net=net,layer=layer,start=start,end=end,length=math.hypot(dx,dy)))
    nodes[net,layer,start].append(end);nodes[net,layer,end].append(start)
corners=[]
for (net,layer,point),ends in nodes.items():
    if len(ends)!=2:continue
    vectors=[(v[0]-point[0],v[1]-point[1]) for v in ends]
    u,v=vectors;den=math.hypot(*u)*math.hypot(*v)
    if not den:continue
    inside=math.degrees(math.acos(max(-1,min(1,(u[0]*v[0]+u[1]*v[1])/den))))
    if inside<134.9:corners.append(dict(net=net,layer=layer,position=point,inside_angle=inside))
out=dict(segments=count,total_straight_length_mm=length,non_octilinear_count=len(bad),non_octilinear=bad,
         acute_corners=sum(c['inside_angle']<89.9 for c in corners),sharp_corners=corners,
         arcs=len(re.findall(r'^\t?\(arc\n',text,re.M)))
if not count:
    raise ValueError('No straight tracks found; check the input board and parser')
a.output.write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({k:v for k,v in out.items() if k not in ['non_octilinear','sharp_corners']},indent=2))
print('Non-octilinear nets:',dict(Counter(b['net'] for b in bad)))
