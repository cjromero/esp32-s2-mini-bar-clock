#!/usr/bin/env python3
"""
Rev 2.0 ESP32-S2 Mini -> 2.79" NV3007 Bar IPS Clock + 4x THT Right-Angle Buttons + 4x M2.5 Mounting Holes.

Mechanical & Robustness Upgrade (paired with Rev 2.0 3D enclosure in ../enclosure/):
- 4x Through-Hole Right-Angle Tactile Switches (SW1-SW4, C&K PTS645VM58-2 LFS, DigiKey CKN10921-ND):
  * 2 electrical + 2 plated mechanical anchor legs per switch (4 soldered THT legs through 1.6mm FR4!)
  * Actuator center sits 3.50 mm above F.Cu (dead-center in top bezel wall at Z=10.40 mm)
  * 9.60 mm ergonomic switch pitch, straddled directly between top M2.5 mounting bolts H1 & H2
- 4x M2.5 PCB Mounting Holes (H1-H4, MountingHole_2.7mm_M2.5) at all 4 corners:
  * Bolt the PCB solidly onto 4 rigid internal standoffs molded into front_bezel.stl (clear of display & S2 Mini!)
  * Downward button presses transfer directly from THT switch -> PCB -> 4x M2.5 bolts -> front bezel
  * ZERO cantilever or shear load on the 8-pin J3 display header!
  * Copper keep-out radius (2.70 mm) around every M2.5 hole so screw heads can never short a trace
- Preserves all Rev 1.2 Electrical, Thermal, RF & Signal Integrity features:
  * Onboard 0805 10k NTC temperature sensor (TH1, Murata NCP21XV103J03RA) + R16 (10k 1%) + C8 (100nF) on GPIO5
  * TFT_RST cleanly on GPIO33 (J1.4)
  * 2 color-coded diagnostic power LEDs (LED1 Green 5V VBUS, LED2 Blue 3.3V LDO)
  * Source-side SPI 33R damping (R6 SCK, R7 MOSI ~4.9mm from J2.4/J2.6) + 3W SPI spacing (>=0.75mm)
  * U1 (USBLC6-4SC6) 4-ch ESD TVS + 10k pull-up + 1k/100nF hardware RC debounce per button
  * Solid filled B.Cu GND plane with large 100% copper-free Wi-Fi antenna keep-out window (x>26.7, y=8.3..33.3)
"""

from __future__ import annotations

import csv
import heapq
import math
import pathlib
import re
import shutil
import subprocess
import uuid
from dataclasses import dataclass

OUT_DIR = pathlib.Path(__file__).resolve().parent
FP_ROOT = pathlib.Path("/snap/kicad/current/usr/share/kicad/footprints")
KICAD_CLI = "/snap/bin/kicad.kicad-cli"

BOARD_NAME = "esp32_s2_mini_nv3007_clock"
BOARD_W = 51.5
BOARD_H = 40.0
CORNER_R = 1.5
OX = 122.75
OY = 85.00

GRID = 0.15
TRACE_W = 0.18
PWR_TRACE_W = 0.25
VIA_DIA = 0.56
VIA_DRILL = 0.30
CLEARANCE = 0.185

# Mechanical coordinates (matched to ../enclosure/generate_enclosure.py to 0.01 mm!)
# Exact 51.5 x 40.0 mm board fits 4x M3 mounting holes (MountingHole_3.2mm_M3) with ZERO size increase!
MOUNT_HOLES = [
    ("H1", 3.15, 3.30),
    ("H2", 48.35, 3.30),
    ("H3", 3.15, 37.10),
    ("H4", 48.35, 37.10),
]
MOUNT_KEEPOUT_R = 3.00  # Keeps all traces, vias & copper clear of M3 pan/SHCS screw heads (5.5mm dia = 2.75mm r)

ANT_X_MIN = 27.0
ANT_Y_MIN = 10.6
ANT_Y_MAX = 31.2


def det_uuid(key: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"esp32_s2_clock_rev2_0:{key}"))


@dataclass
class Part:
    ref: str
    value: str
    fp_lib: str
    fp_name: str
    x: float
    y: float
    rot: float = 0.0
    side: str = "top"
    mpn: str = ""
    digikey: str = ""
    package: str = ""
    desc: str = ""
    in_bom: bool = True
    ref_offset: tuple[float, float] | None = None
    hide_ref: bool = False


FP_R = ("Resistor_SMD", "R_0805_2012Metric_Pad1.20x1.40mm_HandSolder")
FP_C = ("Capacitor_SMD", "C_0805_2012Metric_Pad1.18x1.45mm_HandSolder")
FP_LED = ("LED_SMD", "LED_0805_2012Metric_Pad1.15x1.40mm_HandSolder")
FP_SW = ("Button_Switch_THT", "SW_Tactile_SPST_Angled_PTS645Vx58-2LFS")
FP_MH = ("MountingHole", "MountingHole_3.2mm_M3")

