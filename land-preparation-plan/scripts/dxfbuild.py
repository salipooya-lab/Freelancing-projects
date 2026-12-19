# Build DXF drawing set for land preparation plan
import sys, os, math
sys.path.insert(0, os.path.dirname(__file__))
import ezdxf
from ezdxf.enums import TextEntityAlignment, MTextEntityAlignment
from ezdxf import const
from shapely.geometry import Polygon, MultiPolygon, LineString, MultiLineString, Point
from shapely.ops import unary_union, polylabel
from model import *
import cadtext as CT
OUTLINE_MODE = [False]
LAYER_COLOR = {}

FD = str.maketrans('0123456789.', '۰۱۲۳۴۵۶۷۸۹٫')
def fa(x, nd=0):
    if isinstance(x, str):
        return x.translate(FD)
    s = f'{x:,.{nd}f}'.replace(',', '٬')
    return s.translate(FD)

M = build()
A, G, DU, POP, ZA, ZDU = stats(M)
U = M['units']
PAPER_W, PAPER_H, SCALE = 841, 594, 2000
SW, SH = PAPER_W * SCALE / 1000, PAPER_H * SCALE / 1000   # 1682 x 1188 m
MAP_OX, MAP_OY = 60, 300        # DWG coordinates + this offset = sheet position
GAP = 150

SHEETS = [
 ('5-1-1', 'نقشه کاربری اراضی پیشنهادی - واحد همسایگی ۱', 'U1'),
 ('5-1-2', 'نقشه کاربری اراضی پیشنهادی - واحد همسایگی ۲', 'U2'),
 ('5-1-3', 'نقشه کاربری اراضی پیشنهادی - کل محله', 'ALL'),
 ('5-2', 'شبکه ارتباطی پیشنهادی محله', 'NET'),
 ('5-3', 'زیرپهنه‌بندی مسکونی پیشنهادی محله', 'ZON'),
 ('5-4', 'تعداد طبقات پیشنهادی محله', 'FLR'),
]
UNIT_NAME = {'U1': 'واحد همسایگی ۱', 'U2': 'واحد همسایگی ۲', 'ALL': 'محله (واحد همسایگی ۱ و ۲)'}
ZONE_RGB = {'R111': (255, 250, 220), 'R112': (255, 240, 170), 'R121': (255, 215, 100), 'R122': (245, 170, 70), 'R133': (215, 95, 50)}
FLR_RGB = {0: (240, 240, 240), 1: (215, 232, 250), 2: (160, 200, 240), 3: (255, 248, 200), 4: (255, 235, 160),
           5: (255, 200, 110), 6: (245, 150, 70), 9: (200, 70, 45)}
GREY = (236, 236, 236)
EMP_LAYER = 'KARFARMA-PARCEL'        # employer's lot lines (from «پارسل بندی.dwg», layer 0)
EMP_BND = 'KARFARMA-ZAMIN'           # employer's site boundary (layer zamin_2)

def new_doc():
    doc = ezdxf.new('R2018', setup=True)
    doc.units = ezdxf.units.M
    doc.header['$INSUNITS'] = 6
    doc.header['$MEASUREMENT'] = 1
    st = doc.styles.new('FA', dxfattribs={'font': 'tahoma.ttf'})
    st.set_extended_font_data(family='Tahoma')
    return doc

def layer(doc, name, color=7, lt='CONTINUOUS', lw=-3):
    if name not in doc.layers:
        doc.layers.add(name, color=color, linetype=lt, lineweight=lw)
    return name

class Sheet:
    def __init__(self, doc, msp, ox, oy):
        self.doc, self.msp, self.ox, self.oy = doc, msp, ox, oy
    def T(self, x, y):
        return (self.ox + x, self.oy + y)
    def M_(self, x, y):   # site (world) -> sheet
        return (self.ox + MAP_OX + x, self.oy + MAP_OY + y)
    def rings(self, g):
        polys = [g] if isinstance(g, Polygon) else [p for p in getattr(g, 'geoms', []) if isinstance(p, Polygon)]
        return polys
    def hatch(self, g, lay, rgb, outline=True, olay=None, ocolor=None):
        for p in self.rings(g):
            if p.area < 0.5:
                continue
            h = self.msp.add_hatch(dxfattribs={'layer': lay})
            h.set_solid_fill(color=7, rgb=rgb)
            h.paths.add_polyline_path([self.M_(*c) for c in p.exterior.coords[:-1]], is_closed=True,
                                      flags=const.BOUNDARY_PATH_EXTERNAL)
            for r in p.interiors:
                h.paths.add_polyline_path([self.M_(*c) for c in r.coords[:-1]], is_closed=True,
                                          flags=const.BOUNDARY_PATH_DEFAULT)
            if outline:
                self.outline(p, olay or lay + '-LINE', ocolor)
    def outline(self, p, lay, color=None, lw=None):
        for p in self.rings(p):
            for r in [p.exterior] + list(p.interiors):
                at = {'layer': lay}
                if color is not None: at['color'] = color
                if lw is not None: at['lineweight'] = lw
                self.msp.add_lwpolyline([self.M_(*c) for c in r.coords[:-1]], close=True, dxfattribs=at)
    def pline(self, coords, lay, sheet=False, close=False, **kw):
        f = self.T if sheet else self.M_
        self.msp.add_lwpolyline([f(*c) for c in coords], close=close, dxfattribs=dict(layer=lay, **kw))
    def text(self, s, x, y, h, lay='TEXT', align='MC', sheet=True, color=None, width=None, rot=0):
        """AutoCAD-safe: one TEXT entity per single-direction run, no ZWNJ, manual line breaks."""
        f = self.T if sheet else self.M_
        ax, ay = f(x, y)
        src = [l for l in str(s).split(chr(92) + 'P')]
        lines = []
        for l in src:
            if width:
                lines += CT.wrap(l, h, width * 0.9)
            else:
                lines.append(CT.clean(l).strip())
        lines = [l for l in lines if l.strip()]
        if not lines:
            return
        ls = 1.6 * h
        n = len(lines)
        if align[0] == 'M':
            top = (n - 1) * ls / 2
        else:   # top aligned: first line middle one half-height below anchor
            top = -0.75 * h
        ca, sa = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        def P(u, v):
            return (ax + u * ca - v * sa, ay + u * sa + v * ca)
        at = {'layer': lay, 'style': 'FA'}
        if color is not None:
            at['color'] = color
        for i, line in enumerate(lines):
            vm = top - i * ls          # middle of this line (local)
            items, tot = CT.layout(line, h)
            if align[1] == 'R':
                r0 = 0.0
            elif align[1] == 'C':
                r0 = tot / 2
            else:
                r0 = tot
            if OUTLINE_MODE[0]:
                for t, k, xl, xr in items:
                    loops, w = CT.outline_loops(t, k, h)
                    if not loops:
                        continue
                    sx = (xr - xl) / w if w else 1
                    hh = self.msp.add_hatch(dxfattribs={'layer': 'TEXT-OUTLINE', 'color': color if color is not None else LAYER_COLOR.get(lay, 7)})
                    hh.set_solid_fill(color=color if color is not None else LAYER_COLOR.get(lay, 7))
                    for lp in loops:
                        pts = [P(r0 + xl + px * sx, vm - 0.5 * h + py) for px, py in lp]
                        hh.paths.add_polyline_path(pts, is_closed=True)
                continue
            fit_single = width and tot > 0.8 * width
            if len(items) == 1 and not fit_single:
                t = self.msp.add_text(items[0][0], height=h, dxfattribs=dict(at, rotation=rot))
                al = {'R': TextEntityAlignment.MIDDLE_RIGHT, 'C': TextEntityAlignment.MIDDLE_CENTER,
                      'L': TextEntityAlignment.MIDDLE_LEFT}[align[1]]
                t.set_placement(P(0, vm), align=al)
                continue
            for t_, k, xl, xr in items:
                t = self.msp.add_text(t_, height=h, dxfattribs=dict(at))
                t.set_placement(P(r0 + xl, vm - 0.5 * h), P(r0 + xr, vm - 0.5 * h), align=TextEntityAlignment.FIT)
    def rect(self, x0, y0, x1, y1, lay, **kw):
        self.pline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], lay, sheet=True, close=True, **kw)
    def fillrect(self, x0, y0, x1, y1, lay, rgb):
        h = self.msp.add_hatch(dxfattribs={'layer': lay})
        h.set_solid_fill(color=7, rgb=rgb)
        h.paths.add_polyline_path([self.T(x0, y0), self.T(x1, y0), self.T(x1, y1), self.T(x0, y1)], is_closed=True)
        self.rect(x0, y0, x1, y1, 'TABLE')

