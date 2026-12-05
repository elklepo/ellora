# Ellora hardware reference — A0

The schematic is the source of truth. This revision implements the agreed
SPI + GPS configuration; no LBT or fuel gauge. Initial PCB placement is limited
to the RAK socket and retention latch; there is no routing or host-board outline.

## Selected components and reuse

| Ref | Component | Source |
| --- | --- | --- |
| U1 | TPD4E05U06DQAR USB data-line ESD | Elbrewtor |
| U2 | TUSB320IRWBR Type-C sink controller | New |
| U3 | BQ25628RYKR charger / power path | Elbrewtor |
| U4 | TPS638221YBGR buck-boost | New |
| U5, U6 | TPS2291L02BYCJR load switches | Elbrewtor part, two instances |
| U7 | ESP32-S3-WROOM-1U-N16R8 | Replaces elbrewtor's C6 |
| U8 | TS5A23166DCUR dual switch, GPS I2C isolation | Lower-power replacement for SN74LVC2G66 |
| U11, U12 | TS5A23166DCUR dual switches, all four RAK SPI lines | New; same DCU footprint/model as U8 |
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
| X1 | FC-135 32.7680KA-A5 | Elbrewtor |
| L1 | DFE201612E-1R0M=P2, 1 uH | Elbrewtor |
| L2 | XFL4015-471MEC, 0.47 uH | New; regulator needs higher current capability |
| D1 | 150066RV54050 red/green LED | Elbrewtor |
| SW1 | EVP-6AWD40, charger QON | Elbrewtor button part |
| SW2, SW3 | EVP-6AWD40, RESET / BOOT, DNP | Elbrewtor button part |

Common resistors and capacitors reuse elbrewtor's 0603/0805 families and exact
MPNs where values match. TPS63900, ESP32-C6 and reed switches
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
| 8 | RAK power enable |
| 9 | microSD power enable |
| 10, 11, 12, 13 | RAK CS / MOSI / SCK / MISO |
| 14 | RAK concentrator reset, active high |
| 15, 16 | 32.768 kHz crystal |
| 17, 18 | GPS host TX / RX |
| 19, 20 | USB D- / D+ |
| 21 | GPS PPS |
| 38, 39 | GPS reset / standby, active low |
| 40, 41, 42 | microSD SCK / MOSI / MISO |
| 43, 44 | Programming UART TX / RX |
| 47, 48 | Red / green LED sinks |

GPIO35-37 are not used because N16R8 uses octal PSRAM. GPIO3/45/46 are left
free of peripheral loads because they are straps. No firmware is included.

## Power and measurement

USB VBUS / battery -> BQ25628 SYS -> TPS638221 -> 3.3 V. JP2 feeds the main
rail; JP5 isolates ESP32 consumption. U5/U6 switch RAK and microSD, with JP3/JP4
for branch measurements. JP1 permits battery-series measurement and Otii supply
injection. Jumpers are bridged by default. For injection, disconnect any cell
and use the intended battery-side pads; USB can also feed the power path.

TPS638221 is configured for fixed 3.3 V by tying FB (D1) directly to AGND;
the obsolete R9/R10 divider is removed. MODE is grounded for PFM operation and
is latched at startup. L2, XFL4015-471MEC, is the exact part in TI's table 8-5.
C11/C12 provide two 22 uF output capacitors; C30 adds the recommended 100 nF
high-frequency bypass nearest VOUT. Verify >=14 uF effective output capacitance
and >=5 uF effective input capacitance, including DC bias. TI's two-22-uF
example applies to VIN >=2.6 V, VOUT =3.3 V and IOUT <=2 A; higher peak loads
still require capacitance and transient review.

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

Both load switches have a 100k enable pull-down. RAK and microSD signal pins
must be high-impedance with internal pulls disabled before cutting power.
GPS I2C has explicit analog isolation and switched-rail pull-ups. UART TX,
SPI and GPS control pin shutdown remains a firmware obligation.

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
| PG (E1) | TP6 never goes actively low during soft-start; it just follows the rail through R39 |
| AGND (C1) | Wrong or absent VOUT: the analog reference is lost |

Bench procedure (about 10 minutes, covers every single-point failure):

1. No-load power-up: VOUT = 3.3 V within tolerance.
2. Scope VOUT from a cold start at light load: normal PFM bursts, no
   continuous 24 kHz ultrasonic signature; MODE is latched at startup.
3. Scope TP6 through a power cycle: PG held low through soft-start and
   released after regulation; an open E1 ball shows TP6 following the rail.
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
internal dead-battery CC terminations. No external CC TVS or CC pull-downs.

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
where available, including ESP32, charger package, load switches, crystal,
microSD, battery holder, LED, passives and expansion connector.

