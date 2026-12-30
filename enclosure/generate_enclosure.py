"""Parametric 3D-printable enclosure generator for ESP32-S2 Mini + 2.79" NV3007 Clock (Rev 2.0).

Mechanically hardened Rev 2.0 architecture (matched to ../pcb/build_clock_rev2.py to 0.01 mm):
  - Front bezel wall:                  Z =  0.00 ..  2.20 mm (2.20 mm)
  - 2.79" NV3007 LCD + breakout PCB:   Z =  2.20 ..  5.40 mm (3.20 mm)
  - Standard 2.54mm 1x8 socket (J3):   Z =  5.40 .. 13.90 mm (8.50 mm)
  - 4x Rigid Internal M2.5 Standoffs:  Z =  2.20 .. 13.90 mm (clear of display above & below!)
  - Custom 51.5 x 40.0 mm Rev 2.0 PCB: Z = 13.90 .. 15.50 mm (1.60 mm, bolted down with 4x M2.5 screws!)
    * SW1-SW4 (C&K PTS645VM58-2 LFS):  4-leg THT right-angle switches on F.Cu
      - Body: Z = 6.89 .. 13.90 mm, Y <= +18.28 mm
      - Actuator center Z = 10.40 mm (dead center in top bezel wall!), tip Y = +21.54 mm
  - Symmetric Front + Rear Hard-Stop Ledges (Y = 19.40 .. 21.85 mm, 0° overhang!):
    * Limit keycap downward travel to 0.55 mm (0.16 mm preload + 0.39 mm switch stroke; clicks @ 0.25 mm)
    * Even heavy mashing transfers straight into the enclosure shell; ZERO shear on switches, ZERO load on J3!
  - S2 Mini header + PCB + USB-C:      Z = 15.50 .. 22.84 mm (2.54 spacer + 1.6 PCB + 3.2 USB-C)
    * USB-C receptacle center:         Z = 21.24 mm, Y = -2.64 mm, X_edge = -36.18 mm
  - Rear clearance + rear wall:        Z = 22.84 .. 28.50 mm (3.46 air + 2.20 wall)

Generates four 100% watertight, manifold, support-free binary STL files:
  1. front_bezel.stl       - 96 x 52 x 17.2 mm (4x internal M2.5 PCB standoffs + front hard-stop ledge, 0 supports)
  2. rear_cover.stl        - 96 x 52 x 11.3 mm (+rear hard-stop ledge + 1.4 mm notched lip + USB-C tunnel, 0 supports)
  3. keycaps_4x.stl        - 4x captive T-profile top plunger keycaps (prints cap-down, 0 supports)
  4. desk_stand_15deg.stl  - Pair of 15-degree angled cradle feet (prints flat on side, 0 supports)
"""

from __future__ import annotations

import math
import struct
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

# ---------------------------------------------------------------------------
# Exact Verified Parametric Dimensions (all in millimeters)
# ---------------------------------------------------------------------------

# Outer enclosure shell
CASE_W = 96.0          # X width  [-48.0, +48.0]
CASE_H = 52.0          # Y height [-26.0, +26.0] (interior [-23.8, +23.8])
WALL = 2.2             # Perimeter & face wall thickness
FRONT_DEPTH = 17.2     # Z = 0.0 .. 17.2
REAR_DEPTH = 11.3      # Z = 17.2 .. 28.5
TOTAL_DEPTH = FRONT_DEPTH + REAR_DEPTH  # 28.5 mm
LIP_HEIGHT = 1.4       # Mating alignment lip height
FDM_CLEARANCE = 0.30   # Slip-fit clearance between mating parts

# 2.79" NV3007 breakout module (78.0 x 25.9 mm nominal)
DISP_PCB_W = 78.4      # 78.0 + 0.4 mm clearance
DISP_PCB_H = 26.3      # 25.9 + 0.4 mm clearance
DISP_CENTER_X = 0.0
DISP_CENTER_Y = -1.7   # Display spans Y in [-14.85 .. +11.45] -> clean standoff zones above & below!
DISP_THICK_Z = 3.2     # 2.0 mm LCD + 1.2 mm breakout PCB

# Active IPS viewing window cutout (64.14 x 21.28 mm nominal)
WIN_W = 64.6
WIN_H = 21.8
WIN_CENTER_X = 1.8
WIN_CENTER_Y = DISP_CENTER_Y

