"""Add the matched JAE latch and correct socket lands from SJ105219.

Edits the current schematic in place; it does not regenerate other circuitry.
"""
from copy import deepcopy
from pathlib import Path
import csv
import json
import shutil
import tempfile
import uuid

from kicad_sexpr import Q, parse, dumps, child, children, prop

ROOT=Path(__file__).resolve().parents[1]
PROJECT=ROOT/'kicad'
FP=PROJECT/'my_footprints.pretty'
MODELS=PROJECT/'my_3d_models'
SYSTEM=Path('/Applications/KiCad/KiCad.app/Contents/SharedSupport')
NAME='JAE_MM60-EZH059-B5'
REF='H1'

def uid(s):return str(uuid.uuid5(uuid.NAMESPACE_URL,'ellora/'+s))
def fx(size=1,hide=False):
    a=['effects',['font',['size',size,size]]]
    if hide:a.append(['hide','yes'])
    return a
def field(name,value,x,y,hide=True):
    return ['property',Q(name),Q(value),['at',x,y,0],fx(hide=hide)]

sch_path=PROJECT/'ellora.kicad_sch'
lib_path=PROJECT/'my_symbols/ellora.kicad_sym'
sch=parse(sch_path.read_text())
lib=parse(lib_path.read_text())
if not any(prop(s,'Reference')==REF for s in children(sch,'symbol')):
    backup=Path(tempfile.mkdtemp(prefix='ellora-retention-before-'))
    for p in [sch_path,lib_path,PROJECT/'ellora.kicad_pro',FP/'JAE_MM60-52B1-E1.kicad_mod']:
        shutil.copy2(p,backup/p.name)
    print('Backed up existing files to',backup)

# Socket datum: centers of the two locating holes, y=0, x=+/-12.5.
# SJ105219 signal-pad centers are y=+/-4.1, NOT the draft +/-2 mm.
socket_path=FP/'JAE_MM60-52B1-E1.kicad_mod'
socket=parse(socket_path.read_text())
for pad in children(socket,'pad'):
    if str(pad[1]).isdigit():
        number=int(pad[1]);child(pad,'at')[2]=4.1 if number%2 else -4.1
        child(pad,'size')[1:]=[.6,1.6]
    elif pad[1] in ['MP1','MP2']:
        child(pad,'at')[2]=3.5
for shape in children(socket,'fp_rect'):
    layer=child(shape,'layer')[1]
    if layer=='F.CrtYd':
        child(shape,'start')[1:]=[-16.05,-5.15]
        child(shape,'end')[1:]=[16.05,5.35]
    elif layer=='F.Fab':
        child(shape,'start')[1:]=[-14.2,-3.2]
        child(shape,'end')[1:]=[14.2,3.2]
for text in children(socket,'fp_text'):
    if text[1]=='reference':child(text,'at')[1:3]=[0,7]
    if text[1]=='value':child(text,'at')[1:3]=[0,8.5]
if not child(socket,'descr'):
    socket.append(['descr',Q('JAE MM60-52B1-E1; SJ105219 lands; locating-hole datum at y=0. Card extends toward -Y.')])
socket_path.write_text(dumps(socket)+'\n')

# Update the approximate RAK model: actual host support plane is 3.55 mm,
# separate from the connector's 5.9 mm overall height. Model +Y maps to PCB -Y.
def envelope(name,boxes):
    lines=['#VRML V2.0 utf8','# Simplified Ellora mechanical visualization; not manufacturer CAD.']
    for center,size,color in boxes:
        c=' '.join(str(v/2.54) for v in center);s=' '.join(str(v/2.54) for v in size)
        lines.append('Transform { translation '+c+' children [ Shape { appearance Appearance { material Material { diffuseColor '+' '.join(map(str,color))+' } } geometry Box { size '+s+' } } ] }')
    (MODELS/name).write_text('\n'.join(lines)+'\n')

envelope('JAE_MM60_E1_with_RAK5146_envelope.wrl',[
    ((0,0,2.95),(28.4,6.4,5.9),(.12,.12,.12)),
    ((0,25.475,4.05),(30,50.95,1),(.05,.35,.12)),
    ((0,26,6.15),(24,30,3.2),(.7,.7,.7))])

# Use KiCad's separate latch land pattern unchanged; all six hold-down pads
# share the existing manufacturer-neutral MP pin number and connect to GND.
source=SYSTEM/'footprints/Connector_PCBEdge.pretty/JAE_MM60-EZH059-Bx_BUS_PCI_Express_Holder.kicad_mod'
latch=parse(source.read_text());latch[1]=Q(NAME)
for model in list(children(latch,'model')):latch.remove(model)
model_name='JAE_MM60_EZH059_B5_envelope.wrl'
envelope(model_name,[
    ((0,-.5,1.1),(12.5,3,2.2),(.18,.18,.18)),
    ((-12.1,-2.3,1.975),(2.2,6.8,3.95),(.7,.7,.7)),
    ((12.1,-2.3,1.975),(2.2,6.8,3.95),(.7,.7,.7))])
