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

def PX(pts):
    return [((x - 501) * 0.1461, 118 - (y - 661) * 0.1461) for x, y in pts]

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
        inner = [(cx + (x - cx) * 0.86, cz + (z - cz) * 0.86) for x, z in pts]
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
base_lower = cyl_z(50, 0, 8) + cone_z(50, 46, 8, 12) - cyl_z(45, -1, 7)
base_lower = base_lower + Pos(0, 0, 10) * Torus(47.5, 1.6)
register("01_base_lower", base_lower, "پایه زیرین", "cast", t=9)
base_upper = cyl_z(40, 12, 18) + cone_z(40, 36, 18, 22) - cyl_z(35, 11, 17)
register("01b_base_bottom_plate", cyl_z(45, 0, 2), "صفحه زیر پایه", "laser", t=2)
base_upper = base_upper + Pos(0, 0, 20) * Torus(37.5, 1.5)
register("02_base_upper", base_upper, "پایه میانی پله‌ای", "cast", t=8)
column = (cyl_z(19, 22, 26) + cone_z(17, 9, 26, 38)
          + cone_z(9, 7, 38, 47) + cyl_z(8, 47, 51))
column = column + Pos(0, 0, 26) * Torus(18.5, 1.6)
register("03_column", column, "ستون پایه", "cast")
# saddle block that clamps the ring bottom, bolted through (M4 pin at z=52)
saddle = cyl_z(8, 45, 53)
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
rear = PX([(205,490),(155,610),(130,770),(150,930),(235,1040),(355,1085),(285,955),(228,785),(222,605),(250,505)])
register("06_rear_crescent", plate(rear, -7.5, 5), "هلال پشتی بال", "cast/laser", t=5, y=-7.5, outline=rear)

main = PX([(545,5),(455,110),(360,260),(280,450),(230,660),(235,850),(310,990),(430,1050),(500,960),(455,800),(430,610),(445,400),(500,180)])
s = hole_y(plate(main, -1, 6, relief=1.6), -12, 84)
register("07_main_crescent", s, "هلال اصلی بال", "cast/laser", t=6, y=-2, outline=main)

band = PX([(505,80),(435,215),(388,410),(383,625),(428,835),(505,950),(458,800),(433,600),(448,385),(492,185)])
register("08_crescent_band", plate(band, -4.5, 4), "تیغه داخلی تیره هلال", "cast/laser", t=4, y=-4.5, outline=band)

inner = PX([(625,185),(612,340),(600,500),(615,615),(570,715),(535,695),(520,520),(545,335),(588,232)])
register("09_inner_flame", plate(inner, -3, 5, relief=1.4), "شعله/هلال داخلی", "cast/laser", t=5, y=-3, outline=inner)

# ---------------------------------------------------------------- body & head
body = PX([(760,800),(720,950),(560,1010),(380,980),(300,880),(340,780),(500,725),(660,730)])
s = plate(body, 1, 12, relief=2.0) + ellipsoid(2, 3, 94, 27, 6, 17) + cyl_y(33, -5, 3, 9, 90)
s = hole_y(s, -12, 84); s = hole_y(s, 6, 100)
register("10_body", s, "بدنه پرنده", "cast", t=12, y=1, outline=body)

breast = PX([(640,640),(600,590),(540,600),(510,670),(520,750),(580,790),(640,760)])
register("11_breast", plate(breast, 0, 10) + ellipsoid(11, 1, 116, 12, 5, 13), "سینه و گردن", "cast", t=13, y=3, outline=breast)

head = PX([(620,600),(710,590),(780,640),(775,700),(700,770),(600,760),(555,690),(570,625)])
brow = PX([(560,620),(650,600),(775,650),(660,668),(575,650)])
cheek = PX([(565,655),(660,615),(770,660),(700,740),(650,775),(575,730)])
s = plate(head, 8.5, 6)
s = s + plate_poly([(16, 119.5), (44, 118.8), (44, 117.2), (16, 117.8)], 12.6, 1.8)
s = hole_y(s, 30, 118)
register("12_head", s, "سر", "cast/laser", t=6, y=8.5, outline=head)

beak = PX([(780,630),(855,665),(775,695),(760,660)])
beak_upper = PX([(775,628),(855,665),(770,662),(758,645)])
beak_lower = PX([(770,662),(840,668),(775,698),(760,680)])
beak_cone = Solid.make_cone(6.2, 0.6, 13, Plane((40, 8.5, 117.4), (0, 1, 0), (1, 0, 0)))
register("13_beak", plate_poly(beak_upper, 8.5, 7) + plate_poly(beak_lower, 8, 6) + beak_cone, "منقار", "cast/laser", t=7, y=8.5, outline=beak)

