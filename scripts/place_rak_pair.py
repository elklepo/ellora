"""Place only J3/H1 with manufacturer-relative spacing. Run with KiCad Python."""
from pathlib import Path
import json
import math
import sys
import uuid
import pcbnew

from kicad_sexpr import parse, child, children, prop

ROOT=Path(__file__).resolve().parents[1]
PROJECT=ROOT/'kicad'
board_path=PROJECT/'ellora.kicad_pcb'
sch=parse((PROJECT/'ellora.kicad_sch').read_text())
symbols={str(prop(s,'Reference')):s for s in children(sch,'symbol')}
netlist=parse((ROOT/'validation/ellora.net').read_text())
net_for_pin={}
for net in children(child(netlist,'nets'),'net'):
    name=str(child(net,'name')[1])
    for node in children(net,'node'):
        net_for_pin[(str(child(node,'ref')[1]),str(child(node,'pin')[1]))]=name

board=pcbnew.LoadBoard(str(board_path)) if board_path.exists() else pcbnew.BOARD()
if not board_path.exists():board.SetCopperLayerCount(4)
assert len(list(board.GetTracks()))==0,'Initial-placement utility must not be run on a routed board'
before_other={f.GetReference():(f.GetPosition().x,f.GetPosition().y,f.GetOrientationDegrees())
    for f in board.GetFootprints() if f.GetReference() not in ['J3','H1']}

nets={str(name):item for name,item in board.GetNetsByName().items()}
def net(name):
    if name not in nets:
        obj=pcbnew.NETINFO_ITEM(board,name);board.Add(obj);nets[name]=obj
    return nets[name]

placed={}
for ref in ['J3','H1']:
    sym=symbols[ref];fp_id=str(prop(sym,'Footprint'))
    old=board.FindFootprintByReference(ref)
    if old:
        # This utility is for initial placement, not destructive footprint updates.
        assert old.GetFPIDAsString()==fp_id,(ref,old.GetFPIDAsString(),fp_id)
        fp=old
    else:
        fp=pcbnew.FootprintLoad(str(PROJECT/'my_footprints.pretty'),fp_id.split(':',1)[1])
        assert fp,fp_id
        fp.SetReference(ref);fp.SetValue(str(prop(sym,'Value')))
        fp.SetFPIDAsString(fp_id)
        fp.SetPath(pcbnew.KIID_PATH('/'+str(child(sch,'uuid')[1])+'/'+str(child(sym,'uuid')[1])))
        fp.SetSheetfile('ellora.kicad_sch');fp.SetSheetname('/')
        board.Add(fp)
    for pad in fp.Pads():
        pin=str(pad.GetNumber())
        if pin:
            name=net_for_pin.get((ref,pin))
            if name:pad.SetNet(net(name))
    fp.SetOrientationDegrees(0)
    placed[ref]=fp

# Socket datum = midpoint between its locating holes (x=+/-12.5, y=0).
# Latch origin is 2.3 mm toward the card from its locating-hole row.
# JAE mounting drawing: peg-row separation 50.3 mm.
socket_pos=(100.0,120.0)
latch_pos=(100.0,120.0-50.3-2.3)
for ref,pos in [('J3',socket_pos),('H1',latch_pos)]:
    fp=placed[ref];fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(pos[0]),pcbnew.FromMM(pos[1])))
    fp.SetLocked(True)
    fp.Reference().SetVisible(True);fp.Value().SetVisible(False)
    if ref=='J3':
        fp.Reference().SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(pos[0]),pcbnew.FromMM(pos[1]+7)))

name='RAK5146_SOCKET_AND_LATCH'
existing=next((g for g in board.Groups() if g.GetName()==name),None)
group=existing or pcbnew.PCB_GROUP(board)
if not existing:group.SetName(name);board.Add(group)
for fp in placed.values():
    if fp.GetParentGroup()!=group:group.AddItem(fp)
group.SetLocked(True)

