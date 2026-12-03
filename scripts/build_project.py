"""Build the Ellora schematic and portable project libraries. Never creates a PCB.

Requires KiCad 10's installed libraries and the sibling elbrewtor reference on
initial generation. Generated files themselves have no external dependencies.
"""
from pathlib import Path
from copy import deepcopy
from collections import Counter
import csv
import json
import math
import re
import shutil
import subprocess
import sys
import uuid
from kicad_sexpr import Q, parse, dumps, child, children, prop

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'kicad'
BASE = Path('/Applications/KiCad/KiCad.app/Contents/SharedSupport')
REF = ROOT.parent/'elbrewtor/kicad'
FP = OUT/'my_footprints.pretty'
MODELS = OUT/'my_3d_models'
SYMS = OUT/'my_symbols'
for d in [OUT, FP, MODELS, SYMS, ROOT/'validation', ROOT/'docs']:
    d.mkdir(exist_ok=True, parents=True)

def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'ellora/'+key))

def n(key,*args): return [key,*args]
def effects(size=1.0, justify=None, hide=False):
    a=n('effects',n('font',n('size',size,size)))
    if justify:a.append(n('justify',justify))
    if hide:a.append(n('hide','yes'))
    return a
def field(name,value,x=0,y=0,hide=True,size=1):
    return n('property',Q(name),Q(value),n('at',x,y,0),effects(size,'left' if name in ['Sheetname','Sheetfile'] else None,hide=hide))

reference=parse((REF/'elBrewtor.kicad_sch').read_text())
refdefs={s[1]:s for s in children(child(reference,'lib_symbols'),'symbol')}
refparts={prop(s,'Reference'):s for s in children(reference,'symbol')}
symbols={}
provenance=[]
footprints={}
components=[]

def envelope(name, boxes):
    """Dimensioned visualization envelope, explicitly not a manufacturer STEP."""
    path=MODELS/(name+'.wrl')
    lines=['#VRML V2.0 utf8','# Ellora simplified mechanical envelope; dimensions in mm via scale.']
    for center,size,color in boxes:
        c=' '.join(str(v/2.54) for v in center)
        s=' '.join(str(v/2.54) for v in size)
        co=' '.join(map(str,color))
        lines.append(f'Transform {{ translation {c} children [ Shape {{ appearance Appearance {{ material Material {{ diffuseColor {co} }} }} geometry Box {{ size {s} }} }} ] }}')
    path.write_text('\n'.join(lines)+'\n')
    return path.name

def local_fp(source, alias=None, fallback=None):
    if source in footprints:return footprints[source]
    lib,name=source.split(':',1)
    src=(REF/'my_footprints'/(name+'.kicad_mod')) if lib=='my_footprints' else BASE/'footprints'/(lib+'.pretty')/(name+'.kicad_mod')
    if not src.exists():raise FileNotFoundError(src)
    alias=alias or name
    text=src.read_text()
    text=re.sub(r'^(\((?:module|footprint)\s+)("[^"]+"|[^\s()]+)',lambda m:m[1]+json.dumps(alias),text,count=1)
    models=re.findall(r'\(model\s+("[^"]+"|[^\s()]+)',text)
    found=False
    for token in models:
        raw=token.strip('"')
        target=None
        if '${KIPRJMOD}' in raw:target=REF/raw.split('${KIPRJMOD}/',1)[1]
        elif re.search(r'\$\{KICAD\d+_3DMODEL_DIR\}',raw):target=BASE/'3dmodels'/re.sub(r'^\$\{[^}]+\}/','',raw)
        else:
            candidates=[REF/'my_3d_models'/Path(raw).name,BASE/'3dmodels'/Path(raw).name]
            target=next((p for p in candidates if p.exists()),None)
        if target and target.exists():
            dest=MODELS/(lib+'__'+target.name)
            shutil.copy2(target,dest)
            text=text.replace(token,json.dumps('${KIPRJMOD}/my_3d_models/'+dest.name))
            found=True
    if not found:
        # Drop missing vendor paths before attaching an honest local envelope.
        if models:
            parsed=parse(text)
            parsed=[a for a in parsed if not (isinstance(a,list) and a[0]=='model')]
            text=dumps(parsed)
        known={'XTAL_FC-135_EPS':'XTAL_FC-135_EPS.step'}
        if alias in known:
            model=known[alias];shutil.copy2(REF/'my_3d_models'/model,MODELS/model)
        else:
            model=envelope(alias+'_envelope',fallback or [((0,0,0.5),(2,2,1),(0.2,0.2,0.2))])
        text=text.rstrip()[:-1]+f'\n(model "${{KIPRJMOD}}/my_3d_models/{model}" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n)\n'
        provenance.append((alias,'elbrewtor STEP' if alias in known else 'Simplified VRML envelope; not manufacturer geometry'))
    else:provenance.append((alias,str(src)))
    (FP/(alias+'.kicad_mod')).write_text(text)
    footprints[source]='my_footprints:'+alias
    return footprints[source]

def custom_fp(name,pads,body,model,holes=()):
    w,h=body
    a=n('footprint',Q(name),n('version',20241229),n('generator',Q('ellora')),
        n('layer',Q('F.Cu')),n('attr','smd'),
        n('fp_text','reference',Q('REF**'),n('at',0,-h/2-1.5),n('layer',Q('F.SilkS')),effects()),
        n('fp_text','value',Q(name),n('at',0,h/2+1.5),n('layer',Q('F.Fab')),effects()),
        n('fp_rect',n('start',-w/2,-h/2),n('end',w/2,h/2),n('stroke',n('width',0.1),n('type','default')),n('fill','none'),n('layer',Q('F.Fab'))),
        n('fp_rect',n('start',-w/2-.5,-h/2-.5),n('end',w/2+.5,h/2+.5),n('stroke',n('width',0.05),n('type','default')),n('fill','none'),n('layer',Q('F.CrtYd'))))
    for num,x,y,pw,ph in pads:
        a.append(n('pad',Q(str(num)),'smd','roundrect',n('at',x,y),n('size',pw,ph),n('layers',Q('F.Cu'),Q('F.Paste'),Q('F.Mask')),n('roundrect_rratio',0.15)))
    for x,y,d in holes:
        a.append(n('pad',Q(''),'np_thru_hole','circle',n('at',x,y),n('size',d,d),n('drill',d),n('layers',Q('*.Cu'),Q('*.Mask'))))
    a.append(n('model',Q('${KIPRJMOD}/my_3d_models/'+model),n('offset',n('xyz',0,0,0)),n('scale',n('xyz',1,1,1)),n('rotate',n('xyz',0,0,0))))
    (FP/(name+'.kicad_mod')).write_text(dumps(a)+'\n')
    return 'my_footprints:'+name

