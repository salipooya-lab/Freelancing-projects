#!/usr/bin/env python3
"""Parametric reconstruction of the patinated bronze phoenix statue.

Units: mm. X = left/right, Y = depth (front +), Z = up.
Reference: bird circumscribed (outer ring) diameter = 140 mm, ring centre Z=118.
All flat parts are true solids with real thickness, layered in Y and joined
with M4 pins/screws so the statue can be sand-cast in brass piece by piece,
or laser-cut from 3 mm brass sheet and stacked (see DXF).
"""
import math, os, json, sys
sys.path.insert(0, os.path.expanduser("~/workspace/pylib"))
from build123d import *

OUT = os.path.expanduser("~/workspace/karlancer/phoenix-statue/final")
os.makedirs(os.path.join(OUT, "STL_parts"), exist_ok=True)

PARTS = {}      # name -> solid
META = {}       # name -> dict(fa, t, y, kind, outline)
ORDER = []

def register(name, solid, fa, kind, t=None, y=None, outline=None):
    solid.label = name
    PARTS[name] = solid
    META[name] = dict(fa=fa, kind=kind, t=t, y=y, outline=outline)
    ORDER.append(name)
    return solid

def plate(pts, y, t, relief=0.0):
    """Extruded closed spline outline (x,z) centred at depth y, thickness t."""
    def one(p, yy, tt):
        with BuildPart() as bp:
            with BuildSketch(Plane.XZ.offset(-(yy + tt / 2))):
                with BuildLine():
                    Spline(*p, periodic=True)
                make_face()
            extrude(amount=tt)
        return bp.part
    s = one(pts, y, t)
    if relief > 0:
        cx = sum(p[0] for p in pts) / len(pts)
        cz = sum(p[1] for p in pts) / len(pts)
        inner = [(cx + (x - cx) * 0.88, cz + (z - cz) * 0.88) for x, z in pts]
        s = s + one(inner, y + t / 2 + relief / 2 - 0.4, relief)
    return s

def plate_poly(pts, y, t):
    with BuildPart() as bp:
        with BuildSketch(Plane.XZ.offset(-(y + t / 2))):
            Polygon(*pts)
        extrude(amount=t)
    return bp.part

def cyl_y(r, y0, y1, x, z):
    """Cylinder with axis along Y."""
    c = Solid.make_cylinder(r, y1 - y0, Plane((x, y0, z), (1, 0, 0), (0, 1, 0)))
    return c

def cyl_z(r, z0, z1, x=0, y=0):
    return Solid.make_cylinder(r, z1 - z0, Plane((x, y, z0)))

def cone_z(r1, r2, z0, z1, x=0, y=0):
    return Solid.make_cone(r1, r2, z1 - z0, Plane((x, y, z0)))

def ellipsoid(cx, cy, cz, rx, ry, rz):
    return Pos(cx, cy, cz) * scale(Sphere(1), by=(rx, ry, rz))

def hole_y(solid, x, z, d=4.5, y0=-30, y1=30):
    return solid - cyl_y(d / 2, y0, y1, x, z)

# ---------------------------------------------------------------- base
base_lower = cyl_z(50, 0, 7) + cone_z(50, 45, 7, 10) - cyl_z(45, -1, 6)
base_lower = base_lower + Pos(0, 0, 8.5) * Torus(46.5, 1.7)
register("01_base_lower", base_lower, "پایه زیرین", "cast", t=10)
base_upper = cyl_z(38, 10, 15) + cone_z(38, 33.5, 15, 18) - cyl_z(33, 9, 14)
register("01b_base_bottom_plate", cyl_z(45, 0, 2), "صفحه زیر پایه", "laser", t=2)
base_upper = base_upper + Pos(0, 0, 16.5) * Torus(35.5, 1.5)
register("02_base_upper", base_upper, "پایه میانی پله‌ای", "cast", t=8)
column = (cone_z(16, 10, 18, 27) + cyl_z(9.5, 27, 32)
          + cone_z(9.5, 6.5, 32, 44) + cyl_z(10.5, 44, 47))
