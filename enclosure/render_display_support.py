#!/usr/bin/env python3
"""
Generate exact 6-axis Display Support Verification engineering illustration
(Front Cradle View + Horizontal X-Z Cutaway + 3D Interior View) for Bar Clock Rev 2.1.
"""

from __future__ import annotations

import math
import shutil
import sys
from pathlib import Path
import cairo

ENC_DIR = Path(__file__).resolve().parent
RENDERS_DIR = ENC_DIR / "renders"
ARTIFACT_DIR = None

sys.path.insert(0, str(ENC_DIR))
import generate_enclosure as ge
import render_button_assembly as rba


def render_display_support(out_path: Path) -> None:
    W, H = 1920, 1140
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_source_rgb(0.985, 0.988, 0.994)
    ctx.paint()

    # Title Banner
    rba.draw_box(ctx, 0, 0, W, 78, fill=(0.11, 0.14, 0.21), stroke=None)
    rba.draw_text(ctx, 36, 33, "ESP32-S2 Mini Bar Clock (Rev 2.1) — 6-Axis Display Support Verification",
                  size=24, bold=True, color=(1, 1, 1))
    rba.draw_text(ctx, 36, 61, "Full 4-sided perimeter cradle in front_bezel.stl + J3/PCB left clamp + Spine-braced arched right clamp in rear_cover.stl (0° overhang, 0 supports)",
                  size=13.5, color=(0.76, 0.82, 0.92))

    C_FRONT = (0.28, 0.45, 0.68)
    C_RAIL  = (0.18, 0.34, 0.56)
    C_REAR  = (0.48, 0.54, 0.62)
    C_PCB   = (0.37, 0.18, 0.52)
    C_LCD   = (0.13, 0.62, 0.55)
    C_WIN   = (0.06, 0.12, 0.16)
    C_GOLD  = (0.85, 0.68, 0.20)
    C_S2    = (0.22, 0.52, 0.34)
    C_FOAM  = (0.94, 0.62, 0.16)

    # Panel frames
    rba.draw_box(ctx, 28, 98, 932, 560, fill=(1, 1, 1), stroke=(0.82, 0.85, 0.90), lw=1.5)
    rba.draw_box(ctx, 984, 98, 908, 560, fill=(1, 1, 1), stroke=(0.82, 0.85, 0.90), lw=1.5)
    rba.draw_box(ctx, 28, 678, 1864, 434, fill=(1, 1, 1), stroke=(0.82, 0.85, 0.90), lw=1.5)

    rba.draw_text(ctx, 48, 128, "A. Rear-Looking Interior Plan View — Complete 4-Sided Display Pocket (X-Y Plane)", size=16.5, bold=True, color=(0.12, 0.16, 0.24))
    rba.draw_text(ctx, 1004, 128, "B. 3D Interior View — Full Perimeter Cradle & Arched Rear Clamp", size=16.5, bold=True, color=(0.12, 0.16, 0.24))
    rba.draw_text(ctx, 48, 708, "C. Horizontal Cross-Section Through Display Center (Y = -1.7 mm, X-Z Plane) — Front-to-Back Clamping Stack", size=16.5, bold=True, color=(0.12, 0.16, 0.24))

    # ------------------------------------------------------------------
    # PANEL A: Plan View (X in [-48..+48], Y in [-26..+26])
    # ------------------------------------------------------------------
    scA = 8.1
    cxA, cyA = 494.0, 392.0

    def mA(x: float, y: float) -> tuple[float, float]:
        return cxA + x * scA, cyA - y * scA

    def boxA(x0, x1, y0, y1, **kw):
        px0, py0 = mA(x0, y1)
        px1, py1 = mA(x1, y0)
        rba.draw_box(ctx, px0, py0, px1 - px0, py1 - py0, **kw)

    hw, hh, W_ = ge.CASE_W / 2.0, ge.CASE_H / 2.0, ge.WALL
    # Outer shell perimeter
    boxA(-hw, hw, -hh, hh, fill=(0.90, 0.93, 0.97), stroke=C_FRONT, lw=2.2)
    boxA(-hw + W_, hw - W_, -hh + W_, hh - W_, fill=(0.98, 0.99, 1.0), stroke=C_FRONT, lw=1.4)

    # Outer 4 M3 corner bosses
    hb = ge.BOSS_OUTER / 2.0
    for sx in (-1, 1):
        for sy in (-1, 1):
            bx, by = sx * ge.BOSS_X, sy * ge.BOSS_Y
            boxA(bx - hb, bx + hb, by - hb, by + hb, fill=C_FRONT, lw=1.2)
            boxA(bx - 1.3, bx + 1.3, by - 1.3, by + 1.3, fill=(1, 1, 1), lw=0.9)

    # 4 Wall-gusseted internal M3 standoffs
    hs = ge.PCB_STANDOFF_OUTER / 2.0
    hg = ge.PCB_GUSSET_THICK / 2.0
    for sx, sy in ge.PCB_STANDOFFS:
        if sy > 0:
            boxA(sx - hg, sx + hg, sy, hh - W_, fill=C_FRONT, lw=1.0)
        else:
            boxA(sx - hg, sx + hg, -hh + W_, sy, fill=C_FRONT, lw=1.0)
        if sx < 0:
            boxA(-hw + W_, sx, sy - hg, sy + hg, fill=C_FRONT, lw=1.0)
        boxA(sx - hs, sx + hs, sy - hs, sy + hs, fill=C_FRONT, lw=1.4)
        boxA(sx - 1.3, sx + 1.3, sy - 1.3, sy + 1.3, fill=(1, 1, 1), lw=0.9)

    # 4-sided Display Cradle Rails (highlighted in dark navy!)
    disp_top = ge.DISP_CENTER_Y + ge.DISP_PCB_H / 2.0   # +11.45
    disp_bot = ge.DISP_CENTER_Y - ge.DISP_PCB_H / 2.0   # -14.85
    rh = 1.6
    boxA(-41.0, -39.2, disp_bot, disp_top, fill=C_RAIL, lw=1.5)                # Left stop!
    boxA(-32.2, 5.8, disp_top, disp_top + rh, fill=C_RAIL, lw=1.5)             # Upper-left!
    boxA(13.0, 39.2, disp_top, disp_top + rh, fill=C_RAIL, lw=1.5)             # Upper-right!
    boxA(-32.2, 5.8, disp_bot - rh, disp_bot, fill=C_RAIL, lw=1.5)             # Lower-left!
    boxA(12.8, 39.2, disp_bot - rh, disp_bot, fill=C_RAIL, lw=1.5)             # Lower-right!
    boxA(39.2, 40.4, disp_bot - rh, disp_top + rh, fill=C_RAIL, lw=1.5)        # Right stop!

    # 2.79" NV3007 Display PCB (78.0 x 25.9 mm) + Active Window (dashed)
    boxA(-39.0, 39.0, ge.DISP_CENTER_Y - 12.95, ge.DISP_CENTER_Y + 12.95,
         fill=(0.13, 0.62, 0.55, 0.35), stroke=(0.06, 0.44, 0.38), lw=2.0)
    boxA(ge.WIN_CENTER_X - ge.WIN_W / 2, ge.WIN_CENTER_X + ge.WIN_W / 2,
         ge.WIN_CENTER_Y - ge.WIN_H / 2, ge.WIN_CENTER_Y + ge.WIN_H / 2,
         fill=(0.06, 0.14, 0.20, 0.14), stroke=(0.06, 0.35, 0.32), lw=1.5, dash=[6, 4])

    # J3 1x8 socket footprint on left + Rear Clamp Pads on right
    boxA(-36.4 - 1.3, -36.4 + 1.3, ge.DISP_CENTER_Y - 10.2, ge.DISP_CENTER_Y + 10.2,
         fill=(0.37, 0.18, 0.52, 0.55), stroke=C_PCB, lw=1.6)
    for py in (-11.5, 8.0):
        boxA(34.0, 38.6, py - 2.3, py + 2.3, fill=(0.94, 0.62, 0.16, 0.72), stroke=(0.68, 0.38, 0.04), lw=1.6)
    # Dashed rear spine connecting the 2 right pads (recessed 4.3mm over FPC!)
    boxA(34.5, 38.1, -9.2, 5.7, fill=(0.48, 0.54, 0.62, 0.22), stroke=C_REAR, lw=1.3, dash=[4, 3])

    # Clean annotations inside Panel A
    rba.draw_text(ctx, *mA(1.8, -1.7), "2.79\" NV3007 Display (78.0 × 25.9 mm)\nActive Viewing Window: 64.6 × 21.8 mm\nFront Bezel Lip: 8.5L / 4.9R / 2.05T / 2.05B mm",
                  size=12.5, bold=True, color=(0.05, 0.28, 0.24), align="center", valign="middle")
    rba.draw_text(ctx, *mA(-36.4, -1.7), "J3\n(1×8)", size=11, bold=True, color=(1, 1, 1), align="center", valign="middle")
    rba.draw_text(ctx, *mA(36.3, 8.0), "PAD", size=9.5, bold=True, color=(0.25, 0.12, 0.02), align="center", valign="middle")
    rba.draw_text(ctx, *mA(36.3, -11.5), "PAD", size=9.5, bold=True, color=(0.25, 0.12, 0.02), align="center", valign="middle")
    rba.draw_text(ctx, *mA(36.3, -1.7), "4.3mm\nFPC\nArch", size=9.5, bold=True, color=(0.30, 0.34, 0.40), align="center", valign="middle")

    # Perimeter rail callout labels around Panel A
    rba.draw_text(ctx, 494, 636, "Navy = 4-sided cradle (0.2mm/side fit)  |  Purple = J3 left clamp  |  Amber = Arched right pads (+0.3mm foam)",
                  size=11.8, bold=True, color=(0.24, 0.28, 0.35), align="center")
    rba.draw_text(ctx, *mA(-13.2, 14.3), "Upper-Left Rail", size=11.5, bold=True, color=C_RAIL, align="center")
    rba.draw_text(ctx, *mA(26.1, 14.3), "Upper-Right Rail", size=11.5, bold=True, color=C_RAIL, align="center")
    rba.draw_text(ctx, *mA(-13.2, -18.2), "Lower-Left Rail", size=11.5, bold=True, color=C_RAIL, align="center")
    rba.draw_text(ctx, *mA(26.1, -18.2), "Lower-Right Rail", size=11.5, bold=True, color=C_RAIL, align="center")
    rba.draw_text(ctx, *mA(-43.4, -1.7), "Left\nStop", size=11, bold=True, color=C_RAIL, align="center", valign="middle")
    rba.draw_text(ctx, *mA(43.2, -1.7), "Right\nStop", size=11, bold=True, color=C_RAIL, align="center", valign="middle")

    # ------------------------------------------------------------------
    # PANEL B: Real 3D STL View showing front_bezel 4-sided cradle + rear_cover arched clamp!
    # ------------------------------------------------------------------
    t_front = rba.load_binary_stl(ENC_DIR / "front_bezel.stl")
    t_rear  = rba.load_binary_stl(ENC_DIR / "rear_cover.stl")
    # Render front_bezel (left half of Panel B) and rear_cover (right half of Panel B)
    rba.render_3d_scene(
        ctx, [(t_front, (0.34, 0.55, 0.80), 0.2)],
        vp=(998, 142, 435, 456), yaw_deg=18, pitch_deg=-22, zoom_margin=0.90,
    )
    rba.render_3d_scene(
        ctx, [(t_rear, (0.56, 0.62, 0.70), 0.2)],
        vp=(1445, 142, 435, 456), yaw_deg=-22, pitch_deg=-20, zoom_margin=0.90,
    )
    rba.draw_text(ctx, 1215, 616, "front_bezel.stl: 4-Sided Display Pocket", size=13, bold=True, color=(0.18, 0.32, 0.52), align="center")
    rba.draw_text(ctx, 1662, 616, "rear_cover.stl: Arched Corner Clamp (FPC Clear)", size=13, bold=True, color=(0.28, 0.34, 0.42), align="center")
    rba.draw_text(ctx, 1438, 642, "Both print completely flat on build plate (0° overhang, zero supports).", size=12.5, color=(0.35, 0.40, 0.48), align="center")

    # ------------------------------------------------------------------
    # PANEL C: Horizontal X-Z Cutaway at Y = -1.7 mm (Full 96 mm width, 28.5 mm depth!)
    # ------------------------------------------------------------------
    scX = 16.5
    scZ = 9.8
    oxC = 960.0    # X = 0 maps here
    oyC = 755.0    # Z = 0 (front outer face) maps here, +Z goes DOWN (+y screen)

    def mC(x: float, z: float) -> tuple[float, float]:
        return oxC + x * scX, oyC + z * scZ

    def boxC(x0, x1, z0, z1, **kw):
        px0, py0 = mC(x0, z0)
        px1, py1 = mC(x1, z1)
        rba.draw_box(ctx, px0, py0, px1 - px0, py1 - py0, **kw)

    TD, FD = ge.TOTAL_DEPTH, ge.FRONT_DEPTH
    # Front bezel shell in X-Z (window open X in [-30.5..+34.1])
    boxC(-hw, ge.WIN_CENTER_X - ge.WIN_W / 2, 0, W_, fill=C_FRONT)
    boxC(ge.WIN_CENTER_X + ge.WIN_W / 2, hw, 0, W_, fill=C_FRONT)
    boxC(-hw, -hw + W_, W_, FD, fill=C_FRONT)
    boxC(hw - W_, hw, W_, FD, fill=C_FRONT)
    # Left & Right Display Stop Walls!
    boxC(-41.0, -39.2, W_, ge.Z_DISP_BACK + 0.8, fill=C_RAIL, lw=1.6)
    boxC(39.2, 40.4, W_, ge.Z_DISP_BACK + 0.8, fill=C_RAIL, lw=1.6)

    # Rear cover shell in X-Z (left USB-C cutout is open at Y=-1.7!)
    boxC(-hw, hw, TD - W_, TD, fill=C_REAR)
    boxC(hw - W_, hw, FD, TD - W_, fill=C_REAR)
    boxC(hw - W_ - 1.7, hw - W_ - 0.3, FD - ge.LIP_HEIGHT, FD, fill=C_REAR)  # right lip
    # Arched Rear Display Clamp (spine to Z=10.0, corner pads projected dashed to Z=5.70 + 0.3mm foam!)
    boxC(34.5, 38.1, 10.0, TD - W_, fill=C_REAR, lw=1.6)
    boxC(34.0, 38.6, 5.70, 10.0, fill=(0.48, 0.54, 0.62, 0.32), stroke=C_REAR, lw=1.5, dash=[5, 3])
    boxC(34.2, 38.4, ge.Z_DISP_BACK, 5.70, fill=C_FOAM, stroke=(0.68, 0.38, 0.04), lw=1.0)

    # 2.79" NV3007 Display (X=-39..+39, Z=2.2..5.4)
    boxC(-39.0, 39.0, W_, ge.Z_DISP_BACK, fill=C_LCD, lw=1.8)
    # Active IPS glass highlight on front of display
    boxC(ge.WIN_CENTER_X - ge.WIN_W / 2, ge.WIN_CENTER_X + ge.WIN_W / 2, W_, W_ + 1.2, fill=(0.06, 0.16, 0.22), lw=1.0)

    # J3 8.5mm socket (X=-37.7..-35.1, Z=5.4..13.9) + gold pins
    boxC(-36.4 - 1.3, -36.4 + 1.3, ge.Z_DISP_BACK, ge.Z_PCB_FRONT, fill=(0.22, 0.24, 0.28), lw=1.4)
    boxC(-36.4 - 0.35, -36.4 + 0.35, ge.Z_DISP_BACK - 0.8, ge.Z_PCB_BACK + 0.8, fill=C_GOLD, lw=0.8)

    # Clock Rev 2.1 PCB (X=-39..+12.5, Z=13.9..15.5) + projected M3 standoffs at H1/H2!
    boxC(ge.PCB_LEFT_X, ge.PCB_LEFT_X + ge.PCB_W, ge.Z_PCB_FRONT, ge.Z_PCB_BACK, fill=C_PCB, lw=1.8)
    for sx in (ge.PCB_LEFT_X + 3.15, ge.PCB_LEFT_X + 48.35):
        boxC(sx - 2.9, sx + 2.9, W_, ge.Z_PCB_FRONT, fill=(0.28, 0.45, 0.68, 0.20), stroke=C_FRONT, lw=1.2, dash=[4, 3])

    # LOLIN S2 Mini + USB-C exiting left wall!
    boxC(ge.PCB_LEFT_X + 4.0, ge.PCB_LEFT_X + 34.5, ge.Z_PCB_BACK + 2.54, ge.Z_PCB_BACK + 4.14, fill=C_S2, lw=1.5)
    boxC(ge.PCB_LEFT_X + 2.8, ge.PCB_LEFT_X + 10.5, ge.Z_PCB_BACK + 4.14, ge.Z_USBC_CENTER + 1.6, fill=(0.76, 0.80, 0.84), lw=1.2)

    # Labels in Panel C
    rba.draw_text(ctx, *mC(1.8, 1.0), "← FRONT VIEWING WINDOW (64.6 mm) →", size=12.5, bold=True, color=(0.06, 0.25, 0.22), align="center", valign="middle")
    rba.draw_text(ctx, *mC(0.0, 3.9), "2.79\" NV3007 Display Module (78.0 × 3.2 mm) — Flat Against Front Bezel Face Z = 2.20 mm",
                  size=12, bold=True, color=(1, 1, 1), align="center", valign="middle")
    rba.draw_text(ctx, *mC(-13.0, 14.7), "Rev 2.1 PCB (Bolted to 4× M3 Standoffs)", size=11.5, bold=True, color=(1, 1, 1), align="center", valign="middle")
    rba.draw_text(ctx, *mC(-16.0, 21.8), "LOLIN S2 Mini", size=11.5, bold=True, color=(0.12, 0.38, 0.22), align="center", valign="middle")
    rba.draw_text(ctx, *mC(-43.0, 21.8), "USB-C\nTunnel", size=11.5, bold=True, color=(0.18, 0.22, 0.28), align="center", valign="middle")
    rba.draw_text(ctx, *mC(-32.0, 9.6), "J3 (8.5mm)\nLeft Z-Clamp", size=11.5, bold=True, color=(0.20, 0.22, 0.28), align="left", valign="middle")
    rba.draw_text(ctx, *mC(26.5, 13.0), "Arched Right Clamp\n(4.3mm FPC tunnel +\n0.3mm foam pad gap)", size=11.5, bold=True, color=(0.28, 0.32, 0.40), align="right", valign="middle")
    rba.draw_text(ctx, *mC(-41.5, 8.8), "Left\nStop", size=11, bold=True, color=C_RAIL, align="right", valign="middle")
    rba.draw_text(ctx, *mC(41.8, 8.8), "Right\nStop", size=11, bold=True, color=C_RAIL, align="left", valign="middle")

    # Clamping force arrows showing Z-capture on BOTH ends of display!
    rba.draw_arrow(ctx, *mC(-36.4, 13.4), *mC(-36.4, 5.8), color=(0.10, 0.56, 0.28), lw=2.4, head=8)
    rba.draw_arrow(ctx, *mC(36.3, 13.4), *mC(36.3, 5.9), color=(0.10, 0.56, 0.28), lw=2.4, head=8)

    # Bottom summary bar
    rba.draw_text(ctx, 960, 1084, "6-Axis Display Constraint Verified:   -Z Front Bezel Lip (4 edges)   |   +Z Left J3/M3-PCB + Right Arched Foam Clamp   |   ±X Left & Right Stop Walls   |   ±Y 4 Upper/Lower Cradle Rails",
                  size=13.5, bold=True, color=(0.12, 0.20, 0.36), align="center")

    surf.write_to_png(str(out_path))
    print(f"Saved display support verification: {out_path} ({W}x{H})")


def main() -> None:
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)
    out = RENDERS_DIR / "display_support_rev2.png"
    render_display_support(out)
    if ARTIFACT_DIR:
        shutil.copy2(out, ARTIFACT_DIR / out.name)


if __name__ == "__main__":
    main()
