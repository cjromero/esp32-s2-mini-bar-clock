# ESP32-S2 Mini 2.79" NV3007 Bar Clock (Rev 2.1)

![Bar Clock Rev 2.1 — Top](pcb/renders/top.png)

![Bar Clock Rev 2.1 — Button Cutaway](enclosure/renders/button_cross_section_rev2.png)

![Bar Clock Rev 2.1 — 3D Enclosure & Exploded Assembly](enclosure/renders/button_assembly_3d_rev2.png)


Mechanically hardened **51.5 × 40.0 mm** (3.19 sq in, ~\$15.97 for 3 boards at OSH Park = \$5.32/clock) backpack PCB for a **LOLIN ESP32-S2 Mini** + **2.79" 142×428 NV3007 8-pin SPI IPS Bar TFT** + **4 through-hole right-angle top tactile buttons** with **4× M3 wall-gusseted fastener standoffs**, datasheet-verified symmetric hard over-travel stops, side-exit USB-C, and a 3D-printable desk enclosure (exact `96 × 52 × 28.5 mm` — standardized on M3 with zero size increase!).

## Rev 2.1 Mechanical & Button Robustness Architecture
- **4× Through-Hole Right-Angle Tactile Switches (`SW1–SW4`, C&K `PTS645VM58-2 LFS`, DigiKey `CKN10921-ND`):**
  - Each switch anchors through the 1.6 mm FR4 board with **4 soldered through-hole legs** (2 electrical + 2 plated mechanical retention tabs) — cannot peel copper pads under heavy pressing.
  - Ergonomic **9.56 mm** center-to-center pitch, straddled directly between top M3 mounting bolts `H1` and `H2`.
  - Actuator center sits `3.500 mm` above `F.Cu` (`Z = 10.40 mm`, verified against the official C&K STEP model).
- **4× M3 Wall-Gusseted Standoffs (`H1–H4`, `MountingHole_3.2mm_M3`):**
  - Four `5.8 × 5.8 mm` M3 standoffs molded into `front_bezel.stl` (`Z = 2.2 → 13.90 mm`, completely clear of the NV3007 display & S2 Mini!) and fused straight into the **top, bottom, and left outer shell walls** via full-depth `3.6 mm` monolithic bulkhead gussets — **zero cantilever bending and 0° overhang (zero supports)**.
  - **Direct load path:** Finger → hard-stop keycap → 4-leg THT switch → PCB → **4× M3 screws → wall-gusseted front bezel** (**zero cantilever or shear load on the 8-pin `J3` display header**).
  - Copper keep-out rings (`r = 2.95 mm`) around all 4 mounting holes prevent M3 screw heads (`5.5 mm` dia) from ever shorting a trace.
- **Datasheet-Verified Symmetric Front + Rear Hard Over-Travel Stops (`front_bezel.stl` + `rear_cover.stl`):**
  - Zero-overhang ledges (`Y = 19.30 .. 21.55 mm`) catch both the front and rear wings (`1.10 mm` overlap each) of every captive keycap flange after **0.85 mm** total travel.
  - Verified against the full C&K `PTS645V` tolerance stack-up (`0.25 +0.20/-0.10 mm` travel = `0.45 mm` max + `5.71–5.85 mm` stem tolerance): guarantees crisp actuation in every worst-case tolerance bin while still hard-stopping heavy mashing or drops cleanly into the PLA shell.

## Pin Mapping (LOLIN ESP32-S2 Mini Mounted Horizontally on Back)
- **Display (`J3`, 1×8 8.5 mm female socket on front):**
  - `1=BL (GPIO3)`, `2=CS (GPIO12)`, `3=DC (GPIO9)`, **`4=RES (GPIO33)`**, `5=SDA/MOSI (GPIO11 via R7 33 Ω)`, `6=SCL/SCK (GPIO7 via R6 33 Ω)`, `7=VDD (5 V via R1 0 Ω; R2 DNP)`, `8=GND`
- **4 Top Buttons (`SW1–SW4`, C&K `PTS645VM58-2 LFS`, hardware RC debounce + ESD TVS `U1`):**
  - `BTN1 = GPIO16`, `BTN2 = GPIO18`, `BTN3 = GPIO37`, `BTN4 = GPIO39`
- **Onboard Temperature Sensor (`TH1`):**
  - **`GPIO5` (`ADC1_CH4`, Wi-Fi safe, zero interrupt blocking):** Murata **`NCP21XV103J03RA`** (`10 kΩ` 0805 NTC, `B25/50 = 3900 K`) + `R16` (`10 kΩ 1%` upper bias to `3V3`) + `C8` (`100 nF` RC noise filter, `f_c = 318 Hz`).
