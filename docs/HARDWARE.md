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
| U4 | TPS63802DLAR buck-boost | New |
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

USB VBUS / battery -> BQ25628 SYS -> TPS63802 -> 3.3 V. JP2 feeds the main
rail; JP5 isolates ESP32 consumption. U5/U6 switch RAK and microSD, with JP3/JP4
for branch measurements. JP1 permits battery-series measurement and Otii supply
injection. Jumpers are bridged by default. For injection, disconnect any cell
and use the intended battery-side pads; USB can also feed the power path.

TPS63802 feedback is 511k / 91k, giving approximately 3.308 V nominal.
MODE is grounded for power-save operation. L2 uses the TI reference-design
inductor family. Output has two 22 uF capacitors; verify effective capacitance
and transients after layout.

Both load switches have a 100k enable pull-down. RAK and microSD signal pins
must be high-impedance with internal pulls disabled before cutting power.
GPS I2C has explicit analog isolation and switched-rail pull-ups. UART TX,
SPI and GPS control pin shutdown remains a firmware obligation.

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

Custom TPS63802 and XFL4015 footprints were drawn from manufacturer land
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

Initial-pair validation: saved board reloads with J3/H1 in a locked group and
both footprints locked; contact and locating-hole geometry is checked numerically.
Schematic ERC has zero findings. PCB DRC reports only the missing host-board
outline plus 25 unrouted connections, expected at this stage. Schematic-to-PCB
parity was not checked because other components have intentionally not been
imported into the PCB yet.

Bench verification before release: USB startup/default-current behavior,
empty-battery boot, switch inrush and shared-rail droop, off-state signal leakage,
crystal startup, effective MLCC capacitance, charger thermals and cell protection.
No standalone VBUS TVS or overvoltage disconnect is populated in A0; U1 is for
D+/D- only. This is distinct from the explicitly omitted CC protection.

## Primary references

- [RAK5146 pinout / SPI + GPS variant](https://docs.rakwireless.com/product-categories/wislink/rak5146/datasheet/)
- [BQ25628](https://www.ti.com/lit/ds/symlink/bq25628.pdf)
- [TPS63802 / DLA land pattern](https://www.ti.com/lit/ds/symlink/tps63802.pdf)
- [TPS2291L02](https://www.ti.com/lit/ds/symlink/tps2291l02.pdf)
- [TUSB320](https://www.ti.com/lit/ds/symlink/tusb320.pdf)
- [TS5A23166 DCU pinout](https://www.ti.com/lit/ds/symlink/ts5a23166.pdf)
- [ESP32-S3 module](https://www.espressif.com/documentation/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf)
- [JAE socket drawing SJ105219](https://s3.amazonaws.com/snapeda/datasheet/MM60-52B1-E1-R650_JAE_Electronics.pdf)
- [Coilcraft XFL4015, document 769-2](https://www.coilcraft.com/getmedia/84927b8b-f089-421b-a7f4-a0fa23afe908/xfl4015.pdf)

## Schematic section reuse

The charger, USB-C connector, USB ESD, TC2030 header, LF crystal and status LED
sections are copied geometrically from elbrewtor, including their wires,
junctions, symbols and section boundaries. References were mapped to Ellora;
all symbol, footprint and model dependencies remain project-local. Everything
is on one 680 × 470 mm sheet. The other sections now use direct local wiring
and plain labels instead of a global-label stub on every passive terminal.

Necessary adaptations to those copies:

- USB-C: remove the two external 5.1k CC resistors and their ground branches.
  CC1/CC2 connect directly to the TUSB320; there is no added CC protection.
- Charger: R5 remains 25.5k; the additional R6/C9 filter is in the adjoining
  startup-limit section. QON keeps the agreed pushbutton in the original reed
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