def label_point(g):
    polys = [g] if isinstance(g, Polygon) else list(g.geoms)
    p = max(polys, key=lambda q: q.area)
    try:
        return polylabel(p, 0.5).coords[0]
    except Exception:
        return p.representative_point().coords[0]

def frame(sh, code, title, extra=''):
    sh.rect(0, 0, SW, SH, 'FRAME', lineweight=50)
    sh.rect(20, 20, SW - 20, SH - 20, 'FRAME', lineweight=70)
    x0, x1 = 1060, SW - 20
    sh.rect(x0, 20, x1, 250, 'FRAME', lineweight=50)
    for y in (70, 120, 170, 210):
        sh.pline([(x0, y), (x1, y)], 'FRAME', sheet=True)
    sh.text('طرح آماده‌سازی زمین - محله پیشنهادی', x1 - 15, 230, 11, 'TITLE', 'MR')
    sh.text(f'بند {fa(code)}', x0 + 15, 230, 11, 'TITLE', 'ML')
    sh.text(title, x1 - 15, 190, 12, 'TITLE', 'MR')
    sh.text(extra, x1 - 15, 145, 8, 'TEXT', 'MR')
    sh.text('مقیاس: ۱:۲۰۰۰ (کاغذ A1)     واحد: متر', x1 - 15, 95, 7, 'TEXT', 'MR')
    sh.text('مبنا: نقشه پارسل‌بندی محدوده، مصوبه شورای عالی شهرسازی و معماری ۱۳۸۹ و منابع طرح',
            x1 - 15, 45, 5.6, 'TEXT', 'MR')
    sh.text('شماره نقشه: ' + fa(code), x0 + 15, 95, 7, 'TEXT', 'ML')
    sh.text('تاریخ: آذر ۱۴۰۵', x0 + 15, 45, 6, 'TEXT', 'ML')
    nx, ny = 900, 1050
    sh.pline([(nx, ny + 40), (nx - 14, ny - 20), (nx, ny - 8), (nx, ny + 40)], 'FRAME', close=True, sheet=True)
    h = sh.msp.add_hatch(dxfattribs={'layer': 'FRAME'}); h.set_solid_fill(color=7, rgb=(30, 30, 30))
    h.paths.add_polyline_path([sh.T(nx, ny + 40), sh.T(nx + 14, ny - 20), sh.T(nx, ny - 8)], is_closed=True)
    sh.pline([(nx, ny + 40), (nx + 14, ny - 20), (nx, ny - 8)], 'FRAME', close=True, sheet=True)
    sh.text('N', nx, ny + 58, 14, 'FRAME', 'MC')
    sh.text('شمال', nx, ny - 38, 5.5, 'FRAME', 'MC')
    bx0, by = 80, 185
    for i in range(4):
        x = bx0 + i * 50
        if i % 2 == 0:
            sh.fillrect(x, by, x + 50, by + 8, 'FRAME', (40, 40, 40))
        else:
            sh.rect(x, by, x + 50, by + 8, 'FRAME')
        sh.text(fa(i * 50), x, by - 10, 6, 'FRAME', 'MC')
    sh.text(fa(200) + ' متر', bx0 + 200, by - 10, 6, 'FRAME', 'MC')
    sh.text(title, MAP_OX + 372, SH - 60, 18, 'TITLE', 'MC')

def draw_site_outline(sh):
    sh.outline(SITE, EMP_BND, lw=70)

OPEN_USES = ('GRN',)
def is_open(p):
    return p['use'] == 'GRN' or (p['floors'] == 0 and p['use'] == 'EDU')
def ordered():
    return [p for p in M['parcels'] if p['use'] in OPEN_USES] + [p for p in M['parcels'] if p['use'] not in OPEN_USES]

SHORT = {'RES': 'مسکونی', 'COM': 'تجاری', 'EDU': 'آموزشی', 'HEA': 'درمانی', 'SPO': 'ورزشی', 'REL': 'مذهبی',
         'CUL': 'فرهنگی', 'UTL': 'تأسیسات', 'EQP': 'تجهیزات', 'TOU': 'گردشگری', 'GRN': 'پارک', 'PRK': 'پارکینگ',
         'STN': 'ایستگاه', 'ROAD': ''}