- **2 Diagnostic Power Status LEDs (HandSolder 0805 — LEFT = `−` Cathode, RIGHT = `+` Anode):**
  - **`LED1` (Green `5V`, `R17 = 1 kΩ`):** Confirms USB-C `VBUS_5V` is reaching the backpack PCB.
  - **`LED2` (Blue `3V3`, `R18 = 1 kΩ`):** Confirms the S2 Mini is seated right-side-up and its onboard 3.3 V LDO is alive.

## Signal Integrity & RF Design
- **Source-Side SPI Damping:** `R6` (`33 Ω` SCK) and `R7` (`33 Ω` MOSI) sit right beside `J2.4`/`J2.6` (**5.80 mm / 5.82 mm** undamped MCU stubs for clean 20–40 MHz display SPI).
- **3W SPI Spacing:** `≥ 0.75 mm` spacing enforced between `SPI_SCK` and `SPI_MOSI`.
- **Solid `B.Cu` GND Plane + Large Wi-Fi Antenna Keep-Out Window:** `0.0 mm` copper in the entire `24.5 × 20.8 mm` RF zone directly under the S2 Mini ceramic antenna (`x > 27.0 mm, y ∈ [10.6..31.2]`).
- **Verification:** **0 ERC errors, 0 OSH Park DRC errors, 0 unconnected items**, all 4 STLs verified 100% watertight 2-manifold.

## ESPHome NTC Config Snippet (`GPIO5` / `ADC1_CH4`)
```yaml
sensor:
  - platform: adc
    id: ntc_voltage
    pin: GPIO5
    attenuation: 12db
    update_interval: 30s
  - platform: resistance
    id: ntc_resistance
    sensor: ntc_voltage
    configuration: DOWNSTREAM
    resistor: 10kOhm
    reference_voltage: 3.3V
  - platform: ntc
    sensor: ntc_resistance
    name: "Clock Ambient Temp"
    calibration:
      b_constant: 3900
      reference_temperature: 25°C
      reference_resistance: 10kOhm
```

## Folder Contents
- `pcb/` — KiCad 9 schematic/PCB (`esp32_s2_mini_nv3007_clock.kicad_pcb` with filled `B.Cu` GND plane — upload directly to OSH Park), `esp32_s2_mini_nv3007_clock_schematic.pdf`, `bom.csv`, `cpl.csv`, `renders/` (`top.png`, `bottom.png`), `build_clock_rev2.py`, and ERC/DRC reports (**0 errors, 0 unconnected**).
- `enclosure/` — Support-free 3D-printable Rev 2.1 STLs (`front_bezel.stl`, `rear_cover.stl`, `keycaps_4x.stl`, `desk_stand_15deg.stl`, ~45.7 g PLA total), `generate_enclosure.py`, and cutaway/3D renders in `enclosure/renders/`.
- `digikey_master_order.csv` / `digikey_fast_add.txt` — Combined DigiKey master order (1× Hot Tub Rev 2.3 + 3× ESP32 Mini Clock Rev 2.1).

## Assembly & Hardware Notes (for 3 Display Boards)
- **Fasteners per clock (all M3 — same size as Hot Tub Controller!):** 4× **M3 × 6–8 mm** screws (PCB to wall-gusseted internal standoffs) + 4× **M3 × 12–16 mm** screws (rear cover to front bezel corners) = 8× M3 screws per clock (24 total for 3 clocks).
- **Assembly order:** (1) Drop the 4 `keycaps_4x.stl` caps up into `front_bezel.stl` slots; (2) seat the 2.79" NV3007 display into the front cradle; (3) plug the Clock Rev 2.1 PCB (`J3`) onto the display pins and fasten all **4× M3 PCB screws**; (4) attach `rear_cover.stl` (its rear hard-stop ledge locks behind the keycap flanges) and fasten the 4 outer corner M3 screws.
- **`J3` (`1×8` 8.5 mm female socket):** Reuse 3 of your 8 leftover `PPPC081LFBN-RC` (`S7041-ND`) sockets from your Dec 7 DigiKey order.
- **`J1, J2`:** Reuse the 1×8 male headers bundled with each LOLIN S2 Mini.
- **`C2` (`10 µF 25 V 0805`):** Reuse 3 of your leftover `GRM21BR61E106KA73L` (`490-5523-1-ND`) caps.
- **`R2`:** Leave **DNP** when `R1` (`0 Ω`) is populated for 5 V display boards with an onboard 3.3 V LDO.
- **External non-DigiKey parts needed:** 3× 2.79" 142×428 NV3007 8-pin SPI displays (AliExpress Choice ~\$12.75 total) + OSH Park 3-pack PCB (~\$15.97) + M3 screw assortment.
