"""Reauthor one sheet, copying elbrewtor's requested sections geometrically.

Usage: python3 scripts/restyle_schematic.py /path/to/pre-edit-snapshot
Snapshot contains kicad/ellora.kicad_sch, kicad/my_symbols/ellora.kicad_sym,
and validation/component_manifest.json. Never writes the PCB or project settings.
"""
import csv, json, math, re, sys, uuid
from copy import deepcopy
from pathlib import Path
from kicad_sexpr import Q,parse,dumps,child,children,prop
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'kicad'
BEFORE=Path(sys.argv[1]); SRC=ROOT.parent/'elbrewtor/kicad/elBrewtor.kicad_sch'
old=parse((BEFORE/'kicad/ellora.kicad_sch').read_text()); src=parse(SRC.read_text())
manifest=json.loads((BEFORE/'validation/component_manifest.json').read_text())
original={str(prop(s,'Reference')):s for s in children(old,'symbol')}
defs={str(s[1]):deepcopy(s) for s in children(child(old,'lib_symbols'),'symbol')}
sdefs={str(s[1]):s for s in children(child(src,'lib_symbols'),'symbol')}
snet=parse(Path('/tmp/elbrewtor.net').read_text())
sourcenets={}
for net in children(child(snet,'nets'),'net'):
 for pin in children(net,'node'):
  sourcenets[(str(child(pin,'ref')[1]),str(child(pin,'pin')[1]))]=str(child(net,'name')[1])
rootuuid=str(child(old,'uuid')[1]); items=[]; placed={}; copied=set(); counter=0; powercounter=1000
wires=[]; connected=set(); labels=set(); copied_report=[]
def uid():
 global counter
 counter+=1;return Q(str(uuid.uuid5(uuid.NAMESPACE_URL,'ellora/restyle/'+str(counter))))
def effects(size=1,justify=None):
 a=['effects',['font',['size',size,size]]]
 if justify:a.append(['justify',*justify.split()])
 return a
def text(value,x,y,size=1):
 items.append(['text',Q(value),['at',x,y,0],effects(size,'left'),['uuid',uid()]])
def box(title,x,y,w,h):
 items.append(['rectangle',['start',x,y],['end',x+w,y+h],['stroke',['width',.254],['type','default']],['fill',['type','none']],['uuid',uid()]])
 text(title,x+1.27,y+2.54,1.5)
def label(net,p,angle=0):
 key=(net,tuple(p))
 if key in labels:return
 labels.add(key)
 items.append(['label',Q(net),['at',*p,angle],effects(.95,'left bottom' if angle==0 else 'right bottom'),['uuid',uid()]])
def wire(net,*pts):
 for a,b in zip(pts,pts[1:]):
  a=tuple(a);b=tuple(b)
  if a==b:continue
  assert a[0]==b[0] or a[1]==b[1],(net,a,b)
  wires.append((net,a,b));connected.update([a,b])
def shift(item,dx,dy):
 def at(n,k):
  a=child(n,k)
  if a:a[1]=round(float(a[1])+dx,4);a[2]=round(float(a[2])+dy,4)
 for k in ['at','start','end','center']:at(item,k)
 for p in children(item,'property'):at(p,'at')
 pts=child(item,'pts')
 if pts:
  for p in children(pts,'xy'):p[1]=round(float(p[1])+dx,4);p[2]=round(float(p[2])+dy,4)
 return item

def pindefs(instance):
 d=defs[str(child(instance,'lib_id')[1])];unit=int(child(instance,'unit',['unit',1])[1]);style=int(child(instance,'convert',['convert',1])[1]);out=[]
 for sub in children(d,'symbol'):
  m=re.search(r'_(\d+)_(\d+)$',sub[1])
  if m and int(m[1]) in [0,unit] and int(m[2]) in [0,style]:out.extend(children(sub,'pin'))
 return out

def endpoints(instance):
 a=child(instance,'at');x,y,ang=map(float,a[1:4]); rad=math.radians(ang);mirror=child(instance,'mirror');out={}
 for pin in pindefs(instance):
  p=child(pin,'at');px,py=float(p[1]),float(p[2]);pa=float(p[3])
  if mirror:
   if mirror[1]=='x':py=-py;pa=-pa
   else:px=-px;pa=180-pa
  point=(round(x+px*math.cos(rad)-py*math.sin(rad),4),round(y-py*math.cos(rad)-px*math.sin(rad),4))
  out[str(child(pin,'number')[1])]=(point,(pa+ang)%360)
 return out

def setprop(s,name,value):
 p=next((p for p in children(s,'property') if p[1]==name),None)
 if p:p[2]=Q(value)
 else:s.append(['property',Q(name),Q(value),['at',0,0,0],['effects',['font',['size',1,1]],['hide','yes']]])