SPECIFIC = [('مهدکودک', 'مهدکودک'), ('دبستان', 'دبستان'), ('حیاط', 'حیاط دبستان'), ('مسجد', 'مسجد'), ('بوستان کودک', 'بوستان کودک'),
            ('آتش‌نشانی', 'آتش‌نشانی'), ('پسماند', 'پسماند'), ('پست برق', 'پست برق'), ('درمانگاه', 'درمانگاه'),
            ('خانه بهداشت', 'خانه بهداشت'), ('مهمان‌پذیر', 'مهمان‌پذیر'), ('کانون', 'کانون پرورش'), ('کتابخانه', 'فرهنگسرا'),
            ('قرائت‌خانه', 'خانه فرهنگ'), ('میدان سبز', 'میدان سبز'), ('سرویس بهداشتی', 'سرویس بهداشتی'), ('منبع', 'منبع آب')]
def short_name(p):
    for k, v in SPECIFIC:
        if k in (p.get('note') or ''):
            return v
    return SHORT[p['use']]

def legend(sh, items, x1=1000, ytop=285, ncol=4, colw=232, rowh=17):
    sh.text('راهنما', x1, ytop + 12, 7, 'TABLE-TEXT', 'MR')
    for i, (txt, rgb) in enumerate(items):
        c, r = i % ncol, i // ncol
        xr = x1 - c * colw; y = ytop - r * rowh
        if rgb is None:
            sh.pline([(xr - 26, y), (xr, y)], 'UNIT-BOUNDARY', sheet=True, color=1, lineweight=50)
        else:
            sh.fillrect(xr - 26, y - 6, xr, y + 6, 'TABLE-SWATCH', rgb)
        sh.text(txt, xr - 32, y, 5.3, 'NOTE', 'MR')

def landuse_map(sh, unit):
    for p in ordered():
        if unit in ('U1', 'U2'):
            gin = p['poly'].intersection(U[unit]); gout = p['poly'].difference(U[unit])
            if gout.area > 0.5:
                sh.hatch(gout, 'LU-OTHER-UNIT', GREY, olay=EMP_LAYER, ocolor=8)
            g = gin
        else:
            g = p['poly']
        if g.area > 0.5:
            sh.hatch(g, 'LU-' + p['use'], USES[p['use']][1], olay=EMP_LAYER if p['block'] or p['id'][0] == 'S' else 'PARCEL', ocolor=7)
    for s in M['streets']:
        if unit in ('U1', 'U2'):
            gin = s['poly'].intersection(U[unit]); gout = s['poly'].difference(U[unit])
            sh.hatch(gout, 'LU-OTHER-UNIT', (246, 246, 246), outline=False)
            sh.hatch(gin, 'LU-ROAD', USES['ROAD'][1], outline=False)
        else:
            sh.hatch(s['poly'], 'LU-ROAD', USES['ROAD'][1], outline=False)
    sh.outline(M['roads'], 'ROAD-EDGE', color=8)
    draw_site_outline(sh)
    for u in ('U1', 'U2'):
        sh.outline(U[u], 'UNIT-BOUNDARY', color=1, lw=50)
    groups = {}
    for p in M['parcels']:
        key = (p['block'], p['use'], p.get('note')) if p['block'] else (p['id'],)
        groups.setdefault(key, []).append(p)
    for key, ps in groups.items():
        g = unary_union([p['poly'] for p in ps])
        if unit != 'ALL':
            g = g.intersection(U[unit])
        p = ps[0]
        if g.area < 380 or (p['use'] == 'GRN' and g.area < 2500 and p['id'][0] == 'G'):
            continue
        x, y = label_point(g)
        hs = 4.6 if g.area >= 900 else 3.2
        sh.text(short_name(p), x, y + hs * 0.55, hs, 'LABEL', 'MC', sheet=False)
        sh.text(fa(round(g.area)), x, y - hs * 0.85, hs * 0.72, 'LABEL', 'MC', sheet=False, color=8)
    for u, (x, y) in UNIT_LABEL.items():
        if unit in (u, 'ALL'):
            sh.text(UNIT_NAME[u], x, y, 9, 'UNIT-LABEL', 'MC', sheet=False, color=1)
    items = [(USES[c][0], USES[c][1]) for c in USE_ORDER] + [('مرز واحد همسایگی', None)]
    if unit != 'ALL':
        items.append(('واحد همسایگی دیگر', GREY))
    legend(sh, items)

def _unit_label_pos():
    out = {}
    for u in ('U1', 'U2'):
        free = U[u].buffer(-6).difference(unary_union([p['poly'] for p in M['parcels'] if p['use'] != 'GRN']).buffer(4)).difference(M['roads'].buffer(3))
        big = max(getattr(free, 'geoms', [free]), key=lambda q: q.area)
        out[u] = label_point(big)
        out[u] = (out[u][0], out[u][1] + 10)
    return out
UNIT_LABEL = {'U1': (255.0, 515.0), 'U2': (215.0, 55.0)}   # outside the site, next to each unit

def cell(sh, x0, y0, x1, y1, txt, h=5.0, fill=None, align='MC', width=None):
    if fill:
        sh.fillrect(x0, y0, x1, y1, 'TABLE-HEAD', fill)
    else:
        sh.rect(x0, y0, x1, y1, 'TABLE')
    if txt != '' and txt is not None:
        if align == 'MR':
            sh.text(str(txt), x1 - 3, (y0 + y1) / 2, h, 'TABLE-TEXT', 'MR', width=width or (x1 - x0 - 6))
        else:
            sh.text(str(txt), (x0 + x1) / 2, (y0 + y1) / 2, h, 'TABLE-TEXT', 'MC', width=width or (x1 - x0 - 4))