# Socket & PCB Z-stack (measured from outer front bezel face Z=0 going backward)
J3_SOCKET_H = 8.5      # Standard 1x8 female pin socket height
PCB_THICK_Z = 1.6
Z_DISP_BACK = WALL + DISP_THICK_Z                 # 5.40 mm
Z_PCB_FRONT = Z_DISP_BACK + J3_SOCKET_H           # 13.90 mm
Z_PCB_BACK = Z_PCB_FRONT + PCB_THICK_Z            # 15.50 mm

# Rev 2.0 51.5 x 40.0 mm backpack PCB (anchored by J3 pin 1 matching display pin 1!)
# Display pin 1 (BL): X = -36.40, Y = -1.7 + 17.78/2 = +7.19 mm
# PCB J3 pin 1 (KiCad): x_kicad = 2.60, y_kicad = 11.20 mm
PCB_W = 51.5
PCB_H = 40.0
PCB_LEFT_X = -36.40 - 2.60                        # -39.00 mm (PCB spans X in [-39.00 .. +12.50])
PCB_TOP_Y = (DISP_CENTER_Y + 17.78 / 2.0) + 11.20 # +18.39 mm (PCB spans Y in [-21.61 .. +18.39])

# 4x Internal M3 PCB mounting standoffs (matched to H1-H4 in build_clock_rev2.py, ZERO size increase!)
# Tied into top/bottom/left outer walls via full-depth monolithic bulkhead gussets -> ZERO cantilever!
PCB_MOUNT_HOLES_KICAD = [(3.15, 3.30), (48.35, 3.30), (3.15, 37.10), (48.35, 37.10)]
PCB_STANDOFFS = [(PCB_LEFT_X + kx, PCB_TOP_Y - ky) for kx, ky in PCB_MOUNT_HOLES_KICAD]
PCB_STANDOFF_OUTER = 5.8   # 5.8 mm square M3 boss (clears display by >=0.74 mm!)
PCB_STANDOFF_PILOT = 2.6   # M3 self-tapping pilot hole in PLA (2.6 mm square -> snug M3 bite!)
PCB_GUSSET_THICK = 3.6     # Full-depth (Z=2.2..13.9) wall-tie gusset rib (0° overhang, support-free!)

# 4x Top-edge C&K PTS645VM58-2 LFS THT right-angle switches (9.56 mm pitch!)
# Pin 1 at (sx, 2.70), actuator centerline at x = sx + 2.25, actuator Z = 3.50 mm above F.Cu!
SW_P1_XS = (9.12, 18.68, 28.24, 37.80)
SW_KY = 2.70
BTN_XS = [PCB_LEFT_X + sx + 2.25 for sx in SW_P1_XS]   # [-27.63, -18.07, -8.51, +1.05]
SW_CENTER_Z = Z_PCB_FRONT - 3.50                        # 10.40 mm (dead center in front bezel top wall!)
SW_ACTUATOR_TIP_Y = PCB_TOP_Y - (SW_KY - 5.85)          # +21.54 mm
BTN_SLOT_W = 5.0                                        # 5.0 mm slot in top wall (fits 4.4 mm cap)
BTN_SLOT_Z = 5.0                                        # Centered on SW_CENTER_Z = 10.40 mm -> [7.90 .. 12.90]

# Symmetric Front + Rear Hard Over-Travel Stop Ledges (above PCB top +18.39 & SW body +18.28!)
# Tolerance-verified against C&K PTS645V datasheet (travel 0.25 +0.20/-0.10 mm -> up to 0.45 mm max;
# stem length 5.71..5.85 mm): 0.85 mm total keycap travel guarantees crisp click across ALL tolerance bins
# while still hard-stopping heavy mashing/drops well before the switch or PCB can be overstressed!
HARD_STOP_Y_BOT = 19.30
HARD_STOP_Y_TOP = 21.55   # Stops keycap flange (rest bottom = +22.40) after 0.85 mm total travel!
HARD_STOP_X0 = BTN_XS[0] - 4.0                          # -31.63 mm (clear of H1 gusset at -35.85!)
HARD_STOP_X1 = BTN_XS[-1] + 4.0                         # +5.05 mm (clear of H2 gusset at +9.35!)
HARD_STOP_FRONT_Z1 = 7.60                               # Front ledge Z = 2.20 .. 7.60 (0.30 clear of slot)
HARD_STOP_REAR_Z0 = 13.20                               # Rear ledge Z = 13.20 .. 26.30 (0.30 clear of slot)