# Assembly geometry is drawn on Dwgs.User, not Edge.Cuts: no board outline is
# prescribed. Card outline / retention datums move with the grouped pair.
if not existing:
    def line(a,b):
        item=pcbnew.PCB_SHAPE(board);item.SetShape(pcbnew.SHAPE_T_SEGMENT)
        item.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(a[0]),pcbnew.FromMM(a[1])))
        item.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(b[0]),pcbnew.FromMM(b[1])))
        item.SetLayer(pcbnew.Dwgs_User);item.SetWidth(pcbnew.FromMM(.1))
        board.Add(item);group.AddItem(item);item.SetLocked(True)
    for a,b in [((85,120),(85,69.05)),((85,69.05),(115,69.05)),
                ((115,69.05),(115,120)),((115,120),(85,120))]:line(a,b)
    # Datum extension lines for the 50.3 mm peg-row dimension.
    line((84,120),(80,120));line((84,69.7),(80,69.7));line((81,69.7),(81,120))
    for y in [69.7,120]:line((80.3,y-.7),(81.7,y+.7))
    txt=pcbnew.PCB_TEXT(board);txt.SetText('50.30 mm locating-hole row spacing\nJAE SJ105219 / SJ105221\nUnlock group + both footprints to move')
    txt.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(100),pcbnew.FromMM(58)))
    txt.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(1),pcbnew.FromMM(1)))
    txt.SetTextThickness(pcbnew.FromMM(.15));txt.SetLayer(pcbnew.Dwgs_User)
    board.Add(txt);group.AddItem(txt);txt.SetLocked(True)

assert board.GroupsSanityCheck()=='',board.GroupsSanityCheck()
pcbnew.SaveBoard(str(board_path),board)

# Reload the saved board so the checks cover its serialized form.
check=pcbnew.LoadBoard(str(board_path))
j3=check.FindFootprintByReference('J3');h1=check.FindFootprintByReference('H1')
assert j3.IsLocked() and h1.IsLocked()
g=next(g for g in check.Groups() if g.GetName()==name)
assert g.IsLocked()
def npth_centers(fp):
    return sorted([(pcbnew.ToMM(p.GetPosition().x),pcbnew.ToMM(p.GetPosition().y))
        for p in fp.Pads() if p.GetAttribute()==pcbnew.PAD_ATTRIB_NPTH])
jholes=npth_centers(j3);hholes=npth_centers(h1)
assert len(jholes)==2 and len(hholes)==2
assert abs(jholes[0][1]-hholes[0][1]-50.3)<1e-6,(jholes,hholes)
assert abs(sum(p[0] for p in jholes)/2-sum(p[0] for p in hholes)/2)<1e-6
assert abs(jholes[1][0]-jholes[0][0]-25)<1e-6
assert abs(hholes[1][0]-hholes[0][0]-24.2)<1e-6
for p in j3.Pads():
    if str(p.GetNumber()).isdigit():
        assert abs(abs(pcbnew.ToMM(p.GetPosition().y)-120)-4.1)<1e-6
for fp in check.GetFootprints():
    ref=fp.GetReference()
    if ref in before_other:assert before_other[ref]==(fp.GetPosition().x,fp.GetPosition().y,fp.GetOrientationDegrees())
assert len(list(check.GetTracks()))==0,'Initial pair board must be unrouted'
report={'socket_reference':'J3','latch_reference':'H1','socket_origin_mm':socket_pos,
    'latch_origin_mm':latch_pos,'relative_offset_mm':[0,-52.6],
    'locating_hole_row_separation_mm':50.3,'socket_hole_pitch_mm':25,
    'latch_hole_pitch_mm':24.2,'socket_contact_row_separation_mm':8.2,
    'group':name,'group_locked':True,'footprints_locked':True,
    'footprints_on_board':[f.GetReference() for f in check.GetFootprints()],
    'tracks':len(list(check.GetTracks())),'copper_layers':check.GetCopperLayerCount(),
    'models':'Project-local; socket/card and latch are simplified envelopes',
    'source':'JAE MB-0147-5 p9, SJ105219/SJ105221'}
(ROOT/'validation/rak-placement-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