TABLE_NO = {'U1': '۱', 'U2': '۲', 'ALL': '۳'}
def use_table(sh, unit, x1=SW - 40, ytop=1100):
    """Exactly the employer's «جدول.pdf» structure."""
    pop = POP[unit]; tot = sum(A[unit].values())
    W = [22, 92, 222, 68, 64, 80, 50]   # right -> left
    X = [x1]
    for w in W: X.append(X[-1] - w)
    x0 = X[-1]
    HEAD = (200, 220, 240); ROW2 = (226, 236, 248)
    y = ytop
    title = f'جدول شماره {TABLE_NO[unit]}- جمعیت، سطوح و سرانه کاربری‌های پیشنهادی {UNIT_NAME[unit]}'
    cell(sh, x0, y - 15, x1, y, title, 6.0, HEAD); y -= 15
    # header block: right 3 columns span 2 header rows
    cell(sh, X[1], y - 40, X[0], y, 'ردیف', 5.2, HEAD)
    cell(sh, X[2], y - 40, X[1], y, 'نام کاربری', 5.2, HEAD)
    cell(sh, X[3], y - 40, X[2], y, 'نام فعالیت', 5.2, HEAD)
    popname = 'محله' if unit == 'ALL' else UNIT_NAME[unit]
    cell(sh, x0, y - 13, X[3], y, f'جمعیت پیشنهادی {popname}: {fa(pop)} نفر', 5.2, HEAD)
    hd = ['مساحت کاربری\\P(مساحت همکف)\\Pمترمربع', 'درصد کاربری\\P(نسبت مساحت همکف\\Pبه مساحت کل)',
          'مجموع مساحت کاربری\\P(با احتساب تعداد طبقات)\\Pمترمربع', 'سرانه\\P(مترمربع\\Pبر نفر)']
    for k, t in enumerate(hd):
        cell(sh, X[4 + k], y - 40, X[3 + k], y - 13, t, 4.2, HEAD)
    y -= 40
    def nums(codes):
        a = sum(A[unit][c] for c in codes); g = sum(G[unit][c] for c in codes)
        if a < 1:
            return ['-', '-', '-', '-']
        return [fa(round(a)), fa(100 * a / tot, 1), fa(round(g)), fa(a / pop, 2)]
    single = ['RES', 'COM', 'EDU', 'HEA', 'SPO', 'REL', 'CUL', 'UTL', 'EQP', 'TOU', 'GRN']
    for i, c in enumerate(single):
        rh = 19 if c in ('UTL', 'EQP') else 13
        fill = ROW2 if i % 2 else None
        vals = [fa(i + 1), USES[c][0], ACTIVITY[c]] + nums([c])
        for k, v in enumerate(vals):
            cell(sh, X[k + 1], y - rh, X[k], y, v, 4.6 if k != 2 else 4.1, fill, 'MR' if k == 2 else 'MC')
        y -= rh
    # row 12: three sub-rows + subtotal
    rh = 12
    cell(sh, X[1], y - 4 * rh, X[0], y, fa(12), 4.6)
    cell(sh, X[2], y - 4 * rh, X[1], y, 'حمل‌ونقل و انبارداری', 4.6)
    for j, c in enumerate(['ROAD', 'PRK', 'STN']):
        vals = [ACTIVITY[c]] + nums([c])
        for k, v in enumerate(vals):
            cell(sh, X[k + 3], y - rh, X[k + 2], y, v, 4.1 if k == 0 else 4.6, ROW2 if j % 2 == 0 else None, 'MR' if k == 0 else 'MC')
        y -= rh
    vals = ['جمع'] + nums(['ROAD', 'PRK', 'STN'])
    for k, v in enumerate(vals):
        cell(sh, X[k + 3], y - rh, X[k + 2], y, v, 4.8, (235, 235, 235))
    y -= rh
    # grand total
    cell(sh, X[1], y - 15, X[0], y, '', 5)
    cell(sh, X[3], y - 15, X[1], y, 'جمع کل', 6.0)
    vals = nums(USE_ORDER)
    for k, v in enumerate(vals):
        cell(sh, X[k + 4], y - 15, X[k + 3], y, v, 5.0)
    y -= 15
    cell(sh, x0, y - 11, x1, y, 'مأخذ: نگارندگان', 4.4, HEAD)
    y -= 11
    hh = DU[unit]
    std = ('۴۰۰ تا ۶۰۰ خانوار (۱٬۸۰۰ تا ۲٬۵۰۰ نفر)' if unit != 'ALL' else '۷۰۰ تا ۱٬۲۵۰ خانوار (۳٬۵۰۰ تا ۵٬۵۰۰ نفر)')
    notes = [f'تعداد واحد مسکونی (خانوار): {fa(round(hh))}  -  معیار {"واحد همسایگی" if unit != "ALL" else "محله"}: {std}',
             f'مساحت: {fa(tot / 1e4, 2)} هکتار  -  تراکم ناخالص جمعیتی: {fa(pop / (tot / 1e4))} نفر در هکتار  -  تراکم خالص مسکونی: {fa(pop / (A[unit]["RES"] / 1e4))} نفر در هکتار',
             'یادداشت‌ها:',
             '۱- سرانه = مساحت همکف (زمین) کاربری ÷ جمعیت؛ مطابق تعریف سرانه زمین در مصوبه شورای عالی شهرسازی و معماری ۱۳۸۹.',
             '۲- مجموع مساحت با احتساب طبقات = مساحت زمین × سطح اشغال × تعداد طبقات؛ برای پارک، معابر، پارکینگ و ایستگاه روباز = مساحت زمین.',
             '۳- جمعیت = تعداد واحد (تراکم واحد در هکتار زیرپهنه‌ها، نگاره ۴-۵) × بعد خانوار ۴٫۵ نفر (جدول تقسیمات کالبدی).',
             '۴- مرز دو واحد همسایگی پیشنهاد مشاور است؛ معابر و فضاهای باز تا مرز، بین دو واحد تقسیم شده‌اند.']
    if unit != 'ALL':
        notes.append('۵- خدمات سطح محله (ورزشی، درمانگاه، فرهنگسرا، گردشگری) در یک واحد مستقر و به کل محله خدمت می‌دهد.')
    notes.append('سرانه‌های مرجع مصوبه ۱۳۸۹ (سطح شهر، شهرهای بیش از یک میلیون نفر): مسکونی ≥۲۵ - آموزشی ۲ تا ۵ - تجاری ≥۳٫۵ -')
    notes.append('ورزشی و درمانی ۱٫۲ تا ۲ - فرهنگی ۱٫۲ تا ۲٫۵ - مذهبی ≥۰٫۷۵ - پارک ≥۸ - تأسیسات ۱ تا ۱٫۵ - تجهیزات ≥۰٫۵ - گردشگری ۰٫۲ تا ۰٫۷۵ - حمل‌ونقل ≥۲۰')
    for i, s in enumerate(notes):
        sh.text(s, x1, y - 12 - i * 10.5, 4.7, 'NOTE', 'MR')

