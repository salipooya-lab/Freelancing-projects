# Planning model v2 — geometry from the employer's DWG «پارسل بندی» (metres), standards from the employer's references
import math, sys, os, json
sys.path.insert(0, os.path.dirname(__file__))
from geom import SQUARES, CIRCLE
from shapely.geometry import Polygon, LineString, Point
from shapely.ops import unary_union, split

_HERE = os.path.dirname(os.path.abspath(__file__))
_AF = json.load(open(os.path.join(_HERE, 'affine.json')))   # employer image px -> DWG metres (only for the plaza circle)
_DW = json.load(open(os.path.join(_HERE, 'poly_A.json')))    # DWG: site boundary (layer zamin_2) + polygonized parcel lines

def P(x, y):   # employer image pixel -> DWG metres
    cx, cy = _AF['cx'], _AF['cy']
    return (cx[0] * x + cx[1] * y + cx[2], cy[0] * x + cy[1] * y + cy[2])

SITE = Polygon(_DW['boundary']).buffer(0)
_ALL = [Polygon(c).buffer(0) for c in _DW['parcels']]
def _is_square(g):
    return any(Point(P((a + c) / 2, (b + d) / 2)).within(g) for (a, b, c, d) in SQUARES.values())
EMP_SQUARES = sorted([g for g in _ALL if _is_square(g)], key=lambda g: (-g.centroid.y, g.centroid.x))
EMP_LOTS = [g for g in _ALL if not _is_square(g)]
EMP_BLOCKS = sorted(list(unary_union(EMP_LOTS).geoms), key=lambda b: (-round(b.centroid.y / 40), b.centroid.x))
BLOCK_ID = {('D%d' % (i + 1)): b for i, b in enumerate(EMP_BLOCKS)}
def lots_of(bid):
    b = BLOCK_ID[bid]
    return sorted([l for l in EMP_LOTS if l.representative_point().within(b)], key=lambda l: (-round(l.centroid.y), l.centroid.x))

PLAZA_C = P(CIRCLE[0], CIRCLE[1])
PLAZA_R = CIRCLE[2] * abs(_AF['cx'][0])     # ~31.8 m (circle from employer's sketch; not in the DWG)

# ---------------- street network (centrelines in metres) ----------------
# widths: collector 18 m (12 carriageway + 2x3 sidewalk), local 10 m (5.5 + 2x2.25) — «کتاب شبکه ارتباطی در طراحی شهری»
# (مأخذ: سازمان ترافیک تهران), pedestrian / shared 6 m.
W_COL, W_LOC, W_PED = 18.0, 10.0, 6.0
STREETS = [  # (id, class, width, centreline, name)
 ('K1', 'COL', W_COL, [(437.0, 338.5), (468.0, 376.0), (730.0, 376.0)], 'جمع‌کننده شمال‌شرقی'),
 ('K2', 'COL', W_COL, [(380.0, 298.25), (196.0, 298.25)], 'جمع‌کننده غربی'),
 ('K3', 'COL', W_COL, [(229.0, 189.85), (330.0, 189.85), (338.0, 199.5), (498.5, 199.5)], 'جمع‌کننده جنوبی'),
 ('L17', 'LOC', W_LOC, [(100.0, 191.95), (229.0, 191.95)], ''),
 ('L1', 'LOC', W_LOC, [(466.0, 570.0), (466.0, 376.0)], ''),
 ('L2', 'LOC', W_LOC, [(307.7, 520.0), (307.7, 357.0), (392.0, 357.0), (400.0, 348.0)], ''),
 ('L3', 'LOC', W_LOC, [(265.5, 520.0), (265.5, 298.25)], ''),
 ('L4', 'LOC', W_LOC, [(193.5, 480.0), (193.5, 298.25)], ''),
 ('L5', 'LOC', W_LOC, [(196.0, 298.25), (196.0, 282.0), (156.0, 282.0), (156.0, 236.6), (60.0, 236.6)], ''),
 ('L7', 'LOC', W_LOC, [(270.6, 189.85), (270.6, 80.0)], ''),
 ('L8', 'LOC', W_LOC, [(270.6, 116.7), (389.3, 116.7), (389.3, 156.6), (498.5, 156.6)], ''),
 ('L9', 'LOC', W_LOC, [(498.5, 156.6), (498.5, 376.0)], ''),
 ('L10', 'LOC', W_LOC, [(498.5, 232.5), (680.0, 232.5)], ''),
 ('L11', 'LOC', W_LOC, [(544.4, 232.5), (544.4, 278.2), (680.0, 278.2)], ''),
 ('L13', 'LOC', W_LOC, [(640.0, 100.0), (464.0, 100.0), (464.0, 30.0)], ''),
 ('L14', 'LOC', W_LOC, [(253.0, 298.25), (253.0, 251.7), (325.4, 251.7), (325.4, 199.5)], ''),
 ('L15', 'LOC', W_LOC, [(522.0, 580.0), (522.0, 462.7), (720.0, 462.7)], ''),
 ('L16', 'LOC', W_LOC, [(369.2, 199.5), (369.2, 265.0), (385.0, 282.0)], ''),
 ('P1', 'PED', W_PED, [(389.3, 114.8), (464.0, 114.8)], 'پیاده‌راه'),
 ('P2', 'PED', W_PED, [(580.55, 156.6), (580.55, 232.5)], 'پیاده‌راه'),
 ('P3', 'PED', W_PED, [(418.0, 349.0), (418.0, 560.0)], 'محور پیاده و سبز'),
 ('P4', 'PED', W_PED, [(202.0, 189.85), (202.0, 236.6)], 'پیاده‌راه'),
 ('P5', 'PED', W_PED, [(596.5, 278.2), (596.5, 376.0)], 'پیاده‌راه'),
]
RING_C = PLAZA_C
RING_R = PLAZA_R + W_LOC / 2      # ring centreline
CUL_DE_SACS = []