def source_definition(libid):
 alias='EB_'+re.sub(r'[^A-Za-z0-9_]','_',libid)
 key='my_symbols:'+alias
 if key not in defs:
  d=deepcopy(sdefs[libid]);d[1]=Q(key)
  for sub in children(d,'symbol'):sub[1]=Q(alias+re.search(r'(_\d+_\d+)$',sub[1])[1])
  if libid.startswith('power:'):
   oldname=str(prop(d,'Value'));newname=netnames.get(oldname,oldname)
   setprop(d,'Value',newname)
   for sub in children(d,'symbol'):
    for pin in children(sub,'pin'):
     if child(pin,'name')[1]==oldname:child(pin,'name')[1]=Q(newname)
  defs[key]=d
 return key

netnames={'Net-(J1-CC1)':'CC1','Net-(J1-CC2)':'CC2','VCC':'VBUS','CHG_SYS':'SYS','+BATT':'VBAT','+3.3V':'+3V3',
 '/I2C_SCL':'I2C_SCL','/I2C_SDA':'I2C_SDA','/CHRG_INT':'PM_INT_N',
 '/USB_D+':'USB_DP_CONN','/USB_D-':'USB_DM_CONN','/ESP_EN':'ESP_EN',
 '/GPIO_09':'ESP_BOOT','/TXD_0':'UART_TX','/RXD_0':'UART_RX',
 '/ESP_CLK_P':'XTAL32_P','/ESP_CLK_N':'XTAL32_N',
 '/G_LED_SINK':'LED_GREEN','/R_LED_SINK':'LED_RED',
 'Net-(D1-+-Pad2)':'LED_GREEN_A','Net-(D1-+-Pad3)':'LED_RED_A',
 'Net-(BT1-+)':'BAT_CELL','Net-(U1-BTST)':'CHG_BTST','Net-(U1-ILIM)':'CHG_ILIM',
 'Net-(U1-PMID)':'CHG_PMID','Net-(U1-QON_N)':'QON_N','Net-(U1-REGN)':'CHG_REGN',
 'Net-(U1-SW)':'CHG_SW','Net-(U1-TS)':'BAT_TS','Net-(U1-TS_BIAS)':'TS_BIAS','GND':'GND'}
# Preserve Ellora's established references and UUIDs wherever possible.
refmap={'U1':'U3','C1':'C1','C2':'C3','C4':'C5','C5':'C6','C6':'C4','C7':'C8','C11':'C7','C19':'C24',
 'L1':'L1','R1':'R5','R2':'R7','R3':'R8','TH1':'TH1','SW1':'SW1','BT1':'BT1','JP1':'JP1',
 'J1':'J1','U4':'U1','J2':'J2','X1':'X1','C14':'C15','C15':'C16','R18':'R40',
 'D1':'D1','R19':'R34','R20':'R35'}
# Region selection is purely geometric; every wire/junction stays at its source offset.
regions=[('Battery charging and power path',(13.97,12.7,106.68,92.71),(15.24,35.56),'charger'),
 ('USB-C connector',(13.97,143.51,68.58,200.66),(118.11,35.56),'usb'),
 ('USB ESD protection',(69.85,143.51,116.84,182.88),(181.61,35.56),'usb'),
 ('Programming header',(118.11,143.51,158.75,179.07),(237.49,35.56),'mcu'),
 ('LF Crystal',(107.95,106.68,149.86,135.89),(288.29,35.56),'mcu'),
 ('Status LEDs',(151.13,106.68,189.23,129.54),(340.36,35.56),'storage')]
