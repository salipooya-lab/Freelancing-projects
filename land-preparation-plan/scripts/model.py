# Planning model: geometry (meters), land uses, streets, units, zones, floors
import math, sys, os
sys.path.insert(0, os.path.dirname(__file__))
from geom import BOUNDARY, BLOCKS, SQUARES, CIRCLE
from shapely.geometry import Polygon, LineString, Point, box, MultiPolygon
from shapely.ops import unary_union, split
from shapely import affinity

S = 0.75          # m per image pixel (assumption)
X0, Y0 = 19, 812  # image origin -> world (0,0)

def P(x, y):
    return ((x - X0) * S, (Y0 - y) * S)

def poly_px(pts):
    return Polygon([P(*p) for p in pts])

def line_px(pts):
    return LineString([P(*p) for p in pts])

SITE = poly_px(BOUNDARY)

# ---------------- streets ----------------
W_COL, W_LOC, W_PED = 14.0, 10.0, 6.0
STREETS = [  # (id, class, width, px-centerline, name)
 ('K1', 'COL', W_COL, [(648, 40), (648, 330)], 'جمع‌کننده شمالی'),
 ('K2', 'COL', W_COL, [(648, 300), (975, 300)], 'جمع‌کننده شرقی'),
 ('K3', 'COL', W_COL, [(694, 300), (694, 613)], 'جمع‌کننده مرکزی'),
 ('K4', 'COL', W_COL, [(524, 408), (355, 408)], 'جمع‌کننده غربی'),
 ('K5', 'COL', W_COL, [(513, 408), (513, 546)], 'جمع‌کننده میانی'),
 ('K6', 'COL', W_COL, [(140, 556.5), (466, 556.5), (466, 546), (694, 546)], 'جمع‌کننده جنوبی'),
 ('L1', 'LOC', W_LOC, [(582, 55), (582, 340)], ''),
 ('L2', 'LOC', W_LOC, [(582, 330), (648, 330)], ''),
 ('L3', 'LOC', W_LOC, [(366.5, 125), (366.5, 408)], ''),
 ('L6', 'LOC', W_LOC, [(268, 160), (268, 431)], ''),
 ('L7', 'LOC', W_LOC, [(355, 408), (355, 431), (210, 431), (210, 493), (100, 493)], ''),
 ('L8', 'LOC', W_LOC, [(30, 354.5), (168, 354.5)], 'بن‌بست'),
 ('L9', 'LOC', W_LOC, [(719.5, 30), (719.5, 179)], ''),
 ('L10', 'LOC', W_LOC, [(719.5, 179), (990, 179)], ''),
 ('L13', 'LOC', W_LOC, [(694, 500), (910, 500)], ''),
 ('L14', 'LOC', W_LOC, [(809, 500), (809, 613)], ''),
 ('L15', 'LOC', W_LOC, [(466, 556.5), (466, 606), (694, 606)], ''),
 ('L16', 'LOC', W_LOC, [(694, 613), (880, 613)], ''),
 ('L17', 'LOC', W_LOC, [(375, 556.5), (375, 664)], 'بن‌بست'),
 ('P1', 'PED', W_PED, [(375, 664), (860, 664)], 'پیاده‌راه'),
 ('P2', 'PED', W_PED, [(645, 664), (645, 790)], 'پیاده‌راه'),
 ('P3', 'PED', W_PED, [(450.5, 463), (450.5, 546)], 'پیاده‌راه'),
 ('P4', 'PED', W_PED, [(280.5, 493), (280.5, 559)], 'پیاده‌راه'),
 ('P5', 'PED', W_PED, [(757.5, 425), (757.5, 500)], 'پیاده‌راه'),
]
RING_C = P(571, 389)
RING_R = 51 * S           # centerline radius
CUL_DE_SACS = [P(168, 354.5), P(375, 664)]  # dead-end points (L8 end, L17 end at ped)