# ==============================================================================
# PARTS LIST (51.5 x 40.0 mm Rev 2.1 M3 fastener-mounted THT-button PCB)
# ==============================================================================
PARTS: list[Part] = [
    # --- 4x Corner M3 Mounting Holes (bolt solidly onto wall-gusseted front_bezel.stl standoffs) ---
    *[
        Part(
            href, "M3", *FP_MH, hx, hy, 0.0,
            mpn="M3_HOLE", digikey="MECHANICAL", package="MountingHole_3.2mm",
            desc="M3 PCB mounting hole to wall-gusseted front_bezel.stl standoff",
            in_bom=False, hide_ref=True,
        )
        for href, hx, hy in MOUNT_HOLES
    ],

    # --- Mechanically fixed connectors (J3 anchored to Display Pin 1; J1/J2 horizontal S2 Mini) ---
    Part(
        "J1", "S2_MINI_RIGHT", "Connector_PinHeader_2.54mm", "PinHeader_1x08_P2.54mm_Vertical",
        25.40, 9.50, 270.0,
        mpn="61300811121", digikey="S2_BUNDLED", package="PinHeader_1x08_2.54mm",
        desc="1x8 2.54mm male header (bundled w/ S2 Mini) top horizontal row",
        ref_offset=(0.0, -2.5), hide_ref=True,
    ),
    Part(
        "J2", "S2_MINI_LEFT", "Connector_PinHeader_2.54mm", "PinHeader_1x08_P2.54mm_Vertical",
        25.40, 32.36, 270.0,
        mpn="61300811121", digikey="S2_BUNDLED", package="PinHeader_1x08_2.54mm",
        desc="1x8 2.54mm male header (bundled w/ S2 Mini) bottom horizontal row",
        ref_offset=(0.0, -2.5), hide_ref=True,
    ),
    Part(
        "J3", "NV3007_SPI", "Connector_PinSocket_2.54mm", "PinSocket_1x08_P2.54mm_Vertical",
        2.60, 11.20, 0.0,
        mpn="PPPC081LFBN-RC", digikey="S7041-ND", package="PinSocket_1x08_8.5mm",
        desc="1x8 2.54mm 8.5mm female socket on FRONT left edge for 2.79in NV3007 LCD",
        hide_ref=True,
    ),

    # --- 4x Top-edge Through-Hole Right-Angle Tactile Switches (4 soldered legs each, 9.56mm pitch!) ---
    # Pin 1 at (sx, 2.70), rot=0 -> actuator points UP (-Y_kicad = +Y_case), center at x = sx + 2.25
    Part("SW1", "PTS645VM58", *FP_SW, 9.12, 2.70, 0.0,
         mpn="PTS645VM58-2 LFS", digikey="CKN10921-ND", package="THT_RA_PTS645_5.85mm",
         desc="C&K 4-leg THT right-angle tactile switch 160gf 5.85mm stem (BTN1 -> GPIO16)", hide_ref=True),
    Part("SW2", "PTS645VM58", *FP_SW, 18.68, 2.70, 0.0,
         mpn="PTS645VM58-2 LFS", digikey="CKN10921-ND", package="THT_RA_PTS645_5.85mm",
         desc="C&K 4-leg THT right-angle tactile switch 160gf 5.85mm stem (BTN2 -> GPIO18)", hide_ref=True),
    Part("SW3", "PTS645VM58", *FP_SW, 28.24, 2.70, 0.0,
         mpn="PTS645VM58-2 LFS", digikey="CKN10921-ND", package="THT_RA_PTS645_5.85mm",
         desc="C&K 4-leg THT right-angle tactile switch 160gf 5.85mm stem (BTN3 -> GPIO37)", hide_ref=True),
    Part("SW4", "PTS645VM58", *FP_SW, 37.80, 2.70, 0.0,
         mpn="PTS645VM58-2 LFS", digikey="CKN10921-ND", package="THT_RA_PTS645_5.85mm",
         desc="C&K 4-leg THT right-angle tactile switch 160gf 5.85mm stem (BTN4 -> GPIO39)", hide_ref=True),

    # --- FRONT (F.Cu) SMD components (HandSolder footprints, strictly left of x=27.0 antenna zone!) ---
    # Row 1 (y=14.6): Display pull-ups/PD + ESD TVS
    Part("R3", "10k", *FP_R, 8.0, 14.6, 0.0,
         mpn="RC0805FR-0710KL", digikey="311-10.0KCRCT-ND", package="0805_HandSolder",
         desc="TFT_CS pull-up (10k)", ref_offset=(0.0, -1.4)),
    Part("R5", "10k", *FP_R, 13.0, 14.6, 0.0,
         mpn="RC0805FR-0710KL", digikey="311-10.0KCRCT-ND", package="0805_HandSolder",
         desc="TFT_RST pull-up (10k, on GPIO33)", ref_offset=(0.0, -1.4)),
    Part("U1", "USBLC6-4SC6", "Package_TO_SOT_SMD", "SOT-23-6_Handsoldering", 18.5, 15.0, 0.0,
         mpn="USBLC6-4SC6", digikey="497-4492-1-ND", package="SOT-23-6_HandSolder",
         desc="4-ch ESD TVS diode array on SW1-SW4 (pin-for-pin drop-in for SRV05-4)",
         hide_ref=True),
    Part("R4", "10k", *FP_R, 24.2, 14.6, 0.0,
         mpn="RC0805FR-0710KL", digikey="311-10.0KCRCT-ND", package="0805_HandSolder",
         desc="TFT_BL boot pull-down (10k)", ref_offset=(0.0, -1.4)),

    # Row 2 (y=18.0): Display decoupling, power rail 0R selector, LED1 resistor
    Part("C1", "100nF", *FP_C, 8.0, 18.0, 0.0,
         mpn="CL21B104KBCNNNC", digikey="1276-1003-1-ND", package="0805_HandSolder",
         desc="TFT_VCC 100nF HF decoupling", ref_offset=(0.0, -1.4)),
    Part("R1", "0", *FP_R, 13.0, 18.0, 0.0,
         mpn="RC0805JR-070RL", digikey="311-0.0ARCT-ND", package="0805_HandSolder",
         desc="TFT_VCC selector: 0R populated for 5V VBUS (default)", ref_offset=(0.0, -1.4)),
    Part("R2", "DNP", *FP_R, 18.2, 18.0, 0.0,
         mpn="DNP", digikey="DNP", package="0805_HandSolder",
         desc="TFT_VCC selector: 3.3V fallback (leave DNP when R1 populated)", in_bom=False, ref_offset=(0.0, -1.4)),
    Part("R17", "1k", *FP_R, 24.2, 18.0, 0.0,
         mpn="RC0805FR-071KL", digikey="311-1.00KCRCT-ND", package="0805_HandSolder",
         desc="LED1 (5V VBUS) current limiter (~2.6mA)", ref_offset=(0.0, -1.4)),

    # Row 3 (y=21.2): Bulk 10uF + 3.3V decoupling + LED2 resistor + LED1 (Green 5V)
    Part("C2", "10uF", *FP_C, 8.0, 21.2, 0.0,
         mpn="GRM21BR61E106KA73L", digikey="490-5523-1-ND", package="0805_HandSolder",
         desc="TFT_VCC 10uF 25V X5R bulk decoupling (reused from Dec 7 spares)", ref_offset=(0.0, -1.4)),
    Part("C3", "100nF", *FP_C, 13.0, 21.2, 0.0,
         mpn="CL21B104KBCNNNC", digikey="1276-1003-1-ND", package="0805_HandSolder",
         desc="VCC_3V3 100nF decoupling", ref_offset=(0.0, -1.4)),
    Part("R18", "1k", *FP_R, 18.2, 21.2, 0.0,
         mpn="RC0805FR-071KL", digikey="311-1.00KCRCT-ND", package="0805_HandSolder",
         desc="LED2 (3V3) current limiter (~0.6mA)", ref_offset=(0.0, -1.4)),
    Part("LED1", "GREEN", *FP_LED, 24.2, 21.2, 0.0,
         mpn="LTST-C170KGKT", digikey="160-1414-1-ND", package="0805_HandSolder",
         desc="Green 0805 LED: USB-C VBUS +5V active (1=K/left, 2=A/right)", hide_ref=True),

    # Row 4 (y=24.4): NTC bias + ADC filter + LED2 (Blue 3V3)
    Part("R16", "10k", *FP_R, 8.0, 24.4, 0.0,
         mpn="RC0805FR-0710KL", digikey="311-10.0KCRCT-ND", package="0805_HandSolder",
         desc="NTC upper 10k 1% bias resistor (3V3 -> GPIO5 ADC1_CH4)", ref_offset=(0.0, -1.4)),
    Part("C8", "100nF", *FP_C, 13.0, 24.4, 0.0,
         mpn="CL21B104KBCNNNC", digikey="1276-1003-1-ND", package="0805_HandSolder",
         desc="100nF RC noise filter on TEMP_ADC (fc=318Hz)", ref_offset=(0.0, -1.4)),
    Part("LED2", "BLUE", *FP_LED, 24.2, 24.4, 0.0,
         mpn="LTST-C170TBKT", digikey="160-1579-1-ND", package="0805_HandSolder",
         desc="Blue 0805 LED: S2 Mini 3.3V LDO alive (1=K/left, 2=A/right)", hide_ref=True),

    # Row 5 (y=27.6): Source-side SPI 33R damping RIGHT NEXT TO J2.6/J2.4 + TH1 NTC at coolest corner!
    Part("R7", "33", *FP_R, 12.7, 27.6, 0.0,
         mpn="RC0805FR-0733RL", digikey="311-33.0CRCT-ND", package="0805_HandSolder",
         desc="SPI_MOSI 33R source damping (4.86mm from J2.6 GPIO11)", ref_offset=(0.0, -1.4)),
    Part("R6", "33", *FP_R, 17.8, 27.6, 0.0,
         mpn="RC0805FR-0733RL", digikey="311-33.0CRCT-ND", package="0805_HandSolder",
         desc="SPI_SCK 33R source damping (4.86mm from J2.4 GPIO7)", ref_offset=(0.0, -1.4)),
    Part("TH1", "10k_NTC", *FP_R, 24.2, 27.6, 0.0,
         mpn="NCP21XV103J03RA", digikey="490-2456-1-ND", package="0805_HandSolder",
         desc="Murata 10k NTC thermistor (B25/50=3900K) 0805 onboard temp sensor on GPIO5",
         ref_offset=(0.0, -1.4)),

    # --- BACK (B.Cu) button pull-up & hardware RC debounce networks (under horizontal S2 Mini!) ---
    # BTN1 (IO16)
    Part("R8", "10k", *FP_R, 9.2, 14.4, 0.0, side="bottom",
         mpn="RC0805FR-0710KL", digikey="311-10.0KCRCT-ND", package="0805_HandSolder",
         desc="BTN1 10k pull-up", ref_offset=(0.0, -1.4)),
    Part("R9", "1k", *FP_R, 16.2, 14.4, 0.0, side="bottom",
         mpn="RC0805FR-071KL", digikey="311-1.00KCRCT-ND", package="0805_HandSolder",
         desc="BTN1 1k RC debounce series", ref_offset=(0.0, -1.4)),
    Part("C4", "100nF", *FP_C, 22.6, 14.4, 0.0, side="bottom",
         mpn="CL21B104KBCNNNC", digikey="1276-1003-1-ND", package="0805_HandSolder",
         desc="BTN1 100nF RC debounce cap", ref_offset=(0.0, -1.4)),
    # BTN2 (IO18)
    Part("R10", "10k", *FP_R, 9.2, 18.2, 0.0, side="bottom",
         mpn="RC0805FR-0710KL", digikey="311-10.0KCRCT-ND", package="0805_HandSolder",
         desc="BTN2 10k pull-up", ref_offset=(0.0, -1.4)),
    Part("R11", "1k", *FP_R, 16.0, 18.2, 0.0, side="bottom",
         mpn="RC0805FR-071KL", digikey="311-1.00KCRCT-ND", package="0805_HandSolder",
         desc="BTN2 1k RC debounce series", ref_offset=(0.0, -1.4)),
    Part("C5", "100nF", *FP_C, 22.6, 18.2, 0.0, side="bottom",
         mpn="CL21B104KBCNNNC", digikey="1276-1003-1-ND", package="0805_HandSolder",
         desc="BTN2 100nF RC debounce cap", ref_offset=(0.0, -1.4)),
    # BTN3 (IO37)
    Part("R12", "10k", *FP_R, 9.2, 22.0, 0.0, side="bottom",
         mpn="RC0805FR-0710KL", digikey="311-10.0KCRCT-ND", package="0805_HandSolder",
         desc="BTN3 10k pull-up", ref_offset=(0.0, -1.4)),
    Part("R13", "1k", *FP_R, 16.0, 22.0, 0.0, side="bottom",
         mpn="RC0805FR-071KL", digikey="311-1.00KCRCT-ND", package="0805_HandSolder",
         desc="BTN3 1k RC debounce series", ref_offset=(0.0, -1.4)),
    Part("C6", "100nF", *FP_C, 22.6, 22.0, 0.0, side="bottom",
         mpn="CL21B104KBCNNNC", digikey="1276-1003-1-ND", package="0805_HandSolder",
         desc="BTN3 100nF RC debounce cap", ref_offset=(0.0, -1.4)),
    # BTN4 (IO39)
    Part("R14", "10k", *FP_R, 9.2, 25.8, 0.0, side="bottom",
         mpn="RC0805FR-0710KL", digikey="311-10.0KCRCT-ND", package="0805_HandSolder",
         desc="BTN4 10k pull-up", ref_offset=(0.0, -1.4)),
    Part("R15", "1k", *FP_R, 16.0, 25.8, 0.0, side="bottom",
         mpn="RC0805FR-071KL", digikey="311-1.00KCRCT-ND", package="0805_HandSolder",
         desc="BTN4 1k RC debounce series", ref_offset=(0.0, -1.4)),
    Part("C7", "100nF", *FP_C, 22.6, 25.8, 0.0, side="bottom",
         mpn="CL21B104KBCNNNC", digikey="1276-1003-1-ND", package="0805_HandSolder",
         desc="BTN4 100nF RC debounce cap", ref_offset=(0.0, -1.4)),
]

