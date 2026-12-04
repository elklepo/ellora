#!/usr/bin/env python3
"""Native copper-only candidate adjustments with endpoint-preserving via moves."""
import argparse
import json
from pathlib import Path
import pcbnew as pcb
from apply_placement import blocks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('board', type=Path)
    parser.add_argument('plan', type=Path)
    args = parser.parse_args()
    text = args.board.read_text()
    board = pcb.LoadBoard(str(args.board))
    plan = json.loads(args.plan.read_text())
    touched = set()
    def pt(xy): return pcb.VECTOR2I(*(pcb.FromMM(v) for v in xy))
    for move in plan.get('moves', []):
        old, new = pt(move['from']), pt(move['to'])
        for item in board.GetTracks():
            if item.GetNetname() != move['net']:
                continue
            if isinstance(item, pcb.PCB_VIA):
                if item.GetPosition() == old:
                    item.SetPosition(new)
                    touched.add(item.m_Uuid.AsString())
            else:
                if item.GetStart() == old:
                    item.SetStart(new)
                    touched.add(item.m_Uuid.AsString())
                if item.GetEnd() == old:
                    item.SetEnd(new)
                    touched.add(item.m_Uuid.AsString())
    for change in plan.get('widths', []):
        for item in board.GetTracks():
            if item.GetNetname() == change['net'] and item.m_Uuid.AsString() in change['uuids']:
                item.SetWidth(pcb.FromMM(change['width']))
                touched.add(item.m_Uuid.AsString())
    for change in plan.get('vias', []):
        for item in board.GetTracks():
            if isinstance(item, pcb.PCB_VIA) and item.m_Uuid.AsString() == change['uuid']:
                item.SetWidth(pcb.FromMM(change['size']))
                item.SetDrill(pcb.FromMM(change['drill']))
                touched.add(item.m_Uuid.AsString())
    native = args.board.with_suffix('.native.kicad_pcb')
    pcb.SaveBoard(str(native), board, True)
    replacements = {uid: b[2] for b in blocks(native.read_text(), ['segment','via'])
                    for uid in touched if uid in b[2]}
    for start,end,block in reversed(blocks(text,['segment','via'])):
        uid = next((uid for uid in touched if uid in block),None)
        if uid:
            text = text[:start] + replacements[uid] + text[end:]
    args.board.write_text(text)
    native.unlink()
    print('Adjusted',len(touched),'copper items')


if __name__ == '__main__':
    main()
