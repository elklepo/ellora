"""Restore and lock the RAK socket/latch on their existing assembly guide.

Run with KiCad Python on a complete candidate project. Only J3, H1, their
group and its existing drawing items are rewritten; other board text is kept
byte-for-byte. This does not import footprints or change net assignments.
"""
import hashlib
import json
from pathlib import Path
import sys

import pcbnew

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kicad_sexpr import parse, child


def blocks(text):
    """Return top-level expressions without changing their formatting."""
    depth = 0
    quoted = escaped = False
    start = None
    result = []
    for i, char in enumerate(text):
        if quoted:
            if escaped:
                escaped = False
            elif char == '\\':
                escaped = True
            elif char == '"':
                quoted = False
            continue
        if char == '"':
            quoted = True
        elif char == '(':
            depth += 1
            if depth == 2:
                start = i
        elif char == ')':
            if depth == 2:
                raw = text[start:i + 1]
                node = parse(raw)
                identity = child(node, 'uuid')
                result.append((start, i + 1, str(identity[1]) if identity else None, raw))
            depth -= 1
    assert depth == 0 and not quoted
    return result


path = Path(sys.argv[1]).resolve()
assert 'candidates' in path.parts, 'Edit a complete candidate project first.'
before = path.read_text()
(path.parent / 'original-board.kicad_pcb').write_text(before)
board = pcbnew.LoadBoard(str(path))
group = next(g for g in board.Groups() if g.GetName() == 'RAK5146_SOCKET_AND_LATCH')
selected = {group.m_Uuid.AsString()}
for item in group.GetItems():
    assert item.GetClass() in ('PCB_SHAPE', 'PCB_TEXT', 'FOOTPRINT')
    if item.GetClass() == 'FOOTPRINT':
        assert item.GetReference() in ('J3', 'H1')
    selected.add(item.m_Uuid.AsString())
    item.SetLocked(True)

# The existing guide defines a socket datum at (100,120). The latch footprint
# origin is 2.30mm above its locating-hole row: 50.30 + 2.30 = 52.60mm offset.
for ref, x, y in [('J3', 100, 120), ('H1', 100, 67.4)]:
    fp = board.FindFootprintByReference(ref)
    assert fp is not None and fp.GetLayer() == pcbnew.F_Cu
    assert fp.GetParentGroup() in (None, group)
    selected.add(fp.m_Uuid.AsString())
    fp.SetOrientationDegrees(0)
    fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)))
    fp.SetLocked(True)
    fp.Reference().SetVisible(True)
    fp.Value().SetVisible(False)
    fp.Reference().SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y + 7 if ref == 'J3' else y - 4)))
    if fp.GetParentGroup() != group:
        group.AddItem(fp)
group.SetLocked(True)
assert board.GroupsSanityCheck() == ''

native = path.parent / 'native-placement.kicad_pcb'
pcbnew.SaveBoard(str(native), board)
replacement = {identity: raw for _, _, identity, raw in blocks(native.read_text()) if identity in selected}
assert set(replacement) == selected
after = before
original_blocks = blocks(before)
for start, end, identity, _ in reversed(original_blocks):
    if identity in selected:
        after = after[:start] + replacement[identity] + after[end:]
after_blocks = blocks(after)
assert len(original_blocks) == len(after_blocks)
for old, new in zip(original_blocks, after_blocks):
    if old[2] not in selected:
        assert old[3] == new[3], 'Unrelated board object changed'
path.write_text(after)

check = pcbnew.LoadBoard(str(path))
result = {}
for ref in ('J3', 'H1'):
    fp = check.FindFootprintByReference(ref)
    holes = sorted(pcbnew.ToMM(p.GetPosition()) for p in fp.Pads() if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH)
    assert fp.IsLocked() and fp.GetOrientationDegrees() == 0
    result[ref] = dict(origin_mm=pcbnew.ToMM(fp.GetPosition()), holes_mm=holes, locked=True)
j, h = result['J3']['holes_mm'], result['H1']['holes_mm']
assert len(j) == len(h) == 2
assert abs(j[0][1] - h[0][1] - 50.3) < 1e-6
assert abs(sum(p[0] for p in j) - sum(p[0] for p in h)) < 1e-6
assert abs(j[1][0] - j[0][0] - 25) < 1e-6
assert abs(h[1][0] - h[0][0] - 24.2) < 1e-6
g = next(g for g in check.Groups() if g.GetName() == 'RAK5146_SOCKET_AND_LATCH')
assert g.IsLocked() and all(item.IsLocked() for item in g.GetItems())
assert check.GroupsSanityCheck() == ''
report = dict(source_sha256=hashlib.sha256(before.encode()).hexdigest(),
              candidate_sha256=hashlib.sha256(after.encode()).hexdigest(),
              placement=result, group=g.GetName(), group_locked=True,
              locating_hole_row_spacing_mm=50.3, footprint_origin_offset_mm=[0, -52.6],
              other_footprints_byte_identical=len(list(check.GetFootprints())) - 2,
              other_board_objects_byte_identical=True,
              source='JAE MB-0147-5 p9, SJ105219 / SJ105221; existing assembly guide')
(path.parent / 'rak-reference-check.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