_LOTS_U = unary_union(EMP_LOTS + EMP_SQUARES)

def street_polys():
    out = {}
    for sid, cls, w, pts, nm in STREETS:
        ln = LineString(pts)
        g = ln.buffer(w / 2, cap_style=2, join_style=2, mitre_limit=3)
        out[sid] = (cls, w, g.intersection(SITE).difference(_LOTS_U), ln.intersection(SITE), nm)
    ring = Point(RING_C).buffer(RING_R + W_LOC / 2, 128).difference(Point(RING_C).buffer(PLAZA_R, 128))
    out['R0'] = ('LOC', W_LOC, ring, Point(RING_C).buffer(RING_R, 128).exterior, 'میدان مرکز محله')
    return out

# ---------------- land uses (12 categories of the employer's table) ----------------
USES = {
 'RES': ('مسکونی', (255, 236, 140)),
 'COM': ('تجاری-خدماتی', (226, 64, 64)),
 'EDU': ('آموزشی', (80, 140, 230)),
 'HEA': ('درمانی', (240, 120, 180)),
 'SPO': ('ورزشی', (150, 205, 60)),
 'REL': ('مذهبی', (40, 150, 130)),
 'CUL': ('فرهنگی و هنری', (160, 100, 200)),
 'UTL': ('تأسیسات شهری', (170, 110, 60)),
 'EQP': ('تجهیزات شهری', (120, 120, 120)),
 'TOU': ('تفریحی-گردشگری', (255, 160, 60)),
 'GRN': ('پارک و فضای سبز', (60, 165, 70)),
 'ROAD': ('شبکه معابر', (220, 220, 220)),
 'PRK': ('پارکینگ', (200, 200, 215)),
 'STN': ('ایستگاه حمل‌ونقل عمومی', (90, 90, 160)),
}
USE_ORDER = ['RES', 'COM', 'EDU', 'HEA', 'SPO', 'REL', 'CUL', 'UTL', 'EQP', 'TOU', 'GRN', 'ROAD', 'PRK', 'STN']
ACTIVITY = {  # «نام فعالیت» column, as in the employer's table
 'RES': 'ویلایی، مجتمع‌ها، آپارتمان‌ها، خوابگاه‌های دانشجویی و...',
 'COM': 'خرید روزانه، دفاتر، پاساژها، مجتمع تجاری و...',
 'EDU': 'مهدکودک، دبستان',
 'HEA': 'درمانگاه، مراکز بهداشت، داروخانه',
 'SPO': 'محوطه‌ها و زمین‌های ورزشی و تأسیسات مربوطه',
 'REL': 'مساجد، حسینیه، فاطمیه‌ها و...',
 'CUL': 'کتابخانه، کانون پرورش فکری کودکان، قرائت‌خانه و...',
 'UTL': 'سرویس بهداشتی عمومی، تأسیسات مربوط به گاز، آب، برق، تلفن، فاضلاب و...',
 'EQP': 'ایستگاه‌های جمع‌آوری زباله، آتش‌نشانی، میدان میوه و تره‌بار، جایگاه سوخت بنزین و CNG و...',
 'TOU': 'مسافرخانه، مهمان‌پذیر و مهمان‌سراها، هتل آپارتمان، متل و...',
 'GRN': 'پارک محله‌ای، بوستان کودک',
 'ROAD': 'شبکه معابر (معابر، حریم راه‌ها، مسیرهای پیاده و دوچرخه و...)',
 'PRK': 'پارکینگ‌های عمومی (مکانیزه، طبقاتی، محوطه‌ای، حاشیه‌ای)',
 'STN': 'ایستگاه‌های حمل‌ونقل عمومی (اتوبوس، مترو، تاکسی و...)',
}
# مصوبه شورای عالی شهرسازی و معماری ۱۳۸۹ — جدول شماره ۳ سرانه‌ها، ستون شهرهای بیش از ۱٬۰۰۰٬۰۰۰ نفر (سرانه کل شهر)
STD_1389 = {'RES': '≥ ۲۵', 'COM': '≥ ۳٫۵', 'EDU': '۲ تا ۵', 'HEA': '۱٫۲ تا ۲', 'SPO': '۱٫۲ تا ۲', 'REL': '≥ ۰٫۷۵',
            'CUL': '۱٫۲ تا ۲٫۵', 'UTL': '۱ تا ۱٫۵', 'EQP': '≥ ۰٫۵', 'TOU': '۰٫۲ تا ۰٫۷۵', 'GRN': '≥ ۸', 'TRN': '≥ ۲۰'}