def std(lib,name,alias=None):
    alias=alias or name
    if alias in symbols:return alias
    root=parse((BASE/'symbols'/(lib+'.kicad_sym')).read_text())
    defs={s[1]:s for s in children(root,'symbol')}
    def resolve(name):
        s=deepcopy(defs[name]);parent=child(s,'extends')
        if parent:
            p=resolve(parent[1]);p[1]=s[1]
            own={v[1]:v for v in children(s,'property')}
            p=[a for a in p if not (isinstance(a,list) and a[0]=='property' and a[1] in own)]
            p.extend(own.values());s=p
        return s
    s=resolve(name);old=s[1];s[1]=Q(alias)
    for sub in children(s,'symbol'):
        sub[1]=Q(alias+re.search(r'(_\d+_\d+)$',sub[1])[1])
    symbols[alias]=s
    return alias

def reuse(ref,alias):
    s=deepcopy(refdefs[child(refparts[ref],'lib_id')[1]])
    s[1]=Q(alias)
    for sub in children(s,'symbol'):sub[1]=Q(alias+re.search(r'(_\d+_\d+)$',sub[1])[1])
    symbols[alias]=s
    return alias

def block(name, left, right, width=25.4, pitch=2.54, ref='U'):
    """Pins: (number, name, electrical_type), listed top to bottom."""
    rows=max(len(left),len(right));height=(rows+1)*pitch
    s=n('symbol',Q(name),n('pin_names',n('offset',0.8)),n('in_bom','yes'),n('on_board','yes'),
        field('Reference',ref,0,height/2+3,False),field('Value',name,0,height/2+1,False),field('Footprint',''),field('Datasheet',''),
        n('symbol',Q(name+'_0_1'),n('rectangle',n('start',-width/2,height/2),n('end',width/2,-height/2),n('stroke',n('width',0.254),n('type','default')),n('fill',n('type','background')))))
    sub=n('symbol',Q(name+'_1_1'))
    for side,pins in [('L',left),('R',right)]:
        for i,(num,label,typ) in enumerate(pins):
            x=-(width/2+5.08) if side=='L' else width/2+5.08
            y=height/2-pitch*(i+1)
            sub.append(n('pin',typ,'line',n('at',x,y,0 if side=='L' else 180),n('length',5.08),
                n('name',Q(label),effects(1)),n('number',Q(str(num)),effects(0.9))))
    s.append(sub);symbols[name]=s;return name

std('Device','R_Small','R');std('Device','C_Small','C');std('Device','L','L')
std('Device','Crystal','Crystal');std('Device','Battery_Cell','Battery_Cell')
std('Device','Thermistor_NTC','NTC');std('Switch','SW_Push','SW_Push')
std('Jumper','SolderJumper_2_Bridged','Measure_Link')
std('Connector','TestPoint','TestPoint');std('Connector','Conn_01x02_Pin','Wire_2')
std('Connector','USB_C_Receptacle_USB2.0_16P','USB_C')
std('Connector','TC2030','TC2030')
std('RF_Module','ESP32-S3-WROOM-1','ESP32_S3')
std('Interface_USB','TUSB320','TUSB320I')
std('Connector','Micro_SD_Card_Det_Hirose_DM3AT','microSD')
reuse('U11','TPS2291L02');reuse('U4','TPD4E05U06');reuse('D1','LED_RG')
std('power','PWR_FLAG','PWR_FLAG')
block('BQ25628',[(18,'VBUS','power_in'),(17,'PMID','passive'),(4,'ILIM','passive'),(13,'SCL','input'),(12,'SDA','bidirectional'),(11,'INT_N','open_collector'),(14,'CE_N','input'),(10,'STAT','open_collector'),(3,'PMID_GD','open_collector')],
      [(16,'SW','passive'),(1,'BTST','passive'),(2,'REGN','passive'),(9,'SYS','power_out'),(8,'BAT','passive'),(5,'TS_BIAS','passive'),(6,'TS','passive'),(7,'QON_N','input'),(15,'GND','power_in')],width=30.48)
block('TPS63802',[(10,'VIN','power_in'),(1,'EN','input'),(2,'MODE','input'),(9,'L1','passive'),(3,'AGND','power_in')],
      [(6,'VOUT','power_out'),(4,'FB','input'),(5,'PG','open_collector'),(7,'L2','passive'),(8,'GND','power_in')])
block('GPS_I2C_SWITCH',[(1,'1A','passive'),(5,'2A','passive'),(7,'1C','input'),(3,'2C','input')],
      [(2,'1B','passive'),(6,'2B','passive'),(8,'VCC','power_in'),(4,'GND','power_in')],ref='U')
rak_power=[2,24,39,41,52]
rak_gnd=[4,9,15,18,21,26,27,29,34,35,37,40,43,50]
rak_names={19:'GPS_PPS',22:'SX1303_RESET',23:'GPS_RESET_N',25:'GPS_STANDBY_N',28:'SX1303_GPIO8',30:'GPS_SCL',31:'HOST_UART_TX',32:'GPS_SDA',33:'HOST_UART_RX',45:'SPI_SCK',47:'SPI_MISO',49:'SPI_MOSI',51:'SPI_CS_N'}
left=[(i,'3V3' if i in rak_power else 'GND' if i in rak_gnd else 'RESERVED_'+str(i),'passive') for i in range(1,53) if i not in rak_names]
left.extend([('MP1','SHIELD','passive'),('MP2','SHIELD','passive')])
right=[(i,label,'passive') for i,label in rak_names.items()]
block('RAK5146_SPI_GPS',left,right,width=35.56,pitch=2.54,ref='J')