for title,bounds,target,section in regions:
 x0,y0,x1,y1=bounds;dx=round(target[0]-x0,4);dy=round(target[1]-y0,4);count=0;source_pin_labels=[]
 for original_item in src[1:]:
  if not isinstance(original_item,list) or original_item[0] not in {'symbol','wire','junction','no_connect','label','global_label','text','rectangle','polyline'}:continue
  a=child(original_item,'at');points=[a[1:3]] if a else []
  pts=child(original_item,'pts')
  if pts:points=[p[1:] for p in children(pts,'xy')]
  if original_item[0]=='rectangle':points=[child(original_item,'start')[1:],child(original_item,'end')[1:]]
  if not points or not all(x0-0.001<=float(p[0])<=x1+.001 and y0-.001<=float(p[1])<=y1+.001 for p in points):continue
  item=deepcopy(original_item);kind=item[0]
  # Remove only the discrete CC termination branches: TUSB320 provides internal Rd.
  if title=='USB-C connector':
   if kind=='symbol' and prop(item,'Reference') in ['R21','R22','#PWR036']:continue
   if kind=='wire' and any(float(p[1]) in [162.56,165.1] for p in points):continue
  if kind=='symbol':
   if child(item,'lib_name'):item.remove(child(item,'lib_name'))
   oldref=str(prop(item,'Reference'));newref=refmap.get(oldref)
   if oldref.startswith('#'):
    powercounter+=1;newref=('#FLG' if oldref.startswith('#FLG') else '#PWR')+str(powercounter)
   assert newref,(title,oldref)
   libid=str(child(item,'lib_id')[1]);child(item,'lib_id')[1]=Q(source_definition(libid))
   setprop(item,'Reference',newref)
   if newref in original:
    oldpart=original[newref]
    child(item,'uuid')[1]=child(oldpart,'uuid')[1]
    for fieldname in ['Footprint','Value','MPN','Datasheet']:
     if prop(oldpart,fieldname):setprop(item,fieldname,str(prop(oldpart,fieldname)))
    # Source battery bridge is mirrored relative to the initial generic symbol.
    # Keep the graphic and use the already-local bridged footprint.
   else:
    child(item,'uuid')[1]=uid()
   if oldref.startswith('#'):
    setprop(item,'Value',netnames.get(str(prop(item,'Value')),str(prop(item,'Value'))))
   if newref in ['BT1','L1','X1']:setprop(item,'Value',str(prop(original_item,'Value')))
   if newref=='C24':
    setprop(item,'Footprint',str(prop(original['C7'],'Footprint')));setprop(item,'MPN','GRM21BR61H106KE43L')
   if newref=='R40':
    setprop(item,'Footprint',str(prop(original['R13'],'Footprint')));setprop(item,'MPN','CRCW060310M0FKEA')
   # Preserve agreed QON pushbutton; source reed has identical endpoint spacing.
   if newref=='SW1':child(item,'lib_id')[1]=child(original['SW1'],'lib_id')[1]
   # An open schematic symbol would contradict the bridged Otii assembly footprint.
   if newref=='JP1':
    # Retain source placement/pin orientation but use the bridged variant drawing.
    lib=defs[str(child(item,'lib_id')[1])]
    lib[1]=Q('my_symbols:EB_Battery_Bridge');child(item,'lib_id')[1]=Q('my_symbols:EB_Battery_Bridge');defs[str(lib[1])]=lib
    for sub in children(lib,'symbol'):sub[1]=Q('EB_Battery_Bridge'+re.search(r'(_\d+_\d+)$',sub[1])[1])
    # Closing the bridge is an assembly instruction; source circle graphic is unchanged.
   if not oldref.startswith('#'):
    setprop(item,'Part Number',str(prop(item,'MPN')))
    if newref=='SW1':setprop(item,'Manufacturer','Panasonic')
    if newref in ['R5','C7','SW1']:
     setprop(item,'Description',str(prop(item,'Value'))+'; Ellora '+newref+'; source section adapted to the agreed power design.')
   inst=child(item,'instances')
   if inst:item.remove(inst)
   item.append(['instances',['project',Q('ellora'),['path',Q('/'+rootuuid),['reference',Q(newref)],['unit',child(item,'unit')[1]]]]])
   for pin in children(item,'pin'):
    if child(pin,'uuid'):child(pin,'uuid')[1]=uid()
   if not oldref.startswith('#'):
    actualnets={}
    for pin in pindefs(item):
     p=str(child(pin,'number')[1]);sn=sourcenets.get((oldref,p),'')
     if sn and not sn.startswith('unconnected-'):
      assert sn in netnames,(oldref,p,sn)
      actualnets[p]=netnames[sn]
    if title=='Programming header':
     actualnets={p:('+3V3_ESP' if n=='+3V3' else n) for p,n in actualnets.items()}
    manifest[newref]={'sheet':'ellora','section':section,'pins':sorted({str(child(p,'number')[1]) for p in pindefs(item)}),'footprint':str(prop(item,'Footprint')),'nets':actualnets}
    copied.add(newref);count+=1
  if kind in ['label','global_label']:
   item[1]=Q(netnames.get('/'+str(item[1]),netnames.get(str(item[1]),str(item[1]))))
  if kind!='symbol' and child(item,'uuid'):child(item,'uuid')[1]=uid()
  shift(item,dx,dy);items.append(item)
  if kind=='symbol':
   newref=str(prop(item,'Reference'));placed[newref]=item
   if newref in manifest:
    for pin,(point,pa) in endpoints(item).items():
     net=manifest[newref]['nets'].get(pin)
     if net and net!='GND':source_pin_labels.append((net,point))
   if title=='Programming header' and str(prop(item,'Value'))=='+3V3':
    # The local MCU branch is measured independently.
    key=source_definition('power:+3.3V');d=deepcopy(defs[key]);d[1]=Q('my_symbols:EB_3V3_ESP')
    setprop(d,'Value','+3V3_ESP')
    for sub in children(d,'symbol'):
     sub[1]=Q('EB_3V3_ESP'+re.search(r'(_\d+_\d+)$',sub[1])[1])
     for pin in children(sub,'pin'):child(pin,'name')[1]=Q('+3V3_ESP')
    defs[str(d[1])]=d;child(item,'lib_id')[1]=d[1];setprop(item,'Value','+3V3_ESP')
 # Assign stable names to source internal nets without redrawing their routing.
 # Select one position per net; source named labels already supply these where present.
 named=set()
 for net,point in source_pin_labels:
  if net not in named and net not in ['VBUS','VBAT','SYS','+3V3_ESP','BAT_CELL']:
   # Small unobtrusive labels adjacent to pins only where source uses autogenerated nets.
   source_generic=[sn for sn,nn in netnames.items() if nn==net and sn.startswith('Net-')]
   if source_generic:
    label(net,point)
    child(items[-1],'effects')[1][1][1:]=[.65,.65]
   named.add(net)
 copied_report.append({'section':title,'source_bounds':bounds,'translation_mm':[dx,dy],'physical_components':count})

