"""Check exported connectivity, local assets and the fixed interface pin mapping."""
from pathlib import Path
import json
import re
from kicad_sexpr import parse, child, children, prop

ROOT=Path(__file__).resolve().parents[1]
PROJECT=ROOT/'kicad'
manifest=json.loads((ROOT/'validation/component_manifest.json').read_text())
netlist=parse((ROOT/'validation/ellora.net').read_text())
actual={}
for net in children(child(netlist,'nets'),'net'):
    # Top-level local labels export with a leading slash; power/global nets do not.
    name=str(child(net,'name')[1]).removeprefix('/')
    for pin in children(net,'node'):
        key=(str(child(pin,'ref')[1]),str(child(pin,'pin')[1]))
        assert key not in actual,('Duplicate exported pin',key)
        actual[key]=str(name)

errors=[]
for ref,data in manifest.items():
    if ref.startswith('#'):continue # ERC power flags are omitted from PCB netlists.
    for pin,net in data['nets'].items():
        if actual.get((ref,pin))!=net:
            errors.append(f'{ref}.{pin}: expected {net}, exported {actual.get((ref,pin))}')
    for pin in data['pins']:
        if pin not in data['nets'] and (ref,pin) in actual:
            name=actual[(ref,pin)]
            if not name.startswith('unconnected-'):
                errors.append(f'{ref}.{pin}: expected no-connect, exported {name}')

# These independent assertions encode manufacturer / module requirements rather
# than merely trusting the schematic-generation manifest.
critical={
    ('U7','4'):'I2C_SDA',('U7','5'):'I2C_SCL',
    ('R31','1'):'+3V3',('R31','2'):'I2C_SDA',
    ('R32','1'):'+3V3',('R32','2'):'I2C_SCL',
    ('U7','12'):'GPS_SDA',('U7','17'):'GPS_SCL',
    ('R36','1'):'+3V3_RAK',('R36','2'):'GPS_SDA',
    ('R37','1'):'+3V3_RAK',('R37','2'):'GPS_SCL',
    ('U7','26'):'RAK_EN',('U7','16'):'SD_EN',
    ('U5','B2'):'RAK_EN',('U6','B2'):'SD_EN',
    ('R11','1'):'RAK_EN',('R11','2'):'GND',
    ('R12','1'):'SD_EN',('R12','2'):'GND',
    ('U7','20'):'RAK_SCK',('U7','19'):'RAK_MOSI',
    ('U7','18'):'RAK_CS_N',('U7','21'):'RAK_MISO',
    ('R17','1'):'RAK_SCK',('R17','2'):'RAK_SCK_CARD',
    ('R18','1'):'RAK_MOSI',('R18','2'):'RAK_MOSI_CARD',
    ('R19','1'):'RAK_CS_N',('R19','2'):'RAK_CS_CARD',
    ('R20','1'):'+3V3_RAK',('R20','2'):'RAK_CS_CARD',
    ('U7','39'):'ACCEL_INT',('U7','38'):'PM_INT_N',
    ('R33','2'):'PM_INT_N',('U3','11'):'PM_INT_N',('U2','6'):'PM_INT_N',
    ('U9','1'):'I2C_SCL',('U9','6'):'I2C_SDA',('U9','5'):'+3V3_TEMP',
    ('U9','4'):'GND',('U9','3'):'PM_INT_N',('TP3','1'):'GND',
    ('U10','12'):'I2C_SCL',('U10','2'):'I2C_SDA',('U10','1'):'GND',
    ('U10','3'):'+3V3_ACCEL',('U10','7'):'+3V3_ACCEL',
    ('U10','10'):'+3V3_ACCEL',('U10','5'):'ACCEL_INT',
    ('U1','1'):'USB_D-',('U1','10'):'USB_D-',
    ('U1','2'):'USB_D+',('U1','9'):'USB_D+',
    ('U1','4'):'CC1',('U1','7'):'CC1',
    ('U1','5'):'CC2',('U1','6'):'CC2',
    ('U1','3'):'GND',('U1','8'):'GND',
    ('D2','1'):'VBUS',('D2','2'):'GND',
    ('J2','2'):'UART_TX',('J2','4'):'UART_RX',
    ('X1','1'):'XTAL32_N',('X1','2'):'XTAL32_P',
    ('R40','1'):'XTAL32_N',('R40','2'):'XTAL32_P',
    ('U7','2'):'+3V3_ESP',('U7','13'):'USB_D_MCU-',('U7','14'):'USB_D_MCU+',
    ('U7','8'):'XTAL32_P',('U7','9'):'XTAL32_N',
    ('J3','19'):'GPS_PPS',('J3','22'):'RAK_RESET',('J3','23'):'GPS_RESET_N',
    ('J3','25'):'GPS_STANDBY_N',('J3','30'):'GPS_SCL',('J3','32'):'GPS_SDA',
    ('J3','31'):'GPS_HOST_TX',('J3','33'):'GPS_HOST_RX',
    ('J3','45'):'RAK_SCK_CARD',('J3','47'):'RAK_MISO',
    ('J3','49'):'RAK_MOSI_CARD',('J3','51'):'RAK_CS_CARD',
    ('U2','1'):'CC1',('U2','2'):'CC2',('U2','3'):'GND',
    ('U2','5'):'GND',('U2','12'):'+3V3',
    # TPS638221 SLVSIO8 table 5-1; use actual package balls, not TPS63802 pins.
    ('U4','A1'):'SYS',('U4','A2'):'SYS',('U4','A3'):'SYS',
    ('U4','B1'):'GND',('U4','B2'):'BB_L1',('U4','B3'):'BB_L1',
    ('U4','C1'):'GND',('U4','C2'):'GND',('U4','C3'):'GND',
    ('U4','D1'):'GND',('U4','D2'):'BB_L2',('U4','D3'):'BB_L2',
    ('U4','E1'):'BB_PG',('U4','E2'):'+3V3_RAW',('U4','E3'):'+3V3_RAW',
    ('C30','1'):'+3V3_RAW',('C30','2'):'GND',
    ('U3','1'):'CHG_BTST',('U3','2'):'CHG_REGN',('U3','8'):'VBAT',
    ('U3','9'):'SYS',('U3','15'):'GND',('U3','16'):'CHG_SW',
    ('U3','17'):'CHG_PMID',('U3','18'):'VBUS',
    ('U5','A2'):'+3V3',('U5','A1'):'+3V3_RAK_SW',
    ('U6','A2'):'+3V3',('U6','A1'):'+3V3_SD_SW',
    ('J4','4'):'+3V3_SD',('J4','6'):'GND',('J4','SH'):'GND',
    ('J4','3'):'SD_MOSI_CARD',('R25','2'):'SD_MOSI_CARD',
    ('R43','1'):'+3V3_SD',('R43','2'):'SD_MOSI_CARD',
}
for key,net in critical.items():
    if actual.get(key)!=net:errors.append(f'Critical pin {key} must be {net}')
