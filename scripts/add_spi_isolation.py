"""Replace U8 and isolate all four RAK SPI lines; preserve PCB and existing layout."""
from pathlib import Path
from copy import deepcopy
import csv,json,math,re,uuid
from kicad_sexpr import Q,parse,dumps,child,children,prop
ROOT=Path(__file__).resolve().parents[1];K=ROOT/'kicad';path=K/'ellora.kicad_sch';sch=parse(path.read_text());board=(K/'ellora.kicad_pcb').read_bytes()
parts={str(prop(s,'Reference')):s for s in children(sch,'symbol')};assert 'U11' not in parts,'SPI isolation already exists'
manifestp=ROOT/'validation/component_manifest.json';m=json.loads(manifestp.read_text());root=str(child(sch,'uuid')[1])
mpn='TS5A23166DCUR';key='my_symbols:TS5A23166';ds='https://www.ti.com/lit/ds/symlink/ts5a23166.pdf'
def uid(k):return Q(str(uuid.uuid5(uuid.NAMESPACE_URL,'ellora/spi-isolation/'+k)))
def setprop(s,n,v):
 p=next((p for p in children(s,'property') if p[1]==n),None)
 if p:p[2]=Q(v)
 else:s.append(['property',Q(n),Q(v),['at',0,0,0],['hide','yes'],['effects',['font',['size',1,1]]]])
def shift(s,dx,dy):
 for n in [s,*children(s,'property')]:
  a=child(n,'at')
  if a:a[1]=round(float(a[1])+dx,4);a[2]=round(float(a[2])+dy,4)
 return s
cached=child(sch,'lib_symbols');oldkey=str(child(parts['U8'],'lib_id')[1]);d=deepcopy(next(d for d in children(cached,'symbol') if d[1]==oldkey));d[1]=Q(key)
for sub in children(d,'symbol'):
 sub[1]=Q('TS5A23166'+re.search(r'(_\d+_\d+)$',sub[1])[1])
 for p in children(sub,'pin'):child(p,'name')[1]=Q({'1':'NO1','2':'COM1','3':'IN2','4':'GND','5':'NO2','6':'COM2','7':'IN1','8':'V+'}[str(child(p,'number')[1])])
for n,v in [('Value',mpn),('Footprint',str(prop(parts['U8'],'Footprint'))),('Datasheet',ds),('Description','Dual active-high SPST switch; DCU pin compatible; 3.3V GPS I2C/SPI isolation')]:setprop(d,n,v)
cached.append(d)
u8=parts['U8'];child(u8,'lib_id')[1]=Q(key)
for n,v in [('Value',mpn),('MPN',mpn),('Datasheet',ds),('Part Number',mpn),('Manufacturer','Texas Instruments')]:setprop(u8,n,v)
# Existing host-to-card damping resistors now follow the isolation switches.
for l in children(sch,'label'):
 a=child(l,'at');x,y=map(float,a[1:3])
 if 280<x<350 and 240<y<265:
  if l[1] in ['RAK_SCK','RAK_MOSI','RAK_CS_N']:l[1]=Q({'RAK_SCK':'RAK_SCK_ISO','RAK_MOSI':'RAK_MOSI_ISO','RAK_CS_N':'RAK_CS_ISO'}[str(l[1])])
 if l[1]=='RAK_MISO' and 260<x<290 and 240<y<265:l[1]=Q('RAK_MISO_CARD')
for ref,net in [('R17','RAK_SCK_ISO'),('R18','RAK_MOSI_ISO'),('R19','RAK_CS_ISO')]:m[ref]['nets']['1']=net
m['J3']['nets']['47']='RAK_MISO_CARD'

def label(net,p,angle,k):sch.append(['label',Q(net),['at',*p,angle],['effects',['font',['size',.95,.95]],['justify','left' if angle==0 else 'right','bottom']],['uuid',uid(k)]])
def wire(a,b,k):sch.append(['wire',['pts',['xy',*a],['xy',*b]],['stroke',['width',0],['type','default']],['uuid',uid(k)]])
def clone(ref,template,x,y,nets):
 s=deepcopy(template);a=child(s,'at');shift(s,x-float(a[1]),y-float(a[2]));child(s,'uuid')[1]=uid(ref);setprop(s,'Reference',ref)
 for p in children(s,'pin'):child(p,'uuid')[1]=uid(ref+'/pin/'+str(p[1]))
 inst=child(s,'instances');s.remove(inst);s.append(['instances',['project',Q('ellora'),['path',Q('/'+root),['reference',Q(ref)],['unit',1]]]])
 sch.append(s);parts[ref]=s;m[ref]={'sheet':'ellora','section':'rak_isolation','pins':sorted(nets),'footprint':str(prop(s,'Footprint')),'nets':nets};return s

