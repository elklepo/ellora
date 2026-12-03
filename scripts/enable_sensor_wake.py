"""Wire both sensor wake sources using existing RTC GPIOs; leave the PCB alone.

Run once after add_sensors.py; refuses a different GPIO1 assignment.
"""
import csv,json,uuid
from pathlib import Path
from kicad_sexpr import Q,parse,dumps,child,children,prop
ROOT=Path(__file__).resolve().parents[1];p=ROOT/'kicad/ellora.kicad_sch';sch=parse(p.read_text())
mp=ROOT/'validation/component_manifest.json';manifest=json.loads(mp.read_text())
assert manifest['U7']['nets']['39']=='VBUS_SENSE','GPIO1 no longer has the expected pre-change assignment'
board=ROOT/'kicad/ellora.kicad_pcb';before=board.read_bytes()
removed={'R15','R16','C18'};kept=[]
for item in sch:
 if not isinstance(item,list):kept.append(item);continue
 a=child(item,'at');points=[a[1:3]] if a else []
 if child(item,'pts'):points=[n[1:] for n in children(child(item,'pts'),'xy')]
 # Only the former divider circuit in the bottom of the reset/boot section.
 in_divider=points and all(490.22<=float(x)<=631.19 and 169<=float(y)<=198.12 for x,y in points)
 if item[0] in ['symbol','wire','label','junction','no_connect'] and in_divider:continue
 if item[0]=='symbol' and prop(item,'Reference') in removed:continue
 if item[0]=='label':
  if item[1]=='VBUS_SENSE':item[1]=Q('ACCEL_INT')
  if item[1]=='TEMP_INT':item[1]=Q('PM_INT_N')
 if item[0]=='symbol':
  ref=str(prop(item,'Reference'))
  if ref=='R42':child(item,'dnp')[1]='yes'
  if ref=='TP8':next(n for n in children(item,'property') if n[1]=='Value')[2]=Q('TEMP / PM_INT_N')
 if item[0]=='text':
  if item[1]=='Reset / boot / USB presence':item[1]=Q('Reset / boot')
  if str(item[1]).startswith('I2C polling; interrupt pads reserved.'):
   item[1]=Q('GPIO1: accel wake (active-low push-pull).\nGPIO2: shared TEMP / charger / CC wake.\nR41 / R42 DNP; PM_INT_N uses R33 pull-up.');child(item,'at')[2]=439.42
  if str(item[1]).startswith('Shared active-low PM_INT_N'):
   item[1]=Q('Shared PM_INT_N: read charger, CC controller and TMP117 status.')
 kept.append(item)
sch=kept
for k in removed:manifest.pop(k)
manifest['U7']['nets']['39']='ACCEL_INT'
for ref,pin in [('U9','3'),('TP8','1'),('R42','2')]:manifest[ref]['nets'][pin]='PM_INT_N'
text='USB presence: BQ25628 I2C status / interrupt.\nGPIO1 reassigned to accelerometer wake.\nNo dedicated VBUS divider or extra IO expander.'
sch.append(['text',Q(text),['at',495.3,182.88,0],['effects',['font',['size',1,1]],['justify','left']],['uuid',Q(str(uuid.uuid5(uuid.NAMESPACE_URL,'ellora/sensor-wake/usb-note')))]])
p.write_text(dumps(sch)+'\n');mp.write_text(json.dumps(manifest,indent=2)+'\n')
bom=ROOT/'docs/components.csv'
with bom.open() as f:r=csv.DictReader(f);fields=r.fieldnames;rows=list(r)
rows=[r for r in rows if r['Reference'] not in removed]
for r in rows:
 if r['Reference']=='R42':r['DNP']='True'
 if r['Reference']=='TP8':r['Value']='TEMP / PM_INT_N'
with bom.open('w') as f:w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
assert board.read_bytes()==before
report={'gpio1':{'module_pin':39,'net':'ACCEL_INT','rtc_gpio':1,'source':'BMA400 INT1','mode':'active-low, latched, push-pull; R41 DNP'},
 'gpio2':{'module_pin':38,'net':'PM_INT_N','rtc_gpio':2,'sources':['TMP117 ALERT','BQ25628 INT','TUSB320 INT_N'],'mode':'open-drain wired-OR; R33 populated, R42 DNP'},
 'wake':'EXT1 ANY_LOW, RTC GPIO1 and GPIO2','removed_components':sorted(removed),
 'vbus_detection':'BQ25628 REG0x1E VBUS_STAT and REG0x21 VBUS_FLAG; VBUS_MASK=0',
 'new_ics':0,'strap_pins_used':[],'pcb_unchanged':True,'status':'file/connectivity validated; firmware and hardware wake tests still required'}
(ROOT/'validation/sensor-wake-check.json').write_text(json.dumps(report,indent=2)+'\n')
print('GPIO1 = accelerometer wake; GPIO2 = shared temperature/PM wake. Removed redundant VBUS divider. PCB unchanged.')
