"""Complete the reviewed TPS638221 migration after the A2 layout migration.

One-time migration only; asserts the old U4 library identity before editing.
TI SLVSIO8 September 2026, table 5-1, section 8.2.1.2, pp. 28-30.
"""
from copy import deepcopy
from pathlib import Path
import csv
import json
import uuid
from kicad_sexpr import Q, parse, dumps, child, children, prop

ROOT = Path(__file__).resolve().parents[1]
path = ROOT / 'kicad/ellora.kicad_sch'
root = parse(path.read_text())
syms = {str(prop(s, 'Reference')): s for s in children(root, 'symbol')}
u4 = syms['U4']
assert child(u4, 'lib_id')[1] == 'my_symbols:TPS63802', 'Migration already applied.'
assert child(root, 'paper')[1] == 'A2', 'First run the layout migration.'
fpname = 'TPS638221_YBG0015_C01'
fp = 'my_footprints:' + fpname
datasheet = 'https://www.ti.com/lit/ds/symlink/tps638221.pdf'


def uid():
    return Q(str(uuid.uuid4()))


def property_set(sym, name, value):
    for p in children(sym, 'property'):
        if p[1] == name:
            p[2] = Q(value)
            return


def move(node, dx, dy):
    for n in node:
        if isinstance(n, list):
            if n[0] in ('at', 'xy'):
                n[1:3] = [round(float(n[1]) + dx, 4), round(float(n[2]) + dy, 4)]
            else:
                move(n, dx, dy)


def relocate(sym, x, y):
    at = child(sym, 'at')
    move(sym, x - float(at[1]), y - float(at[2]))


def clone(ref, newref, x, y):
    s = deepcopy(syms[ref])
    relocate(s, x, y)
    property_set(s, 'Reference', newref)
    child(s, 'uuid')[1] = uid()
    for p in children(s, 'pin'):
        child(p, 'uuid')[1] = uid()
    child(child(child(s, 'instances'), 'project'), 'path')[-2][1] = Q(newref)
    root.append(s)
    return s


def wire(a, b):
    root.append(['wire', ['pts', ['xy', *a], ['xy', *b]],
                 ['stroke', ['width', 0], ['type', 'default']], ['uuid', uid()]])


def junction(p):
    root.append(['junction', ['at', *p], ['diameter', 0], ['color', 0, 0, 0, 0], ['uuid', uid()]])


# The new symbol exposes every real ball separately, including both power and
# switch-node balls. No synthetic pad numbering or hidden stacked power pins.
defs = child(root, 'lib_symbols')
old = next(s for s in children(defs, 'symbol') if s[1] == 'my_symbols:TPS63802')
new = deepcopy(old)
new[1] = Q('my_symbols:TPS638221')
property_set(new, 'Value', 'TPS638221')
property_set(new, 'Footprint', fp)
property_set(new, 'Datasheet', datasheet)
for sub in children(new, 'symbol'):
    sub[1] = Q(str(sub[1]).replace('TPS63802', 'TPS638221'))
    for rect in children(sub, 'rectangle'):
        child(rect, 'start')[1:] = [-7.62, 12.7]
        child(rect, 'end')[1:] = [7.62, -10.16]