# TUSB320 takes the two CC wires at their existing USB connector pin positions.
j1=placed['J1']
for pin,net in [('A5','CC1'),('B5','CC2')]:
 p=endpoints(j1)[pin][0];q=(p[0]+11.43,p[1]);wire(net,p,q);label(net,q)

# Newly drawn circuitry: conventional local wiring, labels only at section boundaries.
def put(ref,x,y,angle=0):
 s=deepcopy(original[ref]);a=child(s,'at');x=round(x/1.27)*1.27;y=round(y/1.27)*1.27
 angle=(360-angle)%360
 a[1:]=[round(x,4),round(y,4),angle]
 if child(s,'mirror'):s.remove(child(s,'mirror'))
 for p in children(s,'property'):
  pa=child(p,'at');pa[1:]=[x,y,0]
 sym=str(child(s,'lib_id')[1]).split(':')[-1]
 passive=sym in ['R','C','L','NTC','Measure_Link','SW_Push','TestPoint']
 if passive:
  if angle in [90,270]:positions=[(x,y-3.3),(x,y-1.7)]
  else:positions=[(x+3.3,y-1.3),(x+3.3,y+.5)]
 else:
  ys=[float(child(p,'at')[2]) for p in pindefs(s)];top=y-max(ys or [0]);positions=[(x,top-5.08),(x,top-2.54)]
 for name,pos in zip(['Reference','Value'],positions):
  p=next(p for p in children(s,'property') if p[1]==name);child(p,'at')[1:]=[*pos,90 if passive and angle in [90,270] else 0]
  p[p.index(child(p,'effects'))]=effects(.95,'left' if passive and angle==0 else None)
 if ref=='U4':
  for name,yy in [('Reference',y-16.51),('Value',y-13.97)]:
   p=next(p for p in children(s,'property') if p[1]==name);child(p,'at')[1:]=[x+22.86,yy,0]
 if ref=='H1':
  for name,yy in [('Reference',y-9.0),('Value',y-7.0)]:
   p=next(p for p in children(s,'property') if p[1]==name);child(p,'at')[1:]=[x,yy,0]
 # Keep compact package values readable; exact MPN remains in the MPN property/BOM.
 short={'L1':'1uH','L2':'0.47uH','JP2':'3V3 / Otii','JP3':'RAK / Otii','JP4':'SD / Otii','JP5':'ESP / Otii','J3':'RAK5146 SPI + GPS','U7':'ESP32-S3-WROOM-1-N16R8','J4':'DM3AT-SF-PEJM5'}
 if ref in short:setprop(s,'Value',short[ref])
 items.append(s);placed[ref]=s;return s

def P(ref,pin):return endpoints(placed[ref])[str(pin)][0]
def join(net,a,b,*via):
 pa=P(*a) if isinstance(a[0],str) else a;pb=P(*b) if isinstance(b[0],str) else b
 path=[pa,*via,pb]
 if not via and pa[0]!=pb[0] and pa[1]!=pb[1]:path=[pa,(pb[0],pa[1]),pb]
 wire(net,*path)
def named(net,ref,pin,dx=0,dy=-5.08):
 p=P(ref,pin);q=(round(p[0]+dx,4),round(p[1]+dy,4));wire(net,p,q);label(net,q)
