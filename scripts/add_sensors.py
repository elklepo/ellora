"""Copy TMP117 and BMA400 sections without regenerating the existing schematic.

Run once against the current schematic. An existing U9/U10 causes a safe stop.
The sibling elbrewtor is needed only when adding these sections, not to open them.
"""
import csv,json,math,re,shutil,subprocess,uuid
from copy import deepcopy
from pathlib import Path
from kicad_sexpr import Q,parse,dumps,child,children,prop
ROOT=Path(__file__).resolve().parents[1];PROJECT=ROOT/'kicad';SOURCE=ROOT.parent/'elbrewtor/kicad'
sch=parse((PROJECT/'ellora.kicad_sch').read_text());source=parse((SOURCE/'elBrewtor.kicad_sch').read_text())
existing={str(prop(p,'Reference')):p for p in children(sch,'symbol')}
assert not ({'U9','U10'}&set(existing)),'Sensor sections already exist; edit in place instead.'
rootid=str(child(sch,'uuid')[1]);cached=child(sch,'lib_symbols');defs={str(d[1]):d for d in children(cached,'symbol')}
sourcedefs={str(d[1]):d for d in children(child(source,'lib_symbols'),'symbol')}
manifest=json.loads((ROOT/'validation/component_manifest.json').read_text());added=[];newdefs={};counter=0
beforepcb=(PROJECT/'ellora.kicad_pcb').read_bytes()
def uid(key):return Q(str(uuid.uuid5(uuid.NAMESPACE_URL,'ellora/sensors/'+key)))
def setprop(item,name,value):
 p=next((p for p in children(item,'property') if p[1]==name),None)
 if p:p[2]=Q(value)
 else:item.append(['property',Q(name),Q(value),['at',0,0,0],['hide','yes'],['effects',['font',['size',1,1]]]])
def shift(item,dx,dy):
 def move(n,k):
  a=child(n,k)
  if a:a[1]=round(float(a[1])+dx,4);a[2]=round(float(a[2])+dy,4)
 for k in ['at','start','end','center']:move(item,k)
 for p in children(item,'property'):move(p,'at')
 if child(item,'pts'):
  for p in children(child(item,'pts'),'xy'):p[1]=round(float(p[1])+dx,4);p[2]=round(float(p[2])+dy,4)
 return item

def localdef(sourceid):
 alias='EB_'+re.sub('[^A-Za-z0-9_]','_',sourceid);key='my_symbols:'+alias
 if key in defs:return key
 d=deepcopy(sourcedefs[sourceid]);d[1]=Q(key)
 for sub in children(d,'symbol'):sub[1]=Q(alias+re.search(r'(_\d+_\d+)$',sub[1])[1])
 if sourceid=='power:+3.3V':
  setprop(d,'Value','+3V3')
  for sub in children(d,'symbol'):
   for p in children(sub,'pin'):child(p,'name')[1]=Q('+3V3')
 cached.append(d);defs[key]=d;newdefs[key]=d;return key

def pins(instance):
 out={};a=child(instance,'at');x,y,angle=map(float,a[1:4]);rad=math.radians(angle)
 for sub in children(defs[str(child(instance,'lib_id')[1])],'symbol'):
  m=re.search(r'_(\d+)_(\d+)$',sub[1])
  if not m or int(m[1]) not in [0,1] or int(m[2]) not in [0,1]:continue
  for p in children(sub,'pin'):
   at=child(p,'at');px,py=map(float,at[1:3]);out[str(child(p,'number')[1])]=(round(x+px*math.cos(rad)-py*math.sin(rad),4),round(y-py*math.cos(rad)-px*math.sin(rad),4))
 return out

# Reuse source footprint geometry and its assigned model, keeping every path local.
for name,model in [('TMP117_WSON-6-1EP_2x2mm_P0.65mm_EP_NoPaste',None),('QFN_BMA400_BOS','QFN_BMA400_BOS.step')]:
 f=parse((SOURCE/'my_footprints'/(name+'.kicad_mod')).read_text())
 if model:
  shutil.copy2(SOURCE/'my_3d_models'/model,PROJECT/'my_3d_models'/model)
  f=[n for n in f if not(isinstance(n,list) and n[0]=='model')]
  f.append(['model',Q('${KIPRJMOD}/my_3d_models/'+model),['offset',['xyz',0,0,0]],['scale',['xyz',1,1,1]],['rotate',['xyz',0,0,0]]])
 else:
  for m in children(f,'model'):
   modelpath=str(m[1]);src=Path('/Applications/KiCad/KiCad.app/Contents/SharedSupport/3dmodels')/re.sub(r'^\$\{[^}]+\}/','',modelpath)
   assert src.is_file(),src
   dest='Sensor__'+src.name;shutil.copy2(src,PROJECT/'my_3d_models'/dest);m[1]=Q('${KIPRJMOD}/my_3d_models/'+dest)
 (PROJECT/'my_footprints.pretty'/(name+'.kicad_mod')).write_text(dumps(f)+'\n')

