#!/usr/bin/env python3
"""Add removable routing-only pads at explicit copper endpoints.

These are temporary router terminals, never physical components. Remove all
RT_ANCHOR footprints before native DRC or promoting the candidate.
"""
import argparse
import json
from pathlib import Path
import pcbnew as pcb
from apply_placement import blocks

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('board', type=Path)
p.add_argument('plan', type=Path)
args = p.parse_args()
text = args.board.read_text()
b = pcb.LoadBoard(str(args.board))
ids = []
for n, anchor in enumerate(json.loads(args.plan.read_text())):
    f = pcb.FOOTPRINT(b)
    f.SetReference('RT_ANCHOR' + str(n))
    f.SetValue('REMOVE BEFORE VERIFICATION')
    f.SetPosition(pcb.VECTOR2I(*(pcb.FromMM(v) for v in anchor['position'])))
    pad = pcb.PAD(f)
    pad.SetNumber('1')
    pad.SetAttribute(pcb.PAD_ATTRIB_SMD)
    pad.SetShape(pcb.PAD_SHAPE_CIRCLE)
    pad.SetSize(pcb.VECTOR2I(pcb.FromMM(.2), pcb.FromMM(.2)))
    pad.SetPosition(f.GetPosition())
    layers = pcb.LSET()
    layers.AddLayer(b.GetLayerID(anchor['layer']))
    pad.SetLayerSet(layers)
    pad.SetNetCode(b.FindNet(anchor['net']).GetNetCode())
    f.Add(pad)
    b.Add(f)
    ids.append(f.m_Uuid.AsString())
native = args.board.with_suffix('.native.kicad_pcb')
pcb.SaveBoard(str(native), b, True)
additions = [s for _, _, s in blocks(native.read_text(), ['footprint']) if any(uid in s for uid in ids)]
end = text.rfind(')')
args.board.write_text(text[:end] + '\t' + '\n\t'.join(additions) + '\n' + text[end:])
native.unlink()