# --------------- sheet 5-2 network ---------------
NET_RGB = {'COL': (215, 80, 60), 'LOC': (245, 175, 70), 'PED': (90, 170, 90)}
def network_map(sh):
    outer = SITE.buffer(20, join_style=2).difference(SITE.buffer(1, join_style=2))
    sh.hatch(outer, 'NET-EXTERNAL', (245, 245, 245), outline=True, olay='NET-EXTERNAL-LINE', ocolor=8)
    for p in ordered():
        col = (250, 228, 228) if not is_open(p) else (232, 244, 226)
        sh.hatch(p['poly'], 'BASE-PARCEL', col, olay=EMP_LAYER if p['block'] or p['id'][0] == 'S' else 'BASE-PARCEL-LINE', ocolor=8)
    for s in M['streets']:
        sh.hatch(s['poly'], 'NET-' + s['cls'], NET_RGB[s['cls']], outline=False)
    draw_site_outline(sh)
    for s in M['streets']:
        geoms = [s['line']] if s['line'].geom_type in ('LineString', 'LinearRing') else list(getattr(s['line'], 'geoms', []))
        for g in geoms:
            if g.length > 0:
                sh.pline(list(g.coords), 'NET-AXIS', linetype='CENTER', color=7, ltscale=0.4)
    for s in M['streets']:
        g = s['line']
        if g.is_empty:
            continue
        geoms = [g] if g.geom_type in ('LineString', 'LinearRing') else list(g.geoms)
        seg = max(geoms, key=lambda q: q.length)
        if seg.length < 45 or s['id'] == 'R0':
            continue
        c = list(seg.coords)
        a, b = max(zip(c[:-1], c[1:]), key=lambda ab: math.dist(*ab))
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        if ang > 90: ang -= 180
        if ang <= -90: ang += 180
        wtxt = {'COL': 'جمع‌کننده ۱۸ متری', 'LOC': 'محلی ۱۰ متری', 'PED': 'پیاده ۶ متری'}[s['cls']]
        sh.text(wtxt, mx, my, 3.6, 'NET-LABEL', 'MC', sheet=False, rot=ang)
    cx, cy = RING_C
    sh.text('میدان مرکز محله', cx, cy, 5, 'LABEL', 'MC', sheet=False)
    sh.text('معبر پیرامونی موجود (خارج از محدوده)', 560, 3, 4.5, 'LABEL', 'MC', sheet=False, color=8)

def network_table(sh):
    x1 = SW - 40
    W = [150, 50, 150, 55, 70, 78, 62]
    hdr = ['سلسله‌مراتب معبر', 'عرض (متر)', 'مقطع عرضی', 'سرعت طرح\\Pکیلومتر/ساعت', 'طول محور\\P(متر)', 'مساحت\\P(مترمربع)', 'درصد از\\Pمساحت محله']
    cls = [('COL', 'خیابان جمع و پخش‌کننده (اتصال محله‌ها)', '۱۸', '۱۲ سواره + ۲×۳ پیاده‌رو', '۵۰'),
           ('LOC', 'خیابان محلی / فرعی (دسترسی بلوک‌ها)', '۱۰', '۵٫۵ سواره + ۲×۲٫۲۵ پیاده‌رو', '۳۰'),
           ('PED', 'پیاده‌راه و مسیر دوچرخه', '۶', 'پیاده و دوچرخه (بدون سواره)', '-')]
    X = [x1]
    for w in W: X.append(X[-1] - w)
    y = 1100
    sh.text('جدول مشخصات شبکه ارتباطی پیشنهادی', x1, y + 12, 7, 'TABLE-TEXT', 'MR')
    for k, t in enumerate(hdr):
        cell(sh, X[k + 1], y - 26, X[k], y, t, 4.4, (200, 220, 240))
    y -= 26
    totL = totA = 0
    for c, nm, w, sec, sp in cls:
        L = sum(s['line'].length for s in M['streets'] if s['cls'] == c)
        a = sum(s['poly'].area for s in M['streets'] if s['cls'] == c)
        totL += L; totA += a
        vals = [nm, w, sec, sp, fa(round(L)), fa(round(a)), fa(100 * a / SITE.area, 1)]
        for k, v in enumerate(vals):
            cell(sh, X[k + 1], y - 15, X[k], y, v, 4.3, None, 'MR' if k == 0 else 'MC')
        sh.fillrect(X[1] - 22, y - 11, X[1] - 4, y - 4, 'TABLE-SWATCH', NET_RGB[c])
        y -= 15
    vals = ['جمع', '', '', '', fa(round(totL)), fa(round(totA)), fa(100 * totA / SITE.area, 1)]
    for k, v in enumerate(vals):
        cell(sh, X[k + 1], y - 14, X[k], y, v, 4.8, (235, 235, 235))
    y -= 14
    notes = ['مبنای طراحی: کتاب «شبکه ارتباطی در طراحی شهری» ',
             '- خیابان جمع و پخش‌کننده: عرض ۱۸ متر (۱۲ متر سواره و ۲×۳ متر پیاده‌رو)، سرعت ۵۰ کیلومتر، فاصله تقاطع‌ها حدود ۴۰۰ متر.',
             '- خیابان محلی (فرعی): عرض ۱۰ متر (۵٫۵ متر سواره و ۲×۲٫۲۵ متر پیاده‌رو)، سرعت ۳۰ کیلومتر، فاصله تقاطع‌ها حدود ۱۰۰ متر.',
             '- سلسله‌مراتب دسترسی بر حسب تعداد واحد: کوچه پیاده‌ و سواره تا ۳۰ واحد، فرعی مسکونی تا ۱۰۰ واحد،',
             '  خیابان محلی تا ۴۰۰ واحد، جمع‌کننده تا ۱٬۵۰۰ واحد (محله پیشنهادی: حدود ' + fa(round(DU['ALL'])) + ' واحد).',
             '- معابر جمع‌کننده در فضاهای بین بلوک‌های نقشه پارسل‌بندی و بدون تغییر قطعات ترسیم شده‌اند.',
             '- میدان مرکز محله (شعاع حدود ' + fa(round(PLAZA_R)) + ' متر) گره اصلی و محل خدمات مرکزی است.',
             '- پیاده‌راه‌ها مدارس، مهدکودک‌ها و بوستان‌های کودک را بدون عبور از جمع‌کننده‌ها به هم وصل می‌کنند.',
             '- دسترسی بلوک‌های لبه از معبر پیرامونی موجود است (خارج از محدوده طرح، عرض آن نامشخص).']
    for i, s in enumerate(notes):
        sh.text(s, x1, y - 16 - i * 11.5, 4.9, 'NOTE', 'MR')
    ly = y - 16 - len(notes) * 11.5 - 18
    sh.text('خط محور معبر', x1 - 40, ly, 5.2, 'NOTE', 'MR')
    sh.pline([(x1 - 30, ly), (x1, ly)], 'NET-AXIS', sheet=True, linetype='CENTER', ltscale=0.4)
    sh.fillrect(x1 - 186, ly - 6, x1 - 160, ly + 6, 'TABLE-SWATCH', (250, 228, 228))
    sh.text('بلوک‌های ساخته‌شده', x1 - 192, ly, 5.2, 'NOTE', 'MR')
    sh.fillrect(x1 - 336, ly - 6, x1 - 310, ly + 6, 'TABLE-SWATCH', (232, 244, 226))
    sh.text('فضای سبز و باز', x1 - 342, ly, 5.2, 'NOTE', 'MR')