def pinpoints(s):
 x,y,ang=map(float,child(s,'at')[1:]);assert ang==0
 points={}
 for sub in children(d,'symbol'):
  for p in children(sub,'pin'):
   a=child(p,'at');points[str(child(p,'number')[1])]=((round(x+float(a[1]),4),round(y-float(a[2]),4)),int(float(a[3])))
 return points

for ref,x,nets,cap,cx in [
 ('U11',317.5,{'1':'RAK_SCK','2':'RAK_SCK_ISO','5':'RAK_MOSI','6':'RAK_MOSI_ISO'},'C28',386.08),
 ('U12',467.36,{'1':'RAK_CS_N','2':'RAK_CS_ISO','5':'RAK_MISO','6':'RAK_MISO_CARD'},'C29',535.94)]:
 nets={**nets,'3':'RAK_EN','7':'RAK_EN','8':'+3V3','4':'GND'}
 s=clone(ref,u8,x,416.56,nets)
 for name,yy in [('Reference',403.86),('Value',406.4)]:
  f=next(f for f in children(s,'property') if f[1]==name);child(f,'at')[1:]=[x,yy,0]
 points=pinpoints(s)
 for num,(p,a) in points.items():
  if num=='8':continue
  q=(round(p[0]+(-3.81 if a==0 else 3.81),4),p[1]);wire(p,q,ref+'/'+num+'/wire');label(nets[num],q,180 if a==0 else 0,ref+'/'+num+'/label')
 c=clone(cap,parts['C21'],cx,421.64,{'1':'+3V3','2':'GND'})
 # C_Small pin spacing is 2.54mm from center; supply bus stays above both capacitor pads.
 top=(cx,419.1);bottom=(cx,424.18);v=points['8'][0];junction=(cx,v[1]);wire(v,junction,ref+'/vcc');wire(junction,top,cap+'/top');label('+3V3',junction,0,cap+'/vcc-label')
 end=(cx,429.26);wire(bottom,end,cap+'/ground');label('GND',end,0,cap+'/gnd-label')
sch.append(['rectangle',['start',267.97,393.7],['end',554.99,445.77],['stroke',['width',.254],['type','default']],['fill',['type','none']],['uuid',uid('section')]])
sch.append(['text',Q('RAK SPI isolation / TS5A23166'),['at',269.24,396.24,0],['effects',['font',['size',1.5,1.5]],['justify','left']],['uuid',uid('title')]])
sch.append(['text',Q('Both switches follow RAK_EN. Supply from always-on +3V3.\nSPI IO high-Z during power ramp; GPS UART / controls still require safe GPIO states.'),['at',270.51,439.42,0],['effects',['font',['size',.95,.95]],['justify','left']],['uuid',uid('note')]])
path.write_text(dumps(sch)+'\n')
libp=K/'my_symbols/ellora.kicad_sym';lib=parse(libp.read_text());ld=deepcopy(d);ld[1]=Q('TS5A23166');lib.append(ld);libp.write_text(dumps(lib)+'\n')
manifestp.write_text(json.dumps(m,indent=2)+'\n')
p=ROOT/'docs/components.csv'
with p.open() as f:r=csv.DictReader(f);fields=r.fieldnames;rows=list(r)
for row in rows:
 if row['Reference']=='U8':row.update(Value=mpn,MPN=mpn)
for ref in ['U11','U12','C28','C29']:
 s=parts[ref];rows.append(dict(zip(fields,[ref,prop(s,'Value'),prop(s,'MPN'),prop(s,'Footprint'),False,'ellora','rak_isolation'])))
with p.open('w') as f:w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
assert (K/'ellora.kicad_pcb').read_bytes()==board
print('U8 replaced; U11/U12 isolate four SPI lines. Existing footprints/models reused. PCB unchanged.')
