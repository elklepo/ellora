"""One-time A0 layout migration from an explicit pre-cleanup schematic snapshot.

Never run an initial-authoring script over the manually edited schematic.
Usage: python3 scripts/cleanup_schematic.py /path/to/snapshot.kicad_sch
"""
from copy import deepcopy
from pathlib import Path
import sys
import uuid
from kicad_sexpr import Q, parse, dumps, child, children, prop

ROOT = Path(__file__).resolve().parents[1]
source = Path(sys.argv[1])
target = ROOT / 'kicad/ellora.kicad_sch'
assert source.resolve() != target.resolve(), 'Use the pre-cleanup snapshot.'
root = parse(source.read_text())
assert child(root, 'paper')[1] == 'User', 'Expected the original oversized sheet.'


def uid():
    return Q(str(uuid.uuid4()))


def move(node, dx, dy):
    for n in node:
        if not isinstance(n, list):
            continue
        if n[0] in ('at', 'xy', 'start', 'end', 'center'):
            n[1:3] = [round(float(n[1]) + dx, 4), round(float(n[2]) + dy, 4)]
        else:
            move(n, dx, dy)


def compressed(v, cuts):
    # Delete blank strips; never scale symbols, their pins, or their fields.
    removed = sum(max(0, min(v - lo, hi - lo)) * amount / (hi - lo)
                  for lo, hi, amount in cuts)
    return v - round(removed / 1.27) * 1.27


# Bounds refer to the original authored functional sections. Destinations are
# on a standard A2 landscape page. Cuts are confined to inter-component gaps.
groups = [
    ('charger', (15.24, 35.56, 107.95, 115.57), (17.78, 27.94), (15.24, 35.56), [], []),
    ('charger_aux', (15.24, 127, 107.95, 198.12), (17.78, 111.76), (15.24, 127), [], []),
    ('usb', (118.11, 35.56, 172.72, 92.71), (109.22, 27.94), (118.11, 35.56), [], []),
    ('esd', (181.61, 35.56, 228.6, 74.93), (167.64, 27.94), (181.61, 35.56), [], []),
    ('cc', (118.11, 104.14, 278.13, 198.12), (109.22, 93.98), (130.81, 104.14),
     [(199.39, 218.44, 12.7), (228.6, 241.3, 7.62)], []),
    ('regulator', (288.29, 83.82, 480.06, 198.12), (228.6, 27.94), (298.45, 93.98),
     [(365.76, 388.62, 12.7), (419.1, 429.26, 5.08)], []),
    ('switches', (490.22, 35.56, 631.19, 124.46), (386.08, 27.94), (490.22, 35.56),
     [(543.56, 574.04, 25.4)], []),
    ('reset', (490.22, 127, 631.19, 198.12), (477.52, 27.94), (497.84, 127),
     [(533.4, 546.1, 5.08), (561.34, 574.04, 5.08)], []),
    ('mcu', (15.24, 208.28, 196.85, 383.54), (10.16, 165.1), (48.26, 231.14),
     [], [(313.69, 328.93, 12.7)]),
    ('rak', (207.01, 208.28, 416.56, 383.54), (165.1, 165.1), (207.01, 208.28),
     [(316.23, 332.74, 5.08)], [(334.01, 346.71, 7.62)]),
    ('sd', (426.72, 208.28, 631.19, 339.09), (383.54, 165.1), (426.72, 208.28),
     [(454.66, 474.98, 10.16)], [(237.49, 252.73, 7.62)]),
    ('bus', (426.72, 345.44, 631.19, 383.54), (383.54, 294.64), (426.72, 345.44),
     [(523.24, 577.85, 35.56)], []),
    ('crystal', (288.29, 35.56, 330.2, 64.77), (17.78, 304.8), (288.29, 35.56), [], []),
    ('program', (237.49, 35.56, 278.13, 71.12), (60.96, 304.8), (237.49, 35.56), [], []),
    ('led', (340.36, 35.56, 378.46, 58.42), (114.3, 304.8), (340.36, 35.56), [], []),
    ('temp', (15.24, 393.7, 57.15, 441.96), (17.78, 353.06), (15.24, 393.7), [], []),
    ('accel', (66.04, 393.7, 148.59, 445.77), (63.5, 353.06), (66.04, 393.7), [], []),
    ('interrupts', (158.75, 393.7, 257.81, 445.77), (154.94, 350.52), (158.75, 393.7),
     [(185.42, 218.44, 17.78)], []),
    ('isolation', (267.97, 393.7, 554.99, 445.77), (251.46, 350.52), (267.97, 393.7),
     [(337.82, 381, 27.94), (401.32, 439.42, 20.32), (487.68, 530.86, 27.94)], []),
]