def street_polys():
    out = {}
    for sid, cls, w, pts, nm in STREETS:
        g = line_px(pts).buffer(w / 2, cap_style=2, join_style=2, mitre_limit=3)
        out[sid] = (cls, w, g.intersection(SITE), line_px(pts).intersection(SITE), nm)
    ring = Point(RING_C).buffer(RING_R + W_LOC / 2, 128).difference(Point(RING_C).buffer(CIRCLE[2] * S, 128))
    ringline = Point(RING_C).buffer(RING_R, 128).exterior
    out['R0'] = ('LOC', W_LOC, ring, ringline, 'میدان‌گرد')
    return out

# ---------------- parcels & land uses ----------------
USES = {  # code: (name, rgb, ref range per capita)
 'RES': ('مسکونی', (255, 236, 140), '-'),
 'COM': ('تجاری - خدماتی', (226, 64, 64), '1 - 2'),
 'EDK': ('آموزشی (کودکستان)', (120, 170, 240), '0.5 - 1'),
 'EDP': ('آموزشی (دبستان)', (70, 130, 225), '1.5 - 2.5'),
 'EDS': ('آموزشی (دبیرستان)', (40, 90, 190), '1 - 1.5'),
 'REL': ('مذهبی', (40, 150, 130), '0.5 - 1'),
 'CUL': ('فرهنگی', (160, 100, 200), '0.2 - 0.5'),
 'HEA': ('درمانی - بهداشتی', (240, 120, 180), '0.3 - 0.5'),
 'SPO': ('ورزشی', (150, 205, 60), '1 - 2'),
 'GRN': ('فضای سبز عمومی (پارک)', (60, 165, 70), '4 - 7'),
 'PLY': ('فضای بازی کودکان', (140, 215, 130), '0.3 - 0.5'),
 'SQR': ('میدان و مرکز محله', (195, 230, 175), '-'),
 'ADM': ('اداری - انتظامی', (150, 150, 150), '0.2 - 0.5'),
 'UTL': ('تأسیسات و تجهیزات شهری', (170, 110, 60), '0.2 - 0.5'),
 'PRK': ('پارکینگ عمومی', (200, 200, 215), '0.5 - 1'),
 'OPN': ('فضای باز و حریم سبز', (228, 243, 218), '-'),
 'COL': ('معبر جمع‌کننده (۱۴ متری)', (205, 205, 205), '-'),
 'LOC': ('معبر محلی دسترسی (۱۰ متری)', (232, 232, 232), '-'),
 'PED': ('پیاده‌راه (۶ متری)', (250, 222, 180), '-'),
}
USE_ORDER = ['RES', 'COM', 'EDK', 'EDP', 'EDS', 'REL', 'CUL', 'HEA', 'SPO', 'GRN', 'PLY', 'SQR',
             'ADM', 'UTL', 'PRK', 'OPN', 'COL', 'LOC', 'PED']

def bx(x0, y0, x1, y1):
    return poly_px([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])

# residential zone/floors: zone -> (floors, coverage)
ZONES = {'R1': ('تراکم کم', 4, 0.60), 'R2': ('تراکم متوسط', 5, 0.60), 'R3': ('تراکم زیاد', 7, 0.50)}
GFA_PER_CAPITA = 36.0   # m2 gross floor per person (household 3.3, ~120 m2 per dwelling)
HH_SIZE = 3.3