# Export the source to derive an independently checkable pin mapping for the copies.
subprocess.run(['/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli','sch','export','netlist','-o','/tmp/ellora-sensor-source.net',str(SOURCE/'elBrewtor.kicad_sch')],check=True)
netlist=parse(Path('/tmp/ellora-sensor-source.net').read_text());srcnets={}
for net in children(child(netlist,'nets'),'net'):
 for p in children(net,'node'):srcnets[(str(child(p,'ref')[1]),str(child(p,'pin')[1]))]=str(child(net,'name')[1])
netmap={'+3.3V':'+3V3','GND':'GND','/I2C_SCL':'I2C_SCL','/I2C_SDA':'I2C_SDA','/ACCEL_INT':'ACCEL_INT','/TEMP_INT':'TEMP_INT',
 'Net-(JP5-B)':'+3V3_TEMP','Net-(JP6-B)':'+3V3_ACCEL'}
refmap={'U5':'U9','U6':'U10','C16':'C25','C17':'C26','C18':'C27','JP5':'JP6','JP6':'JP7'}
regions=[('Temperature sensor',(13.97,201.93,55.88,250.19),(15.24,393.7)),('Accelerometer',(57.15,201.93,139.7,254),(66.04,393.7))]
copyrecord=json.loads((ROOT/'validation/copied-sections.json').read_text())
for title,bounds,target in regions:
 x0,y0,x1,y1=bounds;dx=round(target[0]-x0,4);dy=round(target[1]-y0,4);count=0
 for original in source[1:]:
  if not isinstance(original,list) or original[0] not in {'symbol','wire','junction','no_connect','label','text','rectangle','polyline'}:continue
  kind=original[0];a=child(original,'at');points=[a[1:3]] if a else []
  if child(original,'pts'):points=[p[1:] for p in children(child(original,'pts'),'xy')]
  if kind=='rectangle':points=[child(original,'start')[1:],child(original,'end')[1:]]
  if not points or not all(x0-.001<=float(p[0])<=x1+.001 and y0-.001<=float(p[1])<=y1+.001 for p in points):continue
  item=deepcopy(original);counter+=1
  if child(item,'uuid'):child(item,'uuid')[1]=uid('item/'+str(counter))
  if kind=='symbol':
   oldref=str(prop(item,'Reference'));ref=refmap.get(oldref,'#SENSOR_'+oldref.lstrip('#'))
   if oldref.startswith('#'):ref=('#FLG' if oldref.startswith('#FLG') else '#PWR')+str(2000+counter)
   if child(item,'lib_name'):item.remove(child(item,'lib_name'))
   child(item,'lib_id')[1]=Q(localdef(str(child(item,'lib_id')[1])))
   setprop(item,'Reference',ref)
   if oldref.startswith('#') and prop(item,'Value')=='+3.3V':setprop(item,'Value','+3V3')
   elif not oldref.startswith('#'):
    count+=1;mpn=str(prop(item,'Part Number'))
    if ref.startswith('C'):fp=prop(existing['C14'],'Footprint')
    elif ref.startswith('JP'):
     fp=prop(existing['JP2'],'Footprint');mpn='PCB solder bridge';setprop(item,'Value',('TEMP' if ref=='JP6' else 'ACCEL')+' / Otii')
    else:fp=prop(item,'Footprint')
    setprop(item,'Footprint',str(fp));setprop(item,'MPN',mpn);setprop(item,'Part Number',mpn)
   for p in children(item,'pin'):
    if child(p,'uuid'):child(p,'uuid')[1]=uid(ref+'/pin/'+str(p[1]))
   inst=child(item,'instances')
   if inst:item.remove(inst)
   item.append(['instances',['project',Q('ellora'),['path',Q('/'+rootid),['reference',Q(ref)],['unit',1]]]])
  shift(item,dx,dy)
  sch.append(item)
  if kind=='symbol':
   added.append(item);existing[ref]=item
   if not oldref.startswith('#'):
    pinmap={}
    for pin in pins(item):
     sn=srcnets.get((oldref,pin))
     if sn and not sn.startswith('unconnected-'):pinmap[pin]=netmap[sn]
    manifest[ref]={'sheet':'ellora','section':'sensors','pins':sorted(pins(item)),'footprint':str(prop(item,'Footprint')),'nets':pinmap}
 copyrecord.append({'section':title,'source_bounds':bounds,'translation_mm':[dx,dy],'physical_components':count})

