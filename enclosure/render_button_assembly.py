#!/usr/bin/env python3
"""
Generate exact, publication-grade 2D cross-section & 3D shaded CAD illustrations
of the Bar Clock Rev 2.0 button, hard-stop, and M2.5 standoff assembly directly
from the real Rev 2.0 STL meshes and parametric dimensions.
"""

from __future__ import annotations

import math
import shutil
import struct
from pathlib import Path
import cairo

ENC_DIR = Path(__file__).resolve().parent
RENDERS_DIR = ENC_DIR / "renders"
ARTIFACT_DIR = None

# Import exact verified constants directly from generate_enclosure.py
import sys
sys.path.insert(0, str(ENC_DIR))
import generate_enclosure as ge


# ---------------------------------------------------------------------------
# Cairo Drawing Helpers
# ---------------------------------------------------------------------------

def set_font(ctx: cairo.Context, size: float, bold: bool = False) -> None:
    weight = cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL
    ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, weight)
    ctx.set_font_size(size)


def draw_text(
    ctx: cairo.Context, x: float, y: float, text: str,
    size: float = 14, bold: bool = False, color=(0.12, 0.14, 0.18),
    align: str = "left", valign: str = "baseline", line_spacing: float = 1.25,
) -> None:
    set_font(ctx, size, bold)
    lines = text.split("\n")
    lh = size * line_spacing
    total_h = lh * (len(lines) - 1)
    y_start = y - total_h / 2.0 if valign == "middle" else y
    ctx.set_source_rgb(*color)
    for idx, line in enumerate(lines):
        ext = ctx.text_extents(line)
        dx = 0.0 if align == "left" else (-ext.width / 2.0 - ext.x_bearing if align == "center" else -ext.width - ext.x_bearing)
        dy = 0.0 if valign == "baseline" else (-ext.y_bearing / 2.0 if valign == "middle" else -ext.y_bearing)
        ctx.move_to(x + dx, y_start + idx * lh + dy)
        ctx.show_text(line)


def draw_box(
    ctx: cairo.Context, x: float, y: float, w: float, h: float,
    fill=None, stroke=(0.15, 0.18, 0.22), lw: float = 1.6, dash=None, alpha: float = 1.0,
) -> None:
    ctx.save()
    ctx.rectangle(x, y, w, h)
    if fill is not None:
        if len(fill) == 4:
            ctx.set_source_rgba(*fill)
        else:
            ctx.set_source_rgba(*fill, alpha)
        ctx.fill_preserve()
    if stroke is not None:
        if dash:
            ctx.set_dash(dash)
        if len(stroke) == 4:
            ctx.set_source_rgba(*stroke)
        else:
            ctx.set_source_rgba(*stroke, alpha)
        ctx.set_line_width(lw)
        ctx.stroke()
    else:
        ctx.new_path()
    ctx.restore()


def draw_arrow(
    ctx: cairo.Context, x1: float, y1: float, x2: float, y2: float,
    color=(0.1, 0.1, 0.1), lw: float = 2.0, head: float = 9.0, both: bool = False,
) -> None:
    ctx.save()
    ctx.set_source_rgb(*color)
    ctx.set_line_width(lw)
    ctx.move_to(x1, y1)
    ctx.line_to(x2, y2)
    ctx.stroke()

    def tip(ax, ay, bx, by):
        ang = math.atan2(by - ay, bx - ax)
        ctx.move_to(bx, by)
        ctx.line_to(bx - head * math.cos(ang - 0.42), by - head * math.sin(ang - 0.42))
        ctx.line_to(bx - head * math.cos(ang + 0.42), by - head * math.sin(ang + 0.42))
        ctx.close_path()
        ctx.fill()

    tip(x1, y1, x2, y2)
    if both:
        tip(x2, y2, x1, y1)
    ctx.restore()


def draw_dim_v(
    ctx: cairo.Context, x: float, y1: float, y2: float, label: str,
    side: str = "right", color=(0.15, 0.25, 0.45), ext_x: float | None = None,
) -> None:
    ctx.save()
    ctx.set_source_rgb(*color)
    ctx.set_line_width(1.3)
    if ext_x is not None:
        ctx.set_dash([3, 3])
        ctx.move_to(ext_x, y1); ctx.line_to(x + (6 if side == "right" else -6), y1)
        ctx.move_to(ext_x, y2); ctx.line_to(x + (6 if side == "right" else -6), y2)
        ctx.stroke()
        ctx.set_dash([])
    draw_arrow(ctx, x, y1, x, y2, color=color, lw=1.4, head=6.5, both=True)
    tx = x + 9 if side == "right" else x - 9
    draw_text(ctx, tx, 0.5 * (y1 + y2), label, size=13, bold=True, color=color,
              align=("left" if side == "right" else "right"), valign="middle")
    ctx.restore()


def draw_dim_h(
    ctx: cairo.Context, y: float, x1: float, x2: float, label: str,
    above: bool = True, color=(0.15, 0.25, 0.45), ext_y: float | None = None,
) -> None:
    ctx.save()
    ctx.set_source_rgb(*color)
    ctx.set_line_width(1.3)
    if ext_y is not None:
        ctx.set_dash([3, 3])
        ctx.move_to(x1, ext_y); ctx.line_to(x1, y + (-6 if above else 6))
        ctx.move_to(x2, ext_y); ctx.line_to(x2, y + (-6 if above else 6))
        ctx.stroke()
        ctx.set_dash([])
    draw_arrow(ctx, x1, y, x2, y, color=color, lw=1.4, head=6.5, both=True)
    ty = y - 10 if above else y + 18
    draw_text(ctx, 0.5 * (x1 + x2), ty, label, size=13, bold=True, color=color, align="center")
    ctx.restore()


# ---------------------------------------------------------------------------
# IMAGE 1: Exact 2D Side Cross-Section + 4x Zoomed Button & Hard-Stop Detail
# ---------------------------------------------------------------------------