pinunit = next(s for s in children(new, 'symbol') if children(s, 'pin'))
pinunit[:] = pinunit[:2]
pins = [
    ('A1', 'EN', 'input', -12.7, 2.54, 0),
    ('A2', 'VIN', 'power_in', -12.7, 7.62, 0),
    ('A3', 'VIN', 'power_in', -12.7, 10.16, 0),
    ('B1', 'MODE', 'input', -12.7, -2.54, 0),
    ('B2', 'LX1', 'passive', -5.08, 17.78, 270),
    ('B3', 'LX1', 'passive', -2.54, 17.78, 270),
    ('C1', 'AGND', 'power_in', -5.08, -15.24, 90),
    ('C2', 'GND', 'power_in', 0, -15.24, 90),
    ('C3', 'GND', 'power_in', 2.54, -15.24, 90),
    ('D1', 'FB', 'input', 5.08, -15.24, 90),
    ('D2', 'LX2', 'passive', 2.54, 17.78, 270),
    ('D3', 'LX2', 'passive', 5.08, 17.78, 270),
    ('E1', 'PG', 'open_collector', 12.7, -5.08, 180),
    ('E2', 'VOUT', 'power_out', 12.7, 10.16, 180),
    ('E3', 'VOUT', 'passive', 12.7, 7.62, 180),
]
for num, name, kind, x, y, angle in pins:
    pinunit.append(['pin', kind, 'line', ['at', x, y, angle], ['length', 5.08],
                    ['name', Q(name), ['effects', ['font', ['size', 1, 1]]]],
                    ['number', Q(num), ['effects', ['font', ['size', .9, .9]]]]])
defs.remove(old)
defs.append(new)
libpath = ROOT / 'kicad/my_symbols/ellora.kicad_sym'
lib = parse(libpath.read_text())
local = deepcopy(new)
local[1] = Q('TPS638221')
lib.append(local)
libpath.write_text(dumps(lib) + '\n')
child(u4, 'lib_id')[1] = Q('my_symbols:TPS638221')
property_set(u4, 'Footprint', fp)
u4[:] = [p for p in u4 if not (isinstance(p, list) and p[0] == 'pin')]
for p in pins:
    u4.append(['pin', Q(p[0]), ['uuid', uid()]])

# Remove the obsolete divider and its routing. Fixed mode needs a direct AGND
# connection, so neither the DNP upper resistor nor a zero-ohm lower is needed.
remove_refs = {'R9', 'R10', '#PWR1043'}
remove_wires = {
    '08f8fb23-e935-5451-a63d-cb398072067f',
    '4ddbc50e-d0ce-528f-a0d4-b21cad9cd1d4',
    '6206c67f-1b74-54c9-9042-84e027b15916',
    '6cd04ec1-91cf-5b03-af97-5b08ea449666',
    '9ee0e7be-c21e-527c-b116-6680693abba2',
    'f566d0ba-9b91-59ad-8e43-fe7d901189ec',
    '25ab88a0-1fac-5d66-a17b-16b53607a6a1',
    '7e919804-bf6c-50d0-9bfc-16ae691c58cd',
}
root[:] = [n for n in root if not (isinstance(n, list) and (
    (n[0] == 'symbol' and prop(n, 'Reference') in remove_refs) or
    (n[0] == 'wire' and str(child(n, 'uuid')[1]) in remove_wires) or
    (n[0] == 'label' and n[1] == 'BB_FB') or
    (n[0] == 'junction' and tuple(map(float, child(n, 'at')[1:3])) == (311.15, 80.01))
))]

# Extend the duplicate power balls to the existing local supply connections.
wire((267.97, 55.88), (255.27, 55.88))
wire((255.27, 55.88), (255.27, 58.42))
wire((293.37, 55.88), (307.34, 55.88))
wire((307.34, 55.88), (307.34, 58.42))
junction((307.34, 58.42))
for w in children(root, 'wire'):
    pts = children(child(w, 'pts'), 'xy')
    for p in pts:
        if tuple(map(float, p[1:3])) in [(275.59, 50.8), (285.75, 50.8)]:
            p[2] = 48.26
wire((278.13, 48.26), (278.13, 43.18))
wire((278.13, 43.18), (275.59, 43.18))
wire((283.21, 48.26), (283.21, 43.18))
wire((283.21, 43.18), (285.75, 43.18))
junction((275.59, 43.18))
junction((285.75, 43.18))
relocate(syms['#PWR1039'], 275.59, 86.36)
relocate(syms['#PWR1040'], 283.21, 86.36)
for x in (275.59, 280.67, 283.21, 285.75):
    wire((x, 81.28), (x, 86.36))