def label(net,p,key):sch.append(['label',Q(net),['at',*p,0],['effects',['font',['size',.9,.9]],['justify','left','bottom']],['uuid',uid(key)]])
for ref,pin,net in [('U9','5','+3V3_TEMP'),('U10','7','+3V3_ACCEL')]:label(net,pins(existing[ref])[pin],ref+'/rail-label')
# Keep sensor interrupt wiring available without assigning ESP32 strap pins.
# Copy elbrewtor's 10k pull-up rows, and add project-local test pads.
srcrefs={str(prop(s,'Reference')):s for s in children(source,'symbol')}
for oldref,ref,net,pos,tp in [('R9','R41','ACCEL_INT',(190.5,411.48),'TP7'),('R10','R42','TEMP_INT',(190.5,430.53),'TP8')]:
 r=deepcopy(srcrefs[oldref]);a=child(r,'at');shift(r,pos[0]-float(a[1]),pos[1]-float(a[2]));child(r,'uuid')[1]=uid(ref)
 child(r,'lib_id')[1]=Q(localdef(str(child(r,'lib_id')[1])));setprop(r,'Reference',ref);setprop(r,'Footprint',str(prop(existing['R13'],'Footprint')));setprop(r,'MPN','CRCW060310K0FKEA')
 r.remove(child(r,'instances'));r.append(['instances',['project',Q('ellora'),['path',Q('/'+rootid),['reference',Q(ref)],['unit',1]]]])
 for p in children(r,'pin'):child(p,'uuid')[1]=uid(ref+'/pin/'+str(p[1]))
 sch.append(r);added.append(r);existing[ref]=r
 label('+3V3',pins(r)['1'],ref+'/supply-label')
 # Use short orthogonal wires to the interrupt test point.
 start=pins(r)['2'];end=(223.52,start[1]);sch.append(['wire',['pts',['xy',*start],['xy',*end]],['stroke',['width',0],['type','default']],['uuid',uid(ref+'/wire')]])
 t=deepcopy(existing['TP4']);a=child(t,'at');shift(t,end[0]-float(a[1]),end[1]-float(a[2]));child(t,'uuid')[1]=uid(tp);setprop(t,'Reference',tp);setprop(t,'Value',net)
 t.remove(child(t,'instances'));t.append(['instances',['project',Q('ellora'),['path',Q('/'+rootid),['reference',Q(tp)],['unit',1]]]])
 for p in children(t,'pin'):child(p,'uuid')[1]=uid(tp+'/pin/'+str(p[1]))
 sch.append(t);added.append(t);existing[tp]=t;label(net,end,ref+'/signal-label')
 manifest[ref]={'sheet':'ellora','section':'sensors','pins':['1','2'],'footprint':str(prop(r,'Footprint')),'nets':{'1':'+3V3','2':net}}
 manifest[tp]={'sheet':'ellora','section':'sensors','pins':['1'],'footprint':str(prop(t,'Footprint')),'nets':{'1':net}}

sch.append(['rectangle',['start',158.75,393.7],['end',257.81,445.77],['stroke',['width',.254],['type','default']],['fill',['type','none']],['uuid',uid('interrupt-box')]])
sch.append(['text',Q('Sensor interrupt access'),['at',160.02,396.24,0],['effects',['font',['size',1.5,1.5]],['justify','left']],['uuid',uid('interrupt-title')]])
sch.append(['text',Q('I2C polling; interrupt pads reserved.\nNo ESP32 strap pins assigned.'),['at',160.02,441.96,0],['effects',['font',['size',.95,.95]],['justify','left']],['uuid',uid('interrupt-note')]])
child(sch,'paper')[1:]=[Q('User'),680,470]
(PROJECT/'ellora.kicad_sch').write_text(dumps(sch)+'\n')
libpath=PROJECT/'my_symbols/ellora.kicad_sym';lib=parse(libpath.read_text())
for key,d in newdefs.items():
 dd=deepcopy(d);dd[1]=Q(key.split(':',1)[1]);lib.append(dd)
libpath.write_text(dumps(lib)+'\n')
(ROOT/'validation/component_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
(ROOT/'validation/copied-sections.json').write_text(json.dumps(copyrecord,indent=2)+'\n')
with (ROOT/'docs/components.csv').open() as f:reader=csv.DictReader(f);fields=reader.fieldnames;rows=list(reader)
for s in added:
 r=str(prop(s,'Reference'))
 if r.startswith('#'):continue
 rows.append(dict(zip(fields,[r,prop(s,'Value'),prop(s,'MPN'),prop(s,'Footprint'),False,'ellora','sensors'])))
with (ROOT/'docs/components.csv').open('w') as f:w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
assert (PROJECT/'ellora.kicad_pcb').read_bytes()==beforepcb,'PCB must remain unchanged'
print('Added TMP117, BMA400, three decoupling capacitors, two profiling bridges, two pull-ups and two interrupt test pads; PCB unchanged.')
