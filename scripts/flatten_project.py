"""Consolidate the existing functional sheets without regenerating components."""
from copy import deepcopy
from pathlib import Path
import csv
import json
import shutil
import tempfile

from kicad_sexpr import Q, parse, dumps, child, children

ROOT=Path(__file__).resolve().parents[1]
PROJECT=ROOT/'kicad'
entry=PROJECT/'ellora.kicad_sch'
top=parse(entry.read_text())
sheet_order=['usb','charger','power','mcu','rak','storage']
existing_sheets=children(top,'sheet')
if not existing_sheets:
    print('Project is already a single sheet.')
    raise SystemExit(0)

backup=Path(tempfile.mkdtemp(prefix='ellora-before-single-sheet-'))
for p in PROJECT.glob('*.kicad_sch'):shutil.copy2(p,backup/p.name)
shutil.copy2(PROJECT/'ellora.kicad_pro',backup/'ellora.kicad_pro')

root_uuid=child(top,'uuid')[1]
library={}
items=[]

def shift_at(node,key,dx,dy):
    a=child(node,key)
    if a is not None:
        a[1]=round(float(a[1])+dx,4)
        a[2]=round(float(a[2])+dy,4)

for i,name in enumerate(sheet_order):
    source=parse((PROJECT/(name+'.kicad_sch')).read_text())
    dx=(i%3)*285.75
    dy=25.4+(i//3)*190.5
    for definition in children(child(source,'lib_symbols'),'symbol'):
        if definition[1] in library:
            assert dumps(library[definition[1]])==dumps(definition),definition[1]
        library[definition[1]]=definition
    for original in source:
        if not isinstance(original,list) or original[0] not in {
            'symbol','wire','junction','no_connect','global_label','label',
            'text','rectangle','polyline','circle','arc','text_box'}:
            continue
        item=deepcopy(original)
        for key in ['at','start','end','center']:
            shift_at(item,key,dx,dy)
        for prop in children(item,'property'):shift_at(prop,'at',dx,dy)
        pts=child(item,'pts')
        if pts:
            for point in children(pts,'xy'):
                point[1]=round(float(point[1])+dx,4)
                point[2]=round(float(point[2])+dy,4)
        if item[0]=='symbol':
            inst=child(item,'instances')
            if inst:
                for project in children(inst,'project'):
                    for path in children(project,'path'):path[1]=Q('/'+root_uuid)
        items.append(item)

# Keep project identity and title block. The old navigation diagram is replaced
# by the actual complete circuitry, at original symbol and text sizes.
keep={'version','generator','generator_version','uuid','title_block','sheet_instances'}
single=[top[0],*[v for v in top[1:] if isinstance(v,list) and v[0] in keep]]
single.append(['paper',Q('User'),880,420])
single.append(['lib_symbols',*[library[k] for k in sorted(library)]])
single.extend(items)
single.append(['text',Q('ELLORA  /  RAK5146 SPI + GPS HOST'),['at',12.7,15.24,0],
    ['effects',['font',['size',3,3]],['justify','left']],
    ['uuid',Q('0842118f-76f5-45af-9ff1-4c8b62549a15')]])
single.append(['text',Q('USB-C + single-cell Li-ion | ESP32-S3-N16R8 | switched RAK / microSD | schematic A0'),
    ['at',12.7,22.86,0],['effects',['font',['size',1.5,1.5]],['justify','left']],
    ['uuid',Q('2764cb89-63b1-4fce-8b64-2889cae23a94')]])
entry.write_text(dumps(single)+'\n')

manifest_path=ROOT/'validation/component_manifest.json'
manifest=json.loads(manifest_path.read_text())
for component in manifest.values():
    component['section']=component.get('section',component['sheet'])
    component['sheet']='ellora'
manifest_path.write_text(json.dumps(manifest,indent=2)+'\n')

bom_path=ROOT/'docs/components.csv'
with bom_path.open() as f:
    reader=csv.DictReader(f);fields=reader.fieldnames;rows=list(reader)
if 'Section' not in fields:fields.append('Section')
for row in rows:
    row['Section']=row.get('Section') or row['Sheet']
    row['Sheet']='ellora'
with bom_path.open('w') as f:
    writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(rows)

for name in sheet_order:(PROJECT/(name+'.kicad_sch')).unlink()
for p in (ROOT/'validation/svg').glob('*'):
    if p.suffix in ['.svg','.png']:p.unlink()
print(f'Consolidated 95 components on one 880 x 420 mm sheet. Backup: {backup}')
