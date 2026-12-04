#!/usr/bin/env python3
"""Clearance-aware 0/45/90-degree route cleanup on a candidate PCB.

Keeps terminals, track widths, vias, components and non-track objects fixed.
Uses native copper/outline exports; native DRC is mandatory after each pass.
"""
import argparse
import json
import math
import re
import uuid
from collections import defaultdict
from pathlib import Path
from shapely import set_precision
from shapely.geometry import LineString, Polygon, Point
from shapely.ops import unary_union, linemerge


def clean(points):
    out=[]
    for p in points:
        p=tuple(round(v,6) for v in p)
        if out and p==out[-1]:continue
        while len(out)>1:
            a,b=out[-2:];u=(b[0]-a[0],b[1]-a[1]);v=(p[0]-b[0],p[1]-b[1])
            if abs(u[0]*v[1]-u[1]*v[0])<1e-8 and u[0]*v[0]+u[1]*v[1]>0:out.pop()
            else:break
        out.append(p)
    return out


def octilinear(points):
    return all(min(abs(b[0]-a[0]),abs(b[1]-a[1]),abs(abs(b[0]-a[0])-abs(b[1]-a[1])))<.000003
               for a,b in zip(points,points[1:]))


def turns(points):
    score=0
    for a,b,c in zip(points,points[1:],points[2:]):
        u=(b[0]-a[0],b[1]-a[1]);v=(c[0]-b[0],c[1]-b[1])
        den=math.hypot(*u)*math.hypot(*v)
        if not den:continue
        angle=math.degrees(math.acos(max(-1,min(1,(u[0]*v[0]+u[1]*v[1])/den))))
        score+=.10 if angle<46 else .6 if angle<91 else 4
    return score


def options(a,b):
    dx,dy=b[0]-a[0],b[1]-a[1];sx=1 if dx>=0 else -1;sy=1 if dy>=0 else -1
    dx,dy=abs(dx),abs(dy)
    if min(dx,dy,abs(dx-dy))<.000002:
        yield clean([a,b]);return
    seen=set()
    for fraction in [0,1,.5,.25,.75]:
        if dx>=dy:
            t=(dx-dy)*fraction
            pts=[a,(a[0]+sx*t,a[1]),(a[0]+sx*(t+dy),b[1]),b]
        else:
            t=(dy-dx)*fraction
            pts=[a,(a[0],a[1]+sy*t),(b[0],a[1]+sy*(t+dx)),b]
        pts=clean(pts);key=tuple(pts)
        if key not in seen:seen.add(key);yield pts