def render_cross_section(out_path: Path) -> None:
    W, H = 1920, 1120
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_source_rgb(0.985, 0.988, 0.994)
    ctx.paint()

    # Title Banner
    draw_box(ctx, 0, 0, W, 78, fill=(0.11, 0.14, 0.21), stroke=None)
    draw_text(ctx, 36, 33, "ESP32-S2 Mini Bar Clock (Rev 2.1) — Exact Button, Hard-Stop & Wall-Gusseted M3 Cutaway",
              size=24, bold=True, color=(1, 1, 1))
    draw_text(ctx, 36, 61, "True-to-scale cross-section (96×52×28.5 mm — ZERO size increase!)  |  C&K PTS645VM58-2 LFS (4-leg THT) + 4× Wall-Gusseted M3 Standoffs + Dual Hard-Stop Ledges",
              size=13.5, color=(0.76, 0.82, 0.92))

    # Color Palette
    C_FRONT = (0.28, 0.45, 0.68)      # Front bezel PLA (slate blue)
    C_REAR  = (0.48, 0.54, 0.62)      # Rear cover PLA (steel gray)
    C_CAP   = (0.93, 0.56, 0.14)      # Keycap PLA (amber)
    C_PCB   = (0.37, 0.18, 0.52)      # OSH Park purple FR4
    C_SW    = (0.20, 0.22, 0.26)      # Switch body (charcoal)
    C_STEM  = (0.12, 0.14, 0.17)      # Switch actuator stem
    C_GOLD  = (0.85, 0.68, 0.20)      # ENIG / THT legs / pins
    C_LCD   = (0.13, 0.62, 0.55)      # NV3007 display
    C_S2    = (0.22, 0.52, 0.34)      # LOLIN S2 Mini
    C_SCREW = (0.68, 0.72, 0.76)      # M2.5 steel screw

    # Panel frames
    draw_box(ctx, 28, 98, 910, 994, fill=(1, 1, 1), stroke=(0.82, 0.85, 0.90), lw=1.5)
    draw_box(ctx, 962, 98, 930, 994, fill=(1, 1, 1), stroke=(0.82, 0.85, 0.90), lw=1.5)

    draw_text(ctx, 50, 130, "A. Full Side Cross-Section (Cut Through SW1 Center, X = -27.75 mm)", size=17, bold=True, color=(0.12, 0.16, 0.24))
    draw_text(ctx, 984, 130, "B. 4.2× Zoomed Detail — Button Action, Preload & Symmetric Hard Stops", size=17, bold=True, color=(0.12, 0.16, 0.24))

    # ------------------------------------------------------------------
    # PANEL A: Full Side Cross-Section (Z horizontal 0..28.5, Y vertical -26..+28.2)
    # ------------------------------------------------------------------
    scA = 14.5
    oxA = 205.0
    oyA = 620.0  # Y_case = 0 maps here; +Y_case goes UP (-y screen)

    def mA(z: float, y: float) -> tuple[float, float]:
        return oxA + z * scA, oyA - y * scA

    def boxA(z0, z1, y0, y1, **kw):
        x0, py0 = mA(z0, y1)
        x1, py1 = mA(z1, y0)
        draw_box(ctx, x0, py0, x1 - x0, py1 - py0, **kw)

    # Light grid background in Panel A
    ctx.save()
    ctx.set_source_rgba(0.92, 0.94, 0.97, 0.7)
    ctx.set_line_width(0.8)
    for zv in range(0, 30, 5):
        px, _ = mA(zv, 0)
        ctx.move_to(px, oyA - 30 * scA); ctx.line_to(px, oyA + 28 * scA)
    for yv in range(-25, 30, 5):
        _, py = mA(0, yv)
        ctx.move_to(oxA - 15, py); ctx.line_to(oxA + 30 * scA, py)
    ctx.stroke()
    ctx.restore()

    hh = ge.CASE_H / 2.0          # 26.0
    W_ = ge.WALL                  # 2.2
    FD = ge.FRONT_DEPTH           # 17.2
    TD = ge.TOTAL_DEPTH           # 28.5
    slot_z0 = ge.SW_CENTER_Z - ge.BTN_SLOT_Z / 2.0  # 7.90
    slot_z1 = ge.SW_CENTER_Z + ge.BTN_SLOT_Z / 2.0  # 12.90

    # Front bezel shell (cut at X=SW1, so top wall has slot at Z=7.90..12.90, front face has viewing window)
    win_y0 = ge.WIN_CENTER_Y - ge.WIN_H / 2.0
    win_y1 = ge.WIN_CENTER_Y + ge.WIN_H / 2.0
    boxA(0, W_, win_y1, hh, fill=C_FRONT)                          # Front face upper
    boxA(0, W_, -hh, win_y0, fill=C_FRONT)                         # Front face lower
    boxA(W_, slot_z0, hh - W_, hh, fill=C_FRONT)                   # Top wall front of slot
    boxA(slot_z1, FD, hh - W_, hh, fill=C_FRONT)                   # Top wall behind slot
    boxA(W_, FD, -hh, -hh + W_, fill=C_FRONT)                      # Bottom wall front half
    # Front hard-stop ledge!
    boxA(W_, ge.HARD_STOP_FRONT_Z1, ge.HARD_STOP_Y_BOT, ge.HARD_STOP_Y_TOP, fill=C_FRONT, lw=1.8)

    # Rear cover shell + Rear hard-stop ledge!
    boxA(TD - W_, TD, -hh, hh, fill=C_REAR)                        # Rear face
    boxA(FD, TD - W_, hh - W_, hh, fill=C_REAR)                    # Top wall rear half
    boxA(FD, TD - W_, -hh, -hh + W_, fill=C_REAR)                  # Bottom wall rear half
    # Bottom mating lip
    boxA(FD - ge.LIP_HEIGHT, FD, -hh + W_ + 0.3, -hh + W_ + 1.7, fill=C_REAR)
    # Rear hard-stop ledge (Z = 13.20 .. 26.30, Y = 19.40 .. 21.85)
    boxA(ge.HARD_STOP_REAR_Z0, TD - W_, ge.HARD_STOP_Y_BOT, ge.HARD_STOP_Y_TOP, fill=C_REAR, lw=1.8)

    # Projected M3 internal wall-gusseted standoffs (H1 & H3 behind cut plane -> dashed translucent!)
    for sy_h in (ge.PCB_TOP_Y - 3.30, ge.PCB_TOP_Y - 37.10):
        # Vertical bulkhead gusset tying standoff solidly into top/bottom outer wall!
        if sy_h > 0:
            boxA(W_, ge.Z_PCB_FRONT, sy_h, hh - W_,
                 fill=(0.28, 0.45, 0.68, 0.18), stroke=(0.15, 0.30, 0.55), lw=1.2, dash=[4, 3])
        else:
            boxA(W_, ge.Z_PCB_FRONT, -hh + W_, sy_h,
                 fill=(0.28, 0.45, 0.68, 0.18), stroke=(0.15, 0.30, 0.55), lw=1.2, dash=[4, 3])
        boxA(W_, ge.Z_PCB_FRONT, sy_h - 2.9, sy_h + 2.9,
             fill=(0.28, 0.45, 0.68, 0.28), stroke=(0.15, 0.30, 0.55), lw=1.5, dash=[5, 3])
        # M3 screw shaft + head behind PCB (5.5 mm dia = 2.75 mm r)
        boxA(ge.Z_PCB_FRONT - 6.0, ge.Z_PCB_BACK, sy_h - 1.50, sy_h + 1.50,
             fill=(0.68, 0.72, 0.76, 0.85), stroke=(0.25, 0.28, 0.32), lw=1.2)
        boxA(ge.Z_PCB_BACK, ge.Z_PCB_BACK + 2.2, sy_h - 2.75, sy_h + 2.75,
             fill=C_SCREW, stroke=(0.2, 0.22, 0.26), lw=1.4)

    # 2.79" NV3007 Display + J3 8.5mm socket
    disp_y0 = ge.DISP_CENTER_Y - ge.DISP_PCB_H / 2.0
    disp_y1 = ge.DISP_CENTER_Y + ge.DISP_PCB_H / 2.0
    boxA(W_, ge.Z_DISP_BACK, disp_y0, disp_y1, fill=C_LCD)
    boxA(ge.Z_DISP_BACK, ge.Z_PCB_FRONT, ge.DISP_CENTER_Y - 9.2, ge.DISP_CENTER_Y + 9.2,
         fill=(0.24, 0.24, 0.28, 0.35), stroke=(0.2, 0.2, 0.25), lw=1.2, dash=[4, 3])

    # Clock Rev 2.0 PCB (Z = 13.90 .. 15.50, Y = -21.61 .. +18.39)
    pcb_y0 = ge.PCB_TOP_Y - ge.PCB_H
    pcb_y1 = ge.PCB_TOP_Y
    boxA(ge.Z_PCB_FRONT, ge.Z_PCB_BACK, pcb_y0, pcb_y1, fill=C_PCB, lw=1.8)

    # LOLIN S2 Mini on back (Z = 15.50 .. 22.84)
    s2_y0 = ge.S2_CENTER_Y - 12.7
    s2_y1 = ge.S2_CENTER_Y + 12.7
    boxA(ge.Z_PCB_BACK, ge.Z_PCB_BACK + ge.S2_SPACER_Z, s2_y1 - 2.4, s2_y1 - 0.3, fill=(0.2, 0.2, 0.2))
    boxA(ge.Z_PCB_BACK, ge.Z_PCB_BACK + ge.S2_SPACER_Z, s2_y0 + 0.3, s2_y0 + 2.4, fill=(0.2, 0.2, 0.2))
    boxA(ge.Z_PCB_BACK + ge.S2_SPACER_Z, ge.Z_PCB_BACK + ge.S2_SPACER_Z + ge.S2_PCB_Z, s2_y0, s2_y1, fill=C_S2)
    boxA(ge.Z_PCB_BACK + ge.S2_SPACER_Z + ge.S2_PCB_Z, ge.Z_USBC_CENTER + 1.6,
         ge.S2_CENTER_Y - 4.5, ge.S2_CENTER_Y + 4.5, fill=(0.75, 0.78, 0.82))

    # C&K PTS645VM58-2 LFS Switch (Body Z=6.89..13.90, Y=11.49..18.28; Stem Z=8.84..11.96, Y=18.28..21.54)
    sw_body_y0 = ge.PCB_TOP_Y - (ge.SW_KY + 4.20)   # 11.49
    sw_body_y1 = ge.PCB_TOP_Y - (ge.SW_KY - 2.59)   # 18.28
    sw_body_z0 = ge.Z_PCB_FRONT - 7.01              # 6.89
    boxA(sw_body_z0, ge.Z_PCB_FRONT, sw_body_y0, sw_body_y1, fill=C_SW, lw=1.6)
    boxA(ge.SW_CENTER_Z - 1.56, ge.SW_CENTER_Z + 1.56, sw_body_y1, ge.SW_ACTUATOR_TIP_Y, fill=C_STEM, lw=1.4)
    # 4 Soldered THT legs piercing completely through the 1.6 mm PCB!
    leg_pin_y = ge.PCB_TOP_Y - ge.SW_KY             # 15.69
    leg_anc_y = ge.PCB_TOP_Y - (ge.SW_KY + 2.49)    # 13.20
    boxA(ge.Z_PCB_FRONT, ge.Z_PCB_BACK + 1.2, leg_pin_y - 0.45, leg_pin_y + 0.45, fill=C_GOLD, lw=1.0)
    boxA(ge.Z_PCB_FRONT, ge.Z_PCB_BACK + 1.2, leg_anc_y - 0.65, leg_anc_y + 0.65, fill=C_GOLD, lw=1.0)

    # Captive Keycap at rest (Cap Z=8.2..12.6 Y=23.8..28.2; Flange Z=6.5..14.3 Y=22.4..23.8; Stub Z=8.5..12.3 Y=21.7..22.4)
    boxA(ge.SW_CENTER_Z - 2.2, ge.SW_CENTER_Z + 2.2, hh - W_, hh + 2.2, fill=C_CAP, lw=1.6)
    boxA(ge.SW_CENTER_Z - 3.9, ge.SW_CENTER_Z + 3.9, hh - W_ - 1.4, hh - W_, fill=C_CAP, lw=1.6)
    boxA(ge.SW_CENTER_Z - 1.9, ge.SW_CENTER_Z + 1.9, hh - W_ - 2.1, hh - W_ - 1.4, fill=C_CAP, lw=1.6)

    # Highlight zoom region box on Panel A
    zx0, zy0 = mA(4.2, 29.0)
    zx1, zy1 = mA(17.4, 11.0)
    draw_box(ctx, zx0, zy0, zx1 - zx0, zy1 - zy0, fill=None, stroke=(0.82, 0.22, 0.18), lw=2.0, dash=[7, 4])
    draw_text(ctx, zx1 + 6, zy0 + 14, "ZOOM B", size=12, bold=True, color=(0.82, 0.22, 0.18))

    # Clean Callouts for Panel A
    def callout(px, py, tx, ty, label, sub="", color=(0.14, 0.18, 0.24), align="left"):
        ctx.save()
        ctx.set_source_rgb(*color)
        ctx.set_line_width(1.4)
        ctx.move_to(px, py); ctx.line_to(tx + (-5 if align == "left" else 5), ty)
        ctx.stroke()
        ctx.arc(px, py, 3.2, 0, 2 * math.pi); ctx.fill()
        ctx.restore()
        draw_text(ctx, tx, ty + 4, label, size=13, bold=True, color=color, align=align)
        if sub:
            draw_text(ctx, tx, ty + 20, sub, size=11.5, color=(0.35, 0.40, 0.48), align=align)

    # Left side labels
    callout(*mA(1.1, 20.5), 185, 295, "Front Bezel", "96×52×17.2 mm", C_FRONT, "right")
    callout(*mA(3.8, 3.0), 185, 575, "2.79\" NV3007 LCD", "Z = 2.2..5.4 mm", (0.08, 0.46, 0.40), "right")
    callout(*mA(9.5, -5.0), 185, 695, "J3 8.5 mm Socket", "0 button load!", (0.30, 0.30, 0.36), "right")
    callout(*mA(7.5, -18.7), 185, 895, "Gusseted M3 Standoff", "Fused to bot+left walls!", (0.15, 0.30, 0.55), "right")

    # Right side labels
    callout(*mA(10.4, 27.6), 655, 195, "Captive Keycap", "Drops in from rear", (0.76, 0.40, 0.05), "left")
    callout(*mA(15.2, 20.6), 655, 290, "Rear Hard-Stop Ledge", "Molded into rear_cover", (0.30, 0.35, 0.42), "left")
    callout(*mA(16.6, 15.1), 655, 390, "Top M3 Bolt (H1/H2)", "Gusseted straight to top wall!", (0.15, 0.30, 0.55), "left")
    callout(*mA(15.5, 13.2), 655, 475, "4× THT Switch Legs", "Soldered through 1.6mm FR4", (0.58, 0.42, 0.05), "left")
    callout(*mA(20.5, -2.4), 655, 645, "LOLIN S2 Mini + USB-C", "Clear of all 4 M3 heads", (0.14, 0.40, 0.24), "left")
    callout(*mA(14.7, -19.8), 655, 905, "Rev 2.1 Purple PCB", "51.5×40.0mm (4× M3)", C_PCB, "left")

    # Overall dimension arrows in Panel A
    draw_dim_h(ctx, 1045, mA(0, 0)[0], mA(TD, 0)[0], "Total Depth = 28.5 mm  (Front 17.2 + Rear 11.3)", above=False)
    draw_dim_v(ctx, 104, mA(0, hh)[1], mA(0, -hh)[1], "52.0\nmm", side="left", ext_x=mA(0, 0)[0])

    # ------------------------------------------------------------------
    # PANEL B: 4.2x Zoomed Button Action & Hard-Stop Detail
    # Z in [4.0 .. 17.8], Y in [11.0 .. 29.2]
    # ------------------------------------------------------------------
    scB = 45.0
    oxB = 1005.0 - 4.0 * scB
    oyB = 188.0 + 28.5 * scB

    def mB(z: float, y: float) -> tuple[float, float]:
        return oxB + z * scB, oyB - y * scB

    def boxB(z0, z1, y0, y1, **kw):
        x0, py0 = mB(z0, y1)
        x1, py1 = mB(z1, y0)
        draw_box(ctx, x0, py0, x1 - x0, py1 - py0, **kw)

    # Clip Panel B drawing inside clean viewport
    vp_x, vp_y, vp_w, vp_h = 984, 152, 886, 745
    ctx.save()
    ctx.rectangle(vp_x, vp_y, vp_w, vp_h)
    ctx.clip()

    # Subtle 1 mm engineering grid
    ctx.set_source_rgba(0.92, 0.94, 0.97, 0.85)
    ctx.set_line_width(0.8)
    for zv in range(4, 20):
        px, _ = mB(zv, 0)
        ctx.move_to(px, vp_y); ctx.line_to(px, vp_y + vp_h)
    for yv in range(11, 30):
        _, py = mB(0, yv)
        ctx.move_to(vp_x, py); ctx.line_to(vp_x + vp_w, py)
    ctx.stroke()

    # Top bezel front & rear of slot
    boxB(4.0, slot_z0, hh - W_, hh, fill=C_FRONT, lw=2.0)
    boxB(slot_z1, FD, hh - W_, hh, fill=C_FRONT, lw=2.0)
    boxB(FD, 18.0, hh - W_, hh, fill=C_REAR, lw=2.0)

    # Front & Rear Hard-Stop Ledges!
    boxB(4.0, ge.HARD_STOP_FRONT_Z1, ge.HARD_STOP_Y_BOT, ge.HARD_STOP_Y_TOP, fill=C_FRONT, lw=2.2)
    boxB(ge.HARD_STOP_REAR_Z0, 18.0, ge.HARD_STOP_Y_BOT, ge.HARD_STOP_Y_TOP, fill=C_REAR, lw=2.2)

    # PCB + Switch + THT legs
    boxB(ge.Z_PCB_FRONT, ge.Z_PCB_BACK, 11.0, pcb_y1, fill=C_PCB, lw=2.2)
    boxB(sw_body_z0, ge.Z_PCB_FRONT, sw_body_y0, sw_body_y1, fill=C_SW, lw=2.2)
    boxB(ge.SW_CENTER_Z - 1.56, ge.SW_CENTER_Z + 1.56, sw_body_y1, ge.SW_ACTUATOR_TIP_Y, fill=C_STEM, lw=2.0)
    boxB(ge.Z_PCB_FRONT, ge.Z_PCB_BACK + 1.1, leg_pin_y - 0.45, leg_pin_y + 0.45, fill=C_GOLD, lw=1.4)
    boxB(ge.Z_PCB_FRONT, ge.Z_PCB_BACK + 1.1, leg_anc_y - 0.65, leg_anc_y + 0.65, fill=C_GOLD, lw=1.4)
    # Solder fillets on back of PCB
    for ly, r in ((leg_pin_y, 0.75), (leg_anc_y, 0.95)):
        sx_, sy_ = mB(ge.Z_PCB_BACK, ly)
        ctx.set_source_rgb(0.78, 0.80, 0.84)
        ctx.move_to(sx_, sy_ - r * scB); ctx.line_to(sx_ + 0.85 * scB, sy_ - 0.35 * scB)
        ctx.line_to(sx_ + 0.85 * scB, sy_ + 0.35 * scB); ctx.line_to(sx_, sy_ + r * scB)
        ctx.close_path(); ctx.fill()

    # Keycap AT REST (solid amber)
    boxB(ge.SW_CENTER_Z - 2.2, ge.SW_CENTER_Z + 2.2, hh - W_, hh + 2.2, fill=C_CAP, lw=2.0)
    boxB(ge.SW_CENTER_Z - 3.9, ge.SW_CENTER_Z + 3.9, hh - W_ - 1.4, hh - W_, fill=C_CAP, lw=2.0)
    boxB(ge.SW_CENTER_Z - 1.9, ge.SW_CENTER_Z + 1.9, hh - W_ - 2.1, hh - W_ - 1.4, fill=C_CAP, lw=2.0)

    # Keycap HARD-STOPPED position (-0.85 mm down -> dashed red outline!)
    dy_stop = 0.85
    boxB(ge.SW_CENTER_Z - 3.9, ge.SW_CENTER_Z + 3.9, hh - W_ - 1.4 - dy_stop, hh - W_ - dy_stop,
         fill=(0.90, 0.18, 0.15, 0.12), stroke=(0.84, 0.16, 0.14), lw=2.0, dash=[6, 4])
    boxB(ge.SW_CENTER_Z - 1.9, ge.SW_CENTER_Z + 1.9, hh - W_ - 2.1 - dy_stop, hh - W_ - 1.4 - dy_stop,
         fill=None, stroke=(0.84, 0.16, 0.14), lw=1.8, dash=[6, 4])

    # Centerline Z = 10.40 mm
    cx_b, _ = mB(ge.SW_CENTER_Z, 0)
    ctx.save()
    ctx.set_source_rgba(0.1, 0.45, 0.85, 0.75)
    ctx.set_dash([10, 5, 2, 5])
    ctx.set_line_width(1.5)
    ctx.move_to(cx_b, mB(0, 29.0)[1]); ctx.line_to(cx_b, mB(0, 12.0)[1])
    ctx.stroke()
    ctx.restore()

    # Load path arrows (GREEN = normal force into M2.5 standoffs; RED = overload into hard stops!)
    draw_arrow(ctx, *mB(10.40, 29.1), *mB(10.40, 28.35), color=(0.82, 0.16, 0.14), lw=3.2, head=11)
    draw_arrow(ctx, *mB(7.05, 22.35), *mB(7.05, 21.88), color=(0.82, 0.16, 0.14), lw=2.6, head=8)
    draw_arrow(ctx, *mB(13.75, 22.35), *mB(13.75, 21.88), color=(0.82, 0.16, 0.14), lw=2.6, head=8)
    draw_arrow(ctx, *mB(10.40, 15.69), *mB(13.75, 15.69), color=(0.10, 0.56, 0.28), lw=3.0, head=10)

    # Crisp in-viewport annotations
    draw_text(ctx, *mB(5.8, 25.0), "FRONT\nBEZEL", size=13, bold=True, color=(1, 1, 1), align="center", valign="middle")
    draw_text(ctx, *mB(5.8, 20.6), "FRONT STOP\nLEDGE", size=12.5, bold=True, color=(1, 1, 1), align="center", valign="middle")
    draw_text(ctx, *mB(15.6, 20.6), "REAR STOP LEDGE", size=12.5, bold=True, color=(1, 1, 1), align="center", valign="middle")
    draw_text(ctx, *mB(15.05, 25.0), "TOP\nWALL", size=12.5, bold=True, color=(1, 1, 1), align="center", valign="middle")
    draw_text(ctx, *mB(10.40, 26.2), "KEYCAP", size=13.5, bold=True, color=(1, 1, 1), align="center", valign="middle")
    draw_text(ctx, *mB(10.40, 23.1), "Retaining Flange (7.8mm)", size=12, bold=True, color=(0.25, 0.12, 0.02), align="center", valign="middle")
    draw_text(ctx, *mB(10.40, 19.9), "3.12mm\nStem", size=12, bold=True, color=(1, 1, 1), align="center", valign="middle")
    draw_text(ctx, *mB(10.40, 15.2), "C&K PTS645VM58\nSwitch Body", size=13, bold=True, color=(1, 1, 1), align="center", valign="middle")
    draw_text(ctx, *mB(14.70, 14.0), "PCB", size=12.5, bold=True, color=(1, 1, 1), align="center", valign="middle")
    draw_text(ctx, *mB(17.15, 16.4), "4× THT\nLegs", size=12, bold=True, color=(0.55, 0.38, 0.04), align="center", valign="middle")

    # Exact dimension callouts in Panel B (placed cleanly in open whitespace!)
    draw_dim_h(ctx, mB(0, 18.7)[1], mB(6.50, 0)[0], mB(7.60, 0)[0], "1.10mm", above=False, color=(0.82, 0.16, 0.14), ext_y=mB(0, ge.HARD_STOP_Y_TOP)[1])
    draw_dim_h(ctx, mB(0, 18.7)[1], mB(13.20, 0)[0], mB(14.30, 0)[0], "1.10mm", above=False, color=(0.82, 0.16, 0.14), ext_y=mB(0, ge.HARD_STOP_Y_TOP)[1])
    draw_text(ctx, mB(4.15, 0)[0], mB(0, 22.00)[1], "0.85mm stop gap", size=11.5, bold=True, color=(0.82, 0.16, 0.14), align="left", valign="middle")
    draw_text(ctx, mB(10.40, 0)[0], mB(0, 21.62)[1], "0.16mm", size=10.5, bold=True, color=(0.10, 0.38, 0.72), align="center", valign="middle")

    # Travel & Preload legend box cleanly placed at bottom-right of Panel B!
    ctx.restore()

    # Legend / Specs box at bottom of Panel B
    draw_box(ctx, 984, 912, 886, 160, fill=(0.96, 0.975, 0.995), stroke=(0.74, 0.80, 0.90), lw=1.5)
    draw_text(ctx, 1004, 940, "Datasheet-Verified Rev 2.1 Travel, Tolerance & Load-Path Numbers:", size=15, bold=True, color=(0.12, 0.20, 0.36))
    bullets = [
        ("• Preload Clearance (Rest):", "0.16–0.30 mm gap (stem 5.85 mm fab / 5.71 mm STEP) → never pre-clicks even with FDM tolerances."),
        ("• Guaranteed Actuation:", "PTS645V travel = 0.25 (+0.20/-0.10) mm (0.45 mm max); 0.85 mm hard stop guarantees click in worst case."),
        ("• Symmetric Anti-Tilt Stops:", "1.10 mm solid PLA overlap on front AND rear of flange centered on Z=10.40 mm → zero binding or tilt."),
        ("• Zero Cantilever / J3 Load:", "4 THT switch legs → PCB → 4× M3 bolts → full-depth wall-gusseted standoffs fused into outer shell."),
    ]
    for i, (b_head, b_body) in enumerate(bullets):
        yy = 966 + i * 26
        draw_text(ctx, 1004, yy, b_head, size=13, bold=True, color=(0.15, 0.22, 0.34))
        draw_text(ctx, 1218, yy, b_body, size=13, color=(0.24, 0.28, 0.35))

    surf.write_to_png(str(out_path))
    print(f"Saved 2D cutaway: {out_path} ({W}x{H})")