def power(net,p):
 global powercounter
 powercounter+=1
 template='power:GND' if net=='GND' else 'power:+3.3V'
 key=source_definition(template)
 alias='PWR_'+re.sub('[^A-Za-z0-9]','_',net);libkey='my_symbols:'+alias
 if libkey not in defs:
  d=deepcopy(defs[key]);d[1]=Q(libkey);setprop(d,'Value',net)
  for sub in children(d,'symbol'):
   sub[1]=Q(alias+re.search(r'(_\d+_\d+)$',sub[1])[1])
   for pin in children(sub,'pin'):child(pin,'name')[1]=Q(net)
  defs[libkey]=d
 ref='#PWR'+str(powercounter)
 definition=defs[libkey]
 s=['symbol',['lib_id',Q(libkey)],['at',*p,0],['unit',1],['in_bom','yes'],['on_board','yes'],['dnp','no'],['uuid',uid()]]
 for original_prop in children(definition,'property'):
  v=deepcopy(original_prop);shift(v,0,0);a=child(v,'at');a[1]=round(float(a[1])+p[0],4);a[2]=round(float(a[2])+p[1],4)
  if v[1]=='Reference':v[2]=Q(ref)
  s.append(v)
 s.append(['instances',['project',Q('ellora'),['path',Q('/'+rootuuid),['reference',Q(ref)],['unit',1]]]])
 items.append(s)

def supply(net,ref,pin,dy):
 p=P(ref,pin);q=(p[0],round(p[1]+dy,4));wire(net,p,q);power(net,q)

# Extension below the copied charger: RC filter and profiling pads.
box('Charger startup limit / profiling',15.24,127,92.71,71.12)
put('R6',35.56,142.24,270);put('C9',49.53,152.4)
join('ILIM_RC',('R6','2'),('C9','1'))
named('CHG_ILIM','R6','1',-7.62,0);supply('GND','C9','2',3.81)
for r,x,n in [('TP1',66.04,'BAT_CELL'),('TP2',83.82,'VBAT'),('TP3',99.06,'GND')]:
 put(r,x,143.51);supply(n,r,'1',5.08 if n=='GND' else -5.08)
text('R5 = 25.5k: ~98 mA nominal USB startup.',19.05,169.0,.95)
text('Set IINDPM = 1 A only after source permission;\nthen clear EN_EXTILIM. Keep clamp at startup.\nOpen JP1 to insert Otii in series. Bridge at assembly.',19.05,180.34,.95)

box('TUSB320 / USB source current',118.11,104.14,160.02,93.98)
put('U2',173.99,146.05);put('R3',222.25,124.46);put('R4',144.78,151.13,270);put('C2',247.65,124.46)
supply('VBUS','R3','1',-5.08);join('CC_VBUS_DET',('R3','2'),('U2','4'),(222.25,138.43))
supply('+3V3','R4','1',-5.08);join('CC_EN_N',('R4','2'),('U2','11'))
supply('+3V3','C2','1',-5.08);supply('GND','C2','2',3.81)
text('Internal Rd; no external CC pull-downs or TVS.\nPORT = sink; ADDR = 0x60. Enable after 3V3 is valid\nfor 50 ms. Disable on battery. Poll both interrupt sources.\nDefault USB current: keep the charger startup clamp.',123.19,183.0,.95)

box('TPS63802 / 3.3 V buck-boost',288.29,83.82,191.77,114.3)
# A compact pin arrangement matching the signal flow of the source regulator block.
d=defs['my_symbols:TPS63802'];sub=child(d,'symbol')
for sub in children(d,'symbol'):
 for r in children(sub,'rectangle'):child(r,'start')[1:]=[-7.62,10.16];child(r,'end')[1:]=[7.62,-10.16]
 pinpos={'9':(-5.08,15.24,270),'7':(5.08,15.24,270),'10':(-12.7,7.62,0),'1':(-12.7,2.54,0),'2':(-12.7,-2.54,0),'3':(-2.54,-15.24,90),'8':(2.54,-15.24,90),'6':(12.7,7.62,180),'4':(12.7,2.54,180),'5':(12.7,-5.08,180)}
 for pin in children(sub,'pin'):child(pin,'at')[1:]=pinpos[str(child(pin,'number')[1])]
