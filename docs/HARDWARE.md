# Ellora hardware reference — A0

The schematic is the source of truth. This revision implements the agreed
SPI + GPS configuration; no LBT or fuel gauge. Initial PCB placement is limited
to the RAK socket and retention latch; there is no routing or host-board outline.

## Selected components and reuse

| Ref | Component | Source |
| --- | --- | --- |
| U1 | TPD4E05U06DQAR USB data and CC ESD | Elbrewtor |
| D2 | TSD05DYFR VBUS transient clamp | New |
| U2 | TUSB320IRWBR Type-C sink controller | New |
| U3 | BQ25628RYKR charger / power path | Elbrewtor |
| U4 | TPS638221YBGR buck-boost | New |
| U5, U6 | TPS22916CYFPT load switches | TI YFP0004, 0.40 mm pitch |
| U7 | ESP32-S3-WROOM-1U-N16R8 | Replaces elbrewtor's C6 |
| U9 | TMP117AIDRVR temperature sensor | Elbrewtor complete section |
| U10 | BMA400 accelerometer | Elbrewtor complete section |
| J1 | USB4110-GF-A USB-C | Elbrewtor |
| J2 | TC2030-IDC-NL footprint | Elbrewtor |
| J3 | MM60-52B1-E1-R650 socket | New |
| H1 | MM60-EZH059-B5-R650 quick-release latch | New, matched to socket height |
| Plug-in module | RAK5146-215, EU868 SPI + GPS | New; separate from socket BOM |
| J4 | DM3AT-SF-PEJM5 microSD socket | New |
| J5 | JST SH management I2C connector | Elbrewtor |
| BT1 | Keystone 1042 holder, separately supplied protected cell | Elbrewtor holder |
| TH1 | 103AT-4-70374 cell thermistor | Elbrewtor |
| X1 | Epson FC-135R 32.7680KA-A0, 12.5 pF, 50 kΩ maximum ESR | Fits the existing FC-135 land pattern |
| L1 | DFE201612E-1R0M=P2, 1 uH | Elbrewtor |
| L2 | Bourns SRP4020TA-R47M, 0.47 uH | Mouser-stocked replacement for XFL4015-471MEC |
| D1 | 150066RV54050 red/green LED | Elbrewtor |
| SW1 | EVP-6AWD40, charger QON | Elbrewtor button part |
| SW2, SW3 | EVP-6AWD40, RESET / BOOT, DNP | Elbrewtor button part |

Common resistors and capacitors use 0603/0805 footprints and share MPNs by
value. The selected parts and distributor links are in [components.csv](components.csv).
TPS63900, ESP32-C6 and reed switches
are not populated in this design.

## ESP32 GPIO allocation

| GPIO | Net / use |
| --- | --- |
| 0 | BOOT / TC2030 |
| 1 | BMA400 INT1: dedicated RTC deep-sleep wake |
| 2 | Shared TMP117 / charger / CC open-drain interrupt and RTC wake |
| 4, 5 | Management SDA / SCL |
| 6 | microSD chip select |
| 7 | CC controller EN_N |
| 8, 9 | Dedicated GPS SDA / SCL |
| 10, 11, 12, 13 | RAK CS / MOSI / SCK / MISO |
| 14 | RAK concentrator reset, active high |
| 15, 16 | 32.768 kHz crystal |
| 17, 18 | GPS host TX / RX |
| 19, 20 | USB D- / D+ |
| 21 | GPS PPS |
| 38, 39 | GPS reset / standby, active low |
| 40, 41, 42 | microSD SCK / MOSI / MISO |
| 43, 44 | Programming UART TX / RX |
| 45, 46 | RAK / microSD power enable, held low at reset |
| 47, 48 | Red / green LED sinks |

GPIO35-37 are reserved for octal PSRAM. GPIO3 remains unconnected. GPIO45
and GPIO46 are strapping pins, with a 100 kΩ external pull-down on each
enable. No firmware is included.

## Power and measurement

USB VBUS / battery -> BQ25628 SYS -> TPS638221 -> 3.3 V. JP2 feeds the main
rail; JP5 isolates ESP32 consumption. U5/U6 switch RAK and microSD, with JP3/JP4
for branch measurements. JP1 permits battery-series measurement and Otii supply
injection. JP1–JP7 are normally open, with a 0.30 mm copper gap. Hand-solder
the jumpers closed for normal operation. For series measurements, connect the
Otii across the relevant open jumper. For Otii battery emulation, remove the
cell and connect the supply to JP1 pad 1 (`VBAT`) and TP3 (`GND`). TP3 is the
only dedicated test pad and has 2.00 mm diameter exposed copper. J3 pin 28
(SX1303 GPIO8) is unused after removal of its dedicated test pad.

TPS638221 is configured for fixed 3.3 V by tying FB (D1) directly to AGND;
the obsolete R9/R10 divider is removed. MODE is grounded for PFM operation and
is latched at startup. L2 uses Bourns SRP4020TA-R47M, a shielded 0.47 uH
±20% part with 14 mΩ maximum DCR. Its initial tolerance spans 376–564 nH
before DC bias, extending beyond TI's 390–560 nH recommended range
(SLVSIO8 §6.3). TI's reference circuit uses the Coilcraft XFL4015-471MEC,
also rated ±20%. Treat the Bourns part as a prototype choice pending
inductance range qualification. Bourns lists 8 A typical at a 40 °C
temperature rise and 12 A typical at a 20% inductance drop. TI's peak-current
equation gives about 3.3 A at 2.6 V input and 2 A output, using 90% efficiency,
1.5 MHz switching frequency and the low end of the initial tolerance.
Verify temperature and rail droop during bring-up. The replacement is
4.45 × 4.06 mm nominal and 2.2 mm tall maximum. Its local land pattern
uses two 1.50 × 2.40 mm pads with a 2.20 mm gap.
C11/C12 use two TDK C2012X5R1A226K125AB 22 uF, 10 V, ±10%, X5R 0805 capacitors,
shared with C7/C13/C19/C22. C30 provides the recommended 100 nF high-frequency
bypass nearest VOUT. Verify >=14 uF effective output capacitance
and >=5 uF effective input capacitance, including DC bias. TI's two-22-uF
example applies to VIN >=2.6 V, VOUT =3.3 V and IOUT <=2 A; higher peak loads
still require capacitance and transient review.

At 3.3 V, TDK's typical DC-bias curve puts C11/C12 at about 21 uF combined.
Applying the nominal tolerance and X5R temperature allowance as independent
factors gives about 16 uF for screening. At a 5 V SYS screening point, Murata's typical
curve puts C10 at about 6 uF. Applying the same screening method with its
10% tolerance gives about 4.6 uF. Route C10 and existing parallel C24 locally
at U4 VIN and GND for about 9 uF combined in this screening calculation.
Keep C7 local to U3 SYS. These estimates use typical bias curves. Confirm
startup and droop on hardware.

