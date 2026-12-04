#!/usr/bin/env python3
"""Apply explicit footprint moves through native KiCad, preserving other items.

Run with KiCad's Python. No autorouting. A fresh backup directory is mandatory.
Only affected footprint blocks are replaced in the original text. Explicit
--corner-radius also replaces the outer rectangle and updates its group.
Tracks and locked/unmoved footprints remain byte-for-byte unchanged.
"""
import argparse
import json
import math
import re
from pathlib import Path

import pcbnew as pcb


def blocks(text, kinds):
    """Extract selected top-level blocks, respecting escaped/quoted strings."""
    result = []
    for match in re.finditer(r"(?m)^\t?\((?:" + "|".join(kinds) + r")[\s)]", text):
        start = match.start() + (text[match.start()] == '\t')
        depth, quoted, escaped = 0, False, False
        for i in range(start, len(text)):
            c = text[i]
            if quoted:
                if escaped:
                    escaped = False
                elif c == "\\":
                    escaped = True
                elif c == '"':
                    quoted = False
            elif c == '"':
                quoted = True
            elif c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    block = text[start:i+1]
                    result.append((start, i+1, block))
                    break
        else:
            raise ValueError("Unclosed board item")
    return result


def footprints(text):
    result = {}
    for start, end, block in blocks(text, ["footprint"]):
        ref = re.search(r'\(property "Reference" "([^"]+)"', block).group(1)
        if ref in result:
            raise ValueError("Duplicate reference: " + ref)
        result[ref] = (start, end, block)
    return result


