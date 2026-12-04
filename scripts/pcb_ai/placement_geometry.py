#!/usr/bin/env python3
"""Export native KiCad placement geometry; run with KiCad's bundled Python."""
import argparse
import json
from pathlib import Path

import pcbnew as pcb


def xy(v):
    return [pcb.ToMM(v.x), pcb.ToMM(v.y)]


def polygons(poly):
    return [[xy(poly.COutline(n).CPoint(i))
             for i in range(poly.COutline(n).PointCount())]
            for n in range(poly.OutlineCount())]


def bbox(item):
    b = item.GetBoundingBox()
    return [pcb.ToMM(v) for v in (b.GetX(), b.GetY(), b.GetRight(), b.GetBottom())]


def export(board, allow_missing_outline=False):
    result = {"footprints": [], "edges": []}
    outline = pcb.SHAPE_POLY_SET()
    valid_outline = bool(board.GetBoardPolygonOutlines(outline, False)) and outline.OutlineCount() > 0
    if not valid_outline and not allow_missing_outline:
        raise ValueError("Native KiCad could not construct the board outline")
    result["valid_outline"] = valid_outline
    result["outline"] = []
    for n, exterior in enumerate(polygons(outline) if valid_outline else []):
        holes = []
        for h in range(outline.HoleCount(n)):
            chain = outline.CHole(n, h)
            holes.append([xy(chain.CPoint(i)) for i in range(chain.PointCount())])
        result["outline"].append(dict(exterior=exterior, holes=holes))
    for f in board.GetFootprints():
        f.BuildCourtyardCaches()
        court = polygons(f.GetCourtyard(f.GetLayer()))
        valid_courtyard = bool(court)
        if not court:
            shapes = [g for g in f.GraphicalItems()
                      if g.GetLayer() in (pcb.F_CrtYd, pcb.B_CrtYd)]
            if shapes:
                boxes = [bbox(g) for g in shapes]
                x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
                x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
                court = [[[x0, y0], [x1, y0], [x1, y1], [x0, y1]]]
        entry = dict(ref=f.GetReference(), value=f.GetValue(), uuid=f.m_Uuid.AsString(),
                     position=xy(f.GetPosition()), rotation=f.GetOrientationDegrees(),
                     back=f.GetLayer() == pcb.B_Cu, locked=f.IsLocked(),
                     courtyard=court, valid_courtyard=valid_courtyard, pads=[], graphics=[],
                     zones=[polygons(z.Outline()) for z in f.Zones()])
        for pad in f.Pads():
            entry["pads"].append(dict(number=pad.GetNumber(), net=pad.GetNetname(),
                                      position=xy(pad.GetPosition()), size=xy(pad.GetSize()),
                                      drill=xy(pad.GetDrillSize()), bbox=bbox(pad),
                                      rotation=pad.GetOrientationDegrees(),
                                      npth=pad.GetAttribute() == pcb.PAD_ATTRIB_NPTH))
        for g in f.GraphicalItems():
            if isinstance(g, pcb.PCB_SHAPE) and g.GetLayer() in (pcb.F_Fab, pcb.B_Fab):
                entry["graphics"].append(dict(bbox=bbox(g), start=xy(g.GetStart()),
                                              end=xy(g.GetEnd()), shape=g.GetShapeStr()))
        result["footprints"].append(entry)
    for g in board.GetDrawings():
        if g.GetLayer() == pcb.Edge_Cuts and isinstance(g, pcb.PCB_SHAPE):
            result["edges"].append(dict(shape=g.GetShapeStr(), start=xy(g.GetStart()),
                                        end=xy(g.GetEnd()), polygon=polygons(g.GetPolyShape())
                                        if g.GetShape() == pcb.SHAPE_T_POLY else []))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--moves", type=Path, help="Preview ref: [x, y, angle] moves in memory only")
    parser.add_argument("--allow-missing-outline", action="store_true", help="Export initial placement; outline-dependent checks remain unavailable")
    args = parser.parse_args()
    board = pcb.LoadBoard(str(args.board))
    if args.moves:
        for ref, (x, y, angle) in json.loads(args.moves.read_text()).items():
            f = board.FindFootprintByReference(ref)
            if f is None or f.IsLocked():
                raise ValueError("Missing or locked footprint: " + ref)
            f.SetOrientationDegrees(angle)
            f.SetPosition(pcb.VECTOR2I(pcb.FromMM(x), pcb.FromMM(y)))
    args.output.write_text(json.dumps(export(board, args.allow_missing_outline), indent=2) + "\n")