USB4110, TUSB320 package, L1, the new regulator, L2 and the RAK/socket assembly
use simplified VRML envelopes where a suitable STEP was unavailable. Bare PCB
test pads, measurement bridges and TC2030 pads use flat visual envelopes.
These models support schematic-to-PCB portability but do not establish
enclosure clearances. Replace with manufacturer models before mechanical signoff.

Custom TPS638221 and XFL4015 footprints were drawn from manufacturer land
patterns. The JAE socket uses drawing SJ105219 (5.9 mm E-height). Its draft
contact-row spacing and tab locations were corrected before initial placement:
signal lands are 0.6 x 1.6 mm at Y = +/-4.1 mm and hold-down tabs at Y = +3.5 mm,
relative to the locating-hole row. Independently review before fabrication.

H1 uses KiCad's separate JAE MM60-EZH059 latch footprint, copied locally.
Socket locating holes are 25 mm apart, latch locating holes 24.2 mm apart,
centered on the same X datum. Their rows are 50.30 mm apart, per JAE MB-0147-5
page 9. For the current footprint origins, H1 is (0, -52.60 mm) relative to J3;
both are at 0 degrees. Both footprints and their PCB group are locked. The card
outline and datum notes are on Dwgs.User. H1's MP pads connect to GND.
Verify actual RAK underside clearance before fabrication. Socket/card and latch
3D models remain approximate envelopes; the illustrated support plane is 3.55 mm
above the host PCB, distinct from the connector's overall height.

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

microSD-under-card stack-up (verified 2026-12-04): Hirose DM3AT-SF-PEJM5
profile is 1.68 mm above the board (Hirose CL0609-0031-0-00 detailed
specification). The JAE MM60-52B1-E1 is the height-2 stand-off type (5.9 mm
mounted height), for which JAE's MB-0147 catalog states components of under
1.8 mm height may be placed below the module. 1.68 < 1.8 mm, so the socket
fits beneath the seated RAK5146 with 0.12 mm margin - tight; measure the
physical card's underside components before fabrication (standing check).
The RAK5146's only stated mPCIe deviation is total thickness (5.5 mm at its
thickest, top side).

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
poses no onboard-antenna shadowing. DRC stayed at 62 violations with zero new
finding signatures; unrouted 319 and parity 0 unchanged.

A0 full placement (2026-12-05, candidate `candidates/placement-a0-r4`,
promoted): all 114 footprints placed. User architecture decision: the top
side carries only the large parts - J3/H1, BT1/TH1, U7, J1, J4 and the
mounting holes; every other component lives on B.Cu (supersedes the
single-side assembly decision of the battery flip). microSD seating: the
DM3AT is push-push (TI/Hirose: ejects the card 4.0 mm for removal), so the
footprint fab outline is the 4.0 mm eject position; the pushed-in card edge
sits at x = 76.0, 1 mm inboard of the west edge for larger cards, and the
west edge gained a finger cutout x 75.0-76.9, y 87.995-101.095 (card plus
1 mm per side, 1 mm lead-in fillets at the mouth, 0.5 mm fillets inside,
east end 0.55 mm clear of the socket's front latch pads at 77.45 under the
0.5 mm copper-edge rule). Power section per TI layout sections (BQ25628
11.1, TPS638221 8.4.1): U3 at (108.5, 130.0) rot 180 (VBUS/PMID/SW south
toward J1, SYS/VBAT north, I2C west of the SW node), L1 west of U3, PMID
chain C6 (100 nF) then C5 (10 uF), C1 (1 uF) at VBUS, C7 (22 uF) then C24
(10 uF) at SYS, C8 (10 uF) at VBAT, ILIM network R5 + R6/C9 east, TS divider
R7/R8 east toward TH1, C4 at REGN, C3 (BTST) same-side - documented deviation
from TI's opposite-side bootstrap rule, tighter loop given the free bottom.
U4 at (107.8, 119.8) rot 180 with L2 west at the LX balls, C30 (100 nF)
closest to VOUT then C11/C12 (2x22 uF), C10 (10 uF) closest to VIN, JP2 as
the 3V3 exit. USB front end under J1: U1 ESD and U2 (TUSB320) with R3/R4/C2
on 1-3 mm via drops. Battery path: JP1 + TP2 re-anchored to the BAT_CELL tab
at (131, 55.3) with TP1; the BT1 GND tab is at (131, 134.7). Sensors: U10
(BMA400) at (111, 96) near board center; U9 (TMP117) at (79.8, 56) north-west,
away from charger/buck-boost heat. U7 support: X1 + C15/C16 + R40 under the
XTAL32 pads (8/9, west column), R1/R2 at the USB pads (13/14), C17 at EN,
C13/C14/C19/C20 on +3V3_ESP, J2 (TC2030) east of the module for bottom probe
access, SW2/SW3 (DNP) bottom-facing - pending user decision if any actuated
part moves top. J5 (management I2C) at the west edge (78.5, 116) rot 90.
Unlocked functional groups: USB_MANAGEMENT (5), CHARGER (20), BUCK_BOOST (9),
RAK_INTERFACE (19), SD_CARD (15), ESP32_SUPPORT (16), LED_INDICATOR (3),
BMA400 (6), TEMP_SENSOR (4), MANAGEMENT_I2C (5); the two locked assembly
groups unchanged. POWER_SUPPLY was split into the three power groups
(2026-12-05); the SENSORS group was split into BMA400 (U10, C26/C27, R41,
JP7, TP7) and TEMP_SENSOR (U9, C25, R42, JP6); R13/R14 are the EN/BOOT
pull-ups and sit in ESP32_SUPPORT, with R34/R35 as the LED resistors in
LED_INDICATOR. U10 (BMA400) is locked alone at the exact board middle
(110, 95) per user decision 2026-12-05; its group stays unlocked.U10's courtyard was rebuilt in `my_footprints:QFN_BMA400_BOS` and the board
instance (was 20 degenerate segments; eliminated all 18 baseline
malformed_courtyard findings); the flip leaves one lib_footprint_mismatch
parity artifact on U10 expected to clear at the next GUI round-trip.
Placement DRC: 62 baseline -> 45 violations (39 clearance + 4 hole_clearance
+ 1 text_height baseline-known, plus the U10 parity artifact), unrouted 319
unchanged, zero new copper signatures; same-face courtyard overlaps zero
except the user-confirmed TH1/BT1 pair; bottom pads verified clear of all
NPTH features (J3 locating pins at (87.5, 125)/(112.5, 125), J1 shell posts,
BT1 bosses). Validation records: `validation/sd-edge-cutout-check.json`,
`validation/flip-to-bottom-check.json`, `validation/cluster-groups-check.json`.
No routing exists yet; unrouted 319 is the routing pass's input.