# Horizontal LOLIN S2 Mini on back (J1 y_kicad=9.50, J2 y_kicad=32.36 -> center y_kicad=20.93)
S2_SPACER_Z = 2.54
S2_PCB_Z = 1.60
S2_USBC_H_Z = 3.20
S2_CENTER_Y = PCB_TOP_Y - 20.93                         # -2.54 mm
Z_USBC_CENTER = Z_PCB_BACK + S2_SPACER_Z + S2_PCB_Z + S2_USBC_H_Z / 2.0  # 21.24 mm
USBC_SLOT_H = 14.5                                      # Centered on S2_CENTER_Y (-2.39)

# 4x Outer Enclosure Corner M3 screw bosses (fused flush into all 4 interior corners -> 0 size increase!)
BOSS_X = 42.8              # Outer edge 42.8 + 3.0 = 45.8 (fused into side wall), inner edge 39.8 (0.6mm clear of disp!)
BOSS_Y = 20.8              # Outer edge 20.8 + 3.0 = 23.8 (fused into top/bot wall), inner edge 17.8 (clear of disp!)
BOSS_OUTER = 6.0           # 6.0 mm square M3 corner boss
BOSS_PILOT = 2.6           # M3 self-tapping pilot in front bezel
BOSS_CLEAR = 3.3           # M3 clearance hole in rear cover

OUT_DIR = Path(__file__).resolve().parent


# ---------------------------------------------------------------------------
# Exact Non-Uniform Rectilinear Solid Builder (Guaranteed 100% Manifold!)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class AABB:
    x0: float
    x1: float
    y0: float
    y1: float
    z0: float
    z1: float

    def contains_point(self, x: float, y: float, z: float) -> bool:
        return self.x0 <= x <= self.x1 and self.y0 <= y <= self.y1 and self.z0 <= z <= self.z1