NETS: dict[str, list[str]] = {
    # Power rails
    "VBUS_5V":     ["J1.8", "R1.1", "R17.1"],
    "VCC_3V3":     ["J2.8", "U1.5", "C3.1", "R2.1", "R3.1", "R5.1", "R8.1", "R10.1", "R12.1", "R14.1", "R16.1", "R18.1"],
    "TFT_VCC":     ["R1.2", "R2.2", "J3.7", "C1.1", "C2.1"],
    "GND":         [
        "J1.7", "J3.8", "U1.2",
        "C1.2", "C2.2", "C3.2", "C4.2", "C5.2", "C6.2", "C7.2", "C8.2",
        "R4.2", "TH1.2", "LED1.1", "LED2.1",
        "SW1.2", "SW2.2", "SW3.2", "SW4.2",
    ],

    # Diagnostic LEDs & Onboard 0805 NTC Temp Sensor (GPIO5 / ADC1_CH4)
    "LED1_5V_A":   ["R17.2", "LED1.2"],
    "LED2_3V3_A":  ["R18.2", "LED2.2"],
    "TEMP_ADC":    ["J2.3", "R16.2", "TH1.1", "C8.1"],

    # 2.79" NV3007 SPI + control (TFT_RST on J1.4 = GPIO33 so GPIO5 = ADC1_CH4!)
    "SPI_SCK_MCU":  ["J2.4", "R6.1"],
    "SPI_SCK":      ["R6.2", "J3.6"],
    "SPI_MOSI_MCU": ["J2.6", "R7.1"],
    "SPI_MOSI":     ["R7.2", "J3.5"],
    "TFT_CS":       ["J2.7", "J3.2", "R3.2"],
    "TFT_BL":       ["J2.2", "J3.1", "R4.1"],
    "TFT_RST":      ["J1.4", "J3.4", "R5.2"],
    "TFT_DC":       ["J2.5", "J3.3"],

    # 4x Top buttons (THT right-angle PTS645 + ESD TVS + 10k PU + 1k/100nF hardware RC debounce)
    "BTN1_SW":   ["SW1.1", "U1.1", "R8.2", "R9.1"],
    "BTN1_GPIO": ["R9.2", "C4.1", "J1.6"],
    "BTN2_SW":   ["SW2.1", "U1.3", "R10.2", "R11.1"],
    "BTN2_GPIO": ["R11.2", "C5.1", "J1.5"],
    "BTN3_SW":   ["SW3.1", "U1.4", "R12.2", "R13.1"],
    "BTN3_GPIO": ["R13.2", "C6.1", "J1.2"],
    "BTN4_SW":   ["SW4.1", "U1.6", "R14.2", "R15.1"],
    "BTN4_GPIO": ["R15.2", "C7.1", "J1.1"],
}

PWR_NETS = {"VBUS_5V", "VCC_3V3", "TFT_VCC"}
SPI_NETS = {"SPI_SCK", "SPI_SCK_MCU", "SPI_MOSI", "SPI_MOSI_MCU"}