# ---------------------------------------------------------------------------
# IMAGE 2: Real 3D Shaded STL & Exploded Button Assembly Renders
# ---------------------------------------------------------------------------

def load_binary_stl(path: Path) -> list[tuple[tuple[float, float, float], ...]]:
    data = path.read_bytes()
    n = struct.unpack_from("<I", data, 80)[0]
    tris = []
    off = 84
    for _ in range(n):
        vals = struct.unpack_from("<12fH", data, off)
        off += 50
        tris.append(((vals[3], vals[4], vals[5]), (vals[6], vals[7], vals[8]), (vals[9], vals[10], vals[11])))
    return tris


def box_tris(x0, x1, y0, y1, z0, z1) -> list[tuple[tuple[float, float, float], ...]]:
    s = ge.CSGBoxSolid()
    s.add(x0, x1, y0, y1, z0, z1)
    return s.to_triangles()


def transform_tris(tris, dx=0.0, dy=0.0, dz=0.0, flip_z=False, flip_z_origin=0.0):
    out = []
    for a, b, c in tris:
        pts = []
        for x, y, z in (a, b, c):
            if flip_z:
                z = flip_z_origin - z
            pts.append((x + dx, y + dy, z + dz))
        if flip_z:
            out.append((pts[0], pts[2], pts[1]))  # keep outward winding
        else:
            out.append((pts[0], pts[1], pts[2]))
    return out