put('U4',350.52,132.08);put('L2',350.52,106.68,270);put('C10',304.8,137.16)
put('C11',414.02,137.16);put('C12',431.8,137.16);put('R9',393.7,137.16);put('R10',393.7,156.21);put('JP2',449.58,124.46)
join('BB_L1',('U4','9'),('L2','1'),(345.44,106.68));join('BB_L2',('U4','7'),('L2','2'),(355.6,106.68))
join('SYS',('C10','1'),('U4','10'),(304.8,124.46));join('SYS',('U4','1'),('U4','10'),(325.12,129.54),(325.12,124.46))
power('SYS',(304.8,124.46));supply('GND','C10','2',5.08)
join('+3V3_RAW',('U4','6'),('JP2','1'));join('+3V3_RAW',('C11','1'),('JP2','1'),(414.02,124.46));join('+3V3_RAW',('C12','1'),('JP2','1'),(431.8,124.46));join('+3V3_RAW',('R9','1'),('JP2','1'),(393.7,124.46))
join('BB_FB',('R9','2'),('R10','1'));join('BB_FB',('U4','4'),('R10','1'),(381.0,129.54),(381.0,146.05),(393.7,146.05))
for r,p in [('U4','2'),('U4','3'),('U4','8'),('C11','2'),('C12','2'),('R10','2')]:supply('GND',r,p,5.08)
supply('+3V3','JP2','2',-5.08)
put('R39',454.66,151.13);put('TP6',454.66,171.45)
supply('+3V3','R39','1',-5.08);join('BB_PG',('U4','5'),('R39','2'),(375.92,137.16),(375.92,166.37),(454.66,166.37));join('BB_PG',('R39','2'),('TP6','1'))
text('MODE low: power-save. JP2 measures the entire 3.3 V rail.',293.37,187.96,.95)

box('RAK / microSD power switches',490.22,35.56,140.97,88.9)
for r,jp,pull,x,en,net in [('U5','JP3','R11',520.7,'RAK_EN','+3V3_RAK'),('U6','JP4','R12',520.7,'SD_EN','+3V3_SD')]:
 y=55.88 if r=='U5' else 93.98
 put(r,x,y);put(jp,x+58.42,y-5.08);put(pull,x-15.24,y+19.05)
 # Keep the reused symbol's left-to-right VIN/VOUT arrangement.
 supply('+3V3',r,'A2',-5.08)
 join(net+'_SW',(r,'A1'),(jp,'1'))
 supply(net,jp,'2',-5.08);join(en,(r,'B2'),(pull,'1'));supply('GND',pull,'2',3.81);supply('GND',r,'B1',3.81)
text('IO high-Z before shutdown; QOD discharges outputs.',495.3,121.92,.95)

box('Reset / boot / USB presence',490.22,127,140.97,71.12)
for r,x,y,ang in [('R13',505.46,144.78,0),('C17',528.32,158.75,0),('SW2',551.18,153.67,0),('R14',576.58,144.78,0),('SW3',599.44,153.67,0),('R15',551.18,177.8,270),('R16',576.58,186.69,0),('C18',609.6,186.69,0)]:put(r,x,y,ang)
supply('+3V3','R13','1',-5.08);join('ESP_EN',('R13','2'),('C17','1'));join('ESP_EN',('SW2','1'),('C17','1'));supply('GND','C17','2',3.81);supply('GND','SW2','2',3.81)
supply('+3V3','R14','1',-5.08);join('ESP_BOOT',('R14','2'),('SW3','1'));supply('GND','SW3','2',3.81)
named('VBUS','R15','1',-7.62,0);join('VBUS_SENSE',('R15','2'),('R16','1'));join('VBUS_SENSE',('R16','1'),('C18','1'));supply('GND','R16','2',2.54);supply('GND','C18','2',2.54)

box('ESP32-S3 / native USB / dedicated buses',15.24,208.28,181.61,175.26)
put('U7',91.44,276.86);put('JP5',76.2,337.82);put('C13',91.44,351.79);put('C14',115.57,351.79)
supply('+3V3','JP5','1',-5.08);join('+3V3_ESP',('JP5','2'),('C13','1'),(91.44,337.82));join('+3V3_ESP',('C13','1'),('C14','1'));power('+3V3_ESP',(91.44,337.82))
for r in ['C13','C14']:supply('GND',r,'2',3.81)
put('R1',151.13,340.36,270);put('R2',151.13,350.52,270)
named('USB_DP_CONN','R1','1',-7.62,0);named('USB_DP','R1','2',7.62,0);named('USB_DM_CONN','R2','1',-7.62,0);named('USB_DM','R2','2',7.62,0)
text('GPIO35/36/37 reserved for octal PSRAM.\nGPIO3/45/46 straps left free. USB = GPIO19/20.\nSet RAK and SD interfaces high-Z before power-off.',20.32,372.11,.95)

box('RAK5146 SPI + GPS / switched domain',207.01,208.28,209.55,175.26)
put('J3',251.46,278.13);put('H1',246.38,363.22);put('TP5',304.8,363.22)
put('C19',294.64,229.87);put('C20',317.5,229.87)
join('+3V3_RAK',('C19','1'),('C20','1'));supply('+3V3_RAK','C19','1',-3.81)
for r in ['C19','C20']:supply('GND',r,'2',3.81)
for r,p in [('R17','45'),('R18','49'),('R19','51')]:
 y=P('J3',p)[1];put(r,309.88,y,90);join(manifest[r]['nets']['2'],('J3',p),(r,'2'))