# Portable physical library. All referenced models are copied or generated.
fpr=local_fp('Resistor_SMD:R_0603_1608Metric')
fpc=local_fp('Capacitor_SMD:C_0603_1608Metric')
fpc8=local_fp('Capacitor_SMD:C_0805_2012Metric')
fpusb=local_fp(prop(refparts['J1'],'Footprint'),fallback=[((0,0,1.6),(9,7,3.2),(.7,.7,.7))])
fpesd=local_fp(prop(refparts['U4'],'Footprint'))
fpbq=local_fp(prop(refparts['U1'],'Footprint'),fallback=[((0,0,.4),(2.5,3,.8),(.15,.15,.15))])
# Attach elbrewtor's manufacturer package STEP to its charger footprint.
for source,alias,model in [('my_footprints:RYK0018A-MFG','RYK0018A-MFG','RYK0018A.stp')]:
    shutil.copy2(REF/'my_3d_models'/model,MODELS/model)
    p=FP/(alias+'.kicad_mod');a=parse(p.read_text());a=[v for v in a if not(isinstance(v,list) and v[0]=='model')]
    a.append(n('model',Q('${KIPRJMOD}/my_3d_models/'+model),n('offset',n('xyz',0,0,0)),n('scale',n('xyz',1,1,1)),n('rotate',n('xyz',0,0,0))))
    p.write_text(dumps(a)+'\n')
fpsw=local_fp(prop(refparts['U11'],'Footprint'))
fpesp=local_fp('RF_Module:ESP32-S3-WROOM-1')
fptusb=local_fp('Package_DFN_QFN:Texas_X2QFN-12_1.6x1.6mm_P0.4mm',fallback=[((0,0,.2),(1.6,1.6,.4),(.15,.15,.15))])
fpsd=local_fp('Connector_Card:microSD_HC_Hirose_DM3AT-SF-PEJM5')
fpxtal=local_fp(prop(refparts['X1'],'Footprint'))
fpbat=local_fp(prop(refparts['BT1'],'Footprint'))
fpbutton=local_fp(prop(refparts['SW2'],'Footprint'),fallback=[((0,0,.325),(3.5,2.9,.65),(.5,.5,.5))])
fpdebug=local_fp(prop(refparts['J2'],'Footprint'),fallback=[((0,0,.02),(6,5,.04),(.8,.65,.1))])
fpntc=local_fp(prop(refparts['TH1'],'Footprint'),fallback=[((0,0,.02),(6,3,.04),(.8,.65,.1))])
fpled=local_fp(prop(refparts['D1'],'Footprint'))
fpl1=local_fp(prop(refparts['L1'],'Footprint'),fallback=[((0,0,.8),(2,1.6,1.6),(.25,.25,.25))])
shutil.copy2(REF/'my_3d_models'/'EVP-6AWD40.stp',MODELS/'EVP-6AWD40.stp')
fpj=local_fp('Jumper:SolderJumper-2_P1.3mm_Bridged_RoundedPad1.0x1.5mm',fallback=[((0,0,.02),(2.5,1.5,.04),(.8,.65,.1))])
fptp=local_fp('TestPoint:TestPoint_Pad_D1.5mm',fallback=[((0,0,.02),(1.5,1.5,.04),(.8,.65,.1))])
fpi2c=local_fp('Connector_JST:JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal')
fpgpssw=local_fp('Package_SO:VSSOP-8_2.3x2mm_P0.5mm')
regmodel=envelope('TPS63802_DLA0010A_envelope',[((0,0,.5),(2,3,1),(.16,.16,.16))])
regpads=[]
for i in range(5):regpads.append((i+1,-.9,-1+i*.5,.6,.25))
for i in range(5):
    num=10-i;regpads.append((num,.55 if num==8 else .75,-1+i*.5,1.3 if num==8 else .9,.25))
fpreg=custom_fp('TPS63802_DLA0010A',regpads,(2,3),regmodel)
indmodel=envelope('XFL4015_envelope',[((0,0,.8),(4,4,1.6),(.25,.25,.25))])
# Coilcraft document 769-2, 2026-03-10: 2.37 mm center pitch, 0.98 x 3.4 mm lands.
fpind=custom_fp('Coilcraft_XFL4015',[(1,-1.185,0,.98,3.4),(2,1.185,0,.98,3.4)],(4,4),indmodel)
socketmodel=envelope('JAE_MM60_E1_with_RAK5146_envelope',[
    ((0,0,2.95),(28.4,5.9,5.9),(.12,.12,.12)),
    ((0,24,5.9),(30,50.96,1),(.05,.35,.12)),
    ((0,26,8),(24,30,3.2),(.7,.7,.7))])
socketpads=[]
for i in range(26):
    xodd=.7+i*.8+(3.2 if i>=8 else 0)-12.5
    xeven=1.1+i*.8+(3.2 if i>=8 else 0)-12.5
    socketpads.extend([(2*i+1,xodd,2.1,.7,1.6),(2*i+2,xeven,-2,.7,1.6)])
socketpads.extend([('MP1',-14.65,1.8,2.3,3.2),('MP2',14.65,1.8,2.3,3.2)])
fprak=custom_fp('JAE_MM60-52B1-E1',socketpads,(29.7,6.5),socketmodel,[(-12.5,0,1.6),(12.5,0,1.1)])