wire((275.59, 86.36), (280.67, 86.36))
wire((280.67, 86.36), (283.21, 86.36))
wire((283.21, 86.36), (285.75, 86.36))
junction((280.67, 86.36))
junction((283.21, 86.36))

# C30 replaces the unused upper-divider position with the recommended local
# high-frequency output bypass, sharing an existing 100nF 0603 BOM item.
c30 = clone('C23', 'C30', 311.15, 71.12)
property_set(c30, 'Description', '100 nF output bypass; place closest to U4 VOUT balls. TI TPS638221 section 8.2.1.2.2.')
clone('#PWR1042', '#PWR1094', 311.15, 78.74)
wire((311.15, 73.66), (311.15, 78.74))

# Complete the previously approved passive consolidation and correct stale
# metadata without changing the shared sensor-wake topology.
property_set(syms['R20'], 'Value', '10k')
property_set(syms['R20'], 'MPN', 'CRCW060310K0FKEA')
descriptions = {
    'R1': '33 ohm USB D+ series resistor, 0603, 1%; Vishay CRCW060333R0FKEA.',
    'R2': '33 ohm USB D- series resistor, 0603, 1%; Vishay CRCW060333R0FKEA.',
    'R20': '10k RAK CS pull-up to switched +3V3_RAK; CRCW060310K0FKEA.',
    'R38': '100k card-detect pull-up to switched +3V3_SD; CRCW0603100KFKEA.',
    'R42': 'DNP. Optional extra PM_INT_N pull-up; R33 already pulls up shared TMP117/charger/CC interrupt. Not required for temperature wake.',
    'R43': '10k microSD CMD pull-up on card side of R25 to switched +3V3_SD; CRCW060310K0FKEA.',
}
for ref in ('R27', 'R28', 'R29', 'R30'):
    descriptions[ref] = '10k microSD DAT pull-up to switched +3V3_SD; CRCW060310K0FKEA.'
for ref in ('R31', 'R32', 'R36', 'R37'):
    descriptions[ref] = '5.23k I2C pull-up, 0603, 1%; CRCW06035K23FKEA.'
for ref, desc in descriptions.items():
    property_set(syms[ref], 'Description', desc)
property_set(syms['U9'], 'Value', 'TMP117AIDRVR')

# Split wire tees for explicit junction geometry, leaving existing segment IDs
# on the first segment and adding IDs only for new segments.
branchpoints = [tuple(map(float, child(j, 'at')[1:3])) for j in children(root, 'junction')]
for w in children(root, 'wire')[:]:
    a, b = [tuple(map(float, p[1:3])) for p in children(child(w, 'pts'), 'xy')]
    middle = [p for p in branchpoints if p not in (a, b) and (
        (a[0] == b[0] == p[0] and min(a[1], b[1]) < p[1] < max(a[1], b[1])) or
        (a[1] == b[1] == p[1] and min(a[0], b[0]) < p[0] < max(a[0], b[0])))]
    if middle:
        points = sorted(set([a, b, *middle]))
        child(w, 'pts')[1:] = [['xy', *points[0]], ['xy', *points[1]]]
        for p, q in zip(points[1:], points[2:]):
            wire(p, q)
path.write_text(dumps(root) + '\n')

# Unique physical pad names, top-view orientation, TI copper/mask/paste geometry.
# 0.23mm copper, NSMD +0.03mm radial opening, 0.25mm rounded-square paste with
# R0.05 corners. TI stencil example uses 0.10mm thickness.
f = ['footprint', Q(fpname), ['version', 20241229], ['generator', Q('ellora')],
     ['layer', Q('F.Cu')], ['attr', 'smd'],
     ['descr', Q('TI YBG0015-C01, TPS638221, 15-ball DSBGA; SLVSIO8 pp.28-30')]]
for name, value, y, layer in [('reference', 'REF**', -1.65, 'F.SilkS'), ('value', fpname, 1.65, 'F.Fab')]:
    f.append(['fp_text', name, Q(value), ['at', 0, y], ['layer', Q(layer)], ['effects', ['font', ['size', .6, .6], ['thickness', .1]]]])