[TDK DC-bias curve](https://product.tdk.com/system/files/dam/doc/product/capacitor/ceramic/mlcc/charasheet/c2012x5r1a226k125ab.pdf)
and [Murata DC-bias curve](https://media.ret.hu/datasheet/GRM21BR61H106KE43.pdf#page=3).

U4 uses a dedicated local 15-ball TPS638221 symbol and `TPS638221_YBG0015_C01`
footprint with actual A1–E3 ball names. The top-view land pattern follows TI
SLVSIO8 pp. 29–30: 0.4 mm pitch, 0.23 mm round copper, 0.03 mm radial NSMD
opening, separate 0.25 mm rounded-square paste apertures with R0.05 corners
(TI example: 0.10 mm stencil). The VRML envelope uses KiCad's 2.54 mm units;
it is a dimensional envelope, not manufacturer CAD.

The YBG DSBGA is the only package the TPS638221 ships in. Leadframe
buck-boost alternatives (TPS63802DLAR, TPS631000DRLR) all require an FB
divider and raise the no-load regulator draw to roughly 13.5–16.5 uA typ
(8–11 uA device quiescent plus a ~5.5 uA divider), so the BGA is kept; inner
balls are validated electrically per "U4 YBG assembly and ball-joint
verification" below.

U5/U6 use the active-high, slow-turn-on TPS22916C with output discharge.
Both have a 100 kΩ enable pull-down. RAK and microSD signal pins must be
high-impedance with internal pulls disabled before cutting power.
GPS I2C uses switched-rail pull-ups and its own GPIOs, separate from the
always-on management bus.

R43 is the microSD CMD pull-up: 10k from the **card side of R25**
(`SD_MOSI_CARD`, J4 pin 3) to **switched `+3V3_SD`**. It uses the same
0603 MPN as R27–R30. With the rail on, it draws about 330 uA while CMD is
low and only leakage while high. With the rail off and host GPIOs high-Z
without internal pulls, it introduces no always-on pull-up current.

## U4 YBG assembly and ball-joint verification

The 15-ball array cannot be inspected optically under the package, but the
TPS638221 pinout makes every single-point joint failure electrically
detectable. Ball map (rows A–E, columns 1–3):

| | Col 1 (edge) | Col 2 (interior) | Col 3 (edge) |
| --- | --- | --- | --- |
| A (edge) | A1 EN, single ball | A2 VIN | A3 VIN |
| B | B1 MODE, single ball | B2 LX1 | B3 LX1 |
| C | C1 AGND, single ball | C2 GND | C3 GND |
| D | D1 FB, single ball | D2 LX2 | D3 LX2 |
| E (edge) | E1 PG, single ball | E2 VOUT | E3 VOUT |

The only interior balls are B2/C2/D2, and each shares its net with an edge
partner: LX1 = B2+B3, GND = C2+C3, LX2 = D2+D3. Every single-ball pin (EN,
MODE, AGND, FB, PG) sits on the array perimeter. An open interior ball alone
is therefore electrically silent and benign at the <=2 A design envelope;
sustained operation near the 3.5–4 A peak capability requires both balls of
each power pair, so close that with the X-ray option below or a full-load
thermal check.

Open-ball symptoms — each single-point failure has a unique bench signature:

| Open ball(s) | Bench symptom |
| --- | --- |
| Any single interior ball | None; the edge partner carries the net |
| Both balls of a power pair (VIN / LX1 / LX2 / GND / VOUT) | No output, OCP or erratic regulation |
| EN (A1) | No output: the internal 800k pull-down disables the converter |
| FB (D1) | Wrong VOUT: the FB-to-AGND fixed-3.3 V selection is lost |
| MODE (B1) | Startup-latched ultrasonic mode: a 24 kHz signature replaces normal PFM bursts; the MODE net is grounded elsewhere and cannot be probed directly (SLVSIO8 Table 5-1, section 7.3.2) |
| PG (E1) | `BB_PG` at R39 pad 2 follows the rail through R39 during soft-start |
| AGND (C1) | Wrong or absent VOUT: the analog reference is lost |

Bench procedure (about 10 minutes, covers every single-point failure):

1. No-load power-up: VOUT = 3.3 V within tolerance.
2. Scope VOUT from a cold start at light load: normal PFM bursts, no
   continuous 24 kHz ultrasonic signature; MODE is latched at startup.
3. Scope `BB_PG` at R39 pad 2 through a power cycle. PG is held low through
   soft-start and released after regulation. An open E1 ball lets `BB_PG`
   follow the rail through R39.
4. Load the main rail to about 2 A: regulation holds without unusual droop or
   U4 heating. A fully open power pair fails outright; a partly open pair
   shows up as extra droop or heat at high current.

Optional definitive check: a one-off 2D X-ray of U4 (local EMS/assembly
services offer single-board BGA X-ray) shows all 15 balls, including bridges,
voids and non-collapsed balls.

Assembly notes: the footprint already implements the SLVSIO8 pp. 29–30 NSMD
land pattern and separate 0.25 mm paste apertures (0.10 mm stencil example).
DSBGAs self-center strongly during reflow; after cool-down, a very gentle
sideways nudge with tweezers should not move a seated package.

## USB startup policy

TUSB320 is on the main 3.3 V domain, avoiding an unpowered I2C target being
back-fed by bus pull-ups. EN_N has a 100k pull-up: it defaults to shutdown,
and ESP32 enables it only after the supply has been valid for at least 50 ms.
Disable it without USB; shutdown current remains part of the battery budget.
PORT and ADDR are grounded: sink-only, I2C address 0x60. The controller has
internal dead-battery CC terminations. U1 clamps CC1 and CC2 separately to
ground during ESD events. The controller provides the CC pull-downs.

BQ25628 POR input-current setting is 3.2 A, **not 100 mA**. R5 therefore
provides a conservative external startup clamp: 25.5k gives about 98 mA
nominal. R6/C9 are TI's specified 1.2k/330nF series RC branch in parallel
with that resistor for settings below 400 mA. The ILIM scale-factor tolerance
means the nominal 98 mA is not a guaranteed 100 mA ceiling; validate it before
claiming USB compliance.

After USB permission, firmware must first write the allowed IINDPM setting
(1 A only for a 1.5 A or 3 A advertisement), then clear EN_EXTILIM to bypass
the startup clamp. Do not bypass the clamp while POR IINDPM is still 3.2 A.
Default-current hosts require USB configuration and suspend handling.
On disconnect/current downgrade, restore conservative settings and shed loads.
Keep the register watchdog strategy consistent with this policy. The 1 A
budget is total USB input, not guaranteed battery charge current.

## Mechanical models / footprint review

All assigned model files are local. Exact copied STEP/STP models are used
where available, including ESP32, charger package, crystal,
microSD, battery holder, LED, passives and expansion connector.

USB4110, TUSB320 package, L1, U4, L2, U5/U6 and the RAK/socket assembly
use simplified VRML envelopes where a suitable STEP was unavailable. The ground
test pad, measurement jumpers and TC2030 pads use flat visual envelopes.
These models support schematic-to-PCB portability but do not establish
enclosure clearances. Replace with manufacturer models before mechanical signoff.

The TPS638221, Bourns SRP4020TA and TPS22916 footprints follow manufacturer
land patterns. The TPS22916 YFP0004 footprint uses 0.23 mm NSMD pads on
0.40 mm pitch, 0.05 mm radial mask relief and 0.25 mm paste apertures with
R0.05 corners. The nominal copper gap is 0.17 mm. The existing 0.20 mm
clearance rule flags the same four pad pairs on each switch after the swap.
The nominal mask web is 0.07 mm.

The JAE socket uses drawing SJ105219 (5.9 mm E-height). The library and PCB
both have 52 signal lands of 0.60 x 2.00 mm, centered at Y = +/-4.10 mm.
The hold-down tabs are at Y = +3.50 mm. These dimensions use the footprint's
local coordinates relative to the locating-hole row.

H1 uses KiCad's separate JAE MM60-EZH059 latch footprint, copied locally.
Socket locating holes are 25 mm apart, latch locating holes 24.2 mm apart,
centered on the same X datum. Their rows are 50.30 mm apart, per JAE MB-0147-5
page 9. On the placed board, H1 is (0, +52.60 mm) relative to J3 and both
are rotated 180 degrees. Both footprints and their PCB group are locked.
The card outline and datum notes are on Dwgs.User. H1's MP pads connect to GND.
Socket/card and latch 3D models are approximate envelopes.

Reference-placement validation (2026-12-04): the board now contains 110 imported
footprints. J3 is at (100, 120) mm and H1 at (100, 67.4) mm, both at 0 degrees,
in the locked assembly group with the existing drawing guide. All other 108
footprints retain their staging positions byte-for-byte. Saved-board reload
verifies the locks, centered locating-hole rows and 50.30 mm row separation.
Native courtyard/pad and opposite-face hole review finds no pair-placement
conflicts. PCB DRC changes from 273 to 271 violations, with 318 unrouted
connections in both; individual comparison shows only two removed silkscreen
overlaps. Missing outline and existing imported-footprint findings remain.
See `validation/rak-reference-check.json`; this is a placement reference,
not a completed-board or schematic-parity pass.

A0 host-board layout (2026-12-04, candidate `candidates/placement-a0`,
promoted): Edge.Cuts is now a 90 x 100 mm rounded rectangle (r = 2 mm, eight
locked shapes) spanning (55, 45)-(145, 145), built around the locked J3/H1
assembly. TH1's footprint changed from the SolderWire relief pair to
`my_footprints:R_0402_1005Metric_elBrewtor_Silk`, copied byte-for-byte from
elbrewtor (pads and graphics; model repointed to the local R_0402 STEP). The
part stays 103AT-4-70374; pin 1 is BAT_TS and pin 2 is GND. BT1 is at
(131, 95) mm, -90 degrees, B.Cu and TH1 at (127.16, 127.21) mm, 90 degrees,
B.Cu - the elbrewtor instance geometry was duplicated directly, so the
origin offset (-3.84, +32.21) mm and both pad patterns match elbrewtor
exactly (the thermistor bonds across the holder opening just below the
cell; elbrewtor carries a user-confirmed DRC suppression for this courtyard
pair, mirrored in `kicad/ellora.kicad_dru`). Both are locked in the new
BATTERY_HOLDER_AND_THERMISTOR group. Interface placements: U7 (70, 90) at 0
degrees, J1 (74, 141.325) at 0 degrees with the shell overhanging the south
edge 0.5 mm, J4 (64.88, 64) at -90 degrees with the card inserting through
the west edge. Four M3 mounting holes (3.2 mm, from KiCad's standard
footprints with local envelope models): H2 (140.25, 50.75), H3 (140.25,
139.25), H5 (61.75, 50.75) and H4 (61.75, 139.25) - H4 uses the Pad_Via
footprint with all nine copper pads on GND, elbrewtor's grounded-hole style
(elbrewtor used M2; M3 was chosen for A0). ERC is clean,
`validate_project.py` reports 114 components, 29 local footprints and 29
local models. DRC went from 271 to 62 violations with zero new individual
finding signatures (the staging-area silkscreen pile-ups resolved once the
moved footprints spread out), unrouted connections 318 to 319 - the added
node is H4's grounded hole - and schematic parity stays at 0. Mechanical
notes: keep front-side copper clear of BT1's NPTH holes at (123, 58.87),
(139, 67.38) and (123, 122.62) mm, keep the back side under the cell strip
component-free, keep about 10 mm U.FL cable relief south of U7, and expect
the microSD card to overhang the west edge during insertion and ejection.
The 104 remaining support components remain in their staging positions east
of the outline for the next placement pass.

A0 pass-2 layout (2026-12-04, candidate `candidates/placement-a0-r2`,
promoted; responds to manual repositioning of U7/J1/J4): the RAK assembly
moved down 5 mm as a rigid locked group - J3 is now (100, 125) and H1
(100, 72.4), with the 50.30 mm locating-hole row spacing and all 12 group
members preserved. U7 is centered on the RAK axis at (100, 56.0) at 0
degrees (its library reference text sat across the old top edge and now
sits beside the module at (110.8, 56)). J4 sits under the card: courtyard
west edge on the card's west edge (x = 85 mm) and courtyard centered
vertically in the card region (origin (93.925, 99.495)); the card ejects
4 mm further west (Hirose lock 17.55 / eject 21.55), clearing the card
shadow for access. The left edge moved in 20 mm: the outline is now
(75, 45)-(145, 145), 70 x 100 mm. The four M3 holes sit 5.75 mm from both
edges of their corners and each corner fillet is concentric with its hole -
a constant 2.3 mm standoff from the 3.45 mm hole courtyard, 2.55 mm from
H4's copper ring, 4.15 mm from the drill. H4 (SW, 80.75, 139.25) keeps all
nine pads on GND. J1 is centered on the new bottom edge at (110, 141.325) -
the exact USB4110 PCB-edge datum (0.5 mm shell overhang). DRC went 64 (the
manually moved state) to 62 violations with zero new individual finding
signatures - the two H1-reference-over-ESP-pad findings resolved -
unrouted connections stay 319 and schematic parity stays 0.

The microSD socket is 1.68 mm high. Ellora uses the height-2 MM60-52B1-E1
socket and MM60-EZH059-B5 latch shown on page 4 of JAE's catalog. The
3.15 mm height-axis callout paired with 4.8 mm is on page 3 for the shorter
MM60-EZH039-B5 latch. The corresponding height-axis callout is 5.15 mm on
Ellora's latch. The E1 socket drawing shows the inserted card centerline
about 4.05 mm from the host PCB. A nominal 1.00 mm card puts the bare card
underside about 3.55 mm above the PCB. Rear components on the RAK reduce
that clearance. JAE's under-module component guidance is under 1.80 mm,
so J4 is 0.12 mm below the guidance. Check the actual minimum clearance
over J4 with the RAK seated and latched.
[JAE MM60 catalog](https://static.chipdip.ru/lib/916/DOC041916004.pdf#page=4) ·
[Hirose DM3AT-SF-PEJM5 specification](https://www.hirose.com/en/product/p/CL0609-0031-0-00).

Battery assembly flipped to the front (2026-12-04, candidate
`candidates/placement-a0-r3`, promoted; user decision: single-side hand
assembly). BT1 and TH1 were flipped in place to F.Cu - origins unchanged at
(131, 95) and (127.16, 127.21), the elbrewtor XY relationship preserved with
mirrored handedness (KiCad now stores BT1 at 90 and TH1 at -90 degrees).
Tab and thermistor pad world positions are unchanged, so future routing
anchors are unaffected; the holder's three NPTH boss holes mirrored to
(123, 67.38), (123, 131.13) and (139, 122.62) mm - front-side copper must
clear them. The corner screw heads still clear the holder's plastic ends by
about 2.2 mm and the tabs by more, and the corner-hole courtyards clear the
holder's courtyard polygon (a narrow rail plus boss circles), so no new DRC
suppressions were needed. The cell now swaps from the component side; the
LoRa/GNSS antennas are external U.FL types on the RAK card, so the cell
poses no onboard-antenna shadowing. The back side is now completely
component-free. DRC stayed at 62 violations with zero new finding
signatures; unrouted 319 and parity 0 unchanged.

A0 routing rollback and manual re-placement (2026-12-05, manual): all routing
was rolled back to zero segments, zones and tracks. Big elements were
re-placed by hand: the locked RAK assembly moved to the top - J3 at
(102.5, 56.79) and H1 at (102.5, 109.39), both at 180 degrees, card field
drawn on Dwgs.User spanning x 87.5-117.5, y 56.79-107.74 - U7 to
(93.985, 128.51) at 180 degrees, J4 to (88.88, 94.96) at -90 under the card,
J1 unchanged at (110, 141.325) with U1 beside it at (108.73, 135.215) at 90
degrees. All other footprints remain in the east staging area (x 145-250).

A0 pass-3 placement (2026-12-05, candidate `candidates/placement-a0-r5`,
promoted): the battery assembly moved to the west side of the board on the
front, translated rigidly by (-42, 0) - BT1 to (89, 95) at 90 degrees and
TH1 to (85.16, 127.21) at -90 degrees, both still F.Cu and locked, the
elbrewtor-relative offset preserved (not mirrored), so the thermistor bond
geometry is unchanged. The holder spans x 78.5-99.5, y 56.5-133.5: the same
14 mm center-to-edge and 3.5 mm edge distances it had on the east, and still
exactly vertically centered. Its three NPTH boss holes are now (81, 67.38),
(81, 131.13) and (97, 122.62) mm; front-side copper must clear them. The
holder now overlaps the locked RAK card field, J4, U7 and H1 by design until
their next re-placement: DRC went 67 to 108 violations, 41 added, zero
removed, and every added finding touches BT1 or TH1 (courtyard overlaps,
pad-on-pad shorting, mask bridges, the J4 keepout and silk items). The
unrouted count moved 319 to 318 only because BT1's GND tab now overlaps
J3's MP2 GND pad and ratsnests as connected - an artifact of the same
temporary overlap, not a connectivity change. The four M3 holes moved 1 mm
toward both adjacent edges - H2 (140.25, 49.75), H3 (140.25, 140.25),
H4 (79.75, 140.25), H5 (79.75, 49.75) - so each now sits 4.75 mm from both
edges; the corner fillets were rebuilt concentric with the holes at
r = 4.75 mm, keeping the tangent-to-edges scheme. Remaining clearances:
drill-to-edge 3.15 mm, about 1.55 mm from H4's GND copper ring to the edge.
H2's and H5's reference silk flipped to the interior side (+4.15 mm) because
the old north-facing text clipped the new edge; H3/H4 keep theirs. H4 keeps
all nine pads on GND. ERC clean, `validate_project.py` unchanged (114
components, 29 footprints/models, parity 0), schematic untouched. RAK, J4,
U7 positions are deliberately left for manual re-placement; USB priority
guidance is below.

A0 pass-4 placement (2026-12-05, candidate `candidates/placement-a0-r6`,
promoted; responds to a manual alignment pass): the RAK assembly was moved by
hand to a vertical right-side arrangement - J3 (120.36, 106.69) at 0 degrees,
H1 (120.36, 54.09) at 0 degrees, card field on Dwgs.User x 105.36-135.36,
y 55.74-106.69 - with J1 (141.29, 119.97) at 90 degrees and U1
(135.1575, 121.2275) at 180 degrees on the east edge, U7 at (119.68, 128.94)
at 180 degrees, H5 moved to (102.37, 53.41) and H4 to (97.58, 139.9) near the
battery ends, and BT1/TH1/J4 unchanged. On top of that state, without moving
any placed component: the four mounting holes were swapped from M3 to M2
(2.2 mm drill) as new local footprints `MountingHole_2.2mm_M2` and
`MountingHole_2.2mm_M2_Pad_Via`, added to `my_footprints.pretty` as the
standard KiCad footprints plus local flat-envelope WRL models (4.9 mm box,
the M3 recipe); H4 keeps all pads on GND. H2 and H3 stay on the corner
scheme and followed the trimmed corners to (140.25, 54.75) and
(140.25, 135.25); H4/H5 keep the hand-placed XY. The board height went
100 -> 90 mm: top edge y 45 -> 50, bottom edge y 145 -> 140, outline now
(75, 50)-(145, 140) with the corner fillets unchanged at r = 4.75 mm,
tangent to the edges, concentric with H2/H3. Drill-to-edge clearance is
3.65 mm at H2/H3. H1's reference silk moved to offset (0, +7) because the
north offset clipped the new top edge and the (0, -2) silk text blocked the
gap. DRC went 69 to 71 violations: 1 removed (H1 x H5 courtyard overlap - the
M2 courtyard is smaller) and 3 added, all three `copper_edge_clearance` on
H4's grounded ring versus the new south edge - H4 sits at y 139.9, so its
4.4 mm pad ring and 2.2 mm drill cross y = 140 by about 2.1/1.0 mm. That is
the known consequence of not moving hand-placed components; nudge H4 north
(at least 2.5 mm keeps the ring 0.5 mm clear) or move it when the next
alignment pass lands. Unrouted stayed 319 (only parallel-pad listing churn
on J1/H4). ERC and `validate_project.py` unchanged (114 components, parity 0,
no errors). Schematic untouched.

A0 pass-5 placement (2026-12-05, candidate `candidates/placement-a0-r7`,
promoted; responds to a further manual alignment pass in which J3/H1 nudged
to (119.27, 106.19)/(119.27, 53.59) with the 52.60 mm spacing intact and the
west holes were pre-moved near the battery ends): the west holes went onto
the corner scheme - H5 to the north-west and H4 to the south-west corner -
and all four holes moved 1 mm closer to both adjacent edges, ending 3.75 mm
from both edges: H2 (141.25, 53.75), H3 (141.25, 136.25), H5 (78.75, 53.75),
H4 (78.75, 136.25). The corner fillets were rebuilt concentric with the
holes at r = 3.75 mm, still tangent to the edges; the outline stays
(75, 50)-(145, 140). Drill-to-edge is 2.65 mm at every corner; H4's GND ring
sits 1.55 mm from the edge, clearing the 0.5 mm copper-edge rule. H4/H5's
reference silk moved to offset (+3.5, 0) - the interior offsets would have
crossed the battery silk and the +3.0 mm attempt kissed H4's own via mask by
0.05 mm. DRC went 55 to 53 violations: 4 removed (H4's ring versus the old
south-west fillet and two H4/BT1 silk overlaps at the intermediate
position), 2 added - `courtyards_overlap` between BT1 and each of H4/H5,
both by only 0.05 mm: the hole courtyard circle (r 2.45) touches the
battery's courtyard margin (holder ends 56.25/133.75) while the real bodies
stay about 0.3 mm apart. The kiss disappears with any 0.1 mm battery nudge
or hole standoff increase, or with a reviewed courtyard-margin trim.
Unrouted stayed 319 (parallel-pad listing churn only). Parity 0, no
validation errors, schematic untouched.

A0 pass-6 placement (2026-12-05, candidate `candidates/placement-a0-r8`,
promoted): all four mounting holes moved another 0.5 mm toward both adjacent
edges - 3.75 -> 3.25 mm standoff from both edges: H2 (141.75, 53.25),
H3 (141.75, 136.75), H5 (78.25, 53.25), H4 (78.25, 136.75). Corner fillets
rebuilt concentric with the holes at r = 3.25 mm, still tangent to the
edges; outline unchanged at (75, 50)-(145, 140). Drill-to-edge 2.15 mm, H4's
GND ring 1.05 mm from the edge - both still clear the copper/hole edge
rules. This also pulls the hole courtyards out of the battery's courtyard:
the two 0.05 mm BT1 x H4/H5 courtyard overlaps from pass-5 are gone. DRC
53 -> 51 violations, zero added, two removed; unrouted 319 with only J1
parallel-pad listing churn; parity 0 and no validation errors.

A0 pass-7 placement (2026-12-05, candidate `candidates/placement-a0-r9`,
promoted; responds to a further manual alignment save): the RAK assembly
moved again by hand - J3 (116.21, 84.635) and H1 (116.21, 137.235), both at
180 degrees, 52.60 mm spacing intact - with J1 (132.99, 64.22) at 90
degrees, U7 (111.39, 62.59) at 180 degrees, J4 (125.615, 109.875) at -90
degrees, and H3's reference silk user-dragged to offset (-13.42, -64.16).
On top of that state: the east edge moved 10 mm inwards - outline now
(75, 50)-(135, 140), 60 x 90 mm - with H2/H3 following the corner scheme to
(131.75, 53.25)/(131.75, 136.75) and the NE/SE fillets rebuilt concentric at
r = 3.25 mm; the west edge, west holes and all placed components kept their
positions. J4's reference text (library offset, not user-dragged) mirrored
to the socket's west side after the new east edge clipped it. DRC 49 -> 55
violations, six added, zero removed - all six are known placement conflicts
to resolve in the next alignment pass: three are the SE corner hole versus
the latch's relocated east end (H1 x H3 courtyard overlap of about 1.9 mm,
an NPTH-in-courtyard finding and H1 silk over H3's hole); two are J1's shell
pads crossing the new east edge (pads at x 133.8 with copper past x 135);
one is the user-dragged H3 reference text now sitting on U7's silk at
(118.33, 72.59). Unrouted 319 unchanged; parity 0 and no validation errors.

A0 pass-8 (2026-12-05, promoted directly): repaired "Update PCB from
schematic" divergence and the U1 USB-ESD wiring regression.

- Root cause, holes: the board-side M2 hole footprints had been created
  without `(path ...)` symbol links, and the schematic's H2-H5 symbols still
  carried M3 footprint fields - so the updater deleted the M2 footprints and
  re-added M3 ones off-board. Schematic fixed first (source of truth):
  H2/H3/H5 Footprint fields -> `my_footprints:MountingHole_2.2mm_M2`, H4 ->
  `my_footprints:MountingHole_2.2mm_M2_Pad_Via`, the two embedded lib
  definitions and `my_symbols/ellora.kicad_sym` updated to match, and
  `validation/component_manifest.json` reviewed and updated for the M2
  swap. ERC clean (0 violations).
- Root cause, battery: the original locked BT1 and TH1 board footprints had
  lost their symbol links, so the updater added a fresh linked BT1 copy
  off-board (TH1's link had latched onto a staging R_0402 at (33.805,
  45.735)). The duplicate BT1, the four off-board M3 holes and the staging
  0402 were deleted; the original locked BT1 and TH1 were re-linked to
  their symbols (BT1 -> /064a0870, TH1 -> /222db2f4).
- Fresh M2 holes added WITH symbol links at the corner scheme (r = 3.25
  fillets concentric): H4 (grounded Pad_Via, all pads on GND) at TOP-RIGHT
  (131.75, 53.25) per user decision, H3 at (131.75, 136.75), H5 at (78.25,
  53.25), H2 at (78.25, 136.75). From now on "Update PCB from schematic"
  updates these in place instead of deleting/duplicating them.
- U1 wiring regression fixed in the schematic: a manual edit had moved
  EB_power_VCC onto the D2- pair (VBUS on pins 5/6) and dragged the
  USB_DM_CONN/USB_DP_CONN labels onto the left column (DM on pins 1/10, DP
  on NC pins 2/9, pins 4/7 floating). Restored the documented arrangement
  (HARDWARE.md "USB ESD"): EB_power_VCC back at (176.53, 44.45) on the
  pins-1/10 junction, labels back at (210.82, 44.45/54.61) on wires from
  the shorted 4/7 and 5/6 pairs, pins 2/9 re-flagged no-connect, stale
  flags on pins 4/7 removed. Verified by netlist re-export: all ten U1
  pins match the expected nets.
- DRC 60 -> 63 violations: only the known SE corner hole vs latch-end
  conflict remains as a new finding (H1's east end reaches x = 131.2 at
  y ~ 129-139; H3's courtyard starts at x = 129.3). Parity 0, validator
  clean, unrouted 319.
- USB4110-GF-A 3D model: KiCad's official footprint references
  `Connector_USB.3dshapes/USB_C_Receptacle_GCT_USB4110.step`, which neither
  the local KiCad 10.0.6 install nor the upstream kicad-packages3D repo
  ships; J1 keeps the local VRML envelope until the manufacturer STEP is
  added (GCT partcommunity portal, USB4110-GF-A rev B; drop it in
  `my_3d_models/` and repoint the footprint's model line).

A0 pass-9 (2026-12-06, candidate `candidates/placement-a0-r11`, promoted):
RAK assembly integrity repair after the update-from-schematic session.
Diagnosis: during the 22:07 schematic update, KiCad's updater ejected J3 and
H1 from the `RAK5146_SOCKET_AND_LATCH` group (the footprint instances
survive with their UUIDs, but the group's member list kept only the 10
drawing items), and the pass-8 promotion carried that broken group forward
without a group-integrity check. The J3/H1 geometry itself was never
misaligned - verified against the JAE MB-0147-5 datums on the repaired
board: socket locating holes 25.00 mm apart at y = 84.635, latch holes
24.20 mm apart at y = 134.935, row spacing exactly 50.300 mm, both rows
centered on x = 116.21 (both footprints at 180 degrees). H1 was therefore
NOT moved - moving it would break the factory alignment. Fixes: J3
(3c8f5e71) and H1 (851dbc50) restored as group members (12 total, original
alphabetical order) with `(locked yes)` re-applied as originally
documented; and H3 (the plain M2 hole placed at the south-east corner in
pass-8, which collided with the latch's east end by ~1.9 mm of courtyard)
moved north along the same 3.25 mm east-edge line to (131.75, 126.0) with
its reference at (131.75, 122.85) - the south-east corner itself is
physically occupied by the latch and cannot hold a corner-scheme hole.
DRC 63 -> 60 violations: the three H1-vs-H3 findings removed, zero added.
Group-integrity checks (member count, J3/H1 membership, lock state) are now
part of the pass checklist after any update-from-schematic or scripted
board edit. Parity 0, validator clean, unrouted 319.

A0 pass-10 (2026-12-06, candidate `candidates/placement-a0-r12`, promoted;
user-directed): the RAK card's east standoff zone covered H3 at its
(131.75, 126) retreat, and the latch blocked the south-east corner, so the
whole cluster was re-arranged instead of moving the hole sideways again.
H3 returned to the south-east corner (131.75, 136.75) - back on the corner
scheme, concentric with the r = 3.25 mm fillet like the other three
corners, reference silk at (131.75, 138.5) - and the RAK assembly
(`RAK5146_SOCKET_AND_LATCH`, rigid: J3, H1 and all ten drawing items) was
raised by exactly 5.259 mm, solved from H1's bounding box so the latch's
raised corner passes the H3 courtyard circle with a 0.2 mm gap ("barely
misses"). The solver uses the LARGE root of the clearance equation; the
small root (0.06 mm) leaves the hole centre inside the latch's y-span and
reproduces the corner collision. The ESP cluster (the unnamed group:
U7 + R1 + R2) and J4 moved up by the same 5.259 mm - J4 stays under the
card (the < 1.8 mm stack-up is unchanged) and clears the raised latch by
~3 mm. The battery holder group moved rigidly 1 mm west: BT1 (88, 95),
TH1 (84.16, 127.21). Post-move verification: socket/latch locating-hole
rows still 25.00/24.20 mm apart with exactly 50.300 mm row spacing and
zero x offset; U7's courtyard top at y = 52.86 (2.9 mm inside the north
edge); groups intact (RAK 12 members incl. J3 + H1 and locked, battery 2
locked, ESP cluster 3); native DRC unchanged at 60 violations with zero
added or removed findings. Parity 0, validator clean, unrouted 319.

A0 pass-11 (2026-12-06, candidate `candidates/placement-a0-r13`, promoted;
user-directed): the battery holder moved one more mm west - BT1 (87, 95),
TH1 (83.16, 127.21) - and the RAK assembly (`RAK5146_SOCKET_AND_LATCH`,
rigid: J3, H1 and all ten drawing items) slid west by 2.080 mm, solved from
the measured bounding boxes so the RAK's westmost courtyard (J3, x =
100.135) clears the battery's east courtyard (x = 97.855 after the move) by
exactly 0.2 mm - as close as DRC allows. J3/H1 now sit at (114.13,
79.375)/(114.13, 131.975); the locating-hole row spacing re-verified at
exactly 50.300 mm with zero x offset. Note the battery's bounding box
(which includes the courtyard rail and boss circles) now extends about
0.4 mm past the west board edge - legal, since courtyards may cross the
edge and the holder body stays 1.5 mm inside. Side effects handled: BT1's
reference silk (riding the holder's west side) clipped the west edge and
was repositioned to the holder's east side at (98.5, 95) after a first
attempt below the south end landed on the BAT_CELL tab copper. The latch,
now fully west of the H3 corner hole (east courtyard edge x = 129.155 vs
the hole courtyard from x = 129.3), no longer relies on the corner-diagonal
clearance. DRC 60 -> 59 violations: zero added, one removed (a pre-existing
BT1-silk/U7-reference overlap). Groups intact (RAK 12 incl. J3 + H1 and
locked, battery 2 locked, ESP cluster 3). Parity 0, validator clean,
unrouted 319.

A0 pass-12 (2026-12-06, candidate `candidates/placement-a0-r14`, promoted;
user-directed, four items):

1. RAK: the user moved J3/H1 to their final position ((114.13, 84.3) and
   (114.13, 136.9), both 180 degrees) as a rigid pair - re-verified: socket
   holes 25.00 mm, latch holes 24.20 mm, row spacing exactly 50.300 mm,
   zero x offset; alignment was NOT disturbed. The ten measurement drawings
   (stranded 4.9245 mm north) were translated by the identical delta to sit
   back on the footprints.
2. J1 (USB-C) edge-mounted exactly: origin (131.325, 62.5) at 90 degrees -
   center exactly 12.5 mm from the north edge, 3.675 mm from the east edge
   (the USB4110 PCB-edge datum, 0.5 mm shell overhang). Footprint locked.
   Its reference silk moved below the connector (131.325, 70.8) after the
   default position landed on U1's pad-2 copper.
3. J4 (microSD): origin (126.825, 110.0) at 90 degrees - body center
   exactly 30 mm from the south edge, connector front face (F.Fab east
   edge, origin + 8.175 mm) flush with the east board edge so the card
   enters from outside. The card-mouth silk still overhangs the edge by
   design (two known silk-edge findings moved with it).
4. USB nets renamed for KiCad differential-pair routing (native router
   recognises only +/- and _P/_N suffixes, not P/M): connector side
   USB_DP_CONN/USB_DM_CONN -> USB_D+/USB_D- (3 labels each), MCU side
   USB_DP/USB_DM -> USB_D_MCU+/USB_D_MCU- (2 labels each); board nets
   renamed in place (NETINFO_ITEM.SetNetname; the in-session name map goes
   stale but the saved file and any fresh load are correct);
   `component_manifest.json` (14 entries, slash-less names) and the
   critical-pin assertions in `scripts/validate_project.py` updated for the
   reviewed rename. ERC 0 violations, netlist re-exported.
   BONUS FIX exposed by the rename: the board's U1 pad nets were still
   scrambled from the earlier broken update-from-schematic (VBUS on pins
   5/6, data on pins 1/2/9, pins 4/7 floating) - the pass-8 repair had
   fixed the schematic and footprint links but the pads had never been
   re-synced. All 383 netlist (ref,pin)->net assignments were applied
   verbatim (8 U1 pads changed, everything else already matched); the whole
   USB chain re-verified: J1 on /USB_D+/-, R1 bridging /USB_D+ to
   /USB_D_MCU+, R2 bridging /USB_D- to /USB_D_MCU-, U7 pins 13/14 on the
   MCU-side pair, U1 pins 1/10 VBUS, 4/7 /USB_D-, 5/6 /USB_D+, 3/8 GND,
   2/9 unconnected.
   DRC 59 -> 57 violations, unrouted back to 319. Groups intact (RAK 12
   incl. J3 + H1 and the realigned drawings, battery 2, ESP cluster 3).
   Parity 0, validator clean.

A0 pass-13 (2026-12-06, candidate `candidates/placement-a0-r15`, promoted;
user-directed): the battery holder assembly flipped 180 degrees in place -
BT1 (87, 95) from 90 to 270 degrees (KiCad stores it as -90), TH1
(83.16, 127.21) from -90 to 90 degrees, both still F.Cu and locked, origins
unchanged. The end tabs swapped: BAT_CELL now at the north end (87, 55.31),
GND at the south end (87, 134.69); TH1's BAT_TS/GND pads swapped
orientation at the same bonding spot. Reference texts re-pinned at their
pre-flip absolute positions (BT1 (98.5, 95), TH1 (84.33, 127.21)) so they
do not rotate into the board edge. The holder courtyard is symmetric, so
the battery-RAK 0.2 mm gap and the west-edge courtyard overhang are
unchanged; DRC net-zero (two pre-existing BT1-silk overlaps moved with the
flipped outline, one against U7's reference and one near H2's reference).
Baseline note: the user's intervening save dissolved the unnamed ESP
cluster group (U7 + R1 + R2) and moved J4/U7 - captured as the pass-13
baseline, not modified. Battery group (2 members) and RAK group (12)
intact. Parity 0, validator clean.





## Routing priority plan (2026-12-05)

Ranked for placement and routing; re-verify against the stackup before
fabrication.

1. U4 TPS638221 buck-boost loops - LX1/LX2 to L2 (SRP4020TA-R47M) with C11/C12/C30
   and VIN caps as tight as the YBG layout allows; fastest di/dt nodes on the
   board and the EMI source that can disturb USB, the 32 kHz crystal and GPS.
2. U3 BQ25628 power path - VBUS from J1, SW/L1 loop, C24 on SYS, BAT+ tabs
   through JP1 to BT1, thermal pad, R5/R6/C9 at ILIM.
3. USB D+/D- diff pair J1 -> U1 -> U7 (GPIO 19/20): matched, via-free, solid
   ground reference, series resistors at the MCU, ESD ground via at U1, kept
   away from the LX/SW nodes. ESP32-S3 USB is Full-Speed 12 Mbps, so timing
   is forgiving; pair discipline and EMI separation are what matter. Keep
   CC1/CC2 from J1 through U1 to U2 short. Keep the D2 path from J1 VBUS and
   back to ground short.
4. +3V3 distribution - U4 VOUT to JP2/JP5 and U7 decoupling at the module
   pins; U5/U6 switched rails with JP3/JP4.
5. BAT+/SYS high-current paths, TH1 sense line.
6. X1 32.768 kHz crystal at U7 pins 15/16 - small guarded loop away from the
   switchers.
7. RAK bundle through J3 - SPI (GPIO 10-13, R17-R20 near the
   card), GPS UART 17/18, PPS 21, GPS reset/standby 38/39, concentrator
   reset 14, RAK_EN 45, GPS I2C 8/9. Socket lands are fixed anchors.
8. microSD - GPIO 40-42, CS 6 and SD_EN 46, with R43 at the card side of R25.
9. Management I2C (GPIO 4/5) with PM_INT_N / ACCEL_INT wake lines.
10. TC2030 programming (GPIO 0, 43, 44, ESP_EN), LEDs (47/48), and TP3 (GND).

Non-trace priorities that outrank any of the above: the RAK card field
keep-out, U7 U.FL keep-out with about 10 mm cable relief, microSD card
eject/insertion space, and battery boss-hole copper clearances.



Bench verification before release: USB startup/default-current behavior,
empty-battery boot, switch inrush and shared-rail droop, off-state signal leakage,
crystal startup, effective MLCC capacitance, charger thermals, cell protection,
and U4 YBG assembly/ball-joint verification per the dedicated checklist above.
D2 clamps VBUS transients. The VBUS and CC protection is for brief pulses.
Survival of sustained overvoltage would require a series disconnect.

## 32.768 kHz crystal bring-up

1. Populate X1 with the 12.5 pF FC-135R, fit C15/C16 at 18 pF C0G, and
   leave R40 DNP. Check the two crystal connections and the capacitor grounds
   with the board unpowered.
2. Select the external 32 kHz crystal as the RTC slow-clock source in the test
   firmware. Check the boot log for startup or fallback messages and verify
   the active source in firmware. Scope observation alone cannot establish
   which clock the ESP32 selected.
3. Use a scope channel on 3.3 V or ESP_EN as the startup trigger. Look for a
   steady signal near 32.768 kHz (period about 30.52 µs) with a non-contact
   pickup held close to the crystal trace or an active probe around 1 pF
   or less. A weak pickup may show no trace even if the crystal is running.
   If using an active probe, use a short local ground and probe only one
   crystal node at a time. A typical 10× passive probe can add capacitance
   comparable to either 18 pF load capacitor and change frequency or stop
   oscillation. Use it on the trigger channel.
4. Repeat full power cycles with the probe removed. Record any fallback,
   startup time and whether the RTC wakes the ESP32 from deep sleep. Repeat
   at the lowest intended supply voltage and coldest intended temperature.
5. To measure frequency error for trimming, use a calibrated scope timebase
   or count raw RTC ticks against a trusted PPS reference. Use the same
   observation method before and after each change. If the measured clock
   runs fast at room temperature, try increasing both load capacitors by
   one step. If it runs slow, try decreasing both. Repeat the startup checks
   after a capacitor change.

[Epson FC-135R specifications](https://download.epsondevice.com/td/pdf/app/FC-135R_en.pdf)
and [Espressif RTC clock-source guidance](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html#rtc-clock-source-optional).

## Primary references

- [RAK5146 pinout / SPI + GPS variant](https://docs.rakwireless.com/product-categories/wislink/rak5146/datasheet/)
- [BQ25628](https://www.ti.com/lit/ds/symlink/bq25628.pdf)
- [TPS638221 / YBG land pattern](https://www.ti.com/lit/ds/symlink/tps638221.pdf)
- [TPS63802 (leadframe alternative)](https://www.ti.com/lit/ds/symlink/tps63802.pdf)
- [TPS631000 (leadframe alternative)](https://www.ti.com/lit/ds/symlink/tps631000.pdf)
- [TPS22916](https://www.ti.com/lit/ds/symlink/tps22916.pdf)
- [TI YFP0004 land pattern](https://www.ti.com/lit/ml/mxbg055r/mxbg055r.pdf#page=2)
- [TUSB320](https://www.ti.com/lit/ds/symlink/tusb320.pdf)
- [ESP32-S3 module](https://www.espressif.com/documentation/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf)
- [JAE socket drawing SJ105219](https://s3.amazonaws.com/snapeda/datasheet/MM60-52B1-E1-R650_JAE_Electronics.pdf)
- [Bourns SRP4020TA specifications and land pattern](https://www.bourns.com/docs/product-datasheets/srp4020ta.pdf)

## Schematic section reuse

The charger, USB-C connector, USB ESD, TC2030 header, LF crystal and status LED
circuits originated in elbrewtor. References were mapped to Ellora; all symbol,
footprint and model dependencies remain project-local. The December cleanup
reflows these circuits onto one **A2 landscape sheet (594 × 420 mm)**, retaining
component identifiers and local connectivity. Numbered headings replace the
section boxes; the startup filter joins the charger section, and ERC flags sit
on their relevant supply rails. Programming, crystal and LED circuits are
grouped with the MCU. Long component descriptions remain hidden metadata.

Necessary adaptations to those copies:

- USB-C: the TUSB320 provides the CC pull-downs. U1 clamps both CC lines,
  which continue to the TUSB320.
- Charger: R5 remains 25.5k; the additional R6/C9 filter is in the adjoining
  charger area. QON keeps the agreed pushbutton in the original reed
  switch position. C7 remains 22uF; C24 copies the source’s additional 10uF SYS
  capacitor. JP1 is fabricated open for hand soldering or battery profiling.
- Programming: BOOT maps to S3 GPIO0. TC2030 now follows elbrewtor’s wiring:
  1 = +3V3_ESP, 2 = UART_TX (ESP output), 3 = ESP_EN,
  4 = UART_RX (ESP input), 5 = GND, 6 = ESP_BOOT.
- LF crystal: reuse the two-pad FC-135 symbol and land pattern for FC-135R.
  X1 pin 1 is XTAL32_N and pin 2 is XTAL32_P. Load capacitors are 18 pF
  and parallel resistor R40 is DNP.
- USB ESD: U1 pins 1/10 = USB_D-, 2/9 = USB_D+, 4/7 = CC1,
  5/6 = CC2 and 3/8 = GND. Pins 6/7/9/10 are pass-through pads per the
  [TI DQA pinout](https://www.ti.com/lit/ds/symlink/tpd4e05u06.pdf#page=4).
  The data series resistors remain beside the MCU. D2 connects TI's IO
  pin 1 to VBUS and ground pin 2 to GND. Its footprint follows the TI
  DYF0002A example with 0.90 × 0.50 mm pads on 2.60 mm centers.
  [TSD05 pinout and land pattern](https://www.ti.com/lit/ds/symlink/tsd05.pdf).

J3 and H1 keep their existing symbol UUIDs. The project’s placeholder root
registration was replaced by the schematic’s actual UUID. The PCB file is
byte-for-byte unchanged by this schematic restyling. The association report
checks both existing footprint paths; it does not assert that the UI toolbar
was tested. Reopen the project from its `.kicad_pro` before updating the PCB.

## Added elbrewtor sensor sections

U9 (TMP117AIDRVR) and U10 (BMA400) preserve the source sections’ component
placement, local wires, decoupling and interface straps. They share management
I2C with the charger and USB controller. TMP117 ADD0 is grounded (0x48); BMA400
SDO is grounded and CSB is high for I2C (0x14). No new I2C pull-ups are needed.

JP6 supplies +3V3_TEMP and JP7 supplies +3V3_ACCEL when hand-soldered closed.
Firmware should select the sensors’ low-power or shutdown modes when idle.
Leaving a profiling jumper open can allow backfeeding through I2C, as with
other isolated measurements.

C25 is the TMP117 bypass capacitor; C26/C27 bypass BMA400 VDDIO/VDD. Both
source footprints and assigned 3D models are inside the project. TMP117’s
thermal pad remains NC and has no paste, matching elbrewtor’s footprint.

ACCEL_INT connects to RTC GPIO1. TMP117 ALERT connects to the shared PM_INT_N
net on RTC GPIO2. R41 and R42 are DNP, and the shared net uses the existing
R33 pull-up. Both sensors can trigger
deep-sleep wake after firmware configuration. No strap pin was repurposed.

The PCB and project registration were unchanged when adding these sections.

## Sensor deep-sleep wake wiring and impacts

- BMA400 INT1 → ACCEL_INT → ESP32-S3 module pin 39 / RTC GPIO1.
  Configure INT1 as active-low **push-pull** with latched motion/activity wake.
  R41 stays DNP because the dedicated push-pull driver supplies both levels.
- TMP117 ALERT → PM_INT_N → module pin 38 / RTC GPIO2. It shares the
  existing wired-OR interrupt with BQ25628 and TUSB320. Keep TMP117 POL=0
  (active low); its ALERT output is open-drain. R42 becomes DNP so R33 remains
  the single populated pull-up.
- GPIO1 previously read VBUS_SENSE. Its R15/R16/C18 divider/filter is removed.
  USB power detection now uses BQ25628 Charger_Status_1 (0x1E), VBUS_STAT:
  for **BQ25628**, 000 = not powered from VBUS, 100 = unknown adapter.
  VBUS_FLAG is register 0x21 bit 0; keep VBUS_MASK (0x24 bit 0) at 0 to
  receive attachment/removal interrupts. Read status at startup as well.
  BQ25628’s ADC can measure VBUS if an actual voltage reading is needed.

This adds no ICs and removes three passive components. RAK/GPS, independent
RAK/SD power controls, USB data, oscillator, programming and boot straps keep
their existing pins. GPIO1 no longer provides direct ADC/edge-based VBUS
sensing. This status reflects charger input/power state, not a raw VBUS threshold;
firmware must account for disabled power-path/fault modes and use the charger
VBUS ADC when it needs raw-voltage confirmation.

Firmware setup before deep sleep:

1. Keep the sensor supply bridges closed. Put BMA400 in a motion-capable
   low-power mode; keep TMP117 doing periodic conversions if temperature
   wake is required. A sensor in shutdown cannot detect new events.
2. Configure BMA400’s active-low push-pull INT1 and motion threshold/latching.
   Set TMP117 temperature thresholds, conversion cadence and POL=0.
3. Service and clear pending events, confirm both wake lines are high, disable
   conflicting input pulls, then arm EXT1 ANY_LOW for RTC GPIO1 and GPIO2.
4. On GPIO2 wake/interrupt, inspect **all three** devices over I2C. Charger/USB
   events can also wake the board. A level held low by one device can hide
   another device’s falling edge, so continue status servicing while asserted;
   do not rely only on a fresh edge for USB detection.
5. Clear/rearm the sensor event according to its latch/alert mode before
   sleeping again, or an asserted level will immediately wake the ESP32.

Wake sensing needs the selected sensors powered and measuring; its current
is above their shutdown current. TMP117 is typically 3.5uA at a 1Hz conversion
cycle, versus 150nA in shutdown. Total board sleep current also includes the
ESP32, power supplies, charger and any enabled RAK/SD domains. No firmware
or physical wake test is included in this schematic change.

Primary references: [ESP32-S3 sleep modes](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/system/sleep_modes.html),
[BMA400 datasheet](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bma400-ds000.pdf),
[TMP117 datasheet](https://www.ti.com/lit/ds/symlink/tmp117.pdf),
[BQ25628 datasheet](https://www.ti.com/lit/ds/symlink/bq25628.pdf).

## ESP32 external antenna variant

U7 is ESP32-S3-WROOM-1U-N16R8: external Wi-Fi/BLE antenna connector,
16MB flash and 8MB octal PSRAM. The symbol, BOM and assigned footprint
now identify the 1U variant. GPIO wiring, RTC sensor wake inputs and the
reserved octal-PSRAM pins are unchanged. The 1U module is shorter than the
PCB-antenna variant; its matching footprint is assigned for future placement.

A separate 2.4GHz antenna and compatible cable are required; connect to the
module’s RF connector. No RF feed trace or extra antenna connector is added
to the host schematic. Keep room for cable mating and strain relief during
layout. This is independent of the RAK card’s LoRa/GNSS antenna connections.

The footprint and STEP model are copied from
[Espressif’s KiCad library](https://github.com/espressif/kicad-libraries),
including its model offset (-9, -9.75, 0mm), with project-local model paths.
The PCB remains unchanged (only J3/H1 are placed there).

## Dedicated GPS I2C and peripheral shutdown

GPS uses its own I2C bus on GPIO8 (SDA) and GPIO9 (SCL). R36/R37 pull it up
only to switched `+3V3_RAK`. GPIO4/5 and R31/R32 remain the management bus on
always-on `+3V3`. The schematic removes U8, U11 and U12 and their bypass
capacitors C21, C28 and C29. RAK SPI uses direct MISO and keeps R17/R18/R19
in series with SCK/MOSI/CS. R20 retains the switched card-side CS pull-up.

`RAK_EN` moves to GPIO45 and `SD_EN` to GPIO46. R11/R12 keep both enables
low during reset. These are boot straps, and GPIO46 must stay low for
normal download mode. The N16R8 module fixes the flash supply voltage by
eFuse. See [Espressif's module datasheet](https://www.espressif.com/sites/default/files/documentation/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf)
and the [TPS22916 ON thresholds](https://www.ti.com/lit/ds/symlink/tps22916.pdf#page=4).

Before removing power, stop bus traffic and release the affected ESP32
pins to high impedance with internal pulls disabled, including GPS UART
TX, reset and standby, and concentrator reset for the RAK branch. Keep
pins released until the corresponding rail and peripheral have settled
on startup. Verify cold boot, reset from both branches on, download mode,
and off-state rail voltage and current before relying on power gating.

The PCB matches the current schematic. J3 pin 47 connects to the direct
RAK MISO net. U8, U11, U12 and C21, C28, C29 were removed from the PCB,
and the existing GND test pad was synchronized to reference TP3. Native
KiCad DRC reports zero schematic-parity findings and 282 connections
still to route. Verify GPS I²C on the purchased RAK5146-215.

On the prototype, measure battery-only sleep current in series at JP1 with
a 3.6 V source. Turn off the charger ADC, leave CC_EN_N high, switch RAK and
microSD off, and confirm the wake inputs are idle. Compare the settled
current with the calculated targets of approximately 18 µA with BMA400
25 Hz low-power mode and unaveraged 1 Hz TMP117, or 43 µA with BMA400
normal OSR 3 and eight-sample 1 Hz TMP117. Use JP5 through JP7 for branch
measurements if needed.