# ==============================================================================
# 1. GENERATE KICAD SCHEMATIC (.kicad_sch)
# ==============================================================================
def write_schematic(sch_path: pathlib.Path) -> None:
    pin_net: dict[tuple[str, str], str] = {}
    for net_name, pins in NETS.items():
        for p in pins:
            ref, pnum = p.split(".")
            pin_net[(ref, pnum)] = net_name

    def pin_def(num: str, name: str, x: float, y: float, angle: int, hide_name: bool = False) -> str:
        return (
            f'        (pin passive line (at {x} {y} {angle}) (length 2.54)\n'
            f'          (name "{name}" (effects (font (size 1.27 1.27)){" hide" if hide_name else ""}))\n'
            f'          (number "{num}" (effects (font (size 1.27 1.27))))\n'
            f'        )'
        )

    lib_symbols = []
    hdr8_pins = "\n".join(pin_def(str(i), str(i), 7.62, 10.16 - (i - 1) * 2.54, 180) for i in range(1, 9))
    lib_symbols.append(f'''    (symbol "clk:hdr_1x8"
      (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "J" (at 0 14.605 0) (effects (font (size 1.27 1.27))))
      (property "Value" "hdr_1x8" (at 0 -12.065 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "hdr_1x8_0_1"
        (rectangle (start -5.08 12.7) (end 5.08 -10.16) (stroke (width 0.254) (type default)) (fill (type background)))
      )
      (symbol "hdr_1x8_1_1"
{hdr8_pins}
      )
    )''')

    tvs_pins = "\n".join([
        pin_def("1", "IO1", -7.62, 2.54, 0),
        pin_def("2", "GND", -7.62, 0.0, 0),
        pin_def("3", "IO2", -7.62, -2.54, 0),
        pin_def("6", "IO4", 7.62, 2.54, 180),
        pin_def("5", "VCC", 7.62, 0.0, 180),
        pin_def("4", "IO3", 7.62, -2.54, 180),
    ])
    lib_symbols.append(f'''    (symbol "clk:tvs_4ch"
      (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "U" (at 0 6.35 0) (effects (font (size 1.27 1.27))))
      (property "Value" "USBLC6-4SC6" (at 0 -6.35 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "tvs_4ch_0_1"
        (rectangle (start -5.08 5.08) (end 5.08 -5.08) (stroke (width 0.254) (type default)) (fill (type background)))
      )
      (symbol "tvs_4ch_1_1"
{tvs_pins}
      )
    )''')

    r_pins = pin_def("1", "1", -5.08, 0, 0, True) + "\n" + pin_def("2", "2", 5.08, 0, 180, True)
    lib_symbols.append(f'''    (symbol "clk:res"
      (pin_names (offset 1.016) hide) (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "R" (at 0 2.54 0) (effects (font (size 1.27 1.27))))
      (property "Value" "R" (at 0 -2.54 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "res_0_1"
        (rectangle (start -2.54 1.016) (end 2.54 -1.016) (stroke (width 0.254) (type default)) (fill (type background)))
      )
      (symbol "res_1_1"
{r_pins}
      )
    )''')

    lib_symbols.append(f'''    (symbol "clk:sw"
      (pin_names (offset 1.016) hide) (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "SW" (at 0 2.54 0) (effects (font (size 1.27 1.27))))
      (property "Value" "PTS645VM58" (at 0 -2.54 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "sw_0_1"
        (circle (center -1.905 0) (radius 0.508) (stroke (width 0.254) (type default)) (fill (type none)))
        (circle (center 1.905 0) (radius 0.508) (stroke (width 0.254) (type default)) (fill (type none)))
        (polyline (pts (xy -1.524 0.254) (xy 1.524 1.524)) (stroke (width 0.254) (type default)) (fill (type none)))
      )
      (symbol "sw_1_1"
{r_pins}
      )
    )''')

    lib_symbols.append(f'''    (symbol "clk:cap"
      (pin_names (offset 1.016) hide) (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "C" (at 0 3.175 0) (effects (font (size 1.27 1.27))))
      (property "Value" "C" (at 0 -3.175 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "cap_0_1"
        (polyline (pts (xy -2.54 0) (xy -0.635 0)) (stroke (width 0.254) (type default)) (fill (type none)))
        (polyline (pts (xy 0.635 0) (xy 2.54 0)) (stroke (width 0.254) (type default)) (fill (type none)))
        (polyline (pts (xy -0.635 -1.905) (xy -0.635 1.905)) (stroke (width 0.381) (type default)) (fill (type none)))
        (polyline (pts (xy 0.635 -1.905) (xy 0.635 1.905)) (stroke (width 0.381) (type default)) (fill (type none)))
      )
      (symbol "cap_1_1"
{r_pins}
      )
    )''')

    d_pins = pin_def("1", "K", -5.08, 0, 0, True) + "\n" + pin_def("2", "A", 5.08, 0, 180, True)
    lib_symbols.append(f'''    (symbol "clk:led"
      (pin_names (offset 1.016) hide) (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "LED" (at 0 3.81 0) (effects (font (size 1.27 1.27))))
      (property "Value" "LED" (at 0 -2.54 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "led_0_1"
        (polyline (pts (xy -2.54 0) (xy 2.54 0)) (stroke (width 0.254) (type default)) (fill (type none)))
        (polyline (pts (xy -1.27 -1.27) (xy -1.27 1.27)) (stroke (width 0.381) (type default)) (fill (type none)))
        (polyline (pts (xy 1.27 -1.27) (xy 1.27 1.27) (xy -1.27 0) (xy 1.27 -1.27)) (stroke (width 0.254) (type default)) (fill (type none)))
        (polyline (pts (xy -0.5 1.5) (xy -1.8 2.8)) (stroke (width 0.2) (type default)) (fill (type none)))
        (polyline (pts (xy 0.5 1.5) (xy -0.8 2.8)) (stroke (width 0.2) (type default)) (fill (type none)))
      )
      (symbol "led_1_1"
{d_pins}
      )
    )''')

    sch_pos: dict[str, tuple[str, float, float, list[tuple[str, float, float, int]]]] = {}
    h8 = [(str(i), 7.62, -10.16 + (i - 1) * 2.54, 0) for i in range(1, 9)]
    r2 = [("1", -5.08, 0.0, 180), ("2", 5.08, 0.0, 0)]

    sch_pos["J1"] = ("clk:hdr_1x8", 25.40, 30.48, h8)
    sch_pos["J2"] = ("clk:hdr_1x8", 25.40, 68.58, h8)
    sch_pos["J3"] = ("clk:hdr_1x8", 25.40, 106.68, h8)

    # Display support + SPI damping + power selector
    for idx, (ref, sym) in enumerate([("R1", "clk:res"), ("R2", "clk:res"), ("C1", "clk:cap"), ("C2", "clk:cap"), ("C3", "clk:cap")]):
        sch_pos[ref] = (sym, 86.36, 22.86 + idx * 12.70, r2)
    for idx, (ref, sym) in enumerate([("R3", "clk:res"), ("R4", "clk:res"), ("R5", "clk:res"), ("R6", "clk:res"), ("R7", "clk:res")]):
        sch_pos[ref] = (sym, 137.16, 22.86 + idx * 12.70, r2)

    # Status LEDs + Onboard NTC Temp Sensor
    for idx, (ref, sym) in enumerate([("R17", "clk:res"), ("LED1", "clk:led"), ("R18", "clk:res"), ("LED2", "clk:led")]):
        sch_pos[ref] = (sym, 86.36, 99.06 + idx * 11.43, r2)
    for idx, (ref, sym) in enumerate([("R16", "clk:res"), ("TH1", "clk:res"), ("C8", "clk:cap")]):
        sch_pos[ref] = (sym, 137.16, 99.06 + idx * 12.70, r2)

    # TVS + 4x THT Right-Angle Buttons & RC Debounce
    sch_pos["U1"] = ("clk:tvs_4ch", 198.12, 27.94, [
        ("1", -7.62, -2.54, 180), ("2", -7.62, 0.0, 180), ("3", -7.62, 2.54, 180),
        ("6", 7.62, -2.54, 0), ("5", 7.62, 0.0, 0), ("4", 7.62, 2.54, 0),
    ])
    for idx, (sw, rpu, rser, cdeb) in enumerate([
        ("SW1", "R8", "R9", "C4"), ("SW2", "R10", "R11", "C5"),
        ("SW3", "R12", "R13", "C6"), ("SW4", "R14", "R15", "C7"),
    ]):
        by = 53.34 + idx * 22.86
        sch_pos[sw] = ("clk:sw", 190.50, by, r2)
        sch_pos[rpu] = ("clk:res", 241.30, by, r2)
        sch_pos[rser] = ("clk:res", 190.50, by + 10.16, r2)
        sch_pos[cdeb] = ("clk:cap", 241.30, by + 10.16, r2)

    part_map = {p.ref: p for p in PARTS}
    wires, labels, no_connects, sym_blocks = [], [], [], []
    root_uuid = det_uuid("sch_root")

    for ref, (sym_id, sx, sy, pins_spec) in sch_pos.items():
        p = part_map[ref]
        fp_full = f"{p.fp_lib}:{p.fp_name}"
        pin_uuids = []
        for pnum, dx, dy, dir_deg in pins_spec:
            px, py = round(sx + dx, 4), round(sy + dy, 4)
            pin_uuids.append(f'    (pin "{pnum}" (uuid "{det_uuid(f"pin:{ref}.{pnum}")}"))')
            net = pin_net.get((ref, pnum))
            if net is None:
                no_connects.append(f'  (no_connect (at {px} {py}) (uuid "{det_uuid(f"nc:{ref}.{pnum}")}"))')
            else:
                wx = round(px + (7.62 if dir_deg == 0 else -7.62), 4)
                wires.append(f'  (wire (pts (xy {px} {py}) (xy {wx} {py})) (stroke (width 0) (type default)) (uuid "{det_uuid(f"w:{ref}.{pnum}")}"))')
                just = "left bottom" if dir_deg == 0 else "right bottom"
                ang = 0 if dir_deg == 0 else 180
                labels.append(f'  (label "{net}" (at {wx} {py} {ang}) (effects (font (size 1.0 1.0)) (justify {just})) (uuid "{det_uuid(f"l:{ref}.{pnum}")}"))')

        ref_y = sy - 14.605 if sym_id == "clk:hdr_1x8" else (sy - 6.35 if sym_id == "clk:tvs_4ch" else (sy - 3.81 if sym_id == "clk:led" else sy - 2.54))
        val_y = sy + 12.065 if sym_id == "clk:hdr_1x8" else (sy + 6.35 if sym_id == "clk:tvs_4ch" else sy + 2.54)
        sym_blocks.append(
            f'''  (symbol (lib_id "{sym_id}") (at {sx} {sy} 0) (unit 1)
    (exclude_from_sim no) (in_bom {"yes" if p.in_bom else "no"}) (on_board yes) (dnp {"yes" if p.value == "DNP" else "no"})
    (uuid "{det_uuid(f"sym:{ref}")}")
    (property "Reference" "{ref}" (at {sx} {ref_y} 0) (effects (font (size 1.27 1.27))))
    (property "Value" "{p.value}" (at {sx} {val_y} 0) (effects (font (size 1.27 1.27))))
    (property "Footprint" "{fp_full}" (at {sx} {sy} 0) (effects (font (size 1.27 1.27)) hide))
    (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    (property "MPN" "{p.mpn}" (at {sx} {sy} 0) (effects (font (size 1.27 1.27)) hide))
{chr(10).join(pin_uuids)}
    (instances (project "{BOARD_NAME}" (path "/{root_uuid}" (reference "{ref}") (unit 1))))
  )'''
        )

    notes_text = (
        "ESP32-S2 MINI 2.79in NV3007 BAR CLOCK - REV 2.1 (51.5 x 40.0 mm, OSH Park 2-Layer)\\n"
        "Mechanically Hardened: 4x THT Right-Angle Switches (PTS645VM58-2 LFS) + 4x M3 Wall-Gusseted Standoff Mounts (H1-H4)\\n\\n"
        "1. Mechanical Load Path: Keycap (hard-stopped @ 0.39mm) -> 4-leg THT PTS645 -> PCB -> 4x M3 bolts -> Gusseted Front Bezel (0 load on J3!).\\n"
        "2. Display SPI (J3): 1=BL(IO3), 2=CS(IO12), 3=DC(IO9), 4=RES(IO33), 5=MOSI(IO11 via R7 33R), 6=SCK(IO7 via R6 33R), 7=VDD, 8=GND.\\n"
        "3. Source-Side SPI Damping: R6/R7 (33R) placed ~4.9mm from J2.4/J2.6 with >=0.75mm SCK<->MOSI spacing for clean 20-40MHz SPI.\\n"
        "4. Status LEDs: LED1 (Green, R17=1k) = USB-C 5V VBUS active; LED2 (Blue, R18=1k) = S2 Mini 3.3V LDO alive.\\n"
        "5. Onboard Temp Sensor: TH1 (Murata 10k NTC 0805, B25/50=3900K) + R16 (10k 1%) + C8 (100nF) -> GPIO5 (ADC1_CH4, Wi-Fi safe).\\n"
        "6. Buttons (SW1-SW4): IO16, IO18, IO37, IO39 with U1 (USBLC6-4SC6) ESD TVS + 10k PU + 1k/100nF RC debounce on B.Cu.\\n"
        "7. Power Selector: Populate ONLY R1 (0R, 5V VBUS default) OR R2 (3.3V fallback, DNP). NEVER populate both."
    )

    content = f'''(kicad_sch
  (version 20231120)
  (generator "clock_rev2_0_builder")
  (generator_version "2.0")
  (uuid "{root_uuid}")
  (paper "A4")
  (title_block
    (title "ESP32-S2 Mini 2.79in NV3007 Bar Clock")
    (date "2026-12-27")
    (rev "2.1")
    (company "OSH Park 2-Layer")
    (comment 1 "Board: 51.5 x 40.0 mm | 4x M3 wall-gusseted standoffs + 4x THT PTS645VM58")
    (comment 2 "SPI 33R source damping + 2 Status LEDs + Onboard 0805 NTC (GPIO5)")
    (comment 3 "TFT_RST on GPIO33 (J1.4); USBLC6-4SC6 ESD + RC button debounce")
  )
  (lib_symbols
{chr(10).join(lib_symbols)}
  )
{chr(10).join(wires)}
{chr(10).join(labels)}
{chr(10).join(no_connects)}
{chr(10).join(sym_blocks)}
  (text "{notes_text}" (exclude_from_sim no) (at 15.24 152.40 0)
    (effects (font (size 1.27 1.27)) (justify left top))
    (uuid "{det_uuid('sch_notes')}")
  )
  (sheet_instances (path "/" (page "1")))
)
'''
    sch_path.write_text(content, encoding="utf-8")


# ==============================================================================
# 2. FOOTPRINT LOADER & PAD TRANSFORMER
# ==============================================================================
@dataclass
class PadInfo:
    ref: str
    pnum: str
    net: str
    bx: float
    by: float
    sx: float
    sy: float
    kind: str
    layer: str


def transform_pt(lx: float, ly: float, rot_deg: float) -> tuple[float, float]:
    rad = math.radians(rot_deg)
    return lx * math.cos(rad) + ly * math.sin(rad), -lx * math.sin(rad) + ly * math.cos(rad)