column = column + Pos(0, 0, 33) * Torus(9.8, 2.0) + Pos(0, 0, 24) * Torus(12.5, 1.8)
register("03_column", column, "ستون پایه", "cast")
# saddle block that clamps the ring bottom, bolted through (M4 pin at z=52)
saddle = cyl_z(9.5, 45, 56)
saddle = saddle - cyl_y(2.25, -12, 12, 0, 52)
# groove for the ring (ring is 9 wide radially, 8 thick)
with BuildPart() as bp:
    Box(11, 8.6, 16, align=(Align.CENTER, Align.CENTER, Align.MIN))
saddle = saddle - (Pos(0, 0, 47) * bp.part)
register("04_saddle_bracket", saddle, "براکت اتصال قوس به ستون", "cast")

# ---------------------------------------------------------------- outer ring
with BuildPart() as bp:
    with BuildSketch(Plane.XZ.offset(-4)):
        Circle(70)
        Circle(61, mode=Mode.SUBTRACT)
        pts = [(0, 0)] + [(82 * math.cos(math.radians(a)), 82 * math.sin(math.radians(a)))
                          for a in range(74, 239, 3)]
        Polygon(*pts, mode=Mode.SUBTRACT)
    extrude(amount=8)
ring = Pos(0, 0, 118) * bp.part
ring = hole_y(ring, 0, 52)                 # saddle bolt
ring = hole_y(ring, -37, 63)               # tail pin
register("05_outer_ring", ring, "قوس بیرونی (دایره مبنا Ø۱۴۰)", "cast/laser", t=8, y=0)

# ---------------------------------------------------------------- crescents / flames
rear = [(0, 204), (-20, 188), (-38, 158), (-50, 120), (-48, 88), (-34, 68),
        (-12, 60), (-20, 80), (-28, 112), (-26, 148), (-14, 180)]
register("06_rear_crescent", plate(rear, -7.5, 5), "هلال پشتی بال", "cast/laser", t=5, y=-7.5, outline=rear)

main = [(6, 214), (-12, 196), (-30, 166), (-42, 128), (-40, 94), (-24, 70),
        (-2, 62), (-10, 82), (-18, 116), (-16, 152), (-4, 186)]
s = hole_y(plate(main, -2, 6, relief=1.6), -12, 84)
register("07_main_crescent", s, "هلال اصلی بال", "cast/laser", t=6, y=-2, outline=main)

band = [(9, 206), (-4, 188), (-20, 158), (-27, 122), (-23, 92), (-10, 72),
        (-8, 94), (-12, 124), (-8, 156), (2, 184)]
register("08_crescent_band", plate(band, 2.5, 4), "نوار میانی هلال", "cast/laser", t=4, y=2.5, outline=band)

inner = [(18, 187), (20, 160), (18, 132), (12, 108), (2, 96), (3, 120),
         (6, 150), (11, 172)]
register("09_inner_flame", plate(inner, -3, 5, relief=1.4), "شعله/هلال داخلی", "cast/laser", t=5, y=-3, outline=inner)

# ---------------------------------------------------------------- body & head
body = [(34, 108), (29, 88), (13, 76), (-8, 74), (-24, 83), (-29, 97),
        (-17, 110), (4, 116), (24, 115)]
s = plate(body, 1, 12, relief=2.0) + ellipsoid(2, 3, 94, 27, 6, 17)
s = hole_y(s, -12, 84); s = hole_y(s, 6, 100)
register("10_body", s, "بدنه پرنده", "cast", t=12, y=1, outline=body)

breast = [(40, 120), (35, 133), (23, 138), (11, 133), (7, 121), (11, 108),
          (23, 103), (35, 107)]