def render_3d_scene(
    ctx: cairo.Context,
    meshes: list[tuple[list, tuple[float, float, float], float]],  # (tris, rgb, edge_alpha)
    vp: tuple[float, float, float, float],  # (x, y, w, h)
    yaw_deg: float, pitch_deg: float,
    scale: float = 1.0,
    zoom_margin: float = 0.86,
) -> None:
    vx, vy, vw, vh = vp
    yaw = math.radians(yaw_deg)
    pitch = math.radians(pitch_deg)
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)

    def rot(p):
        x, y, z = p
        # Rotate around Y (yaw) then X (pitch)
        x1 = x * cy + z * sy
        z1 = -x * sy + z * cy
        y2 = y * cp - z1 * sp
        z2 = y * sp + z1 * cp
        return (x1, y2, z2)

    # Light direction in camera space
    lx, ly, lz = -0.38, 0.58, 0.72
    lm = math.sqrt(lx * lx + ly * ly + lz * lz)
    lx, ly, lz = lx / lm, ly / lm, lz / lm

    # Transform all triangles and collect visible (front-facing) ones
    proj_tris = []
    xs_all, ys_all = [], []
    for tris, rgb, edge_a in meshes:
        for a, b, c in tris:
            ra, rb, rc = rot(a), rot(b), rot(c)
            ux, uy, uz = rb[0] - ra[0], rb[1] - ra[1], rb[2] - ra[2]
            vx_, vy_, vz_ = rc[0] - ra[0], rc[1] - ra[1], rc[2] - ra[2]
            nx = uy * vz_ - uz * vy_
            ny = uz * vx_ - ux * vz_
            nz = ux * vy_ - uy * vx_
            if nz <= 1e-6:
                continue  # Backface cull
            nm = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            nx, ny, nz = nx / nm, ny / nm, nz / nm
            # Two-tone CAD lighting (ambient + directional + subtle rim)
            diff = max(0.0, nx * lx + ny * ly + nz * lz)
            shade = 0.38 + 0.62 * diff
            r = min(1.0, rgb[0] * shade)
            g = min(1.0, rgb[1] * shade)
            b_ = min(1.0, rgb[2] * shade)
            z_avg = (ra[2] + rb[2] + rc[2]) / 3.0
            proj_tris.append((z_avg, ra, rb, rc, (r, g, b_), edge_a))
            xs_all.extend((ra[0], rb[0], rc[0]))
            ys_all.extend((ra[1], rb[1], rc[1]))

    if not proj_tris:
        return

    min_x, max_x = min(xs_all), max(xs_all)
    min_y, max_y = min(ys_all), max(ys_all)
    span_x = max(1e-3, max_x - min_x)
    span_y = max(1e-3, max_y - min_y)
    s = min((vw * zoom_margin) / span_x, (vh * zoom_margin) / span_y) * scale
    cx_m = 0.5 * (min_x + max_x)
    cy_m = 0.5 * (min_y + max_y)
    cx_v = vx + vw * 0.5
    cy_v = vy + vh * 0.5

    # Painter's algorithm sort (far to near)
    proj_tris.sort(key=lambda t: t[0])

    ctx.save()
    ctx.rectangle(vx, vy, vw, vh)
    ctx.clip()
    for _, ra, rb, rc, col, edge_a in proj_tris:
        ax, ay = cx_v + (ra[0] - cx_m) * s, cy_v - (ra[1] - cy_m) * s
        bx, by = cx_v + (rb[0] - cx_m) * s, cy_v - (rb[1] - cy_m) * s
        cx_, cy_ = cx_v + (rc[0] - cx_m) * s, cy_v - (rc[1] - cy_m) * s
        ctx.move_to(ax, ay)
        ctx.line_to(bx, by)
        ctx.line_to(cx_, cy_)
        ctx.close_path()
        ctx.set_source_rgb(*col)
        ctx.fill_preserve()
        # Subtle matching seam stroke prevents hairline anti-alias gaps
        ctx.set_source_rgba(col[0] * 0.88, col[1] * 0.88, col[2] * 0.88, 0.9)
        ctx.set_line_width(0.45)
        ctx.stroke()
    ctx.restore()