Bench verification before release: USB startup/default-current behavior,
empty-battery boot, switch inrush and shared-rail droop, off-state signal leakage,
crystal startup, effective MLCC capacitance, charger thermals, cell protection,
and U4 YBG assembly/ball-joint verification per the dedicated checklist above.
No standalone VBUS TVS or overvoltage disconnect is populated in A0; U1 is for
D+/D- only. This is distinct from the explicitly omitted CC protection.

## Primary references

- [RAK5146 pinout / SPI + GPS variant](https://docs.rakwireless.com/product-categories/wislink/rak5146/datasheet/)
- [BQ25628](https://www.ti.com/lit/ds/symlink/bq25628.pdf)
- [TPS638221 / YBG land pattern](https://www.ti.com/lit/ds/symlink/tps638221.pdf)
- [TPS63802 (leadframe alternative)](https://www.ti.com/lit/ds/symlink/tps63802.pdf)
- [TPS631000 (leadframe alternative)](https://www.ti.com/lit/ds/symlink/tps631000.pdf)
- [TMUX1112 (quad-switch alternative)](https://www.ti.com/lit/ds/symlink/tmux1112.pdf)
- [TPS2291L02](https://www.ti.com/lit/ds/symlink/tps2291l02.pdf)
- [TUSB320](https://www.ti.com/lit/ds/symlink/tusb320.pdf)
- [TS5A23166 DCU pinout](https://www.ti.com/lit/ds/symlink/ts5a23166.pdf)
- [ESP32-S3 module](https://www.espressif.com/documentation/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf)
- [JAE socket drawing SJ105219](https://s3.amazonaws.com/snapeda/datasheet/MM60-52B1-E1-R650_JAE_Electronics.pdf)
- [Coilcraft XFL4015, document 769-2](https://www.coilcraft.com/getmedia/84927b8b-f089-421b-a7f4-a0fa23afe908/xfl4015.pdf)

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

- USB-C: remove the two external 5.1k CC resistors and their ground branches.
  CC1/CC2 connect directly to the TUSB320; there is no added CC protection.
- Charger: R5 remains 25.5k; the additional R6/C9 filter is in the adjoining
  charger area. QON keeps the agreed pushbutton in the original reed
  switch position. C7 remains 22uF; C24 copies the source’s additional 10uF SYS
  capacitor. The battery bridge footprint remains bridged at assembly.
- Programming: BOOT maps to S3 GPIO0. TC2030 now follows elbrewtor’s wiring:
  1 = +3V3_ESP, 2 = UART_TX (ESP output), 3 = ESP_EN,
  4 = UART_RX (ESP input), 5 = GND, 6 = ESP_BOOT.
- LF crystal: copy the actual FC-135 symbol and its parallel 10M resistor R40.
  X1 pin 1 is XTAL32_N, pin 2 is XTAL32_P; load capacitors remain 18pF.
- USB ESD: preserve elbrewtor’s channel arrangement, including its VBUS channel.
  U1 pins 1/10 = VBUS, 4/7 = USB_DM_CONN, 5/6 = USB_DP_CONN,
  3/8 = GND; 2/9 remain NC. The data series resistors remain beside the MCU.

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

JP6 supplies +3V3_TEMP; JP7 supplies +3V3_ACCEL. Both use the existing local
bridged profiling footprint. These are measurement links, not firmware power
switches. Sensor supplies remain on the main 3.3 V rail; firmware should select
the sensors’ low-power/shutdown modes when not measuring. Opening a profiling
bridge can allow backfeeding through I2C, as with other isolated measurements.

C25 is the TMP117 bypass capacitor; C26/C27 bypass BMA400 VDDIO/VDD. Both
source footprints and assigned 3D models are inside the project. TMP117’s
thermal pad remains NC and has no paste, matching elbrewtor’s footprint.

ACCEL_INT connects to RTC GPIO1 and remains available on TP7. TMP117 ALERT
connects to the shared PM_INT_N net on RTC GPIO2 and TP8. R41 and R42 are
DNP; the shared net uses the existing R33 pull-up. Both sensors can trigger
deep-sleep wake after firmware configuration. No strap pin was repurposed.

The PCB and project registration were unchanged when adding these sections.

## Sensor deep-sleep wake wiring and impacts

- BMA400 INT1 → ACCEL_INT → ESP32-S3 module pin 39 / RTC GPIO1.
  Configure INT1 as active-low **push-pull** with latched motion/activity wake.
  R41 stays DNP because the dedicated push-pull driver supplies both levels.
- TMP117 ALERT → PM_INT_N → module pin 38 / RTC GPIO2. It shares the
  existing wired-OR interrupt with BQ25628 and TUSB320. Keep TMP117 POL=0
  (active low); its ALERT output is open-drain. R42 becomes DNP so R33 remains
  the single populated pull-up. TP8 observes this shared net, not TMP117 alone.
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

## Low-power GPS I2C and SPI isolation

U8, U11 and U12 are TS5A23166DCUR dual normally-open analog switches.
They reuse the local VSSOP-8 DCU footprint and its package STEP model. All
three use the always-on +3V3 rail and the existing RAK_EN control on both
enable inputs; there is no new GPIO assignment. C21/C28/C29 bypass them.

Quad SPST switches (TMUX1112, TS3A4751) could carry the four SPI lines in one
package, and two quads could replace all three ICs, but three TS5A23166 duals
keep a single MPN, footprint and 3D model across all three positions and use
the 0.5 mm leaded DCU package, whose joints are easier to inspect than the
0.4 mm-pitch leadless UQFN/X2QFN packages of the quad candidates.

| Ref | Channel 1 | Channel 2 |
| --- | --- | --- |
| U8 | I2C_SDA ↔ GPS_SDA | I2C_SCL ↔ GPS_SCL |
| U11 | RAK_SCK ↔ RAK_SCK_ISO | RAK_MOSI ↔ RAK_MOSI_ISO |
| U12 | RAK_CS_N ↔ RAK_CS_ISO | RAK_MISO ↔ RAK_MISO_CARD |

R17/R18/R19 remain between the isolated outputs and the card. R20 stays on
the switched card supply so chip select defaults high on the card side. The
host MISO and card MISO are now separate nets. With RAK_EN low all six
channels are open. Power ramping still requires safe GPIO states: make SPI
outputs high-Z before enabling RAK, wait for the rail/module to settle, then
configure SPI; quiesce transfers before shutdown.

This change isolates **GPS I2C and SPI**, not every RAK signal. GPS UART,
PPS, GPS reset/standby and concentrator reset retain their direct connections
and existing GPIO shutdown requirements. Those paths must still be handled
when assessing backfeeding or profiling the disconnected card.

[TI electrical specifications](https://www.ti.com/lit/ds/symlink/ts5a23166.pdf),
3.0–3.6V supply table: each IC has 1nA typical supply current at 25°C, 50nA
maximum at 25°C and 300nA maximum over −40…85°C. The three ICs therefore
have a combined supply-current budget of 0.9uA maximum over that temperature
range, **excluding** separately specified signal/control leakage. Off-state
signal leakage is ±50nA maximum per terminal under the datasheet test
conditions, and control leakage is ±20nA maximum per input. These figures
assume control inputs at valid supply rails. They are not a measured total
board sleep current. Firmware keeps these ICs supplied when RAK is off.

The DCU package pinout and active-high controls match the former switch. No
PCB changes were made; only J3 and H1 remain placed there.