# residential sub-zones — employer's table «نگاره ۴-۵ مشخصات زیر پهنه‌ها»:
# code -> (name, max floors, coverage, dwellings/ha, min lot m2, suitable street width)
ZONES = {
 'R111': ('مسکونی تراکم خیلی کم', 3, 0.50, 80, 250, '۱۲ تا ۳۲'),
 'R112': ('مسکونی تراکم کم', 4, 0.50, 80, 350, '۱۲ تا ۳۲'),
 'R121': ('مسکونی تراکم متوسط', 5, 0.40, 200, 480, '۱۶ تا ۳۲'),
 'R122': ('مسکونی تراکم متوسط رو به بالا', 6, 0.40, 150, 300, '۱۶ تا ۳۲'),
 'R133': ('مسکونی تراکم زیاد', 9, 0.30, 165, 400, '۲۰ تا ۳۵'),
}
ZONE_ORDER = ['R111', 'R112', 'R121', 'R122', 'R133']
DOWNGRADE = {'R121': 'R122', 'R112': 'R111'}   # if a lot is smaller than the zone's minimum lot size
HH_SIZE = 4.5        # employer's «جدول ۱- تقسیمات کالبدی پیشنهادی»: each dwelling = one household of 4.5 persons
DEFAULT_COV = 0.5    # coverage of service buildings