def parse_footprint_pads(part: Part, net_lookup: dict[tuple[str, str], str]) -> tuple[str, list[PadInfo]]:
    mod_path = FP_ROOT / f"{part.fp_lib}.pretty" / f"{part.fp_name}.kicad_mod"
    raw = mod_path.read_text(encoding="utf-8").strip()
    assert raw.startswith("(footprint ")
    body = raw[len("(footprint "):]
    m_name = re.match(r'"([^"]+)"', body)
    body = body[m_name.end():-1]

    for pat in (r'\(version\s+\d+\)', r'\(generator\s+"[^"]*"\)', r'\(generator_version\s+"[^"]*"\)', r'\(embedded_fonts\s+\w+\)'):
        body = re.sub(pat, '', body)

    if part.side == "bottom":
        for k in ("Cu", "Mask", "Paste", "SilkS", "CrtYd", "Fab"):
            body = body.replace(f'"F.{k}"', f'"B.{k}"')

    def repl_ref(m: re.Match) -> str:
        block = m.group(0).replace('"REF**"', f'"{part.ref}"', 1)
        if part.ref_offset is not None:
            ox_r, oy_r = part.ref_offset
            block = re.sub(r'\(at\s+[\d.-]+\s+[\d.-]+(?:\s+[\d.-]+)?\)', f'(at {ox_r} {oy_r} {part.rot})', block, count=1)
        if part.hide_ref:
            block = block.replace('(effects', '(hide yes) (effects', 1)
            if part.side == "bottom":
                block = block.replace('(font', '(justify mirror) (font', 1)
        else:
            block = re.sub(r'\(size\s+[\d.]+\s+[\d.]+\)', '(size 0.78 0.78)', block)
            block = re.sub(r'\(thickness\s+[\d.]+\)', '(thickness 0.14)', block)
            if part.side == "bottom" and "(justify mirror)" not in block:
                block = block.replace('(font', '(justify mirror) (font', 1)
        return block

    body = re.sub(r'\(property\s+"Reference"\s+"REF\*\*".*?\n\t\)', repl_ref, body, count=1, flags=re.S)
    body = re.sub(
        r'\(property\s+"Value"\s+"[^"]*"(.*?)\n\t\)',
        lambda m: f'(property "Value" "{part.value}"{m.group(1)}\n\t)'.replace(
            '(effects',
            '(hide yes) (effects' + (' (justify mirror)' if part.side == "bottom" else ''),
            1,
        ),
        body, count=1, flags=re.S,
    )

    net_ids = {n: i + 1 for i, n in enumerate(NETS.keys())}
    pads_out: list[PadInfo] = []

    def process_pad(pblock: str) -> str:
        pm = re.match(r'\(pad\s+"([^"]*)"\s+(\S+)\s+(\S+)', pblock)
        pnum, pkind = pm.group(1), pm.group(2)
        pat = re.search(r'\(at\s+([\d.-]+)\s+([\d.-]+)(?:\s+([\d.-]+))?\)', pblock)
        psize = re.search(r'\(size\s+([\d.-]+)\s+([\d.-]+)\)', pblock)
        lx, ly = float(pat.group(1)), float(pat.group(2))
        sw, sh = float(psize.group(1)), float(psize.group(2))

        dx, dy = transform_pt(lx, ly, part.rot)
        bx, by = round(part.x + dx, 4), round(part.y + dy, 4)
        bw, bh = (sh, sw) if abs(part.rot % 180 - 90) < 1e-3 else (sw, sh)

        if part.rot != 0.0:
            p_ang = ((float(pat.group(3)) if pat.group(3) else 0.0) + part.rot) % 360
            pblock = re.sub(r'\(at\s+[\d.-]+\s+[\d.-]+(?:\s+[\d.-]+)?\)', f'(at {lx} {ly} {p_ang})', pblock, count=1)

        net_name = net_lookup.get((part.ref, pnum), "") if pnum else ""
        layer_str = "BOTH" if pkind in ("thru_hole", "np_thru_hole") else ("B.Cu" if part.side == "bottom" else "F.Cu")
        pads_out.append(PadInfo(part.ref, pnum, net_name, bx, by, bw, bh, pkind, layer_str))

        if net_name:
            nid = net_ids[net_name]
            pblock = pblock[:-1] + f'\n\t\t(net {nid} "{net_name}")\n\t)'
        return pblock

    out_chars, i = [], 0
    while i < len(body):
        idx = body.find("(pad ", i)
        if idx == -1:
            out_chars.append(body[i:])
            break
        out_chars.append(body[i:idx])
        depth, j = 0, idx
        while j < len(body):
            if body[j] == "(":
                depth += 1
            elif body[j] == ")":
                depth -= 1
                if depth == 0:
                    j += 1
                    break
            j += 1
        out_chars.append(process_pad(body[idx:j]))
        i = j

    sx, sy = round(OX + part.x, 4), round(OY + part.y, 4)
    at_str = f"{sx} {sy}" if part.rot == 0.0 else f"{sx} {sy} {part.rot}"
    fp_str = (
        f'\t(footprint "{part.fp_lib}:{part.fp_name}"\n'
        f'\t\t(at {at_str})\n'
        f'\t\t(uuid "{det_uuid("fp:" + part.ref)}")\n'
        f'{"".join(out_chars)}\t)'
    )
    return fp_str, pads_out