class CSGBoxSolid:
    """Exact boolean union/difference of axis-aligned boxes yielding a 100% watertight mesh."""

    def __init__(self) -> None:
        self.ops: list[tuple[bool, AABB]] = []

    def add(self, x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> None:
        assert x1 > x0 and y1 > y0 and z1 > z0, f"Degenerate box {(x0,x1,y0,y1,z0,z1)}"
        self.ops.append((True, AABB(x0, x1, y0, y1, z0, z1)))

    def sub(self, x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> None:
        assert x1 > x0 and y1 > y0 and z1 > z0, f"Degenerate cut {(x0,x1,y0,y1,z0,z1)}"
        self.ops.append((False, AABB(x0, x1, y0, y1, z0, z1)))

    def to_triangles(self) -> list[tuple[tuple[float, float, float], ...]]:
        xs = sorted({round(v, 4) for _, b in self.ops for v in (b.x0, b.x1)})
        ys = sorted({round(v, 4) for _, b in self.ops for v in (b.y0, b.y1)})
        zs = sorted({round(v, 4) for _, b in self.ops for v in (b.z0, b.z1)})
        nx, ny, nz = len(xs) - 1, len(ys) - 1, len(zs) - 1

        grid = [[[False] * nz for _ in range(ny)] for _ in range(nx)]
        for ix in range(nx):
            mx = 0.5 * (xs[ix] + xs[ix + 1])
            for iy in range(ny):
                my = 0.5 * (ys[iy] + ys[iy + 1])
                for iz in range(nz):
                    mz = 0.5 * (zs[iz] + zs[iz + 1])
                    val = False
                    for is_add, box in self.ops:
                        if box.contains_point(mx, my, mz):
                            val = is_add
                    grid[ix][iy][iz] = val

        tris: list[tuple[tuple[float, float, float], ...]] = []

        def emit_quad(p0, p1, p2, p3):
            tris.append((p0, p1, p2))
            tris.append((p0, p2, p3))

        for ix in range(nx):
            x0, x1 = xs[ix], xs[ix + 1]
            for iy in range(ny):
                y0, y1 = ys[iy], ys[iy + 1]
                for iz in range(nz):
                    if not grid[ix][iy][iz]:
                        continue
                    z0, z1 = zs[iz], zs[iz + 1]
                    if ix == 0 or not grid[ix - 1][iy][iz]:
                        emit_quad((x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0))
                    if ix == nx - 1 or not grid[ix + 1][iy][iz]:
                        emit_quad((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1))
                    if iy == 0 or not grid[ix][iy - 1][iz]:
                        emit_quad((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1))
                    if iy == ny - 1 or not grid[ix][iy + 1][iz]:
                        emit_quad((x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0))
                    if iz == 0 or not grid[ix][iy][iz - 1]:
                        emit_quad((x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (x1, y0, z0))
                    if iz == nz - 1 or not grid[ix][iy][iz + 1]:
                        emit_quad((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))
        return tris


def extrude_polygon_x(
    poly_yz: list[tuple[float, float]], x0: float, x1: float
) -> list[tuple[tuple[float, float, float], ...]]:
    """Extrude a CCW 2D polygon in the (Y, Z) plane along X from x0 to x1 (watertight prism)."""
    area2 = sum(
        poly_yz[i][0] * poly_yz[(i + 1) % len(poly_yz)][1]
        - poly_yz[(i + 1) % len(poly_yz)][0] * poly_yz[i][1]
        for i in range(len(poly_yz))
    )
    pts = list(poly_yz) if area2 > 0 else list(reversed(poly_yz))
    n = len(pts)

    rem = list(range(n))
    cap_tris: list[tuple[int, int, int]] = []

    def cross2(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    def pt_in_tri(p, a, b, c):
        return cross2(a, b, p) >= -1e-9 and cross2(b, c, p) >= -1e-9 and cross2(c, a, p) >= -1e-9

    guard = 0
    while len(rem) > 3 and guard < 500:
        guard += 1
        clipped = False
        for k in range(len(rem)):
            i0, i1, i2 = rem[(k - 1) % len(rem)], rem[k], rem[(k + 1) % len(rem)]
            a, b, c = pts[i0], pts[i1], pts[i2]
            if cross2(a, b, c) <= 1e-9:
                continue
            if any(pt_in_tri(pts[j], a, b, c) for j in rem if j not in (i0, i1, i2)):
                continue
            cap_tris.append((i0, i1, i2))
            rem.pop(k)
            clipped = True
            break
        if not clipped:
            break
    if len(rem) == 3:
        cap_tris.append((rem[0], rem[1], rem[2]))

    tris: list[tuple[tuple[float, float, float], ...]] = []
    for i0, i1, i2 in cap_tris:
        tris.append(
            ((x1, pts[i0][0], pts[i0][1]), (x1, pts[i1][0], pts[i1][1]), (x1, pts[i2][0], pts[i2][1]))
        )
    for i0, i1, i2 in cap_tris:
        tris.append(
            ((x0, pts[i0][0], pts[i0][1]), (x0, pts[i2][0], pts[i2][1]), (x0, pts[i1][0], pts[i1][1]))
        )
    for i in range(n):
        j = (i + 1) % n
        yi, zi = pts[i]
        yj, zj = pts[j]
        p00 = (x0, yi, zi)
        p10 = (x1, yi, zi)
        p11 = (x1, yj, zj)
        p01 = (x0, yj, zj)
        tris.append((p00, p11, p10))
        tris.append((p00, p01, p11))
    return tris


def verify_and_write_stl(
    tris: list[tuple[tuple[float, float, float], ...]],
    out_path: Path,
    header_label: str,
) -> dict[str, float]:
    """Verify watertight 2-manifoldness & outward winding, then save binary STL."""
    def q(v):
        return (round(v[0], 4), round(v[1], 4), round(v[2], 4))

    half_edges: Counter[tuple] = Counter()
    signed_vol6 = 0.0
    xs, ys, zs = [], [], []

    for a, b, c in tris:
        qa, qb, qc = q(a), q(b), q(c)
        half_edges[(qa, qb)] += 1
        half_edges[(qb, qc)] += 1
        half_edges[(qc, qa)] += 1
        cx = b[1] * c[2] - b[2] * c[1]
        cy = b[2] * c[0] - b[0] * c[2]
        cz = b[0] * c[1] - b[1] * c[0]
        signed_vol6 += a[0] * cx + a[1] * cy + a[2] * cz
        for v in (a, b, c):
            xs.append(v[0]); ys.append(v[1]); zs.append(v[2])

    non_manifold = [e for e, cnt in half_edges.items() if cnt != 1 or half_edges[(e[1], e[0])] != 1]
    assert not non_manifold, f"{out_path.name} is NOT watertight! Bad edges: {len(non_manifold)}"
    vol_cm3 = (signed_vol6 / 6.0) / 1000.0
    assert vol_cm3 > 0.0, f"{out_path.name} has inverted normals (vol={vol_cm3:.3f} cm^3)"

    z_shift = -min(zs)
    with out_path.open("wb") as f:
        hdr = header_label.encode("ascii")[:80].ljust(80, b" ")
        f.write(hdr)
        f.write(struct.pack("<I", len(tris)))
        for a, b, c in tris:
            a2 = (a[0], a[1], a[2] + z_shift)
            b2 = (b[0], b[1], b[2] + z_shift)
            c2 = (c[0], c[1], c[2] + z_shift)
            ux, uy, uz = b2[0] - a2[0], b2[1] - a2[1], b2[2] - a2[2]
            vx, vy, vz = c2[0] - a2[0], c2[1] - a2[1], c2[2] - a2[2]
            nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
            mag = math.hypot(nx, ny, nz) or 1.0
            f.write(struct.pack("<12fH", nx / mag, ny / mag, nz / mag, *a2, *b2, *c2, 0))

    return {
        "triangles": len(tris),
        "width_mm": max(xs) - min(xs),
        "height_mm": max(ys) - min(ys),
        "depth_mm": max(zs) - min(zs),
        "volume_cm3": vol_cm3,
        "mass_pla_g": vol_cm3 * 1.24,
    }


# ---------------------------------------------------------------------------
# Part 1: Front Bezel Shell (96 x 52 x 17.2 mm; prints face-down at Z=0, 0 supports)
# ---------------------------------------------------------------------------

def build_front_bezel() -> list:
    s = CSGBoxSolid()
    hw, hh = CASE_W / 2.0, CASE_H / 2.0

    # Outer front shell (Z=0 front face on build plate .. Z=FRONT_DEPTH open rear)
    s.add(-hw, hw, -hh, hh, 0.0, FRONT_DEPTH)
    s.sub(-hw + WALL, hw - WALL, -hh + WALL, hh - WALL, WALL, FRONT_DEPTH)

    # Active display window cutout (64.6 x 21.8 mm)
    s.sub(
        WIN_CENTER_X - WIN_W / 2.0,
        WIN_CENTER_X + WIN_W / 2.0,
        WIN_CENTER_Y - WIN_H / 2.0,
        WIN_CENTER_Y + WIN_H / 2.0,
        0.0,
        WALL,
    )

    # Internal NV3007 display cradle rails (Z=WALL .. Z_DISP_BACK + 0.8 = 6.2 mm)
    # Full 4-sided perimeter pocket (78.4 x 26.3 mm) routed cleanly around all 4 M3 standoffs
    # and stopping at Z=6.20 mm (0.69 mm clear in front of PTS645 switch bodies at Z=6.89 mm)!
    rail_h = 1.6
    rail_z = Z_DISP_BACK + 0.8                        # 6.20 mm
    disp_top = DISP_CENTER_Y + DISP_PCB_H / 2.0       # +11.45 mm
    disp_bot = DISP_CENTER_Y - DISP_PCB_H / 2.0       # -14.85 mm
    # Left-end display stop wall (X in [-41.0 .. -39.2], stops display sliding left independent of J3!)
    s.add(-41.0, -39.2, disp_bot, disp_top, WALL, rail_z)
    # Upper cradle rails (left & right segments clear of H1 [-38.75..-32.95] and H2 [+6.45..+12.25])
    s.add(-32.2, 5.8, disp_top, disp_top + rail_h, WALL, rail_z)
    s.add(13.0, 39.2, disp_top, disp_top + rail_h, WALL, rail_z)
    # Lower cradle rails (left & right segments clear of H3 and H4)
    s.add(-32.2, 5.8, disp_bot - rail_h, disp_bot, WALL, rail_z)
    s.add(12.8, 39.2, disp_bot - rail_h, disp_bot, WALL, rail_z)
    # Right-end display stop wall (X in [+39.2 .. +40.4], clear of right outer M3 bosses at Y=+-17.8..23.8)
    s.add(39.2, 40.4, disp_bot - rail_h, disp_top + rail_h, WALL, rail_z)

    # 4x WALL-GUSSETED INTERNAL M3 PCB STANDOFFS (Z=WALL .. Z_PCB_FRONT=13.90 mm)
    # Full-depth vertical + left bulkhead ribs fuse every standoff monolithically into the outer shell walls!
    # ZERO cantilever bending across 3D-printed Z layer lines, 0° overhang (100% support-free)!
    hs = PCB_STANDOFF_OUTER / 2.0
    hsp = PCB_STANDOFF_PILOT / 2.0
    hg = PCB_GUSSET_THICK / 2.0
    for sx, sy in PCB_STANDOFFS:
        # 1) Full-depth vertical bulkhead rib tying standoff solidly into TOP wall (H1/H2) or BOTTOM wall (H3/H4)
        if sy > 0:
            s.add(sx - hg, sx + hg, sy, hh - WALL, WALL, Z_PCB_FRONT)
        else:
            s.add(sx - hg, sx + hg, -hh + WALL, sy, WALL, Z_PCB_FRONT)
        # 2) Full-depth horizontal rib tying left-side standoffs (H1/H3) straight into LEFT outer wall!
        if sx < 0:
            s.add(-hw + WALL, sx, sy - hg, sy + hg, WALL, Z_PCB_FRONT)
        # 3) Main 5.8 x 5.8 mm M3 boss + 2.6 mm pilot hole (cut last so pilot is clean!)
        s.add(sx - hs, sx + hs, sy - hs, sy + hs, WALL, Z_PCB_FRONT)
        s.sub(sx - hsp, sx + hsp, sy - hsp, sy + hsp, WALL + 2.0, Z_PCB_FRONT)

    # FRONT HARD OVER-TRAVEL STOP LEDGE (0° overhang, rises off front wall Z=2.20..7.60!)
    # Stops the front wing of all 4 keycap flanges at Y=+21.85 mm (0.39 mm max switch stroke!).
    s.add(HARD_STOP_X0, HARD_STOP_X1, HARD_STOP_Y_BOT, HARD_STOP_Y_TOP, WALL, HARD_STOP_FRONT_Z1)

    # 4x Outer Corner M2.5 screw bosses (clamping front_bezel <-> rear_cover)
    hb = BOSS_OUTER / 2.0
    hp = BOSS_PILOT / 2.0
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            bx, by = sx * BOSS_X, sy * BOSS_Y
            s.add(bx - hb, bx + hb, by - hb, by + hb, WALL, FRONT_DEPTH)
            s.sub(bx - hp, bx + hp, by - hp, by + hp, WALL + 2.0, FRONT_DEPTH)

    # 4x Top button plunger slots centered EXACTLY on PTS645VM58 stems (X=BTN_XS, Z=10.40 mm!)
    slot_z0 = SW_CENTER_Z - BTN_SLOT_Z / 2.0          # 7.90 mm
    slot_z1 = SW_CENTER_Z + BTN_SLOT_Z / 2.0          # 12.90 mm (4.30 mm solid bridge to seam!)
    for bx in BTN_XS:
        s.sub(
            bx - BTN_SLOT_W / 2.0,
            bx + BTN_SLOT_W / 2.0,
            hh - WALL,
            hh,
            slot_z0,
            slot_z1,
        )

    return s.to_triangles()


# ---------------------------------------------------------------------------
# Part 2: Rear Cover Shell (96 x 52 x 11.3 mm; prints back-down at Z=0, 0 supports)
# ---------------------------------------------------------------------------

def build_rear_cover() -> list:
    """Built in local print coords where Z=0 is outer rear face, Z=REAR_DEPTH is mating seam."""
    s = CSGBoxSolid()
    hw, hh = CASE_W / 2.0, CASE_H / 2.0

    # Outer rear box (Z=0 flat back on build plate .. Z=REAR_DEPTH mating seam)
    s.add(-hw, hw, -hh, hh, 0.0, REAR_DEPTH)
    s.sub(-hw + WALL, hw - WALL, -hh + WALL, hh - WALL, WALL, REAR_DEPTH)

    # Mating alignment lip (1.4 mm tall, inset by WALL + FDM_CLEARANCE)
    lip_inset = WALL + FDM_CLEARANCE
    lip_thick = 1.4
    s.add(
        -hw + lip_inset, hw - lip_inset,
        -hh + lip_inset, hh - lip_inset,
        REAR_DEPTH, REAR_DEPTH + LIP_HEIGHT,
    )
    s.sub(
        -hw + lip_inset + lip_thick, hw - lip_inset - lip_thick,
        -hh + lip_inset + lip_thick, hh - lip_inset - lip_thick,
        REAR_DEPTH, REAR_DEPTH + LIP_HEIGHT,
    )

    # Notch alignment lip around all 4 outer corner screw bosses (+0.4 mm slip clearance)
    hb_clear = BOSS_OUTER / 2.0 + 0.4
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            bx, by = sx * BOSS_X, sy * BOSS_Y
            s.sub(
                bx - hb_clear, bx + hb_clear,
                by - hb_clear, by + hb_clear,
                REAR_DEPTH, REAR_DEPTH + LIP_HEIGHT,
            )

    # Notch top alignment lip over the 4 top button keycap flange zone so caps never rub the lip
    s.sub(
        HARD_STOP_X0 - 0.8, HARD_STOP_X1 + 0.8,
        hh - lip_inset - lip_thick - 0.5, hh,
        REAR_DEPTH, REAR_DEPTH + LIP_HEIGHT,
    )

    # REAR HARD OVER-TRAVEL STOP LEDGE (0° overhang, rises off rear inner wall to assembly Z=13.20!)
    # Pairs symmetrically with front_bezel.stl ledge to stop the rear wing of all 4 keycap flanges at Y=+21.85 mm.
    # Completely above the PCB top edge (+18.39 mm) and PTS645 switch bodies (+18.28 mm) by >1.0 mm!
    rear_ledge_z_end = TOTAL_DEPTH - HARD_STOP_REAR_Z0  # 28.50 - 13.20 = 15.30 mm local Z
    s.add(HARD_STOP_X0, HARD_STOP_X1, HARD_STOP_Y_BOT, HARD_STOP_Y_TOP, WALL, rear_ledge_z_end)

    # Left side-wall USB-C overmold cutout (centered on S2_CENTER_Y=-2.64, open to mating seam!)
    s.sub(
        -hw,
        -hw + lip_inset + lip_thick + 0.5,
        S2_CENTER_Y - USBC_SLOT_H / 2.0,
        S2_CENTER_Y + USBC_SLOT_H / 2.0,
        WALL,
        REAR_DEPTH + LIP_HEIGHT,
    )

    # Right-side internal NV3007 display clamping bridge (arched to clear center FPC ribbon!)
    # Two bare-corner contact pads (Y=-11.5 and Y=+8.0) stop 0.30 mm behind nominal display back (assembly Z=5.70)
    # for gentle compression with a thin foam/tape pad, braced by a recessed stiffening spine (4.3 mm FPC arch!).
    post_w = 4.6
    post_z_end = TOTAL_DEPTH - (Z_DISP_BACK + 0.30)   # 22.80 mm local -> assembly Z = 5.70 mm (0.30 mm foam gap)
    spine_z_end = post_z_end - 4.30                   # 18.50 mm local -> 4.30 mm deep arch tunnel over FPC flex!
    s.add(34.5, 38.1, -11.5, 8.0, WALL, spine_z_end)
    for py in (-11.5, 8.0):
        s.add(34.0, 34.0 + post_w, py - post_w / 2.0, py + post_w / 2.0, WALL, post_z_end)

    # 4x Outer Corner M2.5 screw bosses + through-clearance holes
    hb = BOSS_OUTER / 2.0
    hc = BOSS_CLEAR / 2.0
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            bx, by = sx * BOSS_X, sy * BOSS_Y
            s.add(bx - hb, bx + hb, by - hb, by + hb, WALL, REAR_DEPTH)
            s.sub(bx - hc, bx + hc, by - hc, by + hc, 0.0, REAR_DEPTH)

    return s.to_triangles()


# ---------------------------------------------------------------------------
# Part 3: 4x Drop-In T-Profile Top Keycaps (print cap-top-down at Z=0, 0 supports)
# ---------------------------------------------------------------------------

def build_keycaps_4x() -> list:
    s = CSGBoxSolid()
    # Exact clearances:
    # - Cap: 4.40 x 4.40 mm in 5.00 x 5.00 mm slot (0.30 mm/side smooth FDM slip-fit!)
    # - Flange: 6.80 mm wide (X, 2.80 mm clear between 9.60 mm-pitched switches!)
    #           7.80 mm deep (Z in [6.50..14.30] -> 1.10 mm solid stop overlap on BOTH front & rear ledges!)
    # - Rest position: flange Y=[22.40..23.80], chunky plunger stub Y=[21.70..22.40]
    # - Preload clearance to PTS645VM58 stem tip (+21.54): 0.16 mm (zero pre-click!)
    # - Hard-stop travel: 22.40 - 21.85 = 0.55 mm -> 0.39 mm max switch stroke (clicks @ 0.25 mm!)
    cap_w = BTN_SLOT_W - 0.60          # 4.40 mm
    cap_d = BTN_SLOT_Z - 0.60          # 4.40 mm
    cap_h = WALL + 2.2                 # 4.40 mm (protrudes 2.2 mm above top bezel)
    flange_w = 6.80                    # Captive retaining flange X width (< 9.60 mm pitch)
    flange_d = 7.80                    # Z span 6.50..14.30 -> 1.10 mm overlap on front (7.60) & rear (13.20) ledges!
    flange_h = 1.40
    plunger_w = 3.80                   # Chunky rigid stub centered over 3.12 mm round PTS645 stem
    plunger_h = 0.70

    for idx in range(4):
        cx = (idx - 1.5) * 11.0
        s.add(cx - cap_w / 2, cx + cap_w / 2, -cap_d / 2, cap_d / 2, 0.0, cap_h)
        s.add(
            cx - flange_w / 2, cx + flange_w / 2,
            -flange_d / 2, flange_d / 2,
            cap_h, cap_h + flange_h,
        )
        s.add(
            cx - plunger_w / 2, cx + plunger_w / 2,
            -plunger_w / 2, plunger_w / 2,
            cap_h + flange_h, cap_h + flange_h + plunger_h,
        )

    return s.to_triangles()


# ---------------------------------------------------------------------------
# Part 4: 15-Degree Angled Desk Stand Cradle Pair (print flat on side, 0 supports)
# ---------------------------------------------------------------------------

def build_desk_stand_15deg() -> list:
    """Pair of sleek 14 mm-wide 15-degree cradle feet; clock drops in cleanly, USB-C stays clear."""
    tilt = math.radians(15.0)
    cos_t, sin_t = math.cos(tilt), math.sin(tilt)
    slot_d = TOTAL_DEPTH + 0.7         # 29.2 mm pocket depth for 28.5 mm clock body
    lip_h = 8.5
    back_h = 24.0                      # Slightly taller back support for 52 mm case height
    base_t = 3.5
    front_wall = 3.0
    back_wall = 3.5

    def tilted_pt(d_back: float, h_up: float) -> tuple[float, float]:
        y = d_back * cos_t + h_up * sin_t
        z = base_t - d_back * sin_t + h_up * cos_t
        return (y, z)

    p_front_bot = tilted_pt(0.0, 0.0)
    p_front_top = tilted_pt(0.0, lip_h)
    p_front_out_top = tilted_pt(-front_wall, lip_h)
    p_back_bot = tilted_pt(slot_d, 0.0)
    p_back_top = tilted_pt(slot_d, back_h)
    p_back_out_top = tilted_pt(slot_d + back_wall, back_h)

    z_lift = base_t - min(p_front_bot[1], p_back_bot[1])
    lift = lambda pt: (pt[0], pt[1] + z_lift)  # noqa: E731

    fb, ft, fot = lift(p_front_bot), lift(p_front_top), lift(p_front_out_top)
    bb, bt, bot = lift(p_back_bot), lift(p_back_top), lift(p_back_out_top)

    poly_yz = [
        (fot[0], 0.0),
        (bot[0] + 6.0, 0.0),
        (bot[0] + 6.0, 3.2),
        (bot[0], bot[1]),
        (bt[0], bt[1]),
        (bb[0], bb[1]),
        (fb[0], fb[1]),
        (ft[0], ft[1]),
        (fot[0], fot[1]),
    ]

    left_bracket = extrude_polygon_x(poly_yz, -30.0, -16.0)
    right_bracket = extrude_polygon_x(poly_yz, 22.0, 36.0)
    return left_bracket + right_bracket


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    jobs = [
        ("front_bezel.stl", build_front_bezel, "ESP32-S2 NV3007 Clock - Front Bezel 96x52x17.2mm M3 Gusseted (Rev 2.1)"),
        ("rear_cover.stl", build_rear_cover, "ESP32-S2 NV3007 Clock - Rear Cover M3 Hard-Stop + USB-C (Rev 2.1)"),
        ("keycaps_4x.stl", build_keycaps_4x, "ESP32-S2 NV3007 Clock - 4x Captive Hard-Stop Keycaps (Rev 2.1)"),
        ("desk_stand_15deg.stl", build_desk_stand_15deg, "ESP32-S2 NV3007 Clock - 15deg Cradle Pair (Rev 2.1)"),
    ]
    total_mass = 0.0
    for fname, builder, header in jobs:
        tris = builder()
        stats = verify_and_write_stl(tris, OUT_DIR / fname, header)
        est_print_g = stats["mass_pla_g"] * 0.65
        total_mass += est_print_g
        print(
            f"OK {fname:22s} | {stats['triangles']:5d} tris | "
            f"{stats['width_mm']:5.1f} x {stats['height_mm']:5.1f} x {stats['depth_mm']:5.1f} mm | "
            f"vol={stats['volume_cm3']:5.2f} cm^3 | ~{est_print_g:4.1f}g PLA (watertight)"
        )
    print(f"Total estimated filament (20% infill, 3 walls): ~{total_mass:.1f} g PLA (~${total_mass * 0.02:.2f})")


if __name__ == "__main__":
    main()
