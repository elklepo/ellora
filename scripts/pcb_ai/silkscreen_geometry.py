#!/usr/bin/env python3
"""Native silk normalization, geometry export and application of a placement plan.

Run with KiCad Python. Only silk artwork/text is changed; DRC is mandatory.
"""
import argparse
import json
import re
from pathlib import Path
import pcbnew as pcb
from placement_geometry import export as placement_export


def xy(v):
    return [pcb.ToMM(v.x), pcb.ToMM(v.y)]


def polygons(poly):
    def ring(chain):
        return [xy(chain.CPoint(i)) for i in range(chain.PointCount())]
    return [dict(exterior=ring(poly.COutline(n)),
                 holes=[ring(poly.CHole(n, h)) for h in range(poly.HoleCount(n))])
            for n in range(poly.OutlineCount())]


def shape(obj, layer, clearance=0):
    poly = pcb.SHAPE_POLY_SET()
    if isinstance(obj, pcb.PCB_TEXT):
        obj.TransformTextToPolySet(poly, clearance, pcb.FromMM(.002), pcb.ERROR_OUTSIDE)
    else:
        obj.TransformShapeToPolygon(poly, layer, clearance, pcb.FromMM(.002), pcb.ERROR_OUTSIDE)
    return polygons(poly)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('board', type=Path)
    p.add_argument('geometry', type=Path)
    p.add_argument('--normalize', action='store_true')
    p.add_argument('--plan', type=Path)
    p.add_argument('--drop-clipped-originals', type=Path, help='Remove saved originals of lines replaced by this plan')
    args = p.parse_args()
    if args.drop_clipped_originals:
        changes = json.loads(args.drop_clipped_originals.read_text())
        ids = {uid for uid, change in changes.items() if 'lines' in change}
        text = args.board.read_text()
        for m in reversed(list(re.finditer(r'^\t\t\(fp_(?:line|arc|rect|poly|circle)\n.*?^\t\t\)', text, re.M | re.S))):
            if any(uid in m.group() for uid in ids):
                text = text[:m.start()] + text[m.end():]
        args.board.write_text(text)
    b = pcb.LoadBoard(str(args.board))
    silk = [pcb.F_SilkS, pcb.B_SilkS]
    if args.normalize:
        for f in list(b.GetFootprints()):
            for obj in list(f.GraphicalItems()) + [f.Reference(), f.Value()]:
                if obj.GetLayer() not in silk:
                    continue
                if isinstance(obj, pcb.PCB_TEXT):
                    if obj.GetText() in ['*', 'Antenna Area']:
                        obj.SetLayer(pcb.B_Fab if obj.GetLayer() == pcb.B_SilkS else pcb.F_Fab)
                    elif obj.IsVisible():
                        obj.SetTextSize(pcb.VECTOR2I(max(obj.GetTextWidth(), pcb.FromMM(1)),
                                                   max(obj.GetTextHeight(), pcb.FromMM(1))))
                        obj.SetTextThickness(max(obj.GetTextThickness(), pcb.FromMM(.15)))
                elif isinstance(obj, pcb.PCB_SHAPE):
                    obj.SetWidth(max(obj.GetWidth(), pcb.FromMM(.15)))
    if args.plan:
        plan = json.loads(args.plan.read_text())
        for f in list(b.GetFootprints()):
            for obj in list(f.GraphicalItems()) + [f.Reference(), f.Value()]:
                change = plan.get(obj.m_Uuid.AsString())
                if not change:
                    continue
                if 'position' in change:
                    obj.SetPosition(pcb.VECTOR2I(*(pcb.FromMM(v) for v in change['position'])))
                    obj.SetTextAngle(pcb.EDA_ANGLE(change['angle'], pcb.DEGREES_T))
                elif 'lines' in change:
                    for start, end in change['lines']:
                        new = pcb.PCB_SHAPE(f)
                        new.SetShape(pcb.SHAPE_T_SEGMENT)
                        new.SetLayer(obj.GetLayer())
                        new.SetWidth(obj.GetWidth())
                        new.SetStart(pcb.VECTOR2I(*(pcb.FromMM(v) for v in start)))
                        new.SetEnd(pcb.VECTOR2I(*(pcb.FromMM(v) for v in end)))
                        f.Add(new)
                    # Keep the complete component outline on the assembly
                    # layer; the shortened copies are the printable legend.
                    obj.SetLayer(pcb.B_Fab if obj.GetLayer() == pcb.B_SilkS else pcb.F_Fab)
                elif change.get('fab'):
                    obj.SetLayer(pcb.B_Fab if obj.GetLayer() == pcb.B_SilkS else pcb.F_Fab)
        pcb.SaveBoard(str(args.board), b, True)
    elif args.normalize:
        pcb.SaveBoard(str(args.board), b, True)
    data = dict(outline=placement_export(b)['outline'], masks=[], graphics=[], texts=[])
    for f in b.GetFootprints():
        for pad in f.Pads():
            for layer, mask in [(pcb.F_SilkS, pcb.F_Mask), (pcb.B_SilkS, pcb.B_Mask)]:
                if pad.IsOnLayer(mask):
                    data['masks'].append(dict(layer=b.GetLayerName(layer), ref=f.GetReference(),
                                             polygons=shape(pad, mask, pad.GetSolderMaskExpansion(mask))))
        for obj in list(f.GraphicalItems()) + [f.Reference(), f.Value()]:
            layer = obj.GetLayer()
            if layer not in silk:
                continue
            entry = dict(uuid=obj.m_Uuid.AsString(), ref=f.GetReference(),
                         layer=b.GetLayerName(layer), polygons=shape(obj, layer),
                         origin=xy(f.GetPosition()))
            if isinstance(obj, pcb.PCB_TEXT) and obj.IsVisible():
                box = obj.GetBoundingBox()
                entry.update(text=obj.GetShownText(False), position=xy(obj.GetPosition()),
                             angle=obj.GetTextAngleDegrees(),
                             bbox=[pcb.ToMM(v) for v in (box.GetX(), box.GetY(), box.GetRight(), box.GetBottom())],
                             reference=obj == f.Reference())
                data['texts'].append(entry)
            elif isinstance(obj, pcb.PCB_SHAPE):
                entry.update(kind=obj.GetShapeStr(), width=pcb.ToMM(obj.GetWidth()),
                             start=xy(obj.GetStart()), end=xy(obj.GetEnd()))
                if obj.GetShape() == pcb.SHAPE_T_ARC:
                    entry['mid'] = xy(obj.GetArcMid())
                data['graphics'].append(entry)
    args.geometry.write_text(json.dumps(data, indent=2) + '\n')


if __name__ == '__main__':
    main()