def parcels():
    """list of dict(id, use, poly, zone, floors, note)"""
    B = {k: poly_px(v) for k, v in BLOCKS.items()}
    out = []
    def add(pid, use, g, zone=None, floors=None, note=''):
        if zone:
            floors = ZONES[zone][1]
        out.append(dict(id=pid, use=use, poly=g, zone=zone, floors=floors, note=note))
    # B0 split: vertical arm north part culture, south part mosque, rest residential
    b0a = B['B0'].intersection(bx(661, 76, 700, 140)); b0b = B['B0'].intersection(bx(661, 140, 700, 201))
    add('B0-1', 'CUL', b0a, floors=2, note='فرهنگسرا و کتابخانه محله')
    add('B0-2', 'REL', b0b, floors=2, note='مسجد محله')
    add('B0-3', 'RES', B['B0'].difference(b0a).difference(b0b), zone='R3')
    add('B1', 'SPO', B['B1'], floors=1, note='مجموعه ورزشی محله (زمین چندمنظوره + سالن)')
    add('B2', 'COM', B['B2'], floors=3, note='راسته تجاری - خدماتی محله')
    add('B3', 'RES', B['B3'], zone='R2')
    add('B4', 'EDP', B['B4'], floors=2, note='دبستان واحد همسایگی ۱')
    add('B5', 'RES', B['B5'], zone='R2')
    add('B6', 'RES', B['B6'], zone='R1')
    b7l = B['B7'].intersection(bx(217, 371, 258, 420))
    add('B7-1', 'RES', B['B7'].difference(b7l), zone='R1')
    add('B7-2', 'HEA', b7l, floors=2, note='خانه بهداشت / داروخانه')
    add('B8', 'RES', B['B8'], zone='R3')
    add('B9', 'RES', B['B9'], zone='R3')
    b10v = B['B10'].intersection(bx(600, 340, 690, 492))
    b10w = B['B10'].intersection(bx(520, 492, 600, 535))
    b10e = B['B10'].difference(b10v).difference(b10w)
    add('B10-1', 'COM', b10v, floors=3, note='مرکز تجاری محله (رو به میدان)')
    add('B10-2', 'HEA', b10w, floors=2, note='مرکز بهداشتی - درمانی محله')
    add('B10-3', 'ADM', b10e, floors=2, note='پاسگاه انتظامی و دفتر خدمات شهری')
    add('B11', 'EDK', B['B11'], floors=1, note='کودکستان و پیش‌دبستانی واحد ۱')
    add('B12', 'EDP', B['B12'], floors=2, note='دبستان واحد همسایگی ۲')
    add('B13', 'EDS', B['B13'], floors=2, note='دبیرستان (متوسطه اول و دوم) محله')
    add('B14', 'EDK', B['B14'], floors=1, note='کودکستان و پیش‌دبستانی واحد ۲')
    add('B15', 'RES', B['B15'], zone='R3')
    add('B16', 'REL', B['B16'], floors=2, note='مسجد واحد همسایگی ۲')
    add('B17', 'RES', B['B17'], zone='R2')
    add('B18', 'RES', B['B18'], zone='R2')
    add('B19', 'COM', B['B19'], floors=2, note='تجاری روزانه واحد ۲')
    add('B20', 'PRK', B['B20'], floors=0, note='پارکینگ عمومی هم‌سطح')
    add('B21', 'UTL', B['B21'], floors=1, note='پست برق / تأسیسات')
    add('B22', 'RES', B['B22'], zone='R2')
    add('B23', 'RES', B['B23'], zone='R2')
    # squares & circle
    sq_use = {'S1': ('EDP', 'حیاط دبستان'), 'S2': ('EDK', 'حیاط کودکستان'), 'S3': ('PLY', 'زمین بازی کودکان'),
              'S4': ('PLY', 'زمین بازی کودکان'), 'S5': ('PLY', 'زمین بازی کودکان')}
    for k, (x0, y0, x1, y1) in SQUARES.items():
        u, n = sq_use[k]
        add(k, u, bx(x0, y0, x1, y1), floors=0, note=n)
    add('C1', 'SQR', Point(P(CIRCLE[0], CIRCLE[1])).buffer(CIRCLE[2] * S, 128), floors=0, note='میدان مرکز محله')
    return out

def division_line():
    pts = [P(*p) for p in [(90, 493), (210, 493), (210, 431), (355, 431), (355, 408), (523.7, 408)]]
    cx, cy = 571, 389; r = 51
    a0 = math.atan2(408 - cy, 523.7 - cx); a1 = math.atan2(339.2 - cy, 582 - cx) + 2 * math.pi
    for i in range(1, 40):
        a = a0 + (a1 - a0) * i / 40
        pts.append(P(cx + r * math.cos(a), cy + r * math.sin(a)))
    pts += [P(*p) for p in [(582, 339.2), (582, 330), (648, 330), (648, 300), (985, 300)]]
    return LineString(pts)