# --------------- sheet 5-3 zones ---------------
def zone_map(sh):
    for p in ordered():
        if p['use'] == 'RES':
            sh.hatch(p['poly'], 'ZONE-' + p['zone'], ZONE_RGB[p['zone']], olay=EMP_LAYER, ocolor=7)
        else:
            col = (232, 244, 226) if is_open(p) else (225, 225, 225)
            sh.hatch(p['poly'], 'ZONE-NONRES', col, olay=EMP_LAYER if p['block'] or p['id'][0] == 'S' else 'BASE-PARCEL-LINE', ocolor=8)
    for s in M['streets']:
        sh.hatch(s['poly'], 'ROAD-ALL', (250, 250, 250), outline=False)
    sh.outline(M['roads'], 'ROAD-EDGE', color=8)
    draw_site_outline(sh)
    for u in ('U1', 'U2'):
        sh.outline(U[u], 'UNIT-BOUNDARY', color=1, lw=50)
    # one label per block-zone group
    groups = {}
    for p in M['parcels']:
        if p['use'] == 'RES':
            groups.setdefault((p['block'], p['zone']), []).append(p['poly'])
    for (b, z), polys in groups.items():
        g = unary_union(polys)
        x, y = label_point(g)
        sh.text(z, x, y, 6, 'LABEL', 'MC', sheet=False)
    for p in M['parcels']:
        if p['use'] not in ('RES', 'GRN') and p['poly'].area > 1000:
            x, y = label_point(p['poly'])
            sh.text('خدمات', x, y, 4.2, 'LABEL', 'MC', sheet=False, color=8)

def zone_table(sh):
    x1 = SW - 32
    W = [40, 118, 62, 44, 48, 44, 56, 50, 50, 52, 48]
    hdr = ['کد', 'عنوان زیرپهنه', 'مساحت\\P(مترمربع)', 'درصد', 'سطح\\Pاشغال٪', 'حداکثر\\Pطبقات', 'تراکم\\Pساختمانی٪',
           'حداقل\\Pقطعه (م.م)', 'واحد در\\Pهکتار', 'تعداد\\Pواحد', 'جمعیت\\P(نفر)']
    X = [x1]
    for w in W: X.append(X[-1] - w)
    y = 1100
    sh.text('جدول مشخصات زیرپهنه‌های مسکونی پیشنهادی (ضوابط مطابق نگاره ۴-۵)', x1, y + 12, 6.5, 'TABLE-TEXT', 'MR')
    for k, t in enumerate(hdr):
        cell(sh, X[k + 1], y - 26, X[k], y, t, 4.2, (200, 220, 240))
    y -= 26
    totA = A['ALL']['RES']
    for z in ZONE_ORDER:
        a = ZA['ALL'][z]
        if a < 1:
            continue
        nm, fl, cov, dph, mn, sw = ZONES[z]
        du = ZDU['ALL'][z]
        vals = [z, nm, fa(round(a)), fa(100 * a / totA, 1), fa(round(cov * 100)), fa(fl), fa(round(cov * fl * 100)),
                fa(mn), fa(dph), fa(round(du)), fa(round(du * HH_SIZE))]
        for k, v in enumerate(vals):
            cell(sh, X[k + 1], y - 15, X[k], y, v, 4.3)
        sh.fillrect(X[0] - 38, y - 11, X[0] - 30, y - 4, 'TABLE-SWATCH', ZONE_RGB[z])
        y -= 15
    vals = ['', 'جمع مسکونی', fa(round(totA)), fa(100.0, 1), '', '', '', '', fa(round(DU['ALL'] / (totA / 1e4))),
            fa(round(DU['ALL'])), fa(POP['ALL'])]
    for k, v in enumerate(vals):
        cell(sh, X[k + 1], y - 14, X[k], y, v, 4.6, (235, 235, 235))
    y -= 14
    notes = ['ضوابط پیشنهادی:',
             '- کدها، سطح اشغال، حداکثر طبقات، حداقل قطعه و تعداد واحد در هکتار عیناً از جدول «مشخصات زیر پهنه‌ها» (نگاره ۴-۵) است.',
             '- R111/R112 (تراکم کم): لبه جنوبی و غربی محله، روی قطعات کوچک‌تر نقشه پارسل‌بندی.',
             '- R121 (تراکم متوسط): بدنه اصلی مسکونی هر دو واحد همسایگی.',
             '- R122 (متوسط رو به بالا): بلوک‌های مجاور میدان و محور پیاده مرکزی و قطعات کوچک‌تر از حداقل R121.',
             '- R133 (تراکم زیاد): قطعات بزرگ شمال‌شرقی کنار مجموعه ورزشی و معبر جمع‌کننده.',
             '- هر قطعه کوچک‌تر از حداقل قطعه زیرپهنه خود، به زیرپهنه دارای حداقل کمتر منتقل شده است (کنترل خودکار).',
             f'- جمعیت محله: {fa(POP["ALL"])} نفر ({fa(round(DU["ALL"]))} خانوار ۴٫۵ نفره)؛ واحد ۱: {fa(POP["U1"])} نفر، واحد ۲: {fa(POP["U2"])} نفر.',
             '- پارکینگ هر واحد مسکونی در پیلوت یا زیرزمین همان قطعه تأمین شود.']
    for i, s in enumerate(notes):
        sh.text(s, x1, y - 16 - i * 11.5, 4.9, 'NOTE', 'MR')
    ly = y - 16 - len(notes) * 11.5 - 18
    sh.fillrect(x1 - 26, ly - 6, x1, ly + 6, 'TABLE-SWATCH', (225, 225, 225))
    sh.text('کاربری‌های خدماتی (غیرمسکونی)', x1 - 32, ly, 5.2, 'NOTE', 'MR')
    sh.fillrect(x1 - 246, ly - 6, x1 - 220, ly + 6, 'TABLE-SWATCH', (232, 244, 226))
    sh.text('فضای سبز و باز', x1 - 252, ly, 5.2, 'NOTE', 'MR')
    sh.pline([(x1 - 420, ly), (x1 - 394, ly)], 'UNIT-BOUNDARY', sheet=True, color=1, lineweight=50)
    sh.text('مرز واحد همسایگی', x1 - 426, ly, 5.2, 'NOTE', 'MR')