symbols = {str(prop(s, 'Reference')): s for s in children(root, 'symbol')}
flags = {ref: symbols[ref] for ref in ['#FLG03', '#FLG04', '#FLG05', '#FLG06', '#FLG07']}
original_ids = {str(child(s, 'uuid')[1]) for s in symbols.values()}
items = []
for item in root[1:]:
    if not isinstance(item, list):
        continue
    kind = item[0]
    if kind in ('rectangle', 'text'):
        continue  # Replace the maze of boxes and repetitive notes with headings.
    if kind not in ('symbol', 'wire', 'junction', 'no_connect', 'label', 'polyline'):
        items.append(item)
        continue
    if kind == 'symbol' and str(prop(item, 'Reference')) in flags:
        continue
    if kind in ('wire', 'polyline'):
        a = child(child(item, 'pts'), 'xy')
    else:
        a = child(item, 'at')
    x, y = map(float, a[1:3])
    if 392.43 <= x <= 480.06 and 35.56 <= y <= 74.93:
        assert kind == 'label', ('Unexpected object in detached flag section', item)
        continue
    found = [g for g in groups if g[1][0] <= x <= g[1][2] and g[1][1] <= y <= g[1][3]]
    assert len(found) == 1, (kind, x, y, found)
    name, bounds, dest, origin, xcuts, ycuts = found[0]

    def transform(x, y):
        return (round(dest[0] + compressed(x, xcuts) - compressed(origin[0], xcuts), 4),
                round(dest[1] + compressed(y, ycuts) - compressed(origin[1], ycuts), 4))

    if kind == 'symbol':
        nx, ny = transform(x, y)
        move(item, nx - x, ny - y)
        for field in children(item, 'property'):
            effects = child(field, 'effects')
            # KiCad 10 uses a field-level hide setting. Old edits exposed long
            # descriptions, resulting in text across the regulator circuit.
            field[:] = [v for v in field if not (isinstance(v, list) and v[0] == 'hide')]
            effects[:] = [v for v in effects if not (isinstance(v, list) and v[0] == 'hide')]
            hidden = (field[1] not in ('Reference', 'Value') or
                      (str(prop(item, 'Reference')).startswith('#') and
                       (field[1] == 'Reference' or prop(item, 'Value') in ('GND', 'PWR_FLAG'))))
            if hidden:
                field.append(['hide', 'yes'])
            elif not str(prop(item, 'Reference')).startswith('#'):
                child(child(effects, 'font'), 'size')[1:] = [1, 1]
    elif kind in ('wire', 'polyline'):
        for pt in children(child(item, 'pts'), 'xy'):
            pt[1:3] = transform(*map(float, pt[1:3]))
    else:
        a[1:3] = transform(x, y)
        if kind == 'label':
            size = child(child(child(item, 'effects'), 'font'), 'size')
            size[1:] = [max(.8, float(v)) for v in size[1:]]
    items.append(item)

root = [root[0], *items]
child(root, 'paper')[1:] = [Q('A2')]


def text(value, x, y, size=1.05):
    x = max(x, 15.24)
    root.append(['text', Q(value), ['at', x, y, 0],
                 ['effects', ['font', ['size', size, size]], ['justify', 'left']], ['uuid', uid()]])


def heading(value, x, y, width):
    if x < 15.24:
        width -= 15.24 - x
        x = 15.24
    text(value, x, y, 1.65)
    root.append(['polyline', ['pts', ['xy', x, y + 2.54], ['xy', x + width, y + 2.54]],
                 ['stroke', ['width', .254], ['type', 'default']], ['fill', ['type', 'none']], ['uuid', uid()]])


text('ELLORA  /  ESP32-S3 + RAK5146', 10.16, 15.24, 2.8)
text('A0  |  USB-C / Li-ion power  |  EU868 SPI + GPS  |  motion + temperature wake', 10.16, 21.59, 1.25)
for args in [
    ('01  Battery charger / power path', 10.16, 30.48, 91.44),
    ('02  USB-C', 109.22, 30.48, 50.8),
    ('USB ESD', 167.64, 30.48, 48.26),
    ('Source-current detection', 109.22, 93.98, 106.68),
    ('03  3.3 V buck-boost', 228.6, 30.48, 147.32),
    ('04  Switched supplies', 386.08, 30.48, 81.28),
    ('Reset / boot', 477.52, 30.48, 99.06),
    ('05  ESP32-S3 controller', 10.16, 165.1, 144.78),
    ('06  RAK5146 / SPI + GPS', 165.1, 165.1, 205.74),
    ('07  microSD / SPI', 383.54, 165.1, 193.04),
    ('I2C / expansion', 383.54, 297.18, 193.04),
    ('32.768 kHz', 10.16, 307.34, 43.18),
    ('Programming', 60.96, 307.34, 45.72),
    ('Status LEDs', 114.3, 307.34, 40.64),
    ('08  Temperature', 10.16, 353.06, 43.18),
    ('Motion sensor', 63.5, 353.06, 81.28),
    ('Wake / test access', 154.94, 353.06, 81.28),
    ('09  RAK SPI isolation', 251.46, 353.06, 218.44),
]:
    heading(*args)

