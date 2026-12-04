#!/usr/bin/env python3
"""Merge collinear track fragments without changing their copper envelope.

Run with the routing venv. Only segment blocks are rewritten; pads, vias,
zones, rules and other board content are preserved. A backup is mandatory.
"""
import argparse
import re
import uuid
from collections import defaultdict
from pathlib import Path
from shapely.geometry import LineString
from shapely import set_precision
from shapely.ops import unary_union, linemerge


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('board', type=Path)
    parser.add_argument('backup', type=Path)
    parser.add_argument('--tolerance', type=float, default=0.0000001,
                        help='Maximum centerline simplification in mm; verify with native DRC')
    args = parser.parse_args()
    text = args.board.read_text()
    if args.backup.exists():
        raise ValueError('Backup already exists')
    args.backup.write_text(text)
    groups = defaultdict(list)
    matches = list(re.finditer(r'^\t\(segment\n.*?^\t\)', text, re.M | re.S))
    for match in matches:
        block = match.group()
        if '(locked yes)' in block:
            continue
        def field(name):
            return re.search(r'\(' + name + r' ([^\n]+)\)', block).group(1)
        a = tuple(map(float, field('start').split()))
        b = tuple(map(float, field('end').split()))
        if a != b:
            groups[field('net'), field('layer'), field('width')].append(LineString([a,b]))
    additions = []
    for (net, layer, width), lines in groups.items():
        merged = unary_union([set_precision(line, .000001) for line in lines])
        merged = set_precision(merged, .000001)
        if merged.geom_type != 'LineString':
            merged = linemerge(merged)
        paths = [merged] if merged.geom_type == 'LineString' else list(merged.geoms)
        for path in paths:
            points = list(path.simplify(args.tolerance).coords)
            for a,b in zip(points, points[1:]):
                additions.append('\t(segment\n'
                    f'\t\t(start {a[0]:.6f} {a[1]:.6f})\n'
                    f'\t\t(end {b[0]:.6f} {b[1]:.6f})\n'
                    f'\t\t(width {width})\n\t\t(layer {layer})\n'
                    f'\t\t(net {net})\n\t\t(uuid "{uuid.uuid4()}")\n\t)')
    for match in reversed(matches):
        if '(locked yes)' not in match.group():
            text = text[:match.start()] + text[match.end()+1:]
    end = text.rfind(')')
    args.board.write_text(text[:end] + '\n'.join(additions) + '\n' + text[end:])
    print(f'{len(matches)} segments -> {len(additions)} merged segments')


if __name__ == '__main__':
    main()