register("11_breast", plate(breast, 3, 13) + ellipsoid(23, 4, 121, 14, 5.5, 14), "سینه و گردن", "cast", t=13, y=3, outline=breast)

head = [(10, 134), (24, 140), (38, 133), (44, 122), (38, 109), (24, 105),
        (12, 111), (8, 124)]
brow = [(12, 128), (26, 132), (40, 126), (30, 121.5), (17, 122.5)]
cheek = [(14, 116), (28, 120), (40, 114), (29, 106.5), (18, 108.5)]
s = plate(head, 8.5, 6) + plate(brow, 12, 2.6) + plate(cheek, 11.4, 2.2)
s = s + plate_poly([(16, 119.5), (44, 118.8), (44, 117.2), (16, 117.8)], 12.6, 1.8)
s = hole_y(s, 30, 118)
register("12_head", s, "سر", "cast/laser", t=6, y=8.5, outline=head)

beak = [(38, 126), (52, 118.5), (39, 110), (34, 118)]
beak_upper = [(37, 127), (52, 118.5), (38, 115.5), (33, 121)]
beak_lower = [(38, 115.5), (49, 115.8), (38, 109.5), (34, 112.5)]
register("13_beak", plate_poly(beak_upper, 8.5, 7) + plate_poly(beak_lower, 8, 6), "منقار", "cast/laser", t=7, y=8.5, outline=beak)

# crest feathers: four tapered blades sweeping back from the head
crest_tips = [(6, 142), (7, 137), (9, 132), (12, 128)]
for i, (tx, tz) in enumerate(crest_tips):
    bx, bz = 35 - i * 2, 137 - i * 3
    dx, dz = tx - bx, tz - bz
    L = math.hypot(dx, dz); nx, nz = -dz / L * 3.8, dx / L * 3.8
    pts = [(bx + nx, bz + nz), (tx, tz), (bx - nx, bz - nz),
           (bx - dx * 0.25, bz - dz * 0.25)]
    register(f"14{chr(97+i)}_crest_feather_{i+1}", plate_poly(pts, 9 + i * 1.7, 3.2),
             f"پر تاج {i+1}", "cast/laser", t=3.2, y=9 + i * 1.7, outline=pts)

# sun disc behind head
register("15_sun_disc", cyl_y(6.8, -5, 0, 33, 131), "دیسک خورشیدی پشت سر", "cast/laser", t=5, y=-2.5)

# front wing + feather relief
wing = [(32, 100), (24, 86), (6, 77), (-16, 79), (-29, 90), (-22, 103),
        (2, 110), (24, 108)]
s = plate(wing, 8, 5, relief=1.8)
for gi in range(3):
    gz = 90 + gi * 6
    strip = [(-26, gz), (22, gz + 13), (24, gz + 15.2), (-24, gz + 2.2)]
    s = s + plate_poly(strip, 11.2, 1.7)
s = hole_y(s, 6, 100)
register("16_front_wing", s, "بال جلویی", "cast/laser", t=5, y=8, outline=wing)

# tail feathers: four long tapered bars crossing the ring to lower-left
tail_tips = [(-62, 55), (-64, 63), (-60, 71), (-53, 79)]
for i, (tx, tz) in enumerate(tail_tips):
    bx, bz = 9 - i * 2, 101 - i * 3
    dx, dz = tx - bx, tz - bz
    L = math.hypot(dx, dz); nx, nz = -dz / L * 3.2, dx / L * 3.2
    pts = [(bx + nx, bz + nz), (tx + nx * 0.4, tz + nz * 0.4),
           (tx - nx * 0.4, tz - nz * 0.4), (bx - nx, bz - nz)]
    s = plate_poly(pts, 8 + i * 1.8, 3.6)
    ridge = [(bx, bz + 0.9), (tx + 6, tz + 2.6), (tx + 6, tz + 1.2), (bx, bz - 0.9)]
    s = s + plate_poly(ridge, 10.4 + i * 1.8, 1.5)
    if i == 1:
        s = hole_y(s, -37, 63)
    register(f"17{chr(97+i)}_tail_feather_{i+1}", s, f"پر دم {i+1}",
             "cast/laser", t=3.6, y=8 + i * 1.8, outline=pts)