put('R20',335.28,279.4);supply('+3V3_RAK','R20','1',-5.08)
join('RAK_CS_CARD',('R20','2'),('R19','2'),(335.28,289.56),(294.64,289.56),(294.64,P('R19','2')[1]))
put('U8',368.3,321.31);put('C21',403.86,319.0)
supply('+3V3','C21','1',-5.08);supply('GND','C21','2',3.81)
for r,x,n in [('R36',342.9,'GPS_SDA'),('R37',393.7,'GPS_SCL')]:
 put(r,x,293.37);supply('+3V3_RAK',r,'1',-5.08);named(n,r,'2',0,5.08)
for r,x,n in [('R21',335.28,'GPS_RESET_N'),('R22',360.68,'GPS_STANDBY_N'),('R23',388.62,'RAK_RESET')]:
 put(r,x,356.87)
 if r=='R23':named(n,r,'1',0,-5.08);supply('GND',r,'2',3.81)
 else:supply('+3V3_RAK',r,'1',-5.08);named(n,r,'2',0,5.08)
text('Antennas connect on the RAK card. U8 isolates GPS I2C.\nReserved card pins stay NC; H1 is the matching JAE latch.',212.09,378.46,.95)

box('microSD / dedicated SPI / switched pulls',426.72,208.28,204.47,130.81)
put('J4',579.12,266.7)
# Place series resistors inline with the actual connector pins.
for r,p in [('R24','5'),('R25','3'),('R26','2')]:
 y=P('J4',p)[1];put(r,487.68,y,270);join(manifest[r]['nets']['2'],(r,'2'),('J4',p))
for r,x,p in [('R27',501.65,'2'),('R28',514.35,'7'),('R29',527.05,'8'),('R30',539.75,'1')]:
 put(r,x,231.14);supply('+3V3_SD',r,'1',-5.08)
 a=P(r,'2');b=P('J4',p);via=(x,b[1]);wire(manifest[r]['nets']['2'],a,via,b)
put('C22',596.9,307.34);put('C23',614.68,307.34)
join('+3V3_SD',('C22','1'),('C23','1'));supply('+3V3_SD','C22','1',-3.81)
for r in ['C22','C23']:supply('GND',r,'2',3.81)
put('R38',449.58,304.8);put('TP4',476.25,304.8)
supply('+3V3_SD','R38','1',-5.08);join('SD_DETECT',('R38','2'),('TP4','1'))
text('Flush / unmount, disable drives and pulls, then SD_EN = 0.\nAll card pull-ups are supplied from the switched SD rail.',431.8,331.47,.95)

box('Management bus / expansion',426.72,345.44,204.47,38.1)
for r,x,n in [('R31',447.04,'I2C_SDA'),('R32',477.52,'I2C_SCL'),('R33',509.27,'PM_INT_N')]:
 put(r,x,361.95);supply('+3V3',r,'1',-5.08);named(n,r,'2',0,5.08)
put('J5',591.82,367.03)

# Remaining external signals receive short, plain labels, like elbrewtor's MCU.
for ref,s in placed.items():
 if ref in copied or ref.startswith('#'):continue
 done=set()
 for pin,(p,angle) in endpoints(s).items():
  if p in done:continue
  done.add(p);net=manifest[ref]['nets'].get(pin)
  if net is None:
   items.append(['no_connect',['at',*p],['uuid',uid()]])
  elif p not in connected:
   rad=math.radians(angle);q=(round(p[0]-3.81*math.cos(rad),4),round(p[1]+3.81*math.sin(rad),4))
   wire(net,p,q)
   if net=='GND' and angle==90:power(net,q)
   elif net.startswith('+') and angle==270:power(net,q)
   else:label(net,q,180 if angle in [0,90] else 0)

# Label each physically distinct new circuit, including named internal rails.
def onsegment(p,a,b):
 return ((a[0]==b[0]==p[0] and min(a[1],b[1])<=p[1]<=max(a[1],b[1])) or
         (a[1]==b[1]==p[1] and min(a[0],b[0])<=p[0]<=max(a[0],b[0])))
for net in sorted({w[0] for w in wires}):
 if net in ['GND','SYS','VBUS','VBAT','BAT_CELL','+3V3','+3V3_ESP','+3V3_RAK','+3V3_SD']:continue
 pending=[(a,b) for n,a,b in wires if n==net]
 while pending:
  group=[pending.pop()];changed=True
  while changed:
   changed=False
   for seg in pending[:]:
    if any(onsegment(seg[0],a,b) or onsegment(seg[1],a,b) or onsegment(a,*seg) or onsegment(b,*seg) for a,b in group):
     group.append(seg);pending.remove(seg);changed=True
  if any(n==net and any(onsegment(p,a,b) for a,b in group) for n,p in labels):continue
  horizontal=[(a,b) for a,b in group if a[1]==b[1]]
  if horizontal:
   a,b=max(horizontal,key=lambda v:abs(v[0][0]-v[1][0]));point=(min(a[0],b[0]),a[1]);label(net,point)
  else:label(net,group[0][0])