def polygons(item,layer):
    return unary_union([Polygon(p['exterior'],p['holes']).buffer(0) for p in item['layers'].get(layer,[])])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('board',type=Path);p.add_argument('geometry',type=Path);p.add_argument('placement',type=Path)
    p.add_argument('backup',type=Path);p.add_argument('--nets',nargs='+');p.add_argument('--report',type=Path,required=True)
    p.add_argument('--optimize-bends',action='store_true',help='Join overlapping track ends and minimize bends along whole runs')
    args=p.parse_args();text=args.board.read_text()
    if args.backup.exists():raise ValueError('Backup exists')
    args.backup.write_text(text)
    items=json.loads(args.geometry.read_text());placement=json.loads(args.placement.read_text())
    outline=unary_union([Polygon(s['exterior'],s['holes']) for s in placement['outline']]).buffer(-.2001)
    groups=defaultdict(list)
    matches=list(re.finditer(r'^\t?\(segment\n.*?^\t?\)',text,re.M|re.S))
    if not matches:raise ValueError('No tracks found')
    ids=set()
    for m in matches:
        def field(k):return re.search(r'\('+k+r' ([^\n]+)\)',m.group()).group(1)
        net,layer,width=json.loads(field('net')),json.loads(field('layer')),float(field('width'))
        start,end=[tuple(map(float,field(k).split())) for k in ['start','end']]
        ids.add(json.loads(field('uuid')))
        if start!=end:groups[net,layer,width].append((m,LineString([start,end])))
    # Static pads, vias and arcs; all straight tracks are maintained dynamically.
    fixed=defaultdict(list);anchors=defaultdict(list);keepouts={}
    for layer in ['F.Cu','B.Cu','In1.Cu','In2.Cu']:
        keepouts[layer]=unary_union([polygons(i,layer) for i in items if i.get('keepout') and i['tracks']])
        for i in items:
            if i.get('zone') or i.get('keepout') or layer not in i['layers']:continue
            poly=polygons(i,layer)
            if i['uuid'] not in ids:fixed[i['net'],layer].append(poly)
            if 'ref' in i or i.get('via'):anchors[i['net'],layer].append(poly)
    dynamic={key:[line for _,line in es] for key,es in groups.items()}
    net_shapes={}
    def refresh(net):
        for layer in keepouts:
            net_shapes[net,layer]=unary_union(fixed[net,layer]+[
                line.buffer(w/2,quad_segs=24) for (n,l,w),lines in dynamic.items() if n==net and l==layer for line in lines])
    for net in {k[0] for k in groups} | {k[0] for k in fixed}:refresh(net)
    replacements={};stats=[]
    for net in sorted({k[0] for k in groups}):
        if args.nets and net not in args.nets:continue
        for (n,layer,width),entries in groups.items():
            if n!=net:continue
            foreign=unary_union([s for (nn,ll),s in net_shapes.items() if ll==layer and nn!=net])
            # Geometry export approximates native curves outwards by <=1 um.
            forbidden=foreign.buffer(.2001)
            holes=unary_union([Point(i['position']).buffer(max(i['drill'])/2+
                               (.3 if layer.startswith('In') else .28 if 'ref' in i else .2))
                              for i in items if 'drill' in i and max(i['drill'])>0 and i['net']!=net])
            forbidden=unary_union([forbidden,holes])
            union=set_precision(unary_union([set_precision(line,.000001) for _,line in entries]),.000001)
            if union.geom_type!='LineString':union=linemerge(union)
            paths=[union] if union.geom_type=='LineString' else list(union.geoms)
            if args.optimize_bends:
                # Earlier copper simplification left touching end caps with
                # different centreline endpoints. Treat these as one run so
                # they do not artificially pin the optimizer's bend locations.
                joined=True
                while joined:
                    joined=False
                    for i in range(len(paths)):
                        for j in range(i+1,len(paths)):
                            best=None
                            for reverse_a in [False,True]:
                                aa=list(paths[i].coords)[::(-1 if reverse_a else 1)]
                                for reverse_b in [False,True]:
                                    bb=list(paths[j].coords)[::(-1 if reverse_b else 1)]
                                    distance=math.dist(aa[-1],bb[0])
                                    if .000002<distance<width*.95 and (best is None or distance<best[0]):
                                        best=(distance,aa,bb)
                            if best:
                                _,aa,bb=best
                                bridge=min(options(aa[-1],bb[0]),key=lambda q:LineString(q).length)
                                paths[i]=LineString(aa+bridge[1:-1]+bb);paths.pop(j)
                                joined=True;break
                        if joined:break
            outputs=[]
            for path_index,path in enumerate(paths):
                points=clean(path.coords)
                if len(points)<2:continue
                old=path.buffer(width/2,quad_segs=24)
                required=[a for a in anchors[net,layer] if a.intersects(old)]
                contact_cores=[a.buffer(-.049) for a in required if old.buffer(-.049).intersects(a.buffer(-.049))]
                other_same=unary_union([pp.buffer(width/2,quad_segs=24) for j,pp in enumerate(paths) if j!=path_index]+[
                    ll.buffer(ww/2,quad_segs=24) for (nn,ly,ww),lines in dynamic.items()
                    if nn==net and ly==layer and ww!=width for ll in lines])
                junctions=old.intersection(other_same).buffer(-.000005)
                # Shared endpoints stay fixed, so their contact is guaranteed
                # even when the incoming angle changes. Preserve only extra
                # mid-track overlap contacts, not the old endpoint cap shape.
                junctions=junctions.difference(unary_union([Point(points[0]).buffer(width*2+.00001),
                                                          Point(points[-1]).buffer(width*2+.00001)]))
                core=junctions.buffer(-.049)
                junction_points=[g.representative_point() for g in (list(core.geoms) if hasattr(core,'geoms') else [core]) if not g.is_empty]
                def valid(pts,original=None):
                    if len(pts)<2:return False
                    new=LineString(pts).buffer(width/2,quad_segs=24)
                    added=new.difference(old.buffer(.000002))
                    if added.intersects(forbidden) or new.intersects(keepouts[layer]) or not outline.covers(new):return False
                    if original is None:
                        if any(not new.intersects(a) for a in required):return False
                        if any(not new.buffer(-.049).intersects(a) for a in contact_cores):return False
                        if any(not new.buffer(-.049).covers(p) for p in junction_points):return False
                    else:
                        local=original.buffer(width/2,quad_segs=24)
                        if any(local.intersects(a) and not new.intersects(a) for a in required):return False
                        if any(local.buffer(-.049).intersects(a) and not new.buffer(-.049).intersects(a) for a in contact_cores):return False
                        if any(local.covers(p) and not new.buffer(-.049).covers(p) for p in junction_points):return False
                    return True
                def cost(pts):
                    return LineString(pts).length+turns(pts)+(len(pts)-2)*(.65 if args.optimize_bends else 0)
                # Direct octilinear candidates remove detours before local repairs.
                direct=[v for v in options(points[0],points[-1]) if valid(v)]
                if direct:
                    chosen=min(direct,key=cost)
                else:
                    # DAG shortcuts through the old path's vertices. Each edge
                    # itself is strictly octilinear; all contacts are retained.
                    count=len(points);best={0:(0,[points[0]])}
                    for end in range(1,count):
                        for start in range(end-1,-1,-1):
                            if start not in best:continue
                            original=LineString(points[start:end+1])
                            candidates=list(options(points[start],points[end]))
                            for pts in candidates:
                                if not valid(pts,original):continue
                                joined=clean(best[start][1]+pts[1:])
                                score=cost(joined)
                                if score<best.get(end,(float('inf'),))[0]:best[end]=(score,joined)
                    chosen=best[count-1][1] if count-1 in best else points
                    if not valid(chosen):chosen=points
                if args.optimize_bends:
                    # Slide a corner onto the intersection of its neighbouring
                    # 0/45/90-degree tangents. This removes tiny stair steps
                    # without pinning the replacement to the old vertices.
                    changed=True
                    while changed:
                        changed=False
                        for start in range(len(chosen)-3):
                            for end in range(len(chosen)-1,start+2,-1):
                                a,b=chosen[start:start+2];c,d=chosen[end-1:end+1]
                                ux,uy=b[0]-a[0],b[1]-a[1];vx,vy=d[0]-c[0],d[1]-c[1]
                                det=ux*vy-uy*vx
                                if abs(det)<1e-10:continue
                                t=((c[0]-a[0])*vy-(c[1]-a[1])*vx)/det
                                q=(a[0]+t*ux,a[1]+t*uy)
                                trial=clean(chosen[:start+1]+[q]+chosen[end:])
                                if (not octilinear(trial) or cost(trial)>=cost(chosen)-.0001
                                        or LineString(trial).length>LineString(chosen).length+.001):continue
                                if valid(trial):chosen=trial;changed=True;break
                            if changed:break
                if not octilinear(chosen):
                    # Subdivide only a blocked oblique segment; the following
                    # shortcut pass removes intermediate points where possible.
                    expanded=[chosen[0]]
                    for a,b in zip(chosen,chosen[1:]):
                        if octilinear([a,b]):expanded.append(b);continue
                        line=LineString([a,b]);replacement=None
                        for steps in [2,4,8,16,32]:
                            trial=[a]
                            for k in range(steps):
                                s=tuple(line.interpolate(k/steps,normalized=True).coords[0]);e=tuple(line.interpolate((k+1)/steps,normalized=True).coords[0])
                                choices=[pts for pts in options(s,e) if valid(pts,LineString([s,e]))]
                                if not choices:break
                                trial.extend(min(choices,key=lambda pts:turns(clean(trial[-2:]+pts[1:]))) [1:])
                            else:
                                if valid(trial,line):replacement=trial;break
                        expanded.extend((replacement or [a,b])[1:])
                    if valid(expanded):chosen=clean(expanded)
                outputs.append(LineString(chosen))
                stats.append(dict(net=net,layer=layer,width=width,before_length=path.length,after_length=outputs[-1].length,
                                  before_segments=len(points)-1,after_segments=len(chosen)-1,octilinear=octilinear(chosen),
                                  start=chosen[0],end=chosen[-1]))
            dynamic[net,layer,width]=outputs
            refresh(net)
            blocks=[]
            for line in outputs:
                for a,b in zip(line.coords,list(line.coords)[1:]):
                    blocks.append('\t(segment\n'+f'\t\t(start {a[0]:.6f} {a[1]:.6f})\n\t\t(end {b[0]:.6f} {b[1]:.6f})\n'
                                  +f'\t\t(width {width})\n\t\t(layer "{layer}")\n\t\t(net {json.dumps(net)})\n'
                                  +f'\t\t(uuid "{uuid.uuid4()}")\n\t)')
            for m,_ in entries:replacements[m.start()]=(m.end(),'')
            m=entries[0][0];replacements[m.start()]=(m.end(),'\n'.join(blocks))
        print(net,'processed',flush=True)
    for start,(end,replacement) in sorted(replacements.items(),reverse=True):text=text[:start]+replacement+text[end:]
    args.board.write_text(text);args.report.write_text(json.dumps(stats,indent=2)+'\n')
    print('Chains',len(stats),'non-octilinear',sum(not s['octilinear'] for s in stats),
          'length',sum(s['before_length'] for s in stats),'->',sum(s['after_length'] for s in stats))


if __name__=='__main__':main()
