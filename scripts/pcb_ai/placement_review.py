#!/usr/bin/env python3
"""Check/render native placement geometry exported by placement_geometry.py.

Use the KRT venv (Shapely and Pillow). Conservative pad bounding boxes are
intentional. Mechanical clearances supplement, not replace, native KiCad DRC.
"""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from shapely.geometry import Polygon, box, Point
from shapely.ops import unary_union


def courtyard(f):
    return unary_union([Polygon(p) for p in f["courtyard"]])


def board_outline(data):
    if "outline" in data:
        return unary_union([Polygon(p["exterior"], p["holes"]) for p in data["outline"]])
    edges = data["edges"]
    rect = next(e for e in edges if e["shape"] == "Rect")
    outline = box(*rect["start"], *rect["end"])
    for edge in edges:
        for poly in edge["polygon"]:
            outline = outline.difference(Polygon(poly))
    return outline


def check(data):
    outline = board_outline(data)
    fs = data["footprints"]
    findings = []
    if outline.is_empty:
        findings.append(["missing_outline", "edge-clearance checks unavailable"])
    for f in fs:
        if not f.get("valid_courtyard", True):
            findings.append(["invalid_courtyard_fallback_bounds", f["ref"]])
        if not outline.is_empty:
            if not outline.buffer(0.001).covers(courtyard(f)):
                findings.append(["courtyard_outside", f["ref"]])
        for pad in f["pads"]:
            if not outline.is_empty and not outline.buffer(0.001).covers(box(*pad["bbox"])):
                findings.append(["pad_outside", f["ref"], pad["number"]])
    for i, a in enumerate(fs):
        for b in fs[i + 1:]:
            if a["back"] == b["back"] and courtyard(a).intersection(courtyard(b)).area > 0.001:
                findings.append(["courtyard_overlap", a["ref"], b["ref"]])
            # Drilled features have physical presence on BOTH faces.
            for drilled, other in ((a, b), (b, a)):
                for pad in drilled["pads"]:
                    # Conservative access check; review actual boss/pin height.
                    if pad.get("npth"):
                        hole = Point(pad["position"]).buffer(max(pad["drill"]) / 2 + 0.25)
                        if hole.intersection(courtyard(other)).area > 0.001:
                            findings.append(["hole_vs_courtyard", drilled["ref"], other["ref"]])
                            break
    # Connector cable/clip and latch service envelopes require explicit review
    # against manufacturer geometry; reference prefixes do not imply screws.
    return findings


def render(data, output):
    outline = board_outline(data)
    bounds = unary_union([outline] + [courtyard(f) for f in data["footprints"]]
                         + [box(*p["bbox"]) for f in data["footprints"] for p in f["pads"]])
    if bounds.is_empty:
        raise ValueError("No geometry to render")
    x0, y0, x1, y1 = bounds.bounds
    scale = min(900 / max(x1-x0, 1), 1300 / max(y1-y0, 1))
    panel_width = int((x1-x0)*scale) + 80
    image = Image.new("RGB", (panel_width*2, int((y1-y0)*scale)+100), "#111a24")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=13)
    for side in (False, True):
        offset = 40 if not side else panel_width + 40

        def pt(xy):
            return (offset + (xy[0] - x0) * scale, 55 + (xy[1] - y0) * scale)

        draw.text((offset, 10), "FRONT" if not side else "BACK (viewed through board)", font=font, fill="white")
        outline = board_outline(data)
        parts = [outline] if outline.geom_type == "Polygon" else outline.geoms
        for poly in parts:
            draw.polygon([pt(p) for p in poly.exterior.coords], fill="#183929", outline="white", width=2)
            for hole in poly.interiors:
                draw.polygon([pt(p) for p in hole.coords], fill="#111a24", outline="white", width=2)
        # Ghost opposite-side courtyards to show through-board mechanical conflicts.
        ordered = sorted(data["footprints"], key=lambda f: f["back"] == side)
        for f in ordered:
            active = f["back"] == side
            color = "#6ee7ff" if f["locked"] else "#ddb860"
            for poly in f["courtyard"]:
                draw.polygon([pt(p) for p in poly], outline=color if active else "#3b5446", width=2 if active else 1)
            for pad in f["pads"]:
                if active:
                    bb = pad["bbox"]
                    draw.rectangle([pt(bb[:2]), pt(bb[2:])], fill="#9d7455")
                if max(pad["drill"]) > 0:
                    x, y = pad["position"]
                    r = max(pad["drill"]) / 2
                    draw.ellipse([pt((x-r,y-r)), pt((x+r,y+r))], fill="#111a24", outline="#cccccc")
            if active:
                draw.text(pt(f["position"]), f["ref"], fill="white", font=font, anchor="mm", stroke_width=1, stroke_fill="#111a24")
    image.save(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("geometry", type=Path)
    parser.add_argument("--png", type=Path)
    args = parser.parse_args()
    data = json.loads(args.geometry.read_text())
    print(json.dumps(check(data), indent=2))
    if args.png:
        render(data, args.png)