def units():
    parts = split(SITE, division_line())
    parts = sorted(parts.geoms, key=lambda g: -g.centroid.y)
    return {'U1': parts[0], 'U2': parts[1]}   # U1 north, U2 south

def build():
    st = street_polys()
    pc = parcels()
    U = units()
    built = unary_union([p['poly'] for p in pc])
    roads = unary_union([v[2] for v in st.values()])
    # check overlaps
    issues = []
    for p in pc:
        ov = p['poly'].intersection(roads).area
        if ov > 0.5 and p['id'] != 'C1':
            issues.append((p['id'], round(ov, 1)))
    # leftover open space
    left = SITE.difference(built).difference(roads)
    geoms = list(left.geoms) if hasattr(left, 'geoms') else [left]
    k = 0
    for g in geoms:
        if g.area < 1:
            continue
        k += 1
        use = 'GRN' if g.area >= 1500 else 'OPN'
        pc.append(dict(id='G%d' % k, use=use, poly=g, zone=None, floors=0,
                       note='پارک محله' if use == 'GRN' else ''))
    # street pieces as land use
    srows = []
    done = None
    for sid in sorted(st, key=lambda s: order(st[s][0])):
        cls, w, g, cl, nm = st[sid]
        g2 = g if done is None else g.difference(done)
        done = g if done is None else done.union(g)
        srows.append(dict(id=sid, use=cls, poly=g2, width=w, line=cl, name=nm))
    return dict(parcels=pc, streets=srows, units=U, issues=issues, roads=roads, st=st)

def order(cls):
    return {'COL': 0, 'LOC': 1, 'PED': 2}[cls]

def assign_unit(g, U):
    return {u: g.intersection(U[u]) for u in U}

def stats(M):
    """areas per use per unit, residential capacity, population"""
    U = M['units']
    A = {u: {c: 0.0 for c in USE_ORDER} for u in ['U1', 'U2', 'ALL']}
    cap = {u: dict(gfa=0.0, pop=0.0, area=0.0) for u in ['U1', 'U2', 'ALL']}
    zone_area = {u: {z: 0.0 for z in ZONES} for u in ['U1', 'U2', 'ALL']}
    items = M['parcels'] + M['streets']
    for it in items:
        for u, g in assign_unit(it['poly'], U).items():
            a = g.area
            A[u][it['use']] += a; A['ALL'][it['use']] += a
            if it['use'] == 'RES':
                z = it['zone']; fl, cov = ZONES[z][1], ZONES[z][2]
                gfa = a * cov * fl
                for uu in (u, 'ALL'):
                    cap[uu]['gfa'] += gfa; cap[uu]['area'] += a
                    zone_area[uu][z] += a
    for u in cap:
        cap[u]['pop'] = cap[u]['gfa'] / GFA_PER_CAPITA
    # rounded design population
    pop = {u: int(round(cap[u]['pop'] / 50.0) * 50) for u in ['U1', 'U2']}
    pop['ALL'] = pop['U1'] + pop['U2']
    return A, cap, pop, zone_area

if __name__ == '__main__':
    M = build()
    print('overlap issues:', M['issues'])
    A, cap, pop, za = stats(M)
    for u in ['U1', 'U2', 'ALL']:
        tot = sum(A[u].values())
        print(u, 'total', round(tot), 'site' if u == 'ALL' else '', round(SITE.area), 'pop', pop[u], 'cap', round(cap[u]['pop']))
        for c in USE_ORDER:
            print('  %-4s %9.0f  %5.1f%%  %6.2f' % (c, A[u][c], 100 * A[u][c] / tot, A[u][c] / pop[u]))
