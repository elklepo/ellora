#!/usr/bin/env python3
"""Apply explicit copper geometry to a candidate using KiCad's native API.

Input JSON contains tracks (net, layer, width, points) and vias (net, position,
size, drill). Only newly created copper blocks are merged into the source text.
"""
import argparse
import json
import re
from pathlib import Path
import pcbnew as pcb
from apply_placement import blocks


def apply(board_path, plan_path):
    text = board_path.read_text()
    board = pcb.LoadBoard(str(board_path))
    plan = json.loads(plan_path.read_text())
    ids = {}
    def point(xy):
        return pcb.VECTOR2I(*(pcb.FromMM(v) for v in xy))
    for path in plan.get('tracks', []):
        for a, b in zip(path['points'], path['points'][1:]):
            item = pcb.PCB_TRACK(board)
            item.SetStart(point(a))
            item.SetEnd(point(b))
            item.SetWidth(pcb.FromMM(path['width']))
            item.SetLayer(board.GetLayerID(path['layer']))
            item.SetNetCode(board.FindNet(path['net']).GetNetCode())
            board.Add(item)
            ids[item.m_Uuid.AsString()] = path['net']
    for via in plan.get('vias', []):
        item = pcb.PCB_VIA(board)
        item.SetPosition(point(via['position']))
        item.SetWidth(pcb.FromMM(via['size']))
        item.SetDrill(pcb.FromMM(via['drill']))
        item.SetViaType(pcb.VIATYPE_THROUGH)
        item.SetLayerPair(pcb.F_Cu, pcb.B_Cu)
        item.SetNetCode(board.FindNet(via['net']).GetNetCode())
        board.Add(item)
        ids[item.m_Uuid.AsString()] = via['net']
    native = board_path.with_suffix('.native.kicad_pcb')
    pcb.SaveBoard(str(native), board, True)
    additions = []
    for _, _, block in blocks(native.read_text(), ['segment', 'via']):
        uid = next((uid for uid in ids if uid in block), None)
        if uid is not None:
            # SaveBoard can propagate an intersected track's net onto a free
            # via. Keep the requested net so DRC exposes that collision.
            block = re.sub(r'\(net "[^"\n]*"\)',
                           lambda _: '(net ' + json.dumps(ids[uid]) + ')', block)
            additions.append(block)
    assert len(additions) == len(ids)
    assert board_path.read_text() == text
    end = text.rfind(')')
    board_path.write_text(text[:end] + '\t' + '\n\t'.join(additions) + '\n' + text[end:])
    native.unlink()
    print('Added', len(additions), 'copper items')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('board', type=Path)
    parser.add_argument('plan', type=Path)
    args = parser.parse_args()
    apply(args.board, args.plan)