class Sheet:
    def __init__(self,name,title,page,sheetid=None):
        self.name=name;self.title=title;self.page=page;self.sheetid=sheetid
        self.uuid=uid(name);self.items=[];self.used=set();self.count=0
    def text(self,text,x,y,size=1.15):
        self.items.append(n('text',Q(text),n('at',x,y,0),effects(size,'left'),n('uuid',Q(uid(self.name+'/text/'+str(len(self.items)))))))
    def section(self,title,x,y,w,h):
        self.items.append(n('rectangle',n('start',x,y),n('end',x+w,y+h),n('stroke',n('width',.254),n('type','default')),n('fill',n('type','none')),n('uuid',Q(uid(self.name+'/box/'+title)))))
        self.text(title,x+3,y+4,1.5)
    def wire(self,a,b):
        if a==b:return
        self.items.append(n('wire',n('pts',n('xy',*a),n('xy',*b)),n('stroke',n('width',0),n('type','default')),n('uuid',Q(uid(self.name+'/wire/'+str(len(self.items)))))))
    def label(self,net,at,angle=0):
        # Global labels intentionally make sheet crossings explicit and searchable.
        self.items.append(n('global_label',Q(net),n('shape','bidirectional'),n('at',*at,angle),effects(.95,'right' if angle==0 else 'left'),n('uuid',Q(uid(self.name+'/label/'+str(len(self.items))))),
            field('Intersheetrefs','${INTERSHEET_REFS}',*at,hide=True)))
    def part(self,sym,ref,value,x,y,fp='',nets=None,angle=0,dnp=False,mpn='',ds=''):
        # Every electrical endpoint uses the 50 mil connection grid.
        x=round(x/1.27)*1.27;y=round(y/1.27)*1.27
        self.used.add(sym);definition=symbols[sym]
        path='/'+uid('ellora')+('/'+self.sheetid if self.sheetid else '')
        s=n('symbol',n('lib_id',Q('my_symbols:'+sym)),n('at',x,y,angle),n('unit',1),n('in_bom','yes'),n('on_board','yes'),n('dnp','yes' if dnp else 'no'),n('uuid',Q(uid(ref))))
        # Place text above blocks, and to the right of passives.
        allpins=self.pindefs(sym)
        height=max([float(child(p,'at')[2]) for p in allpins]+[0])
        if sym in ['R','C','L','NTC','Battery_Cell','Crystal','Measure_Link','SW_Push','TestPoint']:
            rx,ry=x+3,y-1.8;vx,vy=x+3,y+.2
        elif sym=='microSD':
            rx,ry=x,y-20;vx,vy=x,y-18
        else:rx,ry=x,y-height-5;vx,vy=x,y-height-3
        if sym in ['ESP32_S3','TUSB320I']:
            rx,ry=x+33,y-height-7;vx,vy=x+33,y-height-5
        if sym=='LED_RG':
            rx,ry=x+18,y-7;vx,vy=x+18,y-5
        if sym in ['Crystal','Measure_Link']:
            rx,ry=x,y-6;vx,vy=x,y-4
        if sym=='TC2030':
            rx,ry=x+20,y-10;vx,vy=x+20,y-8
        s.extend([field('Reference',ref,rx,ry,False),field('Value',value,vx,vy,False),field('Footprint',fp,x,y),field('Datasheet',ds,x,y),field('MPN',mpn or value,x,y)])
        s.append(n('instances',n('project',Q('ellora'),n('path',Q(path),n('reference',Q(ref)),n('unit',1)))))
        for p in allpins:s.append(n('pin',Q(child(p,'number')[1]),n('uuid',Q(uid(ref+'/pin/'+child(p,'number')[1])))))
        self.items.append(s)
        part={'sheet':self,'ref':ref,'sym':sym,'x':x,'y':y,'angle':angle,'pins':{},'value':value,'fp':fp,'dnp':dnp,'mpn':mpn or value,'nets':nets or {}}
        for p in allpins:
            num=str(child(p,'number')[1]);at=child(p,'at');a=math.radians(angle)
            px,py=float(at[1]),float(at[2])
            point=(round(x+px*math.cos(a)+py*math.sin(a),4),round(y-py*math.cos(a)+px*math.sin(a),4))
            pa=(float(at[3])+angle)%360
            part['pins'][num]=(point,pa)
        components.append(part)
        if nets is not None:
            done=set()
            for num,(point,pa) in part['pins'].items():
                net=nets.get(num)
                if point in done:continue
                done.add(point)
                if net is None:
                    self.items.append(n('no_connect',n('at',*point),n('uuid',Q(uid(ref+'/nc/'+num)))))
                else:self.stub(point,pa,net)
        return part
    @staticmethod
    def pindefs(sym):
        out=[]
        for sub in children(symbols[sym],'symbol'):
            match=re.search(r'_(\d+)_(\d+)$',sub[1])
            if match and int(match[1]) in [0,1] and int(match[2]) in [0,1]:out.extend(children(sub,'pin'))
        return out
    def stub(self,point,pa,net,length=5.08):
        # Pin angle points into the symbol; extend in opposite direction.
        a=math.radians(pa)
        end=(round(point[0]-length*math.cos(a),4),round(point[1]+length*math.sin(a),4))
        self.wire(point,end)
        self.label(net,end,0 if pa in [0,90] else 180)
    def direct(self,net,pins,waypoints=()):
        """Replace selected labelled stubs by visible point-to-point wires."""
        endpoints=[]
        for ref,num in pins:
            p=next(p for p in components if p['ref']==ref)
            assert p['nets'][num]==net,(ref,num,net)
            point,pa=p['pins'][num];a=math.radians(pa)
            oldend=(round(point[0]-5.08*math.cos(a),4),round(point[1]+5.08*math.sin(a),4))
            filtered=[]
            for item in self.items:
                if item[0]=='wire':
                    pts=[tuple(map(float,v[1:])) for v in children(child(item,'pts'),'xy')]
                    if pts==[point,oldend]:continue
                if item[0]=='global_label' and item[1]==net:
                    at=tuple(map(float,child(item,'at')[1:3]))
                    if at==oldend:continue
                filtered.append(item)
            self.items=filtered;endpoints.append(point)
        path=[endpoints[0],*waypoints,endpoints[-1]]
        if not waypoints and endpoints[0][0]!=endpoints[-1][0] and endpoints[0][1]!=endpoints[-1][1]:
            # A safe local dogleg; callers use waypoints where other nets intervene.
            middle=round((endpoints[0][0]+endpoints[-1][0])/2/1.27)*1.27
            path=[endpoints[0],(middle,endpoints[0][1]),(middle,endpoints[-1][1]),endpoints[-1]]
        for a,b in zip(path,path[1:]):self.wire(a,b)
        self.label(net,path[0],0)
    def save(self):
        a=n('kicad_sch',n('version',20250114),n('generator',Q('eeschema')),n('generator_version',Q('10.0')),n('uuid',Q(self.uuid)),n('paper',Q('A4')),
            n('title_block',n('title',Q(self.title)),n('date',Q('2026-11-25')),n('rev',Q('A0')),n('company',Q('Ellora'))),
            n('lib_symbols',*[self.cached(k) for k in sorted(self.used)]),*self.items)
        if self.name=='ellora':a.append(n('sheet_instances',n('path',Q('/'),n('page',Q('1')))))
        (OUT/(self.name+'.kicad_sch')).write_text(dumps(a)+'\n')
    @staticmethod
    def cached(key):
        s=deepcopy(symbols[key]);s[1]=Q('my_symbols:'+key);return s

sheet_specs=[('usb','USB-C / current detection',2),('charger','Single-cell charger / battery',3),('power','3.3 V conversion / switched domains',4),('mcu','ESP32-S3 / clock / programming',5),('rak','RAK5146 SPI + GPS',6),('storage','microSD / expansion',7)]
sheets={name:Sheet(name,title,page,uid('sheet/'+name)) for name,title,page in sheet_specs}
counts=Counter()
def auto(prefix):counts[prefix]+=1;return prefix+str(counts[prefix])
def resistor(s,value,x,y,a,b,ref=None,dnp=False):
    code={'22R':'22R0','33R':'33R0','887k':'887K','100k':'100K','25.5k':'25K5','1.2k':'1K20','5.23k':'5K23','30.1k':'30K1','511k':'511K','91k':'91K0','10k':'10K0','47k':'47K0','5.1k':'5K10','1k':'1K00'}[value]
    return s.part('R',ref or auto('R'),value,x,y,fpr,{'1':a,'2':b},dnp=dnp,mpn='CRCW0603'+code+'FKEA')