# Keep only notes that affect assembly, firmware sequencing or measurements.
text('R5: ~98 mA nominal startup clamp (not a guaranteed 100 mA ceiling).\nRaise input limit only after USB source permission; then clear EN_EXTILIM.', 10.16, 150, .95)
text('Sink; I2C 0x60. Enable >=50 ms after 3V3 is valid.\nDisable on battery; inspect both shared interrupt sources.', 109.22, 155, .95)
text('FB to AGND: fixed 3.3 V. MODE low: PFM (latched at startup).\nJP2 measures rail loads; converter IQ is upstream.', 228.6, 122, 1.05)
text('Profile: open the relevant solder bridge and insert the ammeter in series.\nBridge JP1-JP7 at assembly. Keep IO high-Z before RAK / SD shutdown.', 228.6, 142, 1.05)
text('USB presence: charger status / interrupt.\nSW2 / SW3 optional (DNP).', 477.52, 86.36, 1.05)
text('GPIO35-37: PSRAM. GPIO3/45/46: reserved straps.\nExternal Wi-Fi / BLE antenna on module.', 10.16, 288.29, 1.05)
text('Antennas on card. H1 is the matching retention latch.\nGPS UART / control pins require safe rail-off GPIO states.', 165.1, 332.74, 1.05)
text('CMD / DAT pull-ups: 10k to switched +3V3_SD.\nFlush / unmount; disable GPIO drives and pulls before SD_EN = 0.', 383.54, 283.21, 1.05)
text('GPIO1: active-low motion wake.\nGPIO2: shared TEMP / PM / CC interrupt.\nR41 / R42 DNP; R33 supplies the shared pull-up.', 154.94, 397.51, .95)
text('U11 / U12 follow RAK_EN; powered from always-on +3V3.\nKeep SPI IO high-Z during power transitions.', 251.46, 397.51, 1.05)

# Move the five formerly detached flags onto the corresponding local supplies.
# Reuse each original flag UUID and attach to an existing labelled rail endpoint.
for ref, power_ref, offset in [
    ('#FLG03', '#PWR1004', (5.08, 0)),
    ('#FLG04', '#PWR1044', (5.08, 0)),
    ('#FLG05', '#PWR1047', (5.08, 0)),
    ('#FLG06', '#PWR1051', (5.08, 0)),
    ('#FLG07', '#PWR1062', (5.08, 0)),
]:
    flag = flags[ref]
    at = child(flag, 'at')
    rail = child(symbols[power_ref], 'at')
    p = tuple(map(float, rail[1:3]))
    q = (p[0] + offset[0], p[1] + offset[1])
    move(flag, q[0] - float(at[1]), q[1] - float(at[2]))
    for field in children(flag, 'property'):
        field[:] = [v for v in field if not (isinstance(v, list) and v[0] == 'hide')]
        field.append(['hide', 'yes'])
    root.extend([flag, ['wire', ['pts', ['xy', *p], ['xy', *q]],
                       ['stroke', ['width', 0], ['type', 'default']], ['uuid', uid()]]])

assert {str(child(s, 'uuid')[1]) for s in children(root, 'symbol')} == original_ids


def field_at(ref, name, x, y, justify=None):
    field = next(p for p in children(symbols[ref], 'property') if p[1] == name)
    child(field, 'at')[1:] = [round(x, 4), round(y, 4), 0]
    effects = child(field, 'effects')
    effects[:] = [p for p in effects if not (isinstance(p, list) and p[0] == 'justify')]
    if justify:
        effects.append(['justify', justify])


# Uniform field positions for measurement links and test pads. The inherited
# autoplacement put several reference/value pairs directly over their wires.
for ref, sym in symbols.items():
    x, y = map(float, child(sym, 'at')[1:3])
    if ref.startswith('JP'):
        field_at(ref, 'Reference', x, y - 3.81)
        field_at(ref, 'Value', x, y + 3.81)
    elif ref.startswith('TP'):
        field_at(ref, 'Reference', x + 2.54, y - 1.27, 'left')
        field_at(ref, 'Value', x + 2.54, y + 1.27, 'left')

for ref, side in [('C5', -1), ('C6', 1), ('C26', 1), ('C27', 1)]:
    x, y = map(float, child(symbols[ref], 'at')[1:3])
    for name, dy in [('Reference', -1.27), ('Value', 1.27)]:
        field_at(ref, name, x + side * 2.54, y + dy, 'left' if side > 0 else 'right')

# Give the added CMD pull-up the same rail symbol as its neighbours.
r43 = symbols['R43']
top = (float(child(r43, 'at')[1]), float(child(r43, 'at')[2]) - 7.62)
root[:] = [n for n in root if not (isinstance(n, list) and n[0] == 'label' and
           n[1] == '+3V3_SD' and tuple(map(float, child(n, 'at')[1:3])) == top)]
pwr = deepcopy(symbols['#PWR1076'])
at = child(pwr, 'at')
move(pwr, top[0] - float(at[1]), top[1] - float(at[2]))
child(pwr, 'uuid')[1] = uid()
for p in children(pwr, 'property'):
    if p[1] == 'Reference':
        p[2] = Q('#PWR1093')
for p in children(pwr, 'pin'):
    child(p, 'uuid')[1] = uid()
project = child(child(pwr, 'instances'), 'project')
child(child(project, 'path'), 'reference')[1] = Q('#PWR1093')
root.append(pwr)

target.write_text(dumps(root) + '\n')
print('A2 layout written; all component UUIDs retained.')