# --------------- sheet 5-4 floors ---------------
def floors_map(sh):
    for p in ordered():
        f = p['floors'] or 0
        if is_open(p):
            sh.hatch(p['poly'], 'FLR-OPEN', (232, 244, 226), olay=EMP_LAYER if p['id'][0] == 'S' else 'BASE-PARCEL-LINE', ocolor=8)
            continue
        sh.hatch(p['poly'], f'FLR-{f}', FLR_RGB[f], olay=EMP_LAYER, ocolor=7)
    for s in M['streets']:
        sh.hatch(s['poly'], 'ROAD-ALL', (250, 250, 250), outline=False)
    sh.outline(M['roads'], 'ROAD-EDGE', color=8)
    draw_site_outline(sh)
    for p in M['parcels']:
        if is_open(p) or p['poly'].area < 250:
            continue
        x, y = label_point(p['poly'])
        f = p['floors']
        sh.text('P' if f == 0 else fa(f), x, y, 6.5 if f else 5, 'LABEL', 'MC', sheet=False)

def floors_table(sh):
    groups = {}
    for p in M['parcels']:
        if is_open(p):
            continue
        groups.setdefault(p['floors'], []).append(p)
    x1 = SW - 32
    W = [62, 270, 50, 85, 95]
    hdr = ['تعداد طبقات', 'کاربری‌ها', 'تعداد\\Pقطعه', 'مساحت زمین\\P(مترمربع)', 'زیربنای کل\\P(مترمربع)']
    X = [x1]
    for w in W: X.append(X[-1] - w)
    y = 1100
    sh.text('جدول تعداد طبقات پیشنهادی', x1, y + 12, 7, 'TABLE-TEXT', 'MR')
    for k, t in enumerate(hdr):
        cell(sh, X[k + 1], y - 24, X[k], y, t, 4.4, (200, 220, 240))
    y -= 24
    tl = tg = n = 0
    for f in sorted(groups):
        ps = groups[f]
        uses = []
        for p in ps:
            nm = (p['zone'] and f'مسکونی {p["zone"]}') or USES[p['use']][0]
            if nm not in uses: uses.append(nm)
        a = sum(p['poly'].area for p in ps)
        g = sum(p['poly'].area * p['cov'] * p['floors'] for p in ps)
        tl += a; tg += g; n += len(ps)
        vals = [fa(f) + ' طبقه' if f else 'همکف P', '، '.join(uses), fa(len(ps)), fa(round(a)), fa(round(g))]
        for k, v in enumerate(vals):
            cell(sh, X[k + 1], y - 15, X[k], y, v, 4.2 if k == 1 else 4.5, None, 'MR' if k == 1 else 'MC')
        sh.fillrect(X[0] - 14, y - 11, X[0] - 4, y - 4, 'TABLE-SWATCH', FLR_RGB[f])
        y -= 15
    for k, v in enumerate(['جمع', '', fa(n), fa(round(tl)), fa(round(tg))]):
        cell(sh, X[k + 1], y - 14, X[k], y, v, 4.7, (235, 235, 235))
    y -= 14
    resfoot = sum(ZA['ALL'][z] * ZONES[z][2] for z in ZONES)
    avg = G['ALL']['RES'] / resfoot
    notes = ['یادداشت‌ها:',
             '- تعداد طبقات بدون احتساب پیلوت و زیرزمین است؛ حداکثر طبقات مسکونی طبق نگاره ۴-۵ (R111=۳، R112=۴، R121=۵، R122=۶، R133=۹).',
             f'- میانگین وزنی طبقات مسکونی: {fa(avg, 1)} طبقه؛ تراکم ساختمانی ناخالص کل محله: {fa(100 * tg / SITE.area)}٪.',
             '- بلندترین بلوک‌ها (۹ طبقه، R133) در شمال‌شرق، کنار مجموعه ورزشی و معبر جمع‌کننده قرار گرفته‌اند تا سایه آنها',
             '  روی مدارس و بوستان‌های کودک نیفتد؛ لبه جنوبی و غربی با ۳ و ۴ طبقه.',
             '- سطح اشغال کاربری‌های خدماتی ۵۰٪ و ورزشی ۳۵٪ فرض شده است.']
    for i, s in enumerate(notes):
        sh.text(s, x1, y - 16 - i * 11.5, 4.9, 'NOTE', 'MR')

LAYERS = {
 'FRAME': 7, 'TITLE': 7, 'TEXT': 7, 'NOTE': 8, 'LABEL': 7, 'UNIT-LABEL': 1, 'TABLE': 7, 'TABLE-TEXT': 7,
 'TABLE-HEAD': 9, 'TABLE-SWATCH': 7, 'SITE-BOUNDARY': 1, 'UNIT-BOUNDARY': 1, 'PARCEL': 7, 'ROAD-EDGE': 8,
 'NET-AXIS': 7, 'NET-LABEL': 7, 'NET-CULDESAC': 1, 'BASE-PARCEL': 9, 'BASE-PARCEL-LINE': 8, 'KARFARMA-PARCEL': 7, 'KARFARMA-ZAMIN': 1,
}

LAYER_COLOR.update(LAYERS)
LAYER_COLOR['MOSHAVER-LABEL'] = 7

