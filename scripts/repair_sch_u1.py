#!/usr/bin/env python3
"""Repair U1 (TPD4E05U06 ESD) wiring in kicad/ellora.kicad_sch.

A recent manual edit scrambled the USB ESD section: EB_power_VCC moved from
U1's left column onto the D2- pin pair (putting VBUS on pins 5/6), and the
USB_DM_CONN / USB_DP_CONN labels were dragged onto the left column (putting
DM on pins 1/10 and DP on the NC pins 2/9), leaving pins 4/7 floating.

This restores the documented arrangement (HARDWARE.md "USB ESD"): pins 1/10
= VBUS, 4/7 = USB_DM_CONN, 5/6 = USB_DP_CONN, 3/8 = GND, 2/9 NC:

1. EB_power_VCC instance (204.47, 54.61, 270) -> (176.53, 44.45, 0)
   [back onto the pins-1/10 junction]
2. Delete wires added by the edit:
   (165.1,44.45)-(176.53,44.45), (165.1,54.61)-(176.53,54.61),
   (176.53,52.07)-(176.53,54.61), (176.53,54.61)-(176.53,57.15),
   (201.93,54.61)-(204.47,54.61)
3. Re-add wires to the right-column label stubs:
   (201.93,44.45)-(210.82,44.45), (201.93,54.61)-(210.82,54.61)
4. Move labels USB_DM_CONN / USB_DP_CONN back to (210.82,44.45/54.61).
"""

import re
import uuid as uuidmod

PATH = "kicad/ellora.kicad_sch"

text = open(PATH).read()
lines = text.split("\n")


def find_block(start_pred, start_after=0):
    for i in range(start_after, len(lines)):
        if start_pred(lines[i].strip()):
            depth = lines[i].count("(") - lines[i].count(")")
            j = i + 1
            while depth > 0 and j < len(lines):
                depth += lines[j].count("(") - lines[j].count(")")
                j += 1
            return i, j
    return None, None


# 1. Move the EB_power_VCC instance at (204.47, 54.61, 270) back to (176.53, 44.45, 0)
moved = 0
for i, l in enumerate(lines):
    if l.strip() == "(at 204.47 54.61 270)":
        # confirm this is inside an EB_power_VCC instance
        ctx = "\n".join(lines[max(0, i - 6):i])
        assert "EB_power_VCC" in ctx, "at-line context is not EB_power_VCC"
        lines[i] = l.replace("(at 204.47 54.61 270)", "(at 176.53 44.45 0)")
        moved += 1
assert moved == 1, f"VCC move: expected 1, did {moved}"
print("moved EB_power_VCC -> (176.53, 44.45, 0)")

# 2. Delete the five wires (match the pts line, remove the whole block)
DEL_PTS = [
    "(xy 165.1 44.45) (xy 176.53 44.45)",
    "(xy 165.1 54.61) (xy 176.53 54.61)",
    "(xy 176.53 52.07) (xy 176.53 54.61)",
    "(xy 176.53 54.61) (xy 176.53 57.15)",
    "(xy 201.93 54.61) (xy 204.47 54.61)",
]
for target in DEL_PTS:
    hits = [i for i, l in enumerate(lines) if l.strip() == f"\t\t\t{target}".strip() or l.strip() == target]
    assert len(hits) == 1, f"wire pts '{target}' matched {len(hits)} lines"
    i = hits[0]
    # walk back to the (wire opener
    w = i
    while lines[w].strip() != "(wire":
        w -= 1
    depth = 0
    j = w
    while True:
        depth += lines[j].count("(") - lines[j].count(")")
        j += 1
        if depth <= 0:
            break
    del lines[w:j]
    print(f"deleted wire {target}")

# 3+4. Move the two labels and add the two label wires
for name, old_xy, new_xy in (("USB_DM_CONN", ("165.1", "44.45"), ("210.82", "44.45")),
                             ("USB_DP_CONN", ("165.1", "54.61"), ("210.82", "54.61"))):
    old_at = f"(at {old_xy[0]} {old_xy[1]} 0)"
    new_at = f"(at {new_xy[0]} {new_xy[1]} 0)"
    hits = [i for i, l in enumerate(lines)
            if l.strip() == f'(label "{name}"' and lines[i + 1].strip() == old_at]
    assert len(hits) == 1, f"label {name}: {len(hits)} matches"
    lines[hits[0] + 1] = lines[hits[0] + 1].replace(old_at, new_at)
    print(f"moved label {name} -> ({new_xy[0]}, {new_xy[1]})")

    # label/shorting wires on the right column, inserted after the 5/6 shorting wire
    new_wires = [
        ("(xy 201.93 41.91) (xy 201.93 44.45)", None),   # pins 7/4 short, upper
        ("(xy 201.93 44.45) (xy 201.93 46.99)", None),   # pins 7/4 short, lower
        (f"(xy 201.93 {new_xy[1]}) (xy {new_xy[0]} {new_xy[1]})", "label"),
    ]
    anchor = next(i for i, l in enumerate(lines)
                  if l.strip() == "(xy 201.93 54.61) (xy 201.93 57.15)")
    j = anchor + 1
    depth = 1
    while depth > 0:
        depth += lines[j].count("(") - lines[j].count(")")
        j += 1
    for pts, _ in new_wires:
        lines[j:j] = [
            "\t(wire",
            "\t\t(pts",
            f"\t\t\t{pts}",
            "\t\t)",
            "\t\t(stroke",
            "\t\t\t(width 0)",
            "\t\t\t(type default)",
            "\t\t)",
            f'\t\t(uuid "{uuidmod.uuid4()}")',
            "\t)",
        ]
        j += 10
    print(f"added wires: pins-7/4 shorts + {name} label wire")

open(PATH, "w").write("\n".join(lines))
print("saved", PATH)
