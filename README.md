# Ellora

KiCad 10 schematic for a battery / USB host carrier for **RAK5146 SPI + GPS**.

Open **[kicad/ellora.kicad_pro](kicad/ellora.kicad_pro)**, then its schematic.
OpenCode agents and PCB tooling: [setup guide](docs/PCB_AI_ROUTING_SETUP.md).
All circuitry is on **one A2 landscape sheet (594 × 420 mm)**, organized into
numbered power, controller, radio, storage and sensor sections. Compact local
wiring and net labels keep related components together; programming, crystal
and LED circuits sit beside the controller. Source-circuit adaptations are
recorded in [hardware notes](docs/HARDWARE.md#schematic-section-reuse).

The schematic is revision A0. The **[PCB](kicad/ellora.kicad_pcb)** contains
107 footprints on a 70 x 100 mm rounded outline. Socket J3 and matching
quick-release latch H1 are precisely placed, grouped and locked (RAK axis at
x = 100); the battery holder BT1 and thermistor TH1 sit on the **front** in
a second locked group at elbrewtor's exact relative position (flipped to the
component side for single-side hand assembly); the ESP32 module
sits above the RAK, the microSD socket sits under the RAK card, the USB-C
receptacle is centered on the bottom edge, and four M3 mounting holes (H4
grounded) sit in corners whose fillets are concentric with the holes. The
back side is completely component-free. The
remaining support components retain their staging positions east of the
outline. Routing has started on the USB data nets.

## Included hardware

- ESP32-S3-WROOM-1U-N16R8, native USB, 32.768 kHz crystal and TC2030 programming.
- RAK5146-215 (EU868 SPI + GPS) in a JAE MM60-52B1-E1-R650 socket. The plug-in
  RAK module is a separate purchase, in addition to socket J3.
- BQ25628 charger / power path, protected single-cell battery, 103AT thermistor.
- TPS638221 3.3 V converter and separate TPS22916CYFPT switches for RAK and microSD.
- TUSB320IRWBR sink controller, with CC pins connected directly. **No external
  CC ESD protection, CC protection footprints, or external CC pull-downs.**
- Elbrewtor's TPD4E05U06DQAR for USB D+/D- protection.
- Hirose DM3AT-SF-PEJM5 microSD socket, dedicated SPI and switched pull-ups.
- GPS UART, PPS, reset, standby and dedicated I2C with pull-ups to the switched
  RAK supply. RAK and microSD use direct signal wiring and require safe GPIO
  states before their supplies are switched off.
- Seven normally open Otii measurement jumpers for hand soldering and one
  2 mm diameter ground test pad (TP3). No fuel gauge.
- BMA400 accelerometer and TMP117 temperature sensor on the management I2C bus;
  accelerometer wake on RTC GPIO1 and shared temperature/PM wake on RTC GPIO2.
  USB presence is read through the charger.
- QON power button; optional DNP BOOT/RESET buttons; red/green status LED.

All symbols, footprints, and assigned 3D models are inside `kicad/`:

| Directory | Contents |
| --- | --- |
| `my_symbols/` | Portable symbol library, including RAK pinout and new power parts |
| `my_footprints.pretty/` | Copied and custom land patterns |
| `my_3d_models/` | Local STEP/STP models and simplified VRML envelopes |

All footprint/model references are project-relative. No sibling elbrewtor path
is needed to open the finished project. Model envelopes are explicitly named
`*_envelope.wrl`; they are visual approximations, not manufacturer mechanical
models. See [hardware notes](docs/HARDWARE.md) for the remaining verification.

## Review and validation

- [Archived schematic overview](validation/schematic-overview.png) and
  [full-sheet SVG](validation/svg/ellora.svg), from before the GPS I2C rewire
- [ERC report](validation/erc.rpt)
- [Dedicated GPS I2C and peripheral shutdown](docs/HARDWARE.md#dedicated-gps-i2c-and-peripheral-shutdown)
- [External-antenna module check](validation/external-antenna-check.json)
- [Sensor wake wiring](validation/sensor-wake-check.json)
- [Project association check](validation/project-association-check.json)
- [Copied section record](validation/copied-sections.json)
- [Connectivity and asset checks](validation/asset-and-connectivity-check.json)
- [Socket/latch PCB preview](validation/rak-pair-pcb.png)
- [Socket/latch placement checks](validation/rak-placement-check.json)
- [Component list](docs/components.csv)
- [Library provenance](docs/library-provenance.json)

Generation utilities in `scripts/` are for initial authoring; **do not rerun
`build_project.py` after manually editing the schematic**, because it replaces
the generated files. It requires the installed KiCad libraries and sibling
elbrewtor as sources. This dependency applies to regeneration only.

To repeat validation after schematic edits, export a new KiCad netlist to
`validation/ellora.net`, run ERC, and run `python3 scripts/validate_project.py`.
If intentionally changing connectivity, update the validation manifest and
independent assertions to match the reviewed design.

The socket/latch locating-hole rows are **50.30 mm apart**. Their footprint
origin offset is **(0, -52.60 mm)** because the latch's locating holes are at
local Y = +2.30 mm. Group `RAK5146_SOCKET_AND_LATCH` and both footprints are
locked. Unlock the group and its members before repositioning the assembly.
The card outline and datum notes are on Dwgs.User and belong to the group.
The latest [reference-placement check](validation/rak-reference-check.json)
confirms that all other footprints are unchanged. Native DRC has 271 violations
and 318 unrouted connections in this staged board, versus 273 and 318 before
the pair was placed; individual comparison finds no new violations and two
removed silkscreen overlaps. It is not a fabrication-ready board.

Open `kicad/ellora.kicad_pro` in KiCad Project Manager and launch both editors
from that project. **Tools → Update PCB from Schematic (F8)** opens the update
preview. The root sheet is registered with its actual UUID, and the placed J3/H1
footprints retain their matching schematic identifiers. The toolbar itself was
not inspected. See [KiCad’s forward-annotation documentation](https://docs.kicad.org/10.0/en/pcbnew/pcbnew.html#forward-and-back-annotation).