# crest feathers: five wide layered blades sweeping back from the head
crest_polys = [PX(p) for p in [
    [(565,500),(720,605),(710,620),(562,515)],
    [(575,535),(740,620),(730,634),(572,550)],
    [(585,565),(755,635),(745,647),(582,579)],
    [(600,590),(768,648),(758,659),(598,603)],
    [(615,610),(778,660),(769,670),(614,622)],
]]
for i, pts in enumerate(crest_polys):
    register(f"14{chr(97+i)}_crest_feather_{i+1}", plate_poly(pts, 9.5 + i * 1.4, 3.2),
             f"پر تاج {i+1}", "cast/laser", t=3.2, y=9.5 + i * 1.4, outline=pts)

# sun disc behind head
register("15_sun_disc", cyl_y(9.1, -5, 0, 33.5, 131.3), "دیسک خورشیدی پشت سر", "cast/laser", t=5, y=-2.5)

# front wing + feather relief
wing = PX([(330,855),(420,780),(560,735),(680,745),(760,830),(720,940),(560,985),(400,950)])
s = plate(wing, 8, 5, relief=1.8)
for gi in range(3):
        strip = PX([(380, 880 + gi * 28), (640, 790 + gi * 28),
                    (645, 802 + gi * 28), (390, 895 + gi * 28)])
        s = s + plate_poly(strip, 11.2, 1.7)
s = s + plate_poly(PX([(345,825),(520,760),(545,782),(380,852)]), 12.4, 2.2)
s = hole_y(s, 6, 100)
register("16_front_wing", s, "بال جلویی", "cast/laser", t=5, y=8, outline=wing)

wing_inner = PX([(530,850),(620,795),(695,810),(705,875),(645,925),(560,925),(520,890)])
register("16b_wing_inner", plate(wing_inner, 11, 2.0), "مرکز سبز بال", "cast/laser",
         t=2.0, y=11, outline=wing_inner)

# tail feathers: four long tapered bars crossing the ring to lower-left
tail_bars_px = [((560,790),(110,990)), ((540,822),(85,1045)),
                ((520,852),(95,1085)), ((500,882),(130,1125))]
tail_widths = [2.2, 2.0, 2.2, 3.6]
for i, ((bpx, bpy), (tpx, tpy)) in enumerate(tail_bars_px):
    (bx, bz), (tx, tz) = PX([(bpx, bpy), (tpx, tpy)])
    dx, dz = tx - bx, tz - bz
    L = math.hypot(dx, dz); nx, nz = -dz / L * tail_widths[i], dx / L * tail_widths[i]
    pts = [(bx + nx, bz + nz), (tx + nx * 0.4, tz + nz * 0.4),
           (tx - nx * 0.4, tz - nz * 0.4), (bx - nx, bz - nz)]
    s = plate_poly(pts, 8 + i * 1.8, 3.6)
    ridge = [(bx, bz + 0.9), (tx + 6, tz + 2.6), (tx + 6, tz + 1.2), (bx, bz - 0.9)]
    s = s + plate_poly(ridge, 10.4 + i * 1.8, 1.5)
    if i == 2:
        s = hole_y(s, -37, 63)
    register(f"17{chr(97+i)}_tail_feather_{i+1}", s, f"پر دم {i+1}",
             "cast/laser", t=3.6, y=8 + i * 1.8, outline=pts)

# eye: pearl sphere + brass bezel ring, pinned through head
eye = Pos(29.8, 14.6, 117.9) * Sphere(4.1)
register("18_eye_pearl", eye, "چشم (گوی مرواریدی)", "cast")
bezel = Pos(29.8, 13.2, 117.9) * Rot(90, 0, 0) * Torus(4.8, 1.2)
register("19_eye_bezel", bezel, "قاب چشم", "cast")

# decorative spheres on rear stems (floating in the image -> stemmed for casting)
spheres = [(25.4, 144.6, 3.5), (29.8, 151.2, 2.0), (20.3, 153.9, 1.8), (21.8, 159.8, 1.6)]
for i, (x, z, r) in enumerate(spheres):
    stem = cyl_y(1.15, -6, 0, x, z)
    ball = Pos(x, 1.5, z) * Sphere(r)
    register(f"20{chr(97+i)}_decor_sphere_{i+1}", stem + ball,
             f"گوی تزئینی {i+1} با پایه", "cast")

# ring end caps and radial bolts (visible in the reference at both arc ends)
cap_top = Pos(18.5, 0, 181.5) * Rot(0, 16, 0) * Box(11, 9, 7.5)
bolt_top = cyl_z(2.6, 167, 176, 14.5, 0) + cyl_z(3.8, 164.5, 167.5, 14.5, 0)
bolt_low_dir = Vector(-0.53, 0, -0.85)
bolt_low = Solid.make_cylinder(2.6, 9, Plane((-33, 0, 61), (0, 1, 0), (-0.53, 0, -0.85)))
bolt_low_head = Solid.make_cylinder(4.0, 3.5, Plane((-37.5, 0, 53.5), (0, 1, 0), (-0.53, 0, -0.85)))
register("22_ring_end_caps", cap_top + bolt_top + bolt_low + bolt_low_head,
         "کلاهک و پیچ‌های دو سر قوس", "cast")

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