# ==============================================================================
# 3. 2-LAYER GRID A* AUTOROUTER (3W SPI SPACING + ANTENNA & SCREW KEEP-OUTS)
# ==============================================================================
def route_board(pads: list[PadInfo]) -> tuple[list[tuple[float, float, float, float, str, float, str]], list[tuple[float, float, str]]]:
    nx = int(round(BOARD_W / GRID)) + 1
    ny = int(round(BOARD_H / GRID)) + 1

    def to_grid(x: float, y: float) -> tuple[int, int]:
        return max(0, min(nx - 1, int(round(x / GRID)))), max(0, min(ny - 1, int(round(y / GRID))))

    def to_mm(gx: int, gy: int) -> tuple[float, float]:
        return round(gx * GRID, 4), round(gy * GRID, 4)

    edge_margin = 0.65
    edge_blocked = [[False] * ny for _ in range(nx)]
    for gx in range(nx):
        x = gx * GRID
        for gy in range(ny):
            y = gy * GRID
            # 1) Full Wi-Fi antenna keep-out window on right side under S2 Mini ceramic antenna
            if x > ANT_X_MIN and (ANT_Y_MIN <= y <= ANT_Y_MAX):
                edge_blocked[gx][gy] = True
            # 2) Board edges
            elif x < edge_margin or x > BOARD_W - edge_margin or y < edge_margin or y > BOARD_H - edge_margin:
                edge_blocked[gx][gy] = True
            # 3) M2.5 screw-head keep-out around all 4 mounting holes H1-H4
            elif any(math.hypot(x - hx, y - hy) < MOUNT_KEEPOUT_R for _, hx, hy in MOUNT_HOLES):
                edge_blocked[gx][gy] = True

    def mark_pad_obstacles(pad_list: list[PadInfo], half_trace: float) -> tuple[list[list[set[str]]], list[list[set[str]]]]:
        obs = [[set() for _ in range(ny)] for _ in range(nx)]
        obs_b = [[set() for _ in range(ny)] for _ in range(nx)]
        for p in pad_list:
            owner = p.net if p.net else "__NC__"
            clr = CLEARANCE + half_trace + 0.02
            hx, hy = p.sx / 2.0 + clr, p.sy / 2.0 + clr
            x0, x1 = max(0, int(math.floor((p.bx - hx) / GRID))), min(nx - 1, int(math.ceil((p.bx + hx) / GRID)))
            y0, y1 = max(0, int(math.floor((p.by - hy) / GRID))), min(ny - 1, int(math.ceil((p.by + hy) / GRID)))
            for gx in range(x0, x1 + 1):
                x = gx * GRID
                for gy in range(y0, y1 + 1):
                    y = gy * GRID
                    dx = max(0.0, abs(x - p.bx) - p.sx / 2.0)
                    dy = max(0.0, abs(y - p.by) - p.sy / 2.0)
                    if math.hypot(dx, dy) < clr:
                        if p.layer in ("F.Cu", "BOTH"):
                            obs[gx][gy].add(owner)
                        if p.layer in ("B.Cu", "BOTH"):
                            obs_b[gx][gy].add(owner)
        return obs, obs_b

    obs_f_sig, obs_b_sig = mark_pad_obstacles(pads, TRACE_W / 2.0)
    obs_f_pwr, obs_b_pwr = mark_pad_obstacles(pads, PWR_TRACE_W / 2.0)
    obs_f_via, obs_b_via = mark_pad_obstacles(pads, VIA_DIA / 2.0 + 0.02)

    def disk_offsets(radius_mm: float) -> list[tuple[int, int]]:
        r = int(math.ceil(radius_mm / GRID))
        return [(dx, dy) for dx in range(-r, r + 1) for dy in range(-r, r + 1) if math.hypot(dx * GRID, dy * GRID) < radius_mm]

    off_sig = disk_offsets(0.375)
    off_pwr = disk_offsets(0.445)
    off_spi_3w = disk_offsets(0.75)  # Enforce >=0.75mm spacing between SPI SCK and MOSI!
    off_via_sig = disk_offsets(0.565)
    off_via_pwr = disk_offsets(0.605)
    off_via_via = disk_offsets(0.745)

    net_pads: dict[str, list[PadInfo]] = {}
    for p in pads:
        if p.net:
            net_pads.setdefault(p.net, []).append(p)

    def net_sort_key(item: tuple[str, list[PadInfo]]) -> tuple[int, int]:
        n, ps = item
        if n in ("SPI_SCK_MCU", "SPI_MOSI_MCU", "SPI_SCK", "SPI_MOSI"):
            return (0, len(ps))
        if n in ("BTN1_SW", "BTN2_SW", "BTN3_SW", "BTN4_SW"):
            return (1, len(ps))
        if n in ("TFT_DC", "TFT_CS", "TFT_RST", "TFT_BL", "TEMP_ADC"):
            return (2, len(ps))
        if n in ("BTN1_GPIO", "BTN2_GPIO", "BTN3_GPIO", "BTN4_GPIO", "VBUS_5V", "TFT_VCC", "LED1_5V_A", "LED2_3V3_A"):
            return (3, len(ps))
        if n == "VCC_3V3":
            return (4, len(ps))
        return (5, len(ps))  # Route GND last (solid B.Cu GND plane backs all GND pads!)

    net_order = [n for n, _ in sorted(net_pads.items(), key=net_sort_key)]

    def pad_entry_nodes(p: PadInfo) -> list[tuple[int, int, int]]:
        gx, gy = to_grid(p.bx, p.by)
        layers = [0, 1] if p.layer == "BOTH" else ([0] if p.layer == "F.Cu" else [1])
        return [(gx, gy, l) for l in layers]

    failed_net: str | None = None
    for attempt in range(45):
        used_f: list[list[str | None]] = [[None] * ny for _ in range(nx)]
        used_b: list[list[str | None]] = [[None] * ny for _ in range(nx)]
        via_used: list[list[str | None]] = [[None] * ny for _ in range(nx)]
        segments: list[tuple[float, float, float, float, str, float, str]] = []
        vias: list[tuple[float, float, str]] = []
        failed_net = None

        def can_place_trace(gx: int, gy: int, layer: int, net: str, is_pwr: bool) -> bool:
            if edge_blocked[gx][gy]:
                return False
            obs = (obs_f_pwr if is_pwr else obs_f_sig) if layer == 0 else (obs_b_pwr if is_pwr else obs_b_sig)
            for o in obs[gx][gy]:
                if o != net:
                    return False
            used = used_f if layer == 0 else used_b
            for dx, dy in (off_pwr if is_pwr else off_sig):
                xx, yy = gx + dx, gy + dy
                if 0 <= xx < nx and 0 <= yy < ny:
                    u = used[xx][yy]
                    if u is not None and u != net:
                        return False
            if net in SPI_NETS:
                for dx, dy in off_spi_3w:
                    xx, yy = gx + dx, gy + dy
                    if 0 <= xx < nx and 0 <= yy < ny:
                        u = used[xx][yy]
                        if u in SPI_NETS and u != net:
                            return False
            for dx, dy in (off_via_pwr if is_pwr else off_via_sig):
                xx, yy = gx + dx, gy + dy
                if 0 <= xx < nx and 0 <= yy < ny:
                    v = via_used[xx][yy]
                    if v is not None and v != net:
                        return False
            return True

        def can_place_via(gx: int, gy: int, net: str) -> bool:
            if edge_blocked[gx][gy]:
                return False
            for obs in (obs_f_via, obs_b_via):
                for o in obs[gx][gy]:
                    if o != net:
                        return False
            for used in (used_f, used_b):
                for dx, dy in off_via_pwr:
                    xx, yy = gx + dx, gy + dy
                    if 0 <= xx < nx and 0 <= yy < ny:
                        u = used[xx][yy]
                        if u is not None and u != net:
                            return False
            for dx, dy in off_via_via:
                xx, yy = gx + dx, gy + dy
                if 0 <= xx < nx and 0 <= yy < ny:
                    v = via_used[xx][yy]
                    if v is not None and v != net:
                        return False
            return True

        def astar(starts: set[tuple[int, int, int]], goals: set[tuple[int, int, int]], net: str, is_pwr: bool) -> list[tuple[int, int, int]] | None:
            goal_list = list(goals)
            def h(gx: int, gy: int) -> float:
                return min(abs(gx - tx) + abs(gy - ty) for tx, ty, _ in goal_list)

            pq: list[tuple[float, float, int, int, int]] = []
            g_score: dict[tuple[int, int, int], float] = {}
            parent: dict[tuple[int, int, int], tuple[int, int, int] | None] = {}
            for s in starts:
                g_score[s] = 0.0
                parent[s] = None
                heapq.heappush(pq, (h(s[0], s[1]), 0.0, s[0], s[1], s[2]))

            dirs = [(1, 0), (-1, 0), (0, 1), (0, -1)]
            while pq:
                _, cur_g, gx, gy, gl = heapq.heappop(pq)
                state = (gx, gy, gl)
                if cur_g > g_score.get(state, 1e18):
                    continue
                if state in goals:
                    path = []
                    c: tuple[int, int, int] | None = state
                    while c is not None:
                        path.append(c)
                        c = parent[c]
                    path.reverse()
                    return path

                for dx, dy in dirs:
                    nx_, ny_ = gx + dx, gy + dy
                    if not (0 <= nx_ < nx and 0 <= ny_ < ny):
                        continue
                    nxt = (nx_, ny_, gl)
                    if nxt not in goals and not can_place_trace(nx_, ny_, gl, net, is_pwr):
                        continue
                    step_cost = 1.0 + (0.15 if (gl == 0 and dy != 0) or (gl == 1 and dx != 0) else 0.0)
                    par = parent[state]
                    if par is not None and par[2] == gl and ((gx - par[0]) != dx or (gy - par[1]) != dy):
                        step_cost += 0.25
                    ng = cur_g + step_cost
                    if ng < g_score.get(nxt, 1e18):
                        g_score[nxt] = ng
                        parent[nxt] = state
                        heapq.heappush(pq, (ng + h(nx_, ny_), ng, nx_, ny_, gl))

                ol = 1 - gl
                nxt_v = (gx, gy, ol)
                if (state in starts and nxt_v in starts) or (state in goals and nxt_v in goals) or can_place_via(gx, gy, net):
                    ng = cur_g + 8.0
                    if ng < g_score.get(nxt_v, 1e18):
                        g_score[nxt_v] = ng
                        parent[nxt_v] = state
                        heapq.heappush(pq, (ng + h(gx, gy), ng, gx, gy, ol))
            return None

        for net in net_order:
            ps = net_pads[net]
            if len(ps) < 2:
                continue
            is_pwr = net in PWR_NETS
            tw = PWR_TRACE_W if is_pwr else TRACE_W

            connected = [ps[0]]
            remaining = list(ps[1:])
            tree_nodes: set[tuple[int, int, int]] = set(pad_entry_nodes(ps[0]))

            while remaining:
                best_i = min(range(len(remaining)), key=lambda idx: min(math.hypot(remaining[idx].bx - cp.bx, remaining[idx].by - cp.by) for cp in connected))
                target_pad = remaining.pop(best_i)
                goals = set(pad_entry_nodes(target_pad))

                if tree_nodes & goals:
                    connected.append(target_pad)
                    tree_nodes |= goals
                    continue

                path = astar(tree_nodes, goals, net, is_pwr)
                if path is None and is_pwr:
                    path = astar(tree_nodes, goals, net, False)
                    seg_tw = TRACE_W
                else:
                    seg_tw = tw

                if path is None:
                    failed_net = net
                    print(f"   [attempt {attempt+1}] Net '{net}' blocked at {target_pad.ref}.{target_pad.pnum}; promoting & retrying...")
                    break

                start_node = path[0]
                exact_start: tuple[float, float] | None = None
                for cp in connected:
                    if start_node in pad_entry_nodes(cp):
                        exact_start = (cp.bx, cp.by)
                        break

                for k in range(len(path) - 1):
                    a, b = path[k], path[k + 1]
                    tree_nodes.add(a)
                    tree_nodes.add(b)
                    if a[2] != b[2]:
                        is_tht = any(p.layer == "BOTH" and to_grid(p.bx, p.by) == (a[0], a[1]) for p in ps)
                        if not is_tht:
                            vx, vy = to_mm(a[0], a[1])
                            if via_used[a[0]][a[1]] != net:
                                via_used[a[0]][a[1]] = net
                                vias.append((vx, vy, net))
                    else:
                        used = used_f if a[2] == 0 else used_b
                        steps = max(abs(b[0] - a[0]), abs(b[1] - a[1]), 1)
                        for s in range(steps + 1):
                            gx_ = int(round(a[0] + (b[0] - a[0]) * s / steps))
                            gy_ = int(round(a[1] + (b[1] - a[1]) * s / steps))
                            used[gx_][gy_] = net

                run_pts: list[tuple[float, float, int]] = []
                for idx_p, node in enumerate(path):
                    if idx_p == 0 and exact_start is not None:
                        px, py = exact_start
                    elif idx_p == len(path) - 1:
                        px, py = target_pad.bx, target_pad.by
                    else:
                        px, py = to_mm(node[0], node[1])
                    run_pts.append((px, py, node[2]))

                seg_start = run_pts[0]
                prev = run_pts[0]
                for cur in run_pts[1:]:
                    if cur[2] != prev[2]:
                        if (seg_start[0], seg_start[1]) != (prev[0], prev[1]):
                            segments.append((seg_start[0], seg_start[1], prev[0], prev[1], "F.Cu" if prev[2] == 0 else "B.Cu", seg_tw, net))
                        seg_start = cur
                        prev = cur
                        continue
                    same_x = abs(seg_start[0] - prev[0]) < 1e-4 and abs(prev[0] - cur[0]) < 1e-4
                    same_y = abs(seg_start[1] - prev[1]) < 1e-4 and abs(prev[1] - cur[1]) < 1e-4
                    if (seg_start[0], seg_start[1]) == (prev[0], prev[1]) or same_x or same_y:
                        prev = cur
                    else:
                        segments.append((seg_start[0], seg_start[1], prev[0], prev[1], "F.Cu" if prev[2] == 0 else "B.Cu", seg_tw, net))
                        seg_start = prev
                        prev = cur
                if (seg_start[0], seg_start[1]) != (prev[0], prev[1]):
                    segments.append((seg_start[0], seg_start[1], prev[0], prev[1], "F.Cu" if prev[2] == 0 else "B.Cu", seg_tw, net))

                connected.append(target_pad)
                tree_nodes |= goals

            if failed_net is not None:
                break

        if failed_net is None:
            return segments, vias
        net_order.remove(failed_net)
        net_order.insert(0, failed_net)

    raise RuntimeError(f"Routing did not converge after retries (last blocked: {failed_net})")