label('BAT_CELL',P('JP1','2'))

# Split new wires at their own branch points, then add junctions where appropriate.
allpoints={n:{p for nn,a,b in wires if nn==n for p in [a,b]} for n in {w[0] for w in wires}}
segments=set()
for net,a,b in wires:
 between=[]
 for p in allpoints[net]:
  if (a[0]==b[0]==p[0] and min(a[1],b[1])<=p[1]<=max(a[1],b[1])) or (a[1]==b[1]==p[1] and min(a[0],b[0])<=p[0]<=max(a[0],b[0])):between.append(p)
 between.sort()
 for p,q in zip(between,between[1:]):segments.add((net,p,q))
degrees={}
for net,a,b in sorted(segments):
 items.append(['wire',['pts',['xy',*a],['xy',*b]],['stroke',['width',0],['type','default']],['uuid',uid()]])
 for p in [a,b]:degrees[(net,p)]=degrees.get((net,p),0)+1
for (net,p),degree in degrees.items():
 if degree>=3:items.append(['junction',['at',*p],['diameter',0],['color',0,0,0,0],['uuid',uid()]])

box('Supply ERC flags',392.43,35.56,87.63,39.37)
# Original ERC supply flags, translated to already-labelled supply nets.
for oldflag in children(old,'symbol'):
 ref=str(prop(oldflag,'Reference'))
 if not ref.startswith('#FLG') or ref in ['#FLG01','#FLG02']:continue
 flag=deepcopy(oldflag);a=child(flag,'at');i=len([i for i in placed if i.startswith('#FLGOLD')]);p=(403.86+(i%3)*25.4,49.53+(i//3)*15.24);shift(flag,p[0]-float(a[1]),p[1]-float(a[2]))
 placed['#FLGOLD'+ref]=flag;items.append(flag)
 # Flag's only original connected pin is encoded in the manifest.
 net=manifest.get(ref,{}).get('nets',{}).get('1')
 if net:label(net,p)

assert all(ref in placed for ref in original if not ref.startswith('#')),sorted(set(original)-set(placed))
# New copied passives absent from the initial BOM.
keep={'version','generator','generator_version','uuid','title_block','sheet_instances'}
root=[old[0],*[deepcopy(v) for v in old[1:] if isinstance(v,list) and v[0] in keep],['paper',Q('User'),680,435]]
text('ELLORA  /  RAK5146 SPI + GPS HOST',15.24,17.78,3)
text('USB-C + protected Li-ion  |  ESP32-S3 module  |  switched RAK + microSD  |  copied elbrewtor sections',15.24,25.4,1.3)
used={str(child(s,'lib_id')[1]) for s in items if s[0]=='symbol'}
child(root,'version')[1]='20260306'
root.append(['lib_symbols',*[defs[k] for k in sorted(used)]]);root.extend(items)
(OUT/'ellora.kicad_sch').write_text(dumps(root)+'\n')
lib=parse((BEFORE/'kicad/my_symbols/ellora.kicad_sym').read_text())
existing={str(s[1]) for s in children(lib,'symbol')}
for key in sorted(used):
 name=key.split(':',1)[1]
 if name in existing:
  # TPS63802 was intentionally rearranged while retaining electrical pin identity.
  if name not in ['TPS63802','TPS2291L02']:continue
  lib=[v for v in lib if not(isinstance(v,list) and v[0]=='symbol' and v[1]==name)]
 d=deepcopy(defs[key]);d[1]=Q(name);lib.append(d)
(OUT/'my_symbols/ellora.kicad_sym').write_text(dumps(lib)+'\n')
# Power symbols are not part of the physical manifest, except the original flags.
(ROOT/'validation/component_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
with (ROOT/'docs/components.csv').open('w') as f:
 fields=['Reference','Value','MPN','Footprint','DNP','Sheet','Section'];writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader()
 for ref,s in placed.items():
  if ref.startswith('#'):continue
  writer.writerow(dict(zip(fields,[ref,prop(s,'Value'),prop(s,'MPN'),prop(s,'Footprint'),child(s,'dnp',['dnp','no'])[1]=='yes','ellora',manifest[ref]['section']])))
(ROOT/'validation/copied-sections.json').write_text(json.dumps(copied_report,indent=2)+'\n')
print('Copied 6 sections; placed',len([r for r in placed if not r.startswith('#')]),'physical components on one sheet. PCB untouched.')