# programme: lot index = order of lots_of(bid) (north->south, west->east); 'rest' = all other lots
PROGRAM = {
 'D1': {0: ('RES', 'R133'), 1: ('RES', 'R133'), 2: ('RES', 'R133'), 3: ('SPO', 1, 'مجموعه ورزشی محله - زمین چندمنظوره'),
        4: ('RES', 'R133'), 5: ('SPO', 2, 'مجموعه ورزشی محله - سالن سرپوشیده')},
 'D2': {'rest': ('COM', 2, 'راسته تجاری - خدماتی محله (محور پیاده)')},
 'D3': {4: ('REL', 2, 'مسجد محله'), 12: ('CUL', 2, 'فرهنگسرا و کتابخانه محله'), 'rest': ('RES', 'R122')},
 'D4': {0: ('HEA', 2, 'خانه بهداشت و داروخانه - واحد ۱'), 'rest': ('RES', 'R112')},
 'D5': {'rest': ('RES', 'R121')},
 'D6': {'rest': ('EDU', 2, 'دبستان واحد همسایگی ۱')},
 'D7': {7: ('CUL', 2, 'خانه فرهنگ و قرائت‌خانه واحد ۱'), 'rest': ('RES', 'R121')},
 'D8': {'rest': ('RES', 'R122')},
 'D9': {'rest': ('RES', 'R122')},
 'D10': {1: ('EDU', 1, 'مهدکودک واحد همسایگی ۱'), 'rest': ('RES', 'R112')},
 'D11': {0: ('UTL', 1, 'پست برق و ایستگاه تنظیم فشار گاز'), 1: ('EQP', 1, 'ایستگاه جمع‌آوری پسماند - واحد ۱')},
 'D12': {'rest': ('EDU', 2, 'دبستان واحد همسایگی ۲')},
 'D13': {'rest': ('REL', 2, 'مسجد و حسینیه واحد همسایگی ۲')},
 'D14': {'rest': ('HEA', 2, 'درمانگاه و مرکز بهداشت محله')},
 'D15': {0: ('COM', 3, 'مرکز تجاری - خدماتی محله (رو به میدان)'), 1: ('TOU', 4, 'مهمان‌پذیر / هتل آپارتمان محله'),
         2: ('CUL', 2, 'کانون پرورش فکری کودکان'), 'rest': ('COM', 2, 'واحدهای تجاری - خدماتی')},
 'D16': {'rest': ('EQP', 1, 'ایستگاه آتش‌نشانی محله')},
 'D17': {'rest': ('EDU', 1, 'مهدکودک واحد همسایگی ۲')},
 'D18': {'rest': ('RES', 'R121')},
 'D19': {'rest': ('RES', 'R121')},
 'D20': {'rest': ('SPO', 1, 'زمین ورزشی واحد همسایگی ۲')},
 'D21': {'rest': ('RES', 'R121')},
 'D22': {'rest': ('RES', 'R121')},
 'D23': {'rest': ('COM', 2, 'راسته تجاری روزانه واحد ۲ (کنار جمع‌کننده جنوبی)')},
 'D24': {0: ('STN', 0, 'ایستگاه اتوبوس و تاکسی'), 4: ('PRK', 0, 'پارکینگ عمومی محوطه‌ای'), 5: ('PRK', 0, 'پارکینگ عمومی محوطه‌ای'),
         6: ('PRK', 0, 'پارکینگ عمومی محوطه‌ای'), 'rest': ('RES', 'R112')},
 'D25': {1: ('EQP', 1, 'ایستگاه جمع‌آوری پسماند - واحد ۲'), 2: ('UTL', 1, 'سرویس بهداشتی عمومی و تأسیسات آب'), 0: ('UTL', 1, 'منبع و ایستگاه پمپاژ آب')},
 'D26': {'rest': ('RES', 'R112')},
 'D27': {6: ('UTL', 1, 'پست برق'), 'rest': ('RES', 'R112')},
}

def parcels():
    out = []
    for bid in BLOCK_ID:
        prog = PROGRAM[bid]
        for i, lot in enumerate(lots_of(bid)):
            spec = prog.get(i, prog.get('rest'))
            use = spec[0]
            pid = f'{bid}-{i + 1}'
            if use == 'RES':
                z = spec[1]
                while lot.area < ZONES[z][4] - 1 and z in DOWNGRADE:
                    z = DOWNGRADE[z]
                if lot.area < ZONES[z][4] - 1:
                    print('WARNING lot below min size', pid, round(lot.area), z)
                out.append(dict(id=pid, block=bid, use='RES', poly=lot, zone=z, floors=ZONES[z][1], cov=ZONES[z][2], note=ZONES[z][0]))
            else:
                fl = spec[1]
                cov = 0.0 if fl == 0 else (0.35 if use == 'SPO' else DEFAULT_COV)
                out.append(dict(id=pid, block=bid, use=use, poly=lot, zone=None, floors=fl, cov=cov, note=spec[2]))
    for i, g in enumerate(EMP_SQUARES):
        # the square inside the D6 courtyard becomes the school yard; the others are children's parks
        u, n = ('EDU', 'حیاط دبستان واحد ۱') if g.distance(BLOCK_ID['D6']) < 1 else ('GRN', 'بوستان کودک')
        out.append(dict(id=f'S{i + 1}', block=None, use=u, poly=g, zone=None, floors=0, cov=0.0, note=n))
    out.append(dict(id='C1', block=None, use='GRN', poly=Point(PLAZA_C).buffer(PLAZA_R, 128), zone=None, floors=0, cov=0.0,
                    note='میدان سبز مرکز محله'))
    return out

def division_line():
    cx, cy = RING_C; r = RING_R
    pts = [(40.0, 236.6), (156.0, 236.6), (156.0, 282.0), (196.0, 282.0), (196.0, 298.25)]
    xw = cx - math.sqrt(r * r - (298.25 - cy) ** 2)
    pts.append((xw, 298.25))
    a0 = math.atan2(298.25 - cy, xw - cx)
    a1 = math.atan2(338.5 - cy, 437.0 - cx)
    if a1 > a0: a1 -= 2 * math.pi
    for i in range(1, 40):
        a = a0 + (a1 - a0) * i / 40
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    pts += [(437.0, 338.5), (468.0, 376.0), (760.0, 376.0)]
    return LineString(pts)