for pin in ['28','29','30']:
    if not actual.get(('U7',pin),'unconnected-').startswith('unconnected-'):
        errors.append('An octal PSRAM pin is being used externally')

# Both sensor wake inputs must be RTC capable and avoid all strapping pins.
assert manifest['U7']['nets']['39']=='ACCEL_INT'  # module pin 39 = RTC GPIO1
assert manifest['U7']['nets']['38']=='PM_INT_N'   # module pin 38 = RTC GPIO2
# GPIO3 stays NC. GPIO45/46 drive the pulled-down enables checked above.
if not actual.get(('U7','15'),'unconnected-').startswith('unconnected-'):
    errors.append('Strapping pin GPIO3 must stay unconnected')

symbol_lib=parse((PROJECT/'my_symbols/ellora.kicad_sym').read_text())
defs={str(s[1]):s for s in children(symbol_lib,'symbol')}
exported_components={str(child(c,'ref')[1]):c for c in children(child(netlist,'components'),'comp')}
schematic_refs=set()
model_paths=set()
footprints=set()
for sh in PROJECT.glob('*.kicad_sch'):
    root=parse(sh.read_text())
    for comp in children(root,'symbol'):
        ref=str(prop(comp,'Reference'))
        sym=str(child(comp,'lib_id')[1])
        if not sym.startswith('my_symbols:') or sym.split(':',1)[1] not in defs:
            errors.append(f'{ref}: symbol is not local')
        fp=str(prop(comp,'Footprint'))
        if ref.startswith('#'):continue
        schematic_refs.add(ref)
        if ref not in manifest:
            errors.append(f'{ref}: missing reviewed component manifest');continue
        exported=exported_components.get(ref)
        if exported is None:
            errors.append(f'{ref}: missing from exported netlist; export a fresh netlist')
        else:
            for key in ['value','footprint']:
                entry=child(exported,key)
                if entry is None or str(entry[1])!=str(prop(comp,key.capitalize())):
                    errors.append(f'{ref}: stale exported {key}')
        definition=defs.get(sym.split(':',1)[-1])
        if definition is not None:
            symbol_pins={str(child(p,'number')[1]) for unit in children(definition,'symbol') for p in children(unit,'pin')}
            if symbol_pins!=set(manifest[ref]['pins']):
                errors.append(f'{ref}: library pins differ from reviewed manifest')
        if fp!=manifest[ref]['footprint']:
            errors.append(f'{ref}: assigned footprint differs from reviewed manifest')
        if not fp.startswith('my_footprints:'):
            errors.append(f'{ref}: footprint is not local');continue
        path=PROJECT/'my_footprints.pretty'/(fp.split(':',1)[1]+'.kicad_mod')
        if not path.exists():errors.append(f'{ref}: missing footprint');continue
        footprints.add(path)
        f=parse(path.read_text())
        pads={str(p[1]) for p in children(f,'pad') if p[1]}
        pins=set(manifest[ref]['pins'])
        if pins-pads:errors.append(f'{ref}: missing physical pads {pins-pads}')
        for pad in pads-pins:
            errors.append(f'{ref}: footprint pad {pad} has no symbol pin')
        models=children(f,'model')
        if not models:errors.append(f'{ref}: missing model assignment')
        for model in models:
            name=str(model[1])
            if not name.startswith('${KIPRJMOD}/my_3d_models/'):
                errors.append(f'{ref}: model path is not local');continue
            p=PROJECT/name.split('${KIPRJMOD}/',1)[1]
            if not p.is_file() or not p.stat().st_size:errors.append(f'{ref}: missing model file {p}')
            model_paths.add(p)