def setup_layers(doc):
    for k, c in LAYERS.items():
        layer(doc, k, c, 'DASHED' if k == 'UNIT-BOUNDARY' else 'CONTINUOUS')

def draw(doc, msp, which, ox, oy):
    code, title, kind = which
    sh = Sheet(doc, msp, ox, oy)
    if kind in ('U1', 'U2', 'ALL'):
        landuse_map(sh, kind)
        use_table(sh, kind)
        extra = f'{UNIT_NAME[kind]} - جمعیت {fa(POP[kind])} نفر - مساحت {fa(sum(A[kind].values()) / 1e4, 2)} هکتار'
    elif kind == 'NET':
        network_map(sh); network_table(sh); extra = 'سلسله‌مراتب و عرض معابر (جمع‌کننده ۱۸، محلی ۱۰، پیاده ۶ متر)'
    elif kind == 'ZON':
        zone_map(sh); zone_table(sh); extra = 'زیرپهنه‌های R111 / R112 / R121 / R122 / R133'
    else:
        floors_map(sh); floors_table(sh); extra = 'تعداد طبقات هر قطعه (بدون پیلوت)'
    frame(sh, code, title, extra)

def ensure_layers(doc):
    # create any layer referenced by entities
    used = {e.dxf.layer for e in doc.modelspace()}
    for l in used:
        if l not in doc.layers:
            c = 7
            if l.startswith('LU-') or l.startswith('ROAD-') or l.startswith('ZONE-') or l.startswith('FLR-') or l.startswith('NET-'):
                c = 8 if l.endswith('LINE') else 7
            doc.layers.add(l, color=c)
    doc.layers.get('UNIT-BOUNDARY').dxf.linetype = 'DASHED'

def add_layout(doc, name, cx, cy):
    lay = doc.layouts.new(name)
    lay.page_setup(size=(PAPER_W, PAPER_H), margins=(0, 0, 0, 0), units='mm')
    lay.add_viewport(center=(PAPER_W / 2, PAPER_H / 2), size=(PAPER_W, PAPER_H),
                     view_center_point=(cx, cy), view_height=SH)

def build_all(outdir):
    os.makedirs(outdir, exist_ok=True)
    doc = new_doc(); setup_layers(doc); msp = doc.modelspace()
    for i, s in enumerate(SHEETS):
        ox = i * (SW + GAP)
        draw(doc, msp, s, ox, 0)
    ensure_layers(doc)
    for i, s in enumerate(SHEETS):
        add_layout(doc, 'Sheet ' + s[0], i * (SW + GAP) + SW / 2, SH / 2)
    try:
        doc.layouts.delete('Layout1')
    except Exception:
        pass
    doc.set_modelspace_vport(height=SH * 1.2, center=(len(SHEETS) * (SW + GAP) / 2, SH / 2))
    full = os.path.join(outdir, 'Land_Preparation_Plan_All_Sheets.dxf')
    doc.saveas(full)
    singles = []
    for s in SHEETS:
        d = new_doc(); setup_layers(d); m = d.modelspace()
        draw(d, m, s, 0, 0); ensure_layers(d)
        add_layout(d, 'Sheet ' + s[0], SW / 2, SH / 2)
        try: d.layouts.delete('Layout1')
        except Exception: pass
        d.set_modelspace_vport(height=SH * 1.05, center=(SW / 2, SH / 2))
        fn = os.path.join(outdir, f'Sheet_{s[0]}.dxf')
        d.saveas(fn); singles.append(fn)
    # our land-use + network drawn in the employer's own coordinates, on top of his converted DWG content
    emp = os.path.expanduser('~/workspace/karlancer/land-preparation-plan/work/emp/parcel.dxf')
    if os.path.exists(emp):
        from ezdxf import recover
        d, _ = recover.readfile(emp)
        if 'FA' not in d.styles:
            st = d.styles.new('FA', dxfattribs={'font': 'tahoma.ttf'}); st.set_extended_font_data(family='Tahoma')
        for k, c in LAYERS.items():
            layer(d, k, c)
        m = d.modelspace()
        sh = Sheet(d, m, -MAP_OX, -MAP_OY)
        for p in ordered():
            sh.hatch(p['poly'], 'MOSHAVER-LU-' + p['use'], USES[p['use']][1], outline=False)
        for st_ in M['streets']:
            sh.hatch(st_['poly'], 'MOSHAVER-NET-' + st_['cls'], NET_RGB[st_['cls']], outline=False)
            g = st_['line']
            for gg in ([g] if g.geom_type in ('LineString', 'LinearRing') else list(getattr(g, 'geoms', []))):
                if gg.length > 0:
                    sh.pline(list(gg.coords), 'MOSHAVER-NET-AXIS', color=7)
        for u in ('U1', 'U2'):
            sh.outline(U[u], 'MOSHAVER-UNIT-BOUNDARY', color=1, lw=50)
        groups = {}
        for p in M['parcels']:
            key = (p['block'], p['use'], p.get('note')) if p['block'] else (p['id'],)
            groups.setdefault(key, []).append(p)
        for key, ps in groups.items():
            g = unary_union([p['poly'] for p in ps])
            if g.area >= 380 and not (ps[0]['use'] == 'GRN' and g.area < 2500 and ps[0]['id'][0] == 'G'):
                x, y = label_point(g)
                sh.text(short_name(ps[0]), x, y, 4 if g.area >= 900 else 3, 'MOSHAVER-LABEL', 'MC', sheet=False)
        for l in {e.dxf.layer for e in m}:
            if l not in d.layers: d.layers.add(l, color=7)
        # hatches drawn first in the draw order so the employer's lines stay visible
        try:
            hs = [e for e in m if e.dxftype() == 'HATCH']
            m.get_redraw_order  # noqa
            sortents = m.get_redraw_order()
            order = {e.dxf.handle: ('1' if e.dxftype() == 'HATCH' else 'F') for e in m}
            m.set_redraw_order(order)
        except Exception:
            pass
        fn = os.path.join(outdir, 'Overlay_on_parcel_plan.dxf')
        d.saveas(fn); singles.append(fn)
    return full, singles

if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser('~/workspace/karlancer/land-preparation-plan/work/dxf')
    if '--outline' in sys.argv:
        OUTLINE_MODE[0] = True
    full, singles = build_all(out)
    print(full); print('\n'.join(singles))
    print('POP', POP)