# ==============================================================================
# 4. GENERATE PCB, BOM, CPL
# ==============================================================================
def board_outline_sexpr() -> str:
    r = CORNER_R
    x0, y0, x1, y1 = OX, OY, OX + BOARD_W, OY + BOARD_H
    lines = [(x0 + r, y0, x1 - r, y0), (x1, y0 + r, x1, y1 - r), (x1 - r, y1, x0 + r, y1), (x0, y1 - r, x0, y0 + r)]
    k = r * (1.0 - math.sqrt(2.0) / 2.0)
    arcs = [
        ((x1 - r, y0), (x1 - k, y0 + k), (x1, y0 + r)),
        ((x1, y1 - r), (x1 - k, y1 - k), (x1 - r, y1)),
        ((x0 + r, y1), (x0 + k, y1 - k), (x0, y1 - r)),
        ((x0, y0 + r), (x0 + k, y0 + k), (x0 + r, y0)),
    ]
    out = [
        f'\t(gr_line (start {ax:.4f} {ay:.4f}) (end {bx:.4f} {by:.4f}) (stroke (width 0.1) (type solid)) (layer "Edge.Cuts") (uuid "{det_uuid(f"edge_l_{i}")}"))'
        for i, (ax, ay, bx, by) in enumerate(lines)
    ]
    out += [
        f'\t(gr_arc (start {sx:.4f} {sy:.4f}) (mid {mx:.4f} {my:.4f}) (end {ex:.4f} {ey:.4f}) (stroke (width 0.1) (type solid)) (layer "Edge.Cuts") (uuid "{det_uuid(f"edge_a_{i}")}"))'
        for i, ((sx, sy), (mx, my), (ex, ey)) in enumerate(arcs)
    ]
    return "\n".join(out)


def silkscreen_graphics() -> str:
    def txt(text: str, bx: float, by: float, layer: str, size: float = 0.78, thick: float = 0.14, rot: float = 0.0, just: str = "") -> str:
        j_str = f" (justify {just})" if just else ""
        return (
            f'\t(gr_text "{text}" (at {OX + bx:.3f} {OY + by:.3f} {rot}) (layer "{layer}") '
            f'(uuid "{det_uuid(f"txt:{layer}:{bx}:{by}:{text}")}")\n'
            f'\t\t(effects (font (size {size} {size}) (thickness {thick})){j_str})\n\t)'
        )

    def line(x1: float, y1: float, x2: float, y2: float, layer: str, w: float = 0.15) -> str:
        return (
            f'\t(gr_line (start {OX + x1:.3f} {OY + y1:.3f}) (end {OX + x2:.3f} {OY + y2:.3f}) '
            f'(stroke (width {w}) (type solid)) (layer "{layer}") (uuid "{det_uuid(f"ln:{layer}:{x1}:{y1}:{x2}:{y2}")}"))'
        )

    items = [
        # --- FRONT (F.SilkS): Switches, display pins, polarity, LED colors, & antenna keep-out ---
        txt("SW1", 11.37, 6.2, "F.SilkS", 0.78, 0.14),
        txt("SW2", 20.93, 6.2, "F.SilkS", 0.78, 0.14),
        txt("SW3", 30.49, 6.2, "F.SilkS", 0.78, 0.14),
        txt("SW4", 40.05, 6.2, "F.SilkS", 0.78, 0.14),
        txt("M3", 3.15, 7.2, "F.SilkS", 0.72, 0.14),
        txt("M3", 48.35, 7.2, "F.SilkS", 0.72, 0.14),
        txt("M3", 3.15, 33.1, "F.SilkS", 0.72, 0.14),
        txt("M3", 48.35, 33.1, "F.SilkS", 0.72, 0.14),

        txt("J1", 27.6, 9.35, "F.SilkS", 0.78, 0.14),
        txt("J2", 27.6, 32.2, "F.SilkS", 0.78, 0.14),
        txt("BL", 2.6, 9.3, "F.SilkS", 0.78, 0.14),
        txt("GND", 2.6, 31.3, "F.SilkS", 0.76, 0.14),
        txt("U1", 15.6, 15.0, "F.SilkS", 0.74, 0.14),
        txt("R1:5V\\nR2:3V3", 17.7, 24.4, "F.SilkS", 0.62, 0.12),

        # Explicit polarity & color labels for LED1 (Green 5V) and LED2 (Blue 3V3)
        txt("G -", 21.3, 21.2, "F.SilkS", 0.66, 0.13),
        txt("+5V", 27.6, 21.2, "F.SilkS", 0.66, 0.13),
        txt("B -", 21.3, 24.4, "F.SilkS", 0.66, 0.13),
        txt("+3V", 27.6, 24.4, "F.SilkS", 0.66, 0.13),

        txt("LCD HERE | S2 ON BACK", 16.5, 30.0, "F.SilkS", 0.74, 0.14),
        txt("WI-FI ANT\\nKEEP-OUT\\nNO COPPER", 39.0, 20.8, "F.SilkS", 0.90, 0.16),
        txt("BAR CLOCK REV 2.1 (M3)", 25.8, 36.8, "F.SilkS", 0.90, 0.16),

        # Antenna keep-out dashed/frame marker on F.SilkS & B.SilkS
        line(29.0, 10.6, 50.5, 10.6, "F.SilkS"),
        line(50.5, 10.6, 50.5, 31.2, "F.SilkS"),
        line(50.5, 31.2, 29.0, 31.2, "F.SilkS"),
        line(29.0, 31.2, 29.0, 10.6, "F.SilkS"),

        # --- BACK (B.SilkS): Foolproof horizontal S2 Mini installation + bench BOM key ---
        txt("ESP32-S2 THIS SIDE (R2.1)", 25.8, 36.2, "B.SilkS", 0.85, 0.15, just="mirror"),
        txt("<- ANT   USB-C ->", 16.5, 7.4, "B.SilkS", 0.80, 0.15, just="mirror"),
        txt("39", 27.9, 9.35, "B.SilkS", 0.80, 0.15, just="mirror"),
        txt("5V", 5.4, 9.35, "B.SilkS", 0.80, 0.15, just="mirror"),
        txt("EN", 27.9, 32.2, "B.SilkS", 0.80, 0.15, just="mirror"),
        txt("3V3", 5.2, 32.2, "B.SilkS", 0.76, 0.14, just="mirror"),
        txt("CHIPS FACE UP (OUT)", 16.5, 28.4, "B.SilkS", 0.74, 0.14, just="mirror"),
        txt("LED:[-|+] G=5V B=3V3", 16.5, 30.0, "B.SilkS", 0.66, 0.13, just="mirror"),
        txt("TH1:10k NTC->IO5 RST=IO33", 25.8, 38.2, "B.SilkS", 0.68, 0.13, just="mirror"),
        txt("ANTENNA ZONE\\n(NO COPPER)", 39.0, 20.8, "B.SilkS", 0.90, 0.16, just="mirror"),
    ]
    return "\n".join(items)