def cap(s,value,x,y,net,ground='GND',ref=None):
    return s.part('C',ref or auto('C'),value,x,y,fpc8 if value.startswith(('10u','22u','47u')) else fpc,{'1':net,'2':ground},mpn={'100nF':'GRM188R71E104KA01D','1uF':'GRM188R71E105KA12D','10uF':'GRM21BR61H106KE43L','22uF':'GRM21BR61C226ME44L','47nF':'GRM188R71E473KA01D','4.7uF':'GRM188R61E475KE11D','330nF':'GRM188R71E334KA01D','18pF':'GRM1885C1H180JA01D','10nF':'GRM188R71E103KA01D'}[value])
def link(s,ref,value,x,y,a,b):return s.part('Measure_Link',ref,value,x,y,fpj,{'1':a,'2':b},mpn='PCB solder bridge')
def tp(s,ref,net,x,y):return s.part('TestPoint',ref,net,x,y,fptp,{'1':net},mpn='PCB test pad')

# USB: no external CC termination or CC ESD components, by explicit request.
s=sheets['usb'];s.section('01  USB-C connector / USB data ESD',12,12,270,88)
s.part('USB_C','J1','USB4110-GF-A',42,52,fpusb,{**{p:'GND' for p in ['A1','A12','B1','B12','SH']},**{p:'VBUS' for p in ['A4','A9','B4','B9']},'A5':'CC1','B5':'CC2','A6':'USB_DP_CONN','B6':'USB_DP_CONN','A7':'USB_DM_CONN','B7':'USB_DM_CONN'})
s.part('TPD4E05U06','U1','TPD4E05U06DQAR',125,53,fpesd,{'1':'USB_DP_CONN','2':'USB_DM_CONN','3':'GND','8':'GND'},mpn='TPD4E05U06DQAR')
resistor(s,'22R',204,45,'USB_DP_CONN','USB_DP',ref='R1');resistor(s,'22R',237,45,'USB_DM_CONN','USB_DM',ref='R2')
cap(s,'1uF',205,76,'VBUS',ref='C1')
s.text('CC1 / CC2 go directly to U2. No CC TVS or spare CC protection footprint.',20,92,1)
s.section('02  Type-C sink controller / 1 A permission',12,106,270,75)
s.part('TUSB320I','U2','TUSB320IRWBR',73,143,fptusb,{'1':'CC1','2':'CC2','3':'GND','4':'CC_VBUS_DET','5':'GND','6':'PM_INT_N','7':'I2C_SDA','8':'I2C_SCL','10':'GND','11':'CC_EN_N','12':'+3V3'},mpn='TUSB320IRWBR',ds='https://www.ti.com/lit/ds/symlink/tusb320.pdf')
resistor(s,'887k',135,127,'VBUS','CC_VBUS_DET',ref='R3')
resistor(s,'100k',175,127,'+3V3','CC_EN_N',ref='R4')
cap(s,'100nF',215,127,'+3V3',ref='C2')
s.text('Sink-only (PORT=GND), I2C address 0x60. CC internal Rd supports dead battery.',120,149,1)
s.text('ESP enables U2 after 3V3 valid for >=50 ms; disable on battery for low standby.',120,155,1)
s.text('Read 1.5 A / 3 A advertisement before raising charger IINDPM to 1 A.',120,161,1)
s.text('Shared active-low PM_INT_N: poll U2 and charger to identify source.',120,167,1)

# Charger and battery. Conservative ILIM enabled by default; software can bypass.
s=sheets['charger'];s.section('03  BQ25628 power path / USB startup clamp',12,12,270,93)
s.part('BQ25628','U3','BQ25628RYKR',77,56,fpbq,{'18':'VBUS','17':'CHG_PMID','4':'CHG_ILIM','13':'I2C_SCL','12':'I2C_SDA','11':'PM_INT_N','14':'GND','16':'CHG_SW','1':'CHG_BTST','2':'CHG_REGN','9':'SYS','8':'VBAT','5':'TS_BIAS','6':'BAT_TS','7':'QON_N','15':'GND'},ds='https://www.ti.com/lit/ds/symlink/bq25628.pdf')
cap(s,'47nF',141,34,'CHG_BTST','CHG_SW',ref='C3')
cap(s,'4.7uF',178,34,'CHG_REGN',ref='C4')
s.part('L','L1','1uH / DFE201612E',220,35,fpl1,{'1':'CHG_SW','2':'SYS'},mpn='DFE201612E-1R0M=P2')
cap(s,'10uF',139,71,'CHG_PMID',ref='C5');cap(s,'100nF',174,71,'CHG_PMID',ref='C6');cap(s,'22uF',209,71,'SYS',ref='C7');cap(s,'10uF',245,71,'VBAT',ref='C8')
s.text('CE_N tied low; set cell-specific charge current / 4.2 V limit in firmware.',20,92,1)
s.section('04  Input limit / thermistor / ship-mode wake',12,111,270,70)
resistor(s,'25.5k',35,136,'CHG_ILIM','GND',ref='R5')
resistor(s,'1.2k',72,136,'CHG_ILIM','ILIM_RC',ref='R6')
cap(s,'330nF',108,136,'ILIM_RC',ref='C9')
resistor(s,'5.23k',151,136,'TS_BIAS','BAT_TS',ref='R7')
resistor(s,'30.1k',187,136,'BAT_TS','GND',ref='R8')
s.part('NTC','TH1','103AT-4-70374',227,137,fpntc,{'1':'BAT_TS','2':'GND'},mpn='103AT-4-70374')
s.part('SW_Push','SW1','QON / POWER',46,167,fpbutton,{'1':'QON_N','2':'GND'},mpn='EVP-6AWD40')
s.text('R5: ~98 mA nominal startup; RC = TI-required low-current ILIM filter.',88,158,1)
s.text('Keep EN_EXTILIM=1 until USB permission; set IINDPM first, then bypass ILIM.',88,164,1)
s.text('Watchdog / register reset restores external clamp. Validate startup tolerance.',88,170,1)