latch.append(['model',Q('${KIPRJMOD}/my_3d_models/'+model_name),
    ['offset',['xyz',0,0,0]],['scale',['xyz',1,1,1]],['rotate',['xyz',0,0,0]]])
(FP/(NAME+'.kicad_mod')).write_text(dumps(latch)+'\n')

definition=['symbol',Q(NAME),['pin_names',['offset',.5]],['in_bom','yes'],['on_board','yes'],
    field('Reference','H',0,8,False),field('Value','MM60-EZH059-B5-R650',0,6,False),
    field('Footprint','my_footprints:'+NAME,0,0),
    field('Datasheet','https://xonstorage.z8.web.core.windows.net/pdf/jae_mm60ezh059b5r650_apr22_xonlink.pdf',0,0),
    ['symbol',Q(NAME+'_0_1'),['rectangle',['start',-10.16,5.08],['end',10.16,-5.08],
        ['stroke',['width',.254],['type','default']],['fill',['type','background']]],
        ['text',Q('RAK card latch'),['at',0,0,0],fx(1)]],
    ['symbol',Q(NAME+'_1_1'),['pin','passive','line',['at',0,-7.62,90],['length',2.54],
        ['name',Q('SHIELD'),fx(1)],['number',Q('MP'),fx(.9)]]]]

def replace_definition(parent,key,definition):
    for old in list(children(parent,'symbol')):
        if old[1]==key:parent.remove(old)
    parent.append(definition)

replace_definition(lib,NAME,definition)
cached=deepcopy(definition);cached[1]=Q('my_symbols:'+NAME)
replace_definition(child(sch,'lib_symbols'),'my_symbols:'+NAME,cached)
if not any(prop(s,'Reference')==REF for s in children(sch,'symbol')):
    x,y=345.44,369.57
    sym=['symbol',['lib_id',Q('my_symbols:'+NAME)],['at',x,y,0],['unit',1],
        ['in_bom','yes'],['on_board','yes'],['dnp','no'],['uuid',Q(uid(REF))],
        field('Reference',REF,x,y-10.16,False),
        field('Value','MM60-EZH059-B5-R650',x,y-7.62,False),
        field('Footprint','my_footprints:'+NAME,x,y),
        field('Datasheet','https://xonstorage.z8.web.core.windows.net/pdf/jae_mm60ezh059b5r650_apr22_xonlink.pdf',x,y),
        field('MPN','MM60-EZH059-B5-R650',x,y),
        ['instances',['project',Q('ellora'),['path',Q('/'+child(sch,'uuid')[1]),['reference',Q(REF)],['unit',1]]]],
        ['pin',Q('MP'),['uuid',Q(uid(REF+'/pin/MP'))]]]
    sch.append(sym)
    sch.append(['wire',['pts',['xy',x,y+7.62],['xy',x,y+12.7]],
        ['stroke',['width',0],['type','default']],['uuid',Q(uid(REF+'/wire'))]])
    sch.append(['global_label',Q('GND'),['shape','bidirectional'],['at',x,y+12.7,0],
        ['effects',['font',['size',.95,.95]],['justify','right']],['uuid',Q(uid(REF+'/gnd'))],
        field('Intersheetrefs','${INTERSHEET_REFS}',x,y+12.7)])
sch_path.write_text(dumps(sch)+'\n');lib_path.write_text(dumps(lib)+'\n')

manifest_path=ROOT/'validation/component_manifest.json'
manifest=json.loads(manifest_path.read_text())
manifest[REF]={'sheet':'ellora','section':'rak','pins':['MP'],
    'footprint':'my_footprints:'+NAME,'nets':{'MP':'GND'}}
manifest_path.write_text(json.dumps(manifest,indent=2)+'\n')
bom_path=ROOT/'docs/components.csv'
with bom_path.open() as f:
    reader=csv.DictReader(f);fields=reader.fieldnames;rows=list(reader)
rows=[r for r in rows if r['Reference']!=REF]
rows.append({'Reference':REF,'Value':'MM60-EZH059-B5-R650','MPN':'MM60-EZH059-B5-R650',
    'Footprint':'my_footprints:'+NAME,'DNP':'False','Sheet':'ellora','Section':'rak'})
with bom_path.open('w') as f:
    writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(rows)
provenance_path=ROOT/'docs/library-provenance.json'
provenance=json.loads(provenance_path.read_text())
provenance=[r for r in provenance if r[0]!=NAME]
provenance.append([NAME,str(source)+'; local simplified latch-envelope VRML'])
provenance_path.write_text(json.dumps(provenance,indent=2)+'\n')
print('Added H1, retained one schematic sheet, corrected J3 land geometry.')