# eye: pearl sphere + brass bezel ring, pinned through head
eye = Pos(30, 14.2, 118) * Sphere(2.2)
register("18_eye_pearl", eye, "چشم (گوی مرواریدی)", "cast")
bezel = Pos(30, 13.0, 118) * Rot(90, 0, 0) * Torus(3.2, 1.0)
register("19_eye_bezel", bezel, "قاب چشم", "cast")

# decorative spheres on rear stems (floating in the image -> stemmed for casting)
spheres = [(24.7, 144.5, 3.3), (29.8, 150.3, 1.9), (20.3, 152.5, 1.6), (21.0, 157.6, 1.7)]
for i, (x, z, r) in enumerate(spheres):
    stem = cyl_y(1.15, -6, 0, x, z)
    ball = Pos(x, 1.5, z) * Sphere(r)
    register(f"20{chr(97+i)}_decor_sphere_{i+1}", stem + ball,
             f"گوی تزئینی {i+1} با پایه", "cast")

# connector pins (M4) with heads
pins = [(0, 52, -9, 9), (-37, 63, -6, 12), (-12, 84, -8, 10),
        (6, 100, -6, 13), (30, 118, 2, 13)]
for i, (x, z, y0, y1) in enumerate(pins):
    pin = cyl_y(2.0, y0, y1, x, z) + cyl_y(2.9, y0 - 2.2, y0, x, z)
    register(f"21{chr(97+i)}_pin_M4_{i+1}", pin, f"پین/پیچ اتصال M4 شماره {i+1}", "hardware")

# ---------------------------------------------------------------- exports
assembly = Compound(children=[PARTS[n] for n in ORDER])
assembly.label = "Phoenix_Statue_Assembly"
export_step(assembly, os.path.join(OUT, "Phoenix_Statue.step"))
for n in ORDER:
    export_stl(PARTS[n], os.path.join(OUT, "STL_parts", n + ".stl"))
export_stl(assembly, os.path.join(OUT, "Phoenix_Statue_assembly.stl"))

info = {}
for n in ORDER:
    bb = PARTS[n].bounding_box()
    info[n] = dict(fa=META[n]["fa"], kind=META[n]["kind"], thickness=META[n]["t"],
                   y_center=META[n]["y"],
                   size_mm=[round(bb.max.X - bb.min.X, 1), round(bb.max.Y - bb.min.Y, 1),
                            round(bb.max.Z - bb.min.Z, 1)],
                   volume_cm3=round(PARTS[n].volume / 1000, 2),
                   valid=bool(PARTS[n].is_valid))
bb = assembly.bounding_box()
info["_assembly"] = dict(size_mm=[round(bb.max.X - bb.min.X, 1), round(bb.max.Y - bb.min.Y, 1),
                                  round(bb.max.Z - bb.min.Z, 1)],
                         volume_cm3=round(sum(PARTS[n].volume for n in ORDER) / 1000, 1),
                         brass_mass_kg=round(sum(PARTS[n].volume for n in ORDER) * 8.5e-6, 2))
with open(os.path.join(OUT, "parts_info.json"), "w", encoding="utf-8") as f:
    json.dump(info, f, ensure_ascii=False, indent=1)
# outlines for DXF / drawings
with open(os.path.join(OUT, "outlines.json"), "w", encoding="utf-8") as f:
    json.dump({n: META[n]["outline"] for n in ORDER if META[n]["outline"]}, f)
print(json.dumps(info["_assembly"], ensure_ascii=False))
print("parts:", len(ORDER), "all valid:", all(info[n]["valid"] for n in ORDER))
for n in ORDER:
    print(n, info[n]["size_mm"], info[n]["volume_cm3"])