expected_refs={r for r in manifest if not r.startswith('#')}
if schematic_refs!=expected_refs:
    errors.append(f'Schematic/manifest reference mismatch: {schematic_refs ^ expected_refs}')
if schematic_refs!=set(exported_components):
    errors.append(f'Schematic/exported reference mismatch: {schematic_refs ^ set(exported_components)}')

# The DSBGA power balls must be independently routable, each with its real name.
# The separate unnumbered paste apertures implement TI's rounded-square stencil.
f=parse((PROJECT/'my_footprints.pretty/TPS638221_YBG0015_C01.kicad_mod').read_text())
ballpads=[p for p in children(f,'pad') if p[1]]
expected_balls={f'{row}{col+1}':(round((col-1)*.4,2),round((i-2)*.4,2))
                for i,row in enumerate('ABCDE') for col in range(3)}
if len(ballpads)!=15 or {str(p[1]) for p in ballpads}!=set(expected_balls):
    errors.append('U4: expected 15 unique package ball pads')
for pad in ballpads:
    if tuple(map(float,child(pad,'at')[1:3]))!=expected_balls.get(str(pad[1])):
        errors.append(f'U4 pad {pad[1]}: incorrect top-view ball coordinate')
    if tuple(map(float,child(pad,'size')[1:]))!=(.23,.23):
        errors.append(f'U4 pad {pad[1]}: incorrect copper diameter')

if errors:
    print('\n'.join(errors));raise SystemExit(1)
result={'schematic_sheets':len(list(PROJECT.glob('*.kicad_sch'))),
    'physical_components':sum(not r.startswith('#') for r in manifest),
    'checked_net_connections':sum(len(d['nets']) for d in manifest.values()),
    'independent_pin_assertions':len(critical),'local_footprints':len(footprints),
    'local_models':len(model_paths),'errors':[],'pcb_created':(PROJECT/'ellora.kicad_pcb').exists()}
(ROOT/'validation/asset-and-connectivity-check.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
