import os, sys, json, math, glob
sys.path.append(os.path.expanduser("~/workspace/pylib"))
OUT = os.path.expanduser("~/workspace/karlancer/phoenix-statue/final")
outlines = json.load(open(os.path.join(OUT, "outlines.json")))
info = json.load(open(os.path.join(OUT, "parts_info.json")))

# --------------------------------------------------------------- 3DM
import rhino3dm as r
import trimesh
model = r.File3dm()
try:
    model.Settings.ModelUnitSystem = r.UnitSystem.Millimeters
except Exception as e:
    print("units", e)
poly_parts = ("13_beak", "14", "17")
for name in sorted(k for k in info if not k.startswith("_")):
    layer = r.Layer(); layer.Name = name
    model.Layers.Add(layer); li = len(model.Layers) - 1
    attr = r.ObjectAttributes(); attr.Name = name; attr.LayerIndex = li
    if name in outlines:
        pts2 = outlines[name]
        t = info[name]["thickness"]; yc = info[name]["y_center"] or 0
        yf = yc + t / 2
        pts = [r.Point3d(x, yf, z) for x, z in pts2] + [r.Point3d(pts2[0][0], yf, pts2[0][1])]
        deg = 1 if name.startswith(poly_parts) else 3
        curve = r.NurbsCurve.CreateControlPointCurve(pts, deg)
        ext = r.Extrusion.Create(curve, t, True)
        if ext:
            model.Objects.AddExtrusion(ext, attr)
            # editable profile curve on its own layer
            pattr = r.ObjectAttributes(); pattr.Name = name + "_profile"; pattr.LayerIndex = li
            model.Objects.AddCurve(curve, pattr)
            continue
    # mesh fallback for revolved / spherical / hardware parts
    m = trimesh.load(os.path.join(OUT, "STL_parts", name + ".stl"))
    if hasattr(m, "geometry"):
        m = trimesh.util.concatenate(list(m.geometry.values()))
    mesh = r.Mesh()
    for v in m.vertices:
        mesh.Vertices.Add(float(v[0]), float(v[1]), float(v[2]))
    for f in m.faces:
        mesh.Faces.AddFace(int(f[0]), int(f[1]), int(f[2]))
    mesh.Normals.ComputeNormals()
    model.Objects.AddMesh(mesh, attr)
path3dm = os.path.join(OUT, "Phoenix_Statue.3dm")
print("3dm write", model.Write(path3dm, 7), os.path.getsize(path3dm))

# --------------------------------------------------------------- DXF (laser cutting layout)
import ezdxf
from ezdxf import units

def catmull(pts, samples=10):
    """Closed Catmull-Rom sampling through outline points."""
    out = []
    n = len(pts)
    for i in range(n):
        p0, p1, p2, p3 = pts[i-1], pts[i], pts[(i+1) % n], pts[(i+2) % n]
        for j in range(samples):
            t = j / samples; t2, t3 = t*t, t*t*t
            out.append(tuple(0.5*((2*p1[k]) + (-p0[k]+p2[k])*t +
                             (2*p0[k]-5*p1[k]+4*p2[k]-p3[k])*t2 +
                             (-p0[k]+3*p1[k]-3*p2[k]+p3[k])*t3) for k in range(2)))
    return out

HOLES = {"07_main_crescent": [(-12, 84)], "10_body": [(-12, 84), (6, 100)],
         "12_head": [(30, 118)], "16_front_wing": [(6, 100)],
         "17b_tail_feather_2": [(-37, 63)], "05_outer_ring": [(0, 52), (-37, 63)]}

doc = ezdxf.new("R2010"); doc.units = units.MM
doc.layers.add("CUT", color=1); doc.layers.add("HOLES", color=5)
doc.layers.add("LABEL", color=3); doc.layers.add("NOTE", color=7)
msp = doc.modelspace()
# shelf packing on a 700 x 500 sheet area
items = []
for name, pts in outlines.items():
    xs = [p[0] for p in pts]; zs = [p[1] for p in pts]
    items.append((name, pts, min(xs), min(zs), max(xs)-min(xs), max(zs)-min(zs)))
items.sort(key=lambda it: -it[5])
x_cur, y_cur, row_h = 0, 0, 0
for name, pts, minx, minz, w, h in items:
    if x_cur + w > 700:
        x_cur = 0; y_cur += row_h + 18; row_h = 0
    ox, oy = x_cur - minx, y_cur - minz
    poly = pts if name.startswith(poly_parts) else catmull(pts, 8)
    msp.add_lwpolyline([(px+ox, pz+oy) for px, pz in poly], close=True,
                       dxfattribs={"layer": "CUT"})
    for hx, hz in HOLES.get(name, []):
        msp.add_circle((hx+ox, hz+oy), 2.25, dxfattribs={"layer": "HOLES"})
    t = info[name]["thickness"]
    msp.add_text(f"{name}  t={t}mm  x{max(1, round(t/3))} layers of 3mm",
                 dxfattribs={"layer": "LABEL", "height": 4}).set_placement((x_cur, y_cur + h + 3))
    x_cur += w + 14; row_h = max(row_h, h)
# ring (true arcs) + discs, placed below the packed rows
ry = y_cur + row_h + 30
cx, cy = 75, ry + 72
for rad in (70, 61):
    msp.add_arc((cx, cy), rad, start_angle=-122, end_angle=74,
                dxfattribs={"layer": "CUT"})
for ang in (74, -122):
    a = math.radians(ang)
    msp.add_line((cx+61*math.cos(a), cy+61*math.sin(a)),
                 (cx+70*math.cos(a), cy+70*math.sin(a)), dxfattribs={"layer": "CUT"})
for hx, hz in HOLES["05_outer_ring"]:
    msp.add_circle((cx+hx, cy+hz-118), 2.25, dxfattribs={"layer": "HOLES"})
msp.add_text("05_outer_ring  t=8mm  x3 layers of 3mm (or cast)",
             dxfattribs={"layer": "LABEL", "height": 4}).set_placement((cx-70, cy+76))
msp.add_circle((cx+190, cy), 6.8, dxfattribs={"layer": "CUT"})
msp.add_text("15_sun_disc d=13.6 t=5", dxfattribs={"layer": "LABEL", "height": 4}).set_placement((cx+175, cy+14))
msp.add_circle((cx+300, cy), 45, dxfattribs={"layer": "CUT"})
msp.add_text("01b_base_bottom_plate d=90 t=2", dxfattribs={"layer": "LABEL", "height": 4}).set_placement((cx+250, cy+50))
notes = ["PHOENIX STATUE - LASER CUTTING LAYOUT - units mm - brass sheet 3 mm",
         "CUT = outer profile, HOLES = M4 clearance d=4.5, LABEL = part / thickness / stacked layers",
         "Apply kerf compensation of your machine; keep min bridge 1.5 mm; deburr before stacking.",
         "Cast parts (base, column, body, breast, spheres) are NOT in this file - see STEP/STL."]
for i, s in enumerate(notes):
    msp.add_text(s, dxfattribs={"layer": "NOTE", "height": 5}).set_placement((0, ry + 165 + i*8))
doc.saveas(os.path.join(OUT, "Phoenix_Statue_laser_cut.dxf"))
print("dxf done, sheet height approx", ry + 200)