def rounded_outline(board, radius):
    """Replace the rectangular perimeter with tangent lines/arcs; retain bounds.

    Explicitly requested outline edits may change the locked perimeter, retaining
    its locked state and parent group. Other locked board items are untouched.
    """
    rects = [g for g in board.GetDrawings() if isinstance(g, pcb.PCB_SHAPE)
             and g.GetLayer() == pcb.Edge_Cuts and g.GetShape() == pcb.SHAPE_T_RECT]
    if len(rects) != 1:
        raise ValueError("Expected exactly one rectangular outer perimeter")
    rect = rects[0]
    x0, x1 = sorted(pcb.ToMM(v.x) for v in (rect.GetStart(), rect.GetEnd()))
    y0, y1 = sorted(pcb.ToMM(v.y) for v in (rect.GetStart(), rect.GetEnd()))
    r = radius
    if not 0 < r < min(x1-x0, y1-y0)/2:
        raise ValueError("Invalid corner radius")
    d = r / math.sqrt(2)
    paths = [
        [(x0+r,y0), (x1-r,y0)],
        [(x1-r,y0), (x1-r+d,y0+r-d), (x1,y0+r)],
        [(x1,y0+r), (x1,y1-r)],
        [(x1,y1-r), (x1-r+d,y1-r+d), (x1-r,y1)],
        [(x1-r,y1), (x0+r,y1)],
        [(x0+r,y1), (x0+r-d,y1-r+d), (x0,y1-r)],
        [(x0,y1-r), (x0,y0+r)],
        [(x0,y0+r), (x0+r-d,y0+r-d), (x0+r,y0)],
    ]
    parent = next((g for g in board.Groups()
                   if any(i.m_Uuid.AsString() == rect.m_Uuid.AsString() for i in g.GetItems())), None)
    ids = []
    for i, path in enumerate(paths):
        shape = rect if i == 0 else pcb.PCB_SHAPE(board)
        shape.SetLayer(pcb.Edge_Cuts)
        shape.SetWidth(rect.GetWidth())
        shape.SetLocked(rect.IsLocked())
        points = [pcb.VECTOR2I(pcb.FromMM(x), pcb.FromMM(y)) for x, y in path]
        shape.SetShape(pcb.SHAPE_T_SEGMENT if len(points) == 2 else pcb.SHAPE_T_ARC)
        if len(points) == 2:
            shape.SetStart(points[0])
            shape.SetEnd(points[1])
        else:
            shape.SetArcGeometry(*points)
        if i:
            board.Add(shape)
            if parent:
                parent.AddItem(shape)
        ids.append(shape.m_Uuid.AsString())
    return ids, parent.m_Uuid.AsString() if parent else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", type=Path)
    parser.add_argument("moves", type=Path)
    parser.add_argument("backup_directory", type=Path)
    parser.add_argument("--repair-tag-connect-keepout", action="store_true")
    parser.add_argument("--labels", type=Path, help="Reference text ref: [x, y, angle, optional layer]")
    parser.add_argument("--corner-radius", type=float, help="Round the outer rectangle, in mm")
    args = parser.parse_args()
    text = args.board.read_text()
    original = footprints(text)
    moves = json.loads(args.moves.read_text())
    labels = json.loads(args.labels.read_text()) if args.labels else {}
    changed = moves.keys() | labels.keys()
    args.backup_directory.mkdir(parents=True, exist_ok=False)
    (args.backup_directory / args.board.name).write_text(text)
    board = pcb.LoadBoard(str(args.board))
    edge_ids, edge_group = rounded_outline(board, args.corner_radius) if args.corner_radius else ([], None)
    for ref, (x, y, angle) in moves.items():
        f = board.FindFootprintByReference(ref)
        if f is None or f.IsLocked():
            raise ValueError("Missing or locked footprint: " + ref)
        f.SetOrientationDegrees(angle)
        f.SetPosition(pcb.VECTOR2I(pcb.FromMM(x), pcb.FromMM(y)))
    for ref, label in labels.items():
        x, y, angle = label[:3]
        f = board.FindFootprintByReference(ref)
        if f is None or f.IsLocked():
            raise ValueError("Missing or locked footprint: " + ref)
        text_item = f.Reference()
        text_item.SetPosition(pcb.VECTOR2I(pcb.FromMM(x), pcb.FromMM(y)))
        text_item.SetTextAngleDegrees(angle)
        if len(label) == 4:
            layer = board.GetLayerID(label[3])
            if layer not in (pcb.F_SilkS, pcb.B_SilkS):
                raise ValueError("Expected a silkscreen label layer")
            text_item.SetLayer(layer)
            text_item.SetMirrored(layer == pcb.B_SilkS)
    if args.repair_tag_connect_keepout:
        if "J2" not in moves or moves["J2"][2] != 0:
            raise ValueError("J2 must be explicitly moved at zero degrees")
        f = board.FindFootprintByReference("J2")
        zones = list(f.Zones())
        if len(zones) != 1:
            raise ValueError("Expected one existing J2 keepout")
        zone = zones[0]
        # Rev B drawing, sheet 1: contact-centre rectangle between rows.
        x, y, _ = moves["J2"]
        outline = zone.Outline()
        outline.RemoveAllContours()
        outline.NewOutline()
        for px, py in [(x-1.27,y-.635),(x+1.27,y-.635),(x+1.27,y+.635),(x-1.27,y+.635)]:
            outline.Append(pcb.FromMM(px), pcb.FromMM(py))
        zone.SetDoNotAllowTracks(True)
    native = args.backup_directory / "native-export.kicad_pcb"
    if not pcb.SaveBoard(str(native), board, True):
        raise RuntimeError("KiCad save failed")
    updated = footprints(native.read_text())
    replacements = []
    for ref in changed:
        start, end, _ = original[ref]
        replacements.append((start, end, updated[ref][2]))
    if edge_ids:
        native_text = native.read_text()
        old_edges = blocks(text, ["gr_rect"])
        original_edge = next(item for item in old_edges if edge_ids[0] in item[2])
        new_edges = {re.search(r'\(uuid "([^"]+)"', item[2]).group(1): item[2]
                     for item in blocks(native_text, ["gr_line", "gr_arc"])}
        replacements.append((original_edge[0], original_edge[1], "\n\t".join(new_edges[i] for i in edge_ids)))
        if edge_group:
            old_group = next(item for item in blocks(text, ["group"]) if edge_group in item[2])
            new_group = next(item for item in blocks(native_text, ["group"]) if edge_group in item[2])
            replacements.append((old_group[0], old_group[1], new_group[2]))
    for start, end, block in sorted(replacements, reverse=True):
        text = text[:start] + block + text[end:]
    # Catch a concurrent save from PCB Editor before replacing its working file.
    if args.board.read_text() != (args.backup_directory / args.board.name).read_text():
        raise RuntimeError("Board changed during placement operation; reload and retry")
    args.board.write_text(text)
    print("Moved", len(moves), "footprints; positioned", len(labels), "labels on", args.board)
    print("Backup:", args.backup_directory / args.board.name)


if __name__ == "__main__":
    main()
