#!/usr/bin/env python3
"""Remove tracks wholly covered by same-net pads, vias or retained tracks.

Pours are deliberately excluded: refilling them must not undo connectivity.
Requires native geometry for the exact input board and a native DRC afterwards.
"""
import argparse
import json
import re
from collections import defaultdict
from pathlib import Path
from shapely.geometry import Polygon
from shapely.ops import unary_union

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('board',type=Path);p.add_argument('geometry',type=Path);p.add_argument('backup',type=Path)
a=p.parse_args();text=a.board.read_text()
if a.backup.exists():raise ValueError('Backup exists')
a.backup.write_text(text)
matches={re.search(r'\(uuid "([^"]+)"\)',m.group()).group(1):m
         for m in re.finditer(r'^\t\(segment\n.*?^\t\)',text,re.M|re.S)}
shapes=defaultdict(dict)
for i in json.loads(a.geometry.read_text()):
    if i.get('zone') or i.get('keepout'):continue
    for layer,ps in i['layers'].items():
        shapes[i['net'],layer][i['uuid']]=unary_union([Polygon(v['exterior'],v['holes']).buffer(0) for v in ps])
remove=set()
for key,group in shapes.items():
    for uid,poly in sorted(group.items(),key=lambda entry:entry[1].area):
        if uid not in matches or uid in remove:continue
        others=unary_union([s for u,s in group.items() if u!=uid and u not in remove])
        if poly.difference(others.buffer(.000001)).area<1e-9:
            remove.add(uid)
for uid in sorted(remove,key=lambda u:matches[u].start(),reverse=True):
    m=matches[uid];text=text[:m.start()]+text[m.end():]
a.board.write_text(text)
print('Removed',len(remove),'fully covered tracks')