def units():
    parts = sorted(split(SITE, division_line()).geoms, key=lambda g: -g.centroid.y)
    return {'U1': parts[0], 'U2': unary_union(parts[1:])}

def order(cls):
    return {'COL': 0, 'LOC': 1, 'PED': 2}[cls]

def build():
    st = street_polys()
    pc = parcels()
    U = units()
    roads = unary_union([v[2] for v in st.values()])
    for p in pc:
        if p['id'] == 'C1':
            p['poly'] = p['poly'].difference(roads)
    built = unary_union([p['poly'] for p in pc])
    issues = []
    for p in pc:
        ov = p['poly'].intersection(roads).area
        if ov > 0.5 and p['id'] != 'C1':
            issues.append((p['id'], round(ov, 1)))
    left = SITE.difference(built).difference(roads)
    k = 0
    for g in (list(left.geoms) if hasattr(left, 'geoms') else [left]):
        if g.area < 1:
            continue
        k += 1
        pc.append(dict(id='G%d' % k, block=None, use='GRN', poly=g, zone=None, floors=0, cov=0.0,
                       note='پارک محله' if g.area >= 1500 else 'فضای سبز حاشیه‌ای'))
    srows = []; done = None
    for sid in sorted(st, key=lambda s: order(st[s][0])):
        cls, w, g, cl, nm = st[sid]
        g2 = g if done is None else g.difference(done)
        done = g if done is None else done.union(g)
        srows.append(dict(id=sid, use='ROAD', cls=cls, poly=g2, width=w, line=cl, name=nm))
    return dict(parcels=pc, streets=srows, units=U, issues=issues, roads=roads, st=st)

def unit_of(g, U):
    return 'U1' if g.intersection(U['U1']).area >= g.area / 2 else 'U2'

def stats(M):
    """A: ground area per use; G: total floor area (with floors); DU dwellings; POP; ZA zone areas; ZDU zone dwellings"""
    U = M['units']
    keys = ['U1', 'U2', 'ALL']
    A = {u: {c: 0.0 for c in USE_ORDER} for u in keys}
    G = {u: {c: 0.0 for c in USE_ORDER} for u in keys}
    DU = {u: 0.0 for u in keys}
    ZA = {u: {z: 0.0 for z in ZONES} for u in keys}
    ZDU = {u: {z: 0.0 for z in ZONES} for u in keys}
    for it in M['parcels'] + M['streets']:
        for u in ('U1', 'U2'):
            g = it['poly'].intersection(U[u]); a = g.area
            if a < 1e-6:
                continue
            use = it['use']
            fl = it.get('floors') or 0; cov = it.get('cov') or 0.0
            gfa = a * cov * fl if fl else a          # open uses (park, streets, open parking): ground area
            for uu in (u, 'ALL'):
                A[uu][use] += a; G[uu][use] += gfa
            if use == 'RES':
                z = it['zone']; du = a / 1e4 * ZONES[z][3]
                for uu in (u, 'ALL'):
                    DU[uu] += du; ZA[uu][z] += a; ZDU[uu][z] += du
    POP = {u: int(round(DU[u] * HH_SIZE / 10.0) * 10) for u in ('U1', 'U2')}
    POP['ALL'] = POP['U1'] + POP['U2']
    return A, G, DU, POP, ZA, ZDU

def clearance_report():
    lots = unary_union(EMP_LOTS + EMP_SQUARES + [Point(PLAZA_C).buffer(PLAZA_R)])
    rep = []
    for sid, cls, w, pts, nm in STREETS:
        ln = LineString(pts).intersection(SITE)
        poly = LineString(pts).buffer(w / 2, cap_style=2, join_style=2).intersection(SITE)
        rep.append((sid, w, round(ln.distance(lots) - w / 2, 2), round(poly.intersection(lots).area, 1)))
    return rep

if __name__ == '__main__':
    M = build()
    print('overlap issues:', M['issues'])
    for r in clearance_report(): print(r)
    A, G, DU, POP, ZA, ZDU = stats(M)
    for u in ['U1', 'U2', 'ALL']:
        tot = sum(A[u].values())
        print(u, 'area', round(tot), 'DU', round(DU[u]), 'pop', POP[u])
        for c in USE_ORDER:
            print('  %-4s %9.0f %5.1f%% gfa %9.0f  pc %6.2f' % (c, A[u][c], 100 * A[u][c] / tot, G[u][c], A[u][c] / POP[u]))
    print('site', round(SITE.area))