# Power and switched domains; per-branch profiling links and explicit pull-downs.
s=sheets['power'];s.section('05  Single protected cell / whole-board measurement',12,12,270,45)
s.part('Battery_Cell','BT1','18650 / protected cell',37,36,fpbat,{'1':'BAT_CELL','2':'GND'},mpn='Keystone 1042')
link(s,'JP1','BATTERY / Otii',100,33,'BAT_CELL','VBAT');tp(s,'TP1','BAT_CELL',145,33);tp(s,'TP2','VBAT',180,33);tp(s,'TP3','GND',215,33)
s.text('Open JP1 for series current measurement. Otii may replace cell; use TP2 / TP3.',70,49,1)
s.section('06  TPS63802 / 3.3 V',12,63,270,63)
s.part('TPS63802','U4','TPS63802DLAR',65,96,fpreg,{'10':'SYS','1':'SYS','2':'GND','9':'BB_L1','3':'GND','6':'+3V3_RAW','4':'BB_FB','5':'BB_PG','7':'BB_L2','8':'GND'},ds='https://www.ti.com/lit/ds/symlink/tps63802.pdf')
s.part('L','L2','0.47uH / 5.4A',126,86,fpind,{'1':'BB_L1','2':'BB_L2'},mpn='XFL4015-471MEC')
cap(s,'10uF',164,86,'SYS',ref='C10');cap(s,'22uF',202,86,'+3V3_RAW',ref='C11');cap(s,'22uF',239,86,'+3V3_RAW',ref='C12')
resistor(s,'511k',128,113,'+3V3_RAW','BB_FB',ref='R9');resistor(s,'91k',164,113,'BB_FB','GND',ref='R10')
link(s,'JP2','3V3 / Otii',218,113,'+3V3_RAW','+3V3')
s.section('07  Independently switched RAK / microSD',12,132,270,49)
for ref,x,net,en,jp in [('U5',58,'+3V3_RAK','RAK_EN','JP3'),('U6',190,'+3V3_SD','SD_EN','JP4')]:
    raw=net+'_SW'
    s.part('TPS2291L02',ref,'TPS2291L02BYCJR',x,158,fpsw,{'A2':'+3V3','A1':raw,'B1':'GND','B2':en})
    link(s,jp,net+' / Otii',x+44,153,raw,net)
    resistor(s,'100k',x-28,167,en,'GND',ref='R11' if ref=='U5' else 'R12')
s.text('Do not cut power until IO is high-Z. QOD discharges output; switches are not current limiters.',19,177,.95)

# MCU GPIO budget deliberately excludes all three octal-PSRAM pins and straps.
s=sheets['mcu'];s.section('08  ESP32-S3 module / full interface allocation',12,12,130,169)
mcu_nets={'1':'GND','2':'+3V3_ESP','3':'ESP_EN','4':'I2C_SDA','5':'I2C_SCL','6':'SD_CS_N','7':'CC_EN_N','8':'XTAL32_P','9':'XTAL32_N','10':'GPS_HOST_TX','11':'GPS_HOST_RX','12':'RAK_EN','13':'USB_DM','14':'USB_DP','17':'SD_EN','18':'RAK_CS_N','19':'RAK_MOSI','20':'RAK_SCK','21':'RAK_MISO','22':'RAK_RESET','23':'GPS_PPS','24':'LED_RED','25':'LED_GREEN','27':'ESP_BOOT','31':'GPS_RESET_N','32':'GPS_STANDBY_N','33':'SD_SCK','34':'SD_MOSI','35':'SD_MISO','36':'UART_RX','37':'UART_TX','38':'PM_INT_N','39':'VBUS_SENSE','40':'GND','41':'GND'}
s.part('ESP32_S3','U7','ESP32-S3-WROOM-1-N16R8',76,62,fpesp,mcu_nets,ds='https://www.espressif.com/documentation/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf')
cap(s,'22uF',42,123,'+3V3_ESP',ref='C13');cap(s,'100nF',86,123,'+3V3_ESP',ref='C14')
link(s,'JP5','ESP32 / Otii',60,157,'+3V3','+3V3_ESP')
s.text('GPIO35/36/37 unavailable (N16R8 octal PSRAM).',20,172,1)
s.text('GPIO3/45/46 straps left free. USB uses GPIO19/20.',20,177,1)
s.section('09  RTC crystal / reset / boot recovery',149,12,133,87)
s.part('Crystal','X1','32.768kHz / FC-135',207,36,fpxtal,{'1':'XTAL32_P','2':'XTAL32_N'},mpn='FC-135 32.7680KA-A5')
cap(s,'18pF',177,57,'XTAL32_P',ref='C15');cap(s,'18pF',237,57,'XTAL32_N',ref='C16')
resistor(s,'10k',176,80,'+3V3','ESP_EN',ref='R13');cap(s,'1uF',224,80,'ESP_EN',ref='C17')
s.text('Crystal CL=12.5 pF; trim load capacitance after layout.',156,94,.95)
s.section('10  Programming / buttons / USB presence',149,105,133,76)
s.part('TC2030','J2','TC2030-NL',185,130,fpdebug,{'1':'+3V3_ESP','2':'UART_RX','3':'ESP_EN','4':'UART_TX','5':'GND','6':'ESP_BOOT'},mpn='TC2030-IDC-NL footprint')
resistor(s,'10k',242,127,'+3V3','ESP_BOOT',ref='R14')
s.part('SW_Push','SW2','RESET / DNP',178,151,fpbutton,{'1':'ESP_EN','2':'GND'},dnp=True,mpn='EVP-6AWD40')
s.part('SW_Push','SW3','BOOT / DNP',245,151,fpbutton,{'1':'ESP_BOOT','2':'GND'},dnp=True,mpn='EVP-6AWD40')
resistor(s,'100k',176,172,'VBUS','VBUS_SENSE',ref='R15');resistor(s,'100k',219,172,'VBUS_SENSE','GND',ref='R16');cap(s,'10nF',259,172,'VBUS_SENSE',ref='C18')