def render_3d_views(out_path: Path) -> None:
    W, H = 1920, 1180
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_source_rgb(0.985, 0.988, 0.994)
    ctx.paint()

    # Title Banner
    draw_box(ctx, 0, 0, W, 78, fill=(0.11, 0.14, 0.21), stroke=None)
    draw_text(ctx, 36, 33, "ESP32-S2 Mini Bar Clock (Rev 2.1) — 3D Wall-Gusseted M3 Standoffs & Exploded Assembly",
              size=24, bold=True, color=(1, 1, 1))
    draw_text(ctx, 36, 61, "Exact 96×52×28.5 mm shell (0 size increase!)  |  All 8 screws standardized on M3  |  Monolithic wall-tied bulkhead ribs (0 cantilever, 0 supports)",
              size=13.5, color=(0.76, 0.82, 0.92))

    # Load real STLs
    t_front = load_binary_stl(ENC_DIR / "front_bezel.stl")
    t_rear  = load_binary_stl(ENC_DIR / "rear_cover.stl")

    # Build individual keycaps placed in assembly coordinates
    # In assembly: cap top at Y=+28.2, flange bottom at Y=+22.4, stub bottom at Y=+21.7, centered on X=BTN_XS, Z=10.40
    t_caps_asm = []
    for bx in ge.BTN_XS:
        t_caps_asm += box_tris(bx - 2.2, bx + 2.2, 23.8, 28.2, 10.4 - 2.2, 10.4 + 2.2)
        t_caps_asm += box_tris(bx - 3.4, bx + 3.4, 22.4, 23.8, 10.4 - 3.9, 10.4 + 3.9)
        t_caps_asm += box_tris(bx - 1.9, bx + 1.9, 21.7, 22.4, 10.4 - 1.9, 10.4 + 1.9)

    # Display module in assembly coords (Z = 2.2..5.4)
    t_disp = box_tris(-39.0, 39.0, ge.DISP_CENTER_Y - 12.95, ge.DISP_CENTER_Y + 12.95, 2.2, 5.4)

    # Rev 2.0 PCB + 4x PTS645VM58 switches + 4x M2.5 screws in assembly coords
    pcb_x0, pcb_x1 = ge.PCB_LEFT_X, ge.PCB_LEFT_X + ge.PCB_W
    pcb_y0, pcb_y1 = ge.PCB_TOP_Y - ge.PCB_H, ge.PCB_TOP_Y
    t_pcb = box_tris(pcb_x0, pcb_x1, pcb_y0, pcb_y1, ge.Z_PCB_FRONT, ge.Z_PCB_BACK)
    t_j3  = box_tris(-36.4 - 1.3, -36.4 + 1.3, ge.DISP_CENTER_Y - 10.2, ge.DISP_CENTER_Y + 10.2, ge.Z_DISP_BACK, ge.Z_PCB_FRONT)

    t_sw_bodies, t_sw_stems = [], []
    for bx in ge.BTN_XS:
        t_sw_bodies += box_tris(bx - 3.6, bx + 3.6, ge.PCB_TOP_Y - 6.9, ge.PCB_TOP_Y - 0.11, ge.Z_PCB_FRONT - 7.01, ge.Z_PCB_FRONT)
        t_sw_stems  += box_tris(bx - 1.56, bx + 1.56, ge.PCB_TOP_Y - 0.11, ge.SW_ACTUATOR_TIP_Y, 10.4 - 1.56, 10.4 + 1.56)

    t_screws = []
    for sx, sy in ge.PCB_STANDOFFS:
        t_screws += box_tris(sx - 1.50, sx + 1.50, sy - 1.50, sy + 1.50, ge.Z_PCB_BACK, ge.Z_PCB_BACK + 6.0)
        t_screws += box_tris(sx - 2.75, sx + 2.75, sy - 2.75, sy + 2.75, ge.Z_PCB_BACK + 6.0, ge.Z_PCB_BACK + 8.2)

    # Panel frames (Top-Left, Top-Right, Bottom Full-Width Exploded!)
    draw_box(ctx, 28, 98, 916, 488, fill=(1, 1, 1), stroke=(0.82, 0.85, 0.90), lw=1.5)
    draw_box(ctx, 976, 98, 916, 488, fill=(1, 1, 1), stroke=(0.82, 0.85, 0.90), lw=1.5)
    draw_box(ctx, 28, 608, 1864, 548, fill=(1, 1, 1), stroke=(0.82, 0.85, 0.90), lw=1.5)

    draw_text(ctx, 48, 128, "1. front_bezel.stl Interior (Wall-Gusseted M3 Bulkhead Standoffs — ZERO Cantilever!)", size=16.5, bold=True, color=(0.12, 0.16, 0.24))
    draw_text(ctx, 996, 128, "2. rear_cover.stl Interior (Rear Hard-Stop Ledge + Corner M3 Bosses + USB-C)", size=16.5, bold=True, color=(0.12, 0.16, 0.24))
    draw_text(ctx, 48, 638, "3. Exploded Assembly — Keycaps → Gusseted Front Bezel → Display → Rev 2.1 PCB (4× THT Switches) → 4× M3 Bolts → Rear Cover",
              size=16.5, bold=True, color=(0.12, 0.16, 0.24))

    C_FRONT = (0.35, 0.56, 0.82)
    C_REAR  = (0.56, 0.62, 0.70)
    C_CAP   = (0.95, 0.60, 0.16)
    C_PCB   = (0.48, 0.24, 0.66)
    C_SW    = (0.26, 0.28, 0.33)
    C_STEM  = (0.14, 0.16, 0.20)
    C_LCD   = (0.16, 0.68, 0.60)
    C_SCREW = (0.76, 0.80, 0.86)

    # Panel 1: front_bezel.stl interior + 4 keycaps seated in top slots!
    render_3d_scene(
        ctx,
        [(t_front, C_FRONT, 0.2), (t_caps_asm, C_CAP, 0.3)],
        vp=(44, 142, 884, 428),
        yaw_deg=26, pitch_deg=-24,
    )
    draw_text(ctx, 56, 566, "Every M3 standoff is fused straight into the top/bottom/left perimeter walls via 3.6 mm full-depth gussets (0 cantilever, 0 supports).",
              size=13, color=(0.30, 0.36, 0.44))

    # Panel 2: rear_cover.stl interior (tilted to clearly highlight the tall rear hard-stop ledge & USB-C slot!)
    render_3d_scene(
        ctx,
        [(t_rear, C_REAR, 0.2)],
        vp=(992, 142, 884, 428),
        yaw_deg=28, pitch_deg=24,
    )
    draw_text(ctx, 1004, 566, "Rear hard-stop ledge (along top wall) locks behind all 4 keycap flanges (0° overhang, support-free) while clearing the PCB by >1 mm.",
              size=13, color=(0.30, 0.36, 0.44))

    # Panel 3: Exploded Assembly along Z axis viewed from front-right (+50 deg yaw) so EVERY single layer is 100% visible!
    t_rear_asm = transform_tris(t_rear, flip_z=True, flip_z_origin=ge.TOTAL_DEPTH)
    exploded = [
        (t_front, C_FRONT, 0.2),
        (transform_tris(t_caps_asm, dy=11.0, dz=0.0), C_CAP, 0.3),
        (transform_tris(t_disp, dz=32.0), C_LCD, 0.2),
        (transform_tris(t_j3, dz=72.0), (0.28, 0.28, 0.32), 0.2),
        (transform_tris(t_pcb, dz=72.0), C_PCB, 0.2),
        (transform_tris(t_sw_bodies, dz=72.0), C_SW, 0.2),
        (transform_tris(t_sw_stems, dz=72.0), C_STEM, 0.2),
        (transform_tris(t_screws, dz=98.0), C_SCREW, 0.3),
        (transform_tris(t_rear_asm, dz=132.0), C_REAR, 0.2),
    ]
    render_3d_scene(
        ctx,
        exploded,
        vp=(44, 650, 1832, 456),
        yaw_deg=54, pitch_deg=-18,
        zoom_margin=0.92,
    )

    # Bottom Legend strip inside Panel 3 (auto-spaced from exact text extents -> zero overlap!)
    legend = [
        (C_CAP,   "4× Captive Keycaps"),
        (C_FRONT, "Front Bezel + Gusseted M3 Standoffs"),
        (C_LCD,   "2.79\" NV3007 Display"),
        (C_PCB,   "Rev 2.1 PCB + 4× THT Switches"),
        (C_SCREW, "4× M3 PCB Screws"),
        (C_REAR,  "Rear Cover + Rear Hard-Stop"),
    ]
    set_font(ctx, 13, bold=True)
    widths = [24 + ctx.text_extents(lbl).width for _, lbl in legend]
    gap = (1800 - sum(widths)) / (len(legend) - 1)
    lx = 60.0
    for (col, lbl), w_item in zip(legend, widths):
        draw_box(ctx, lx, 1120, 16, 16, fill=col, stroke=(0.25, 0.28, 0.32), lw=1.0)
        draw_text(ctx, lx + 23, 1133, lbl, size=13, bold=True, color=(0.18, 0.22, 0.28))
        lx += w_item + gap

    surf.write_to_png(str(out_path))
    print(f"Saved 3D views: {out_path} ({W}x{H})")


def main() -> None:
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)
    p1 = RENDERS_DIR / "button_cross_section_rev2.png"
    p2 = RENDERS_DIR / "button_assembly_3d_rev2.png"
    render_cross_section(p1)
    render_3d_views(p2)
    if ARTIFACT_DIR:
        for p in (p1, p2):
            shutil.copy2(p, ARTIFACT_DIR / p.name)


if __name__ == "__main__":
    main()