for layer, x, y, width in [('F.Fab', .6285, 1.0145, .1), ('F.CrtYd', .88, 1.27, .05)]:
    f.append(['fp_rect', ['start', -x, -y], ['end', x, y], ['stroke', ['width', width], ['type', 'default']], ['fill', 'none'], ['layer', Q(layer)]])
f.append(['fp_circle', ['center', -.8, -.96], ['end', -.74, -.96], ['stroke', ['width', .1], ['type', 'default']], ['fill', 'none'], ['layer', Q('F.SilkS')]])
for row, letter in enumerate('ABCDE'):
    for col in range(3):
        x, y = round((col - 1) * .4, 2), round((row - 2) * .4, 2)
        f.append(['pad', Q(f'{letter}{col + 1}'), 'smd', 'circle', ['at', x, y], ['size', .23, .23],
                  ['layers', Q('F.Cu'), Q('F.Mask')], ['solder_mask_margin', .03]])
        f.append(['pad', Q(''), 'smd', 'roundrect', ['at', x, y], ['size', .25, .25],
                  ['layers', Q('F.Paste')], ['roundrect_rratio', .2]])
f.append(['model', Q('${KIPRJMOD}/my_3d_models/' + fpname + '_envelope.wrl'),
          ['offset', ['xyz', 0, 0, 0]], ['scale', ['xyz', 1, 1, 1]], ['rotate', ['xyz', 0, 0, 0]]])
(ROOT / 'kicad/my_footprints.pretty' / (fpname + '.kicad_mod')).write_text(dumps(f) + '\n')
model = ('#VRML V2.0 utf8\n# Simplified envelope; KiCad VRML units = 0.1 inch (2.54 mm).\n'
         'Transform { translation 0 0 %.9f children [ Shape {\n'
         ' appearance Appearance { material Material { diffuseColor 0.1 0.1 0.1 } }\n'
         ' geometry Box { size %.9f %.9f %.9f }\n} ] }\n') % (.25 / 2.54, 1.257 / 2.54, 2.029 / 2.54, .5 / 2.54)
(ROOT / 'kicad/my_3d_models' / (fpname + '_envelope.wrl')).write_text(model)

mfile = ROOT / 'validation/component_manifest.json'
manifest = json.loads(mfile.read_text())
for ref in ('R9', 'R10'):
    del manifest[ref]
manifest['C30'] = dict(sheet='ellora', section='power', pins=['1', '2'],
                       footprint='my_footprints:C_0603_1608Metric', nets={'1': '+3V3_RAW', '2': 'GND'})
manifest['U4']['footprint'] = fp
manifest['U4']['pins'] = [p[0] for p in pins]
manifest['U4']['nets'] = {
    'A1': 'SYS', 'A2': 'SYS', 'A3': 'SYS', 'B1': 'GND', 'B2': 'BB_L1', 'B3': 'BB_L1',
    'C1': 'GND', 'C2': 'GND', 'C3': 'GND', 'D1': 'GND', 'D2': 'BB_L2', 'D3': 'BB_L2',
    'E1': 'BB_PG', 'E2': '+3V3_RAW', 'E3': '+3V3_RAW',
}
mfile.write_text(json.dumps(manifest, indent=2) + '\n')
csvpath = ROOT / 'docs/components.csv'
with csvpath.open(newline='') as stream:
    reader = csv.DictReader(stream)
    fields = reader.fieldnames
    rows = [r for r in reader if r['Reference'] not in ('R9', 'R10')]
current = {str(prop(s, 'Reference')): s for s in children(root, 'symbol')}
rows.append(dict(Reference='C30', Sheet='ellora', Section='power', DNP='False'))
for row in rows:
    s = current[row['Reference']]
    for key in ('Value', 'MPN', 'Footprint'):
        row[key] = str(prop(s, key))
with csvpath.open('w', newline='') as stream:
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
print('TPS638221 ball map, fixed-mode wiring, C30 and BOM migrated.')