# RAK: the carrier is a socket, not a fake PCIe card-edge footprint.
s=sheets['rak'];s.section('11  RAK5146-215 / EU868 SPI + GPS socket',12,12,145,169)
raknets={str(i):'+3V3_RAK' for i in rak_power};raknets.update({str(i):'GND' for i in rak_gnd})
raknets.update({'19':'GPS_PPS','22':'RAK_RESET','23':'GPS_RESET_N','25':'GPS_STANDBY_N','28':'RAK_GPIO8','30':'GPS_SCL','31':'GPS_HOST_TX','32':'GPS_SDA','33':'GPS_HOST_RX','45':'RAK_SCK_CARD','47':'RAK_MISO','49':'RAK_MOSI_CARD','51':'RAK_CS_CARD'})
raknets.update({'MP1':'GND','MP2':'GND'})
s.part('RAK5146_SPI_GPS','J3','RAK5146-215 / MM60-52B1-E1',80,84,fprak,raknets,mpn='MM60-52B1-E1-R650',ds='https://docs.rakwireless.com/product-categories/wislink/rak5146/datasheet/')
s.text('SPI card only. Pins named RESERVED are intentionally no-connect.',20,169,.95)
s.text('LoRa / GNSS antennas connect to U.FL on the RAK card.',20,175,.95)
s.section('12  Switched rail / safe defaults / SPI damping',164,12,118,86)
cap(s,'22uF',189,34,'+3V3_RAK',ref='C19');cap(s,'100nF',246,34,'+3V3_RAK',ref='C20')
resistor(s,'33R',189,60,'RAK_SCK','RAK_SCK_CARD',ref='R17');resistor(s,'33R',247,60,'RAK_MOSI','RAK_MOSI_CARD',ref='R18')
resistor(s,'33R',189,82,'RAK_CS_N','RAK_CS_CARD',ref='R19');resistor(s,'47k',247,82,'+3V3_RAK','RAK_CS_CARD',ref='R20')
s.section('13  GPS I2C / default-state control',164,104,118,77)
# TI DCU pinout: 1=1A 2=1B 3=2C 4=GND 5=2A 6=2B 7=1C 8=VCC.
s.part('GPS_I2C_SWITCH','U8','SN74LVC2G66DCUR',224,130,fpgpssw,{'1':'I2C_SDA','2':'GPS_SDA','6':'GPS_SCL','5':'I2C_SCL','3':'RAK_EN','7':'RAK_EN','8':'+3V3','4':'GND'},mpn='SN74LVC2G66DCUR',ds='https://www.ti.com/lit/ds/symlink/sn74lvc2g66.pdf')
resistor(s,'10k',185,158,'+3V3_RAK','GPS_RESET_N',ref='R21');resistor(s,'10k',236,158,'+3V3_RAK','GPS_STANDBY_N',ref='R22')
resistor(s,'100k',210,173,'RAK_RESET','GND',ref='R23');cap(s,'100nF',258,173,'+3V3',ref='C21')
resistor(s,'5.1k',176,119,'+3V3_RAK','GPS_SDA',ref='R36')
resistor(s,'5.1k',268,119,'+3V3_RAK','GPS_SCL',ref='R37')
tp(s,'TP5','RAK_GPIO8',125,153)

# microSD and simple user interface.
s=sheets['storage'];s.section('14  microSD / switched pull-ups / dedicated SPI',12,12,270,93)
sdnets={'1':'SD_DAT2','2':'SD_CS_CARD','3':'SD_MOSI_CARD','4':'+3V3_SD','5':'SD_SCK_CARD','6':'GND','7':'SD_MISO','8':'SD_DAT1','9':'GND','10':'SD_DETECT','SH':'GND'}
# Pin names are inherited from KiCad's Hirose-specific SD socket symbol.
s.part('microSD','J4','DM3AT-SF-PEJM5',73,53,fpsd,sdnets,mpn='DM3AT-SF-PEJM5')
resistor(s,'33R',146,33,'SD_SCK','SD_SCK_CARD',ref='R24');resistor(s,'33R',189,33,'SD_MOSI','SD_MOSI_CARD',ref='R25');resistor(s,'33R',235,33,'SD_CS_N','SD_CS_CARD',ref='R26')
for ref,x,net in [('R27',145,'SD_CS_CARD'),('R28',188,'SD_MISO'),('R29',231,'SD_DAT1')]:resistor(s,'47k',x,61,'+3V3_SD',net,ref=ref)
resistor(s,'47k',145,86,'+3V3_SD','SD_DAT2',ref='R30');cap(s,'22uF',188,86,'+3V3_SD',ref='C22');cap(s,'100nF',231,86,'+3V3_SD',ref='C23')
s.section('15  Shared management bus / LED / expansion',12,111,270,70)
resistor(s,'5.1k',35,136,'+3V3','I2C_SDA',ref='R31');resistor(s,'5.1k',78,136,'+3V3','I2C_SCL',ref='R32');resistor(s,'10k',121,136,'+3V3','PM_INT_N',ref='R33')
reuse('J3','Expansion4')
s.part('Expansion4','J5','JST-SH I2C',237,139,fpi2c,{'1':'GND','2':'+3V3','3':'I2C_SDA','4':'I2C_SCL','MP':'GND'},mpn='SM04B-SRSS-TB(LF)(SN)')
s.part('LED_RG','D1','150066RV54050',176,161,fpled,{'1':'LED_GREEN','2':'LED_GREEN_A','3':'LED_RED_A','4':'LED_RED'},mpn='150066RV54050')
resistor(s,'1k',123,168,'+3V3','LED_GREEN_A',ref='R34');resistor(s,'1k',231,168,'+3V3','LED_RED_A',ref='R35')
s.text('SD: flush + unmount, disable pulls / drive, then SD_EN=0. No signal pull-up to always-on rail.',20,99,.95)
tp(s,'TP4','SD_DETECT',104,80)
resistor(s,'47k',258,86,'+3V3_SD','SD_DETECT',ref='R38')
tp(sheets['power'],'TP6','BB_PG',104,113)
resistor(sheets['power'],'100k',97,79,'+3V3','BB_PG',ref='R39')

# Power intent flags: accurately mark supplies coming through passive jumpers/switches.
for ref,net,x,y,sh in [('#FLG01','VBUS',257,90,'usb'),('#FLG02','GND',270,90,'usb'),('#FLG03','VBAT',254,49,'power'),('#FLG04','+3V3',270,119,'power'),('#FLG05','+3V3_RAK',153,178,'rak'),('#FLG06','+3V3_SD',269,99,'storage'),('#FLG07','+3V3_ESP',134,174,'mcu')]:
    sheets[sh].part('PWR_FLAG',ref,'PWR_FLAG',x,y,'',{'1':net})

