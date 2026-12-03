"""Switch U7 to the pin-compatible 1U-N16R8; never modifies the PCB.

Inputs: /tmp/ESP32-S3-WROOM-1U.kicad_mod and
/tmp/ESP32-S3-WROOM-1U-library.STEP, downloaded from Espressif's KiCad library.
"""
import csv,json,re,shutil
from copy import deepcopy
from pathlib import Path
from kicad_sexpr import Q,parse,dumps,child,children,prop
ROOT=Path(__file__).resolve().parents[1];K=ROOT/'kicad'
board=(K/'ellora.kicad_pcb').read_bytes()
sch=parse((K/'ellora.kicad_sch').read_text());u=next(s for s in children(sch,'symbol') if prop(s,'Reference')=='U7')
assert prop(u,'Value')=='ESP32-S3-WROOM-1-N16R8','U7 already changed or uses another module'
oldlib=str(child(u,'lib_id')[1]);newlib='my_symbols:ESP32_S3_1U';part='ESP32-S3-WROOM-1U-N16R8';fp='my_footprints:ESP32-S3-WROOM-1U'
ds='https://www.espressif.com/sites/default/files/documentation/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf'
def update(s,k,v):
 p=next((p for p in children(s,'property') if p[1]==k),None)
 if p:p[2]=Q(v)
 else:s.append(['property',Q(k),Q(v),['at',0,0,0],['hide','yes'],['effects',['font',['size',1,1]]]])
def external_definition(s,name):
 d=deepcopy(s);d[1]=Q(name)
 for sub in children(d,'symbol'):sub[1]=Q('ESP32_S3_1U'+re.search(r'(_\d+_\d+)$',sub[1])[1])
 for key,value in [('Value',part),('Footprint',fp),('Datasheet',ds),('Description','ESP32-S3 module with external antenna connector, 16MB flash and 8MB octal PSRAM'),('ki_keywords','RF Wi-Fi BLE ESP32-S3 external antenna'),('ki_fp_filters','ESP32?S3?WROOM?1U')]:update(d,key,value)
 return d
cached=child(sch,'lib_symbols');old=next(d for d in children(cached,'symbol') if d[1]==oldlib);cached.remove(old);cached.append(external_definition(old,newlib))
child(u,'lib_id')[1]=Q(newlib)
for key,value in [('Value',part),('MPN',part),('Footprint',fp),('Datasheet',ds)]:update(u,key,value)
for t in children(sch,'text'):
 if str(t[1]).startswith('GPIO35/36/37 reserved for octal PSRAM.'):
  t[1]=Q(str(t[1])+'\nExternal Wi-Fi/BLE antenna connects on the module.')
(K/'ellora.kicad_sch').write_text(dumps(sch)+'\n')
libp=K/'my_symbols/ellora.kicad_sym';lib=parse(libp.read_text());old=next(d for d in children(lib,'symbol') if d[1]==oldlib.split(':')[1]);lib.append(external_definition(old,'ESP32_S3_1U'));libp.write_text(dumps(lib)+'\n')
f=parse(Path('/tmp/ESP32-S3-WROOM-1U.kicad_mod').read_text())
update(f,'Description','ESP32-S3-WROOM-1U external-antenna module; Espressif land pattern and model transform') if child(f,'property') else None
# The vendor's footprint and its STEP model form a matched pair; preserve the model offset.
models=children(f,'model');assert len(models)==1
models[0][1]=Q('${KIPRJMOD}/my_3d_models/ESP32-S3-WROOM-1U.STEP')
(K/'my_footprints.pretty/ESP32-S3-WROOM-1U.kicad_mod').write_text(dumps(f)+'\n')
model=Path('/tmp/ESP32-S3-WROOM-1U-library.STEP');assert model.read_bytes().startswith(b'ISO-10303-21;')
shutil.copy2(model,K/'my_3d_models/ESP32-S3-WROOM-1U.STEP')
p=ROOT/'validation/component_manifest.json';m=json.loads(p.read_text());m['U7']['footprint']=fp;p.write_text(json.dumps(m,indent=2)+'\n')
p=ROOT/'docs/components.csv'
with p.open() as f:r=csv.DictReader(f);fields=r.fieldnames;rows=list(r)
for row in rows:
 if row['Reference']=='U7':row.update(Value=part,MPN=part,Footprint=fp)
with p.open('w') as f:w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
for filename in ['README.md','docs/HARDWARE.md']:
 p=ROOT/filename;v=p.read_text().replace('ESP32-S3-WROOM-1-N16R8',part);p.write_text(v)
p=ROOT/'docs/HARDWARE.md';v=p.read_text();v+='''\n## ESP32 external antenna variant\n\nU7 is ESP32-S3-WROOM-1U-N16R8: external Wi-Fi/BLE antenna connector,\n16MB flash and 8MB octal PSRAM. The symbol, BOM and assigned footprint\nnow identify the 1U variant. GPIO wiring, RTC sensor wake inputs and the\nreserved octal-PSRAM pins are unchanged. The 1U module is shorter than the\nPCB-antenna variant; its matching footprint is assigned for future placement.\n\nA separate 2.4GHz antenna and compatible cable are required; connect to the\nmodule’s RF connector. No RF feed trace or extra antenna connector is added\nto the host schematic. Keep room for cable mating and strain relief during\nlayout. This is independent of the RAK card’s LoRa/GNSS antenna connections.\n\nThe footprint and STEP model are copied from\n[Espressif’s KiCad library](https://github.com/espressif/kicad-libraries),\nincluding its model offset (-9, -9.75, 0mm), with project-local model paths.\nThe PCB remains unchanged (only J3/H1 are placed there).\n''';p.write_text(v)
p=ROOT/'docs/library-provenance.json';v=json.loads(p.read_text());record={'component':'U7 ESP32-S3-WROOM-1U-N16R8','footprint_source':'https://github.com/espressif/kicad-libraries/blob/main/footprints/Espressif.pretty/ESP32-S3-WROOM-1U.kicad_mod','model_source':'https://github.com/espressif/kicad-libraries/blob/main/3dmodels/espressif.3dshapes/ESP32-S3-WROOM-1U.STEP','model_transform':'Vendor offset (-9,-9.75,0 mm), unit scale, zero rotation; preserved','datasheet':ds}
if isinstance(v,list):v.append(record)
else:v['external_antenna_module']=record
p.write_text(json.dumps(v,indent=2)+'\n')
assert (K/'ellora.kicad_pcb').read_bytes()==board
print('U7 switched to '+part+' with local symbol/footprint/STEP. PCB unchanged.')