def write_pcb(pcb_path: pathlib.Path) -> tuple[list[PadInfo], int, int]:
    net_lookup: dict[tuple[str, str], str] = {}
    for net_name, plist in NETS.items():
        for p in plist:
            ref, pnum = p.split(".")
            net_lookup[(ref, pnum)] = net_name

    fp_blocks, all_pads = [], []
    for part in PARTS:
        fp_s, pads = parse_footprint_pads(part, net_lookup)
        fp_blocks.append(fp_s)
        all_pads.extend(pads)

    segments, vias = route_board(all_pads)
    net_ids = {n: i + 1 for i, n in enumerate(NETS.keys())}
    net_decls = ['\t(net 0 "")'] + [f'\t(net {nid} "{n}")' for n, nid in net_ids.items()]
    seg_lines = [
        f'\t(segment (start {OX + x1:.4f} {OY + y1:.4f}) (end {OX + x2:.4f} {OY + y2:.4f}) '
        f'(width {w:.3f}) (layer "{layer}") (net {net_ids[net]}) (uuid "{det_uuid(f"seg_{idx}")}"))'
        for idx, (x1, y1, x2, y2, layer, w, net) in enumerate(segments)
    ]
    via_lines = [
        f'\t(via (at {OX + vx:.4f} {OY + vy:.4f}) (size {VIA_DIA:.3f}) (drill {VIA_DRILL:.3f}) '
        f'(layers "F.Cu" "B.Cu") (net {net_ids[net]}) (uuid "{det_uuid(f"via_{idx}")}"))'
        for idx, (vx, vy, net) in enumerate(vias)
    ]

    # Solid B.Cu GND plane with HUGE 100% copper-free RF keep-out window (x > 26.9, y in [10.5..31.3])
    # and clean clearance around M2.5 mounting holes (keepout zones prevent GND under metal screw heads!)
    gnd_nid = net_ids["GND"]
    z_pts = [
        (0.5, 0.5), (BOARD_W - 0.5, 0.5), (BOARD_W - 0.5, 10.5),
        (26.9, 10.5), (26.9, 31.3), (BOARD_W - 0.5, 31.3),
        (BOARD_W - 0.5, BOARD_H - 0.5), (0.5, BOARD_H - 0.5),
    ]
    z_pts_str = " ".join(f"(xy {OX + px:.3f} {OY + py:.3f})" for px, py in z_pts)
    zones = [f'''\t(zone
\t\t(net {gnd_nid})
\t\t(net_name "GND")
\t\t(layer "B.Cu")
\t\t(uuid "{det_uuid('zone_B.Cu_gnd')}")
\t\t(hatch edge 0.5)
\t\t(connect_pads (clearance 0.18))
\t\t(min_thickness 0.18)
\t\t(filled_areas_thickness no)
\t\t(fill (thermal_gap 0.18) (thermal_bridge_width 0.25) (island_removal_mode 0))
\t\t(polygon (pts {z_pts_str}))
\t)''']

    # Add copper keep-out rings around all 4 M3 mounting holes so B.Cu pour never touches M3 screw heads!
    for href, hx, hy in MOUNT_HOLES:
        r_ko = 2.95
        oct_pts = " ".join(
            f"(xy {OX + hx + r_ko * math.cos(2 * math.pi * k / 12):.3f} {OY + hy + r_ko * math.sin(2 * math.pi * k / 12):.3f})"
            for k in range(12)
        )
        zones.append(f'''\t(zone
\t\t(net 0)
\t\t(net_name "")
\t\t(layers "F.Cu" "B.Cu")
\t\t(uuid "{det_uuid(f'ko_{href}')}")
\t\t(hatch edge 0.5)
\t\t(connect_pads (clearance 0))
\t\t(min_thickness 0.25)
\t\t(filled_areas_thickness no)
\t\t(keepout (tracks not_allowed) (vias not_allowed) (pads allowed) (copperpour not_allowed) (footprints allowed))
\t\t(fill (thermal_gap 0.5) (thermal_bridge_width 0.5))
\t\t(polygon (pts {oct_pts}))
\t)''')

    pcb_text = f'''(kicad_pcb
\t(version 20241229)
\t(generator "clock_rev2_0_builder")
\t(generator_version "2.0")
\t(general (thickness 1.6) (legacy_teardrops no))
\t(paper "A4")
\t(layers
\t\t(0 "F.Cu" signal) (31 "B.Cu" signal)
\t\t(32 "B.Adhes" user "B.Adhesive") (33 "F.Adhes" user "F.Adhesive")
\t\t(34 "B.Paste" user) (35 "F.Paste" user)
\t\t(36 "B.SilkS" user "B.Silkscreen") (37 "F.SilkS" user "F.Silkscreen")
\t\t(38 "B.Mask" user) (39 "F.Mask" user)
\t\t(40 "Dwgs.User" user "User.Drawings") (41 "Cmts.User" user "User.Comments")
\t\t(42 "Eco1.User" user "User.Eco1") (43 "Eco2.User" user "User.Eco2")
\t\t(44 "Edge.Cuts" user) (45 "Margin" user)
\t\t(46 "B.CrtYd" user "B.Courtyard") (47 "F.CrtYd" user "F.Courtyard")
\t\t(48 "B.Fab" user) (49 "F.Fab" user)
\t)
\t(setup
\t\t(stackup
\t\t\t(layer "F.SilkS" (type "Top Silk Screen")) (layer "F.Paste" (type "Top Solder Paste"))
\t\t\t(layer "F.Mask" (type "Top Solder Mask") (color "Purple") (thickness 0.01))
\t\t\t(layer "F.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "dielectric 1" (type "core") (thickness 1.51) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))
\t\t\t(layer "B.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "B.Mask" (type "Bottom Solder Mask") (color "Purple") (thickness 0.01))
\t\t\t(layer "B.Paste" (type "Bottom Solder Paste")) (layer "B.SilkS" (type "Bottom Silk Screen"))
\t\t\t(copper_finish "ENIG") (dielectric_constraints no)
\t\t)
\t\t(pad_to_mask_clearance 0.05)
\t\t(allow_soldermask_bridges_in_footprints no)
\t)
{chr(10).join(net_decls)}
{chr(10).join(fp_blocks)}
{board_outline_sexpr()}
{silkscreen_graphics()}
{chr(10).join(seg_lines)}
{chr(10).join(via_lines)}
{chr(10).join(zones)}
)
'''
    pcb_path.write_text(pcb_text, encoding="utf-8")
    return all_pads, len(segments), len(vias)


def write_bom_and_cpl() -> None:
    grouped: dict[tuple[str, str, str, str], list[Part]] = {}
    for p in PARTS:
        if not p.in_bom:
            continue
        grouped.setdefault((p.mpn, p.digikey, p.value, p.package), []).append(p)

    with (OUT_DIR / "bom.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Designators", "Value", "Package", "MPN", "DigiKey_PN", "Quantity", "Description"])
        for (mpn, dk, val, pkg), plist in sorted(grouped.items(), key=lambda x: x[1][0].ref):
            w.writerow([",".join(p.ref for p in plist), val, pkg, mpn, dk, len(plist), plist[0].desc])

    with (OUT_DIR / "cpl.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Value", "Package", "Mid_X_mm", "Mid_Y_mm", "Rotation_deg", "Layer"])
        for p in PARTS:
            if not p.in_bom:
                continue
            w.writerow([p.ref, p.value, p.package, f"{p.x:.2f}", f"{p.y:.2f}", f"{p.rot:.1f}", "top" if p.side == "top" else "bottom"])


def run_cli(args: list[str], allow_rc: set[int] | None = None) -> subprocess.CompletedProcess:
    res = subprocess.run([KICAD_CLI, *args], capture_output=True, text=True)
    if res.returncode not in (allow_rc or {0}):
        raise RuntimeError(f"Command failed ({res.returncode}): {args}\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}")
    return res


def export_all() -> None:
    sch_path = OUT_DIR / f"{BOARD_NAME}.kicad_sch"
    pcb_path = OUT_DIR / f"{BOARD_NAME}.kicad_pcb"

    print("1. Writing Clock Rev 2.0 schematic...")
    write_schematic(sch_path)
    print("2. Placing & routing 2-layer PCB (4x THT PTS645 + 4x M2.5 mounts + 3W SPI + RF keep-out)...")
    pads, n_seg, n_via = write_pcb(pcb_path)
    print(f"   Routed {len(NETS)} nets -> {n_seg} track segments, {n_via} vias ({len(pads)} total pads)")
    print("3. Writing BOM & CPL...")
    write_bom_and_cpl()

    stage = pathlib.Path.home() / "snap" / "kicad" / "common" / "clock_rev2_0_staging"
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)
    for ext in (".kicad_sch", ".kicad_pcb", ".kicad_pro", ".kicad_dru"):
        src = OUT_DIR / f"{BOARD_NAME}{ext}"
        if src.exists():
            shutil.copy2(src, stage / src.name)

    st_sch, st_pcb = stage / f"{BOARD_NAME}.kicad_sch", stage / f"{BOARD_NAME}.kicad_pcb"

    print("3b. Filling B.Cu GND copper pour via KiCad 9 pcbnew (ISLAND_REMOVAL_MODE_ALWAYS)...")
    fill_cmd = (
        f"python3 -c \"import pcbnew; b = pcbnew.LoadBoard('{st_pcb}'); "
        f"b.Zones()[0].SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS); "
        f"pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard('{st_pcb}', b)\""
    )
    subprocess.run(["snap", "run", "--shell", "kicad", "-c", fill_cmd], check=True)
    shutil.copy2(st_pcb, pcb_path)

    print("4. Running KiCad 9 ERC & schematic PDF export...")
    run_cli(["sch", "erc", "--format", "json", "--severity-all", "-o", str(stage / "erc_report.json"), str(st_sch)], allow_rc={0, 5})
    run_cli(["sch", "export", "ps", "-o", str(stage / "sch_ps"), str(st_sch)])
    ps_file = next((stage / "sch_ps").glob("*.ps"))
    subprocess.run(
        ["gs", "-q", "-dNOPAUSE", "-dBATCH", "-sDEVICE=pdfwrite", f"-sOutputFile={stage / f'{BOARD_NAME}_schematic.pdf'}", str(ps_file)],
        check=True,
        env={"PATH": "/usr/bin:/bin", "TMPDIR": "/var/tmp"},
    )

    print("5. Running KiCad 9 DRC (OSH Park 2-layer rules)...")
    run_cli(["pcb", "drc", "--format", "json", "--all-track-errors", "--severity-all", "-o", str(stage / "drc_report.json"), str(st_pcb)], allow_rc={0, 5})

    print("6. Exporting Excellon drills & 3D top/bottom previews...")
    (stage / "drill").mkdir()
    (stage / "renders").mkdir()
    run_cli([
        "pcb", "export", "drill", "--format", "excellon", "--drill-origin", "absolute",
        "--excellon-units", "mm", "--generate-map", "--map-format", "pdf",
        "-o", str(stage / "drill") + "/", str(st_pcb),
    ])
    run_cli(["pcb", "render", "--side", "top", "--quality", "high", "--width", "1600", "--height", "1200", "--zoom", "0.90", "-o", str(stage / "renders/top.png"), str(st_pcb)])
    run_cli(["pcb", "render", "--side", "bottom", "--quality", "high", "--width", "1600", "--height", "1200", "--zoom", "0.90", "-o", str(stage / "renders/bottom.png"), str(st_pcb)])

    for fn in ("erc_report.json", "drc_report.json", f"{BOARD_NAME}_schematic.pdf"):
        shutil.copy2(stage / fn, OUT_DIR / fn)
    for sub in ("drill", "renders"):
        dst = OUT_DIR / sub
        dst.mkdir(exist_ok=True)
        for f in (stage / sub).iterdir():
            if f.is_file():
                shutil.copy2(f, dst / f.name)

    gz = OUT_DIR / "gerbers.zip"
    if gz.exists():
        gz.unlink()
    gd = OUT_DIR / "gerbers"
    if gd.exists():
        shutil.rmtree(gd, ignore_errors=True)

    shutil.rmtree(stage)
    print("DONE!")


if __name__ == "__main__":
    export_all()