# Visible local wiring joins matching connector contacts and passive networks;
# global labels are reserved for sheet crossings and circuit-to-circuit links.
for sh,net,pins in [
    ('usb','USB_DP_CONN',[('J1','A6'),('J1','B6')]),
    ('usb','USB_DM_CONN',[('J1','A7'),('J1','B7')]),
    ('charger','CHG_PMID',[('C5','1'),('C6','1')]),
    ('charger','GND',[('C5','2'),('C6','2')]),
    ('charger','ILIM_RC',[('R6','2'),('C9','1')]),
    ('power','+3V3_RAW',[('C11','1'),('C12','1')]),
    ('power','GND',[('C11','2'),('C12','2')]),
    ('mcu','+3V3_ESP',[('C13','1'),('C14','1')]),
    ('mcu','GND',[('C13','2'),('C14','2')]),
    ('mcu','ESP_EN',[('R13','2'),('C17','1')]),
    ('mcu','VBUS_SENSE',[('R16','1'),('C18','1')]),
    ('mcu','GND',[('R16','2'),('C18','2')]),
    ('rak','+3V3_RAK',[('C19','1'),('C20','1')]),
    ('rak','GND',[('C19','2'),('C20','2')]),
    ('storage','+3V3_SD',[('C22','1'),('C23','1')]),
    ('storage','GND',[('C22','2'),('C23','2')]),
]:
    sheets[sh].direct(net,pins)

# The small custom worksheet leaves the full lower circuit row usable.
(OUT/'ellora.kicad_wks').write_text('''(page_layout
 (setup (textsize 1.2 1.2) (linewidth 0.15) (textlinewidth 0.15)
  (left_margin 10) (right_margin 10) (top_margin 10) (bottom_margin 10))
 (rect (name "Frame") (start 0 0 ltcorner) (end 0 0 rbcorner) (linewidth 0.15))
 (tbtext "ELLORA | ${TITLE} | Rev ${REVISION} | ${ISSUE_DATE} | ${#}/${##}"
  (name "Footer") (pos 2 3 lbcorner) (font (size 1.2 1.2)) (justify left bottom)))\n''')

# Project entry sheet: six navigable functional sections, intentionally no PCB.
top=Sheet('ellora','Ellora - battery / USB RAK5146 carrier',1)
top.uuid=uid('ellora')
top.text('ELLORA  /  RAK5146 SPI + GPS HOST',17,19,2.4)
top.text('ESP32-S3 module  |  USB-C host interface  |  single Li-ion cell  |  switched microSD',17,27,1.3)
for idx,(name,title,page) in enumerate(sheet_specs):
    col=idx%3;row=idx//3;x=18+col*91;y=44+row*56
    sheet=n('sheet',n('at',x,y),n('size',80,42),n('fields_autoplaced','yes'),n('stroke',n('width',.254),n('type','default')),n('fill',n('color',0,0,0,0)),n('uuid',Q(uid('sheet/'+name))),
        field('Sheetname',title,x,y-2,False,1.2),field('Sheetfile',name+'.kicad_sch',x,y+44,False,1),
        n('instances',n('project',Q('ellora'),n('path',Q('/'+top.uuid),n('page',Q(str(page)))))))
    top.items.append(sheet)
    top.text(['USB data / Type-C permission','BQ25628 / battery temperature','TPS63802 / two TPS2291L02','N16R8 / RTC / TC2030','EU868 / SPI / UART / PPS','DM3AT / dedicated SPI'][idx],x+4,y+11,1)
top.text('POWER: USB / battery -> BQ25628 SYS -> TPS63802 3.3 V -> ESP32 + switched RAK / SD',18,159,1.15)
top.text('All sheet crossings use named global nets. JP1-JP5 are bridged measurement links.',18,166,1.1)
top.text('Draft A0: validate startup / inrush / USB current policy before PCB release.',18,173,1.1)
for p in components:
    if p['fp']:
        definition=symbols[p['sym']]
        f=next((v for v in children(definition,'property') if v[1]=='Footprint'),None)
        if f:f[2]=Q(p['fp'])
for sh in [top,*sheets.values()]:sh.save()

# A proper project-local symbol library table (the URI points to a file, not a directory).
(SYMS/'ellora.kicad_sym').write_text(dumps(n('kicad_symbol_lib',n('version',20241209),n('generator',Q('kicad_symbol_editor')),*symbols.values()))+'\n')
(OUT/'sym-lib-table').write_text('(sym_lib_table (version 7) (lib (name "my_symbols") (type "KiCad") (uri "${KIPRJMOD}/my_symbols/ellora.kicad_sym") (options "") (descr "Portable Ellora symbols")))\n')
(OUT/'fp-lib-table').write_text('(fp_lib_table (version 7) (lib (name "my_footprints") (type "KiCad") (uri "${KIPRJMOD}/my_footprints.pretty") (options "") (descr "Portable Ellora footprints")))\n')
(OUT/'ellora.kicad_pro').write_text(json.dumps({'meta':{'filename':'ellora.kicad_pro','version':3},'text_variables':{'PROJECT':'Ellora','REVISION':'A0'},'schematic':{'meta':{'version':1},'page_layout_descr_file':'${KIPRJMOD}/ellora.kicad_wks','drawing':{'default_line_thickness':6,'default_text_size':45,'label_size_ratio':0.25,'pin_symbol_size':0},'annotate_start_num':0,'legacy_lib_dir':'','legacy_lib_list':[]},'erc':{'meta':{'version':0},'erc_exclusions':[],'rule_severities':{}}},indent=2)+'\n')
with (ROOT/'docs/components.csv').open('w') as f:
    w=csv.writer(f);w.writerow(['Reference','Value','MPN','Footprint','DNP','Sheet'])
    for p in components:
        if not p['ref'].startswith('#'):w.writerow([p['ref'],p['value'],p['mpn'],p['fp'],p['dnp'],p['sheet'].name])
(ROOT/'docs/library-provenance.json').write_text(json.dumps(provenance,indent=2)+'\n')
# Machine-readable intended connectivity supports independent exported-netlist checks.
intended={}
for p in components:
    intended[p['ref']]={'sheet':p['sheet'].name,'pins':sorted(p['pins']),'footprint':p['fp'],'nets':p['nets']}
(ROOT/'validation/component_manifest.json').write_text(json.dumps(intended,indent=2)+'\n')
subprocess.run([sys.executable,str(ROOT/'scripts/flatten_project.py')],check=True)
subprocess.run([sys.executable,str(ROOT/'scripts/add_rak_retention.py')],check=True)
print(f'Created {len(components)} symbols on one schematic sheet; {len(list(FP.glob("*.kicad_mod")))} local footprints.')
