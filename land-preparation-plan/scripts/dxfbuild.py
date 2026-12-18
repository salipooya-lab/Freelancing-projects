# Build DXF drawing set for land preparation plan
import sys, os, math
sys.path.insert(0, os.path.dirname(__file__))
import ezdxf
from ezdxf.enums import TextEntityAlignment, MTextEntityAlignment
from ezdxf import const
from shapely.geometry import Polygon, MultiPolygon, LineString, MultiLineString, Point
from shapely.ops import unary_union, polylabel
from model import *

FD = str.maketrans('0123456789.', '۰۱۲۳۴۵۶۷۸۹٫')
def fa(x, nd=0):
    if isinstance(x, str):
        return x.translate(FD)
    s = f'{x:,.{nd}f}'.replace(',', '٬')
    return s.translate(FD)

M = build()
A, CAP, POP, ZA = stats(M)
U = M['units']
PAPER_W, PAPER_H, SCALE = 841, 594, 2000
SW, SH = PAPER_W * SCALE / 1000, PAPER_H * SCALE / 1000   # 1682 x 1188 m
MAP_OX, MAP_OY = 70, 300        # site placement inside sheet
GAP = 150

SHEETS = [
 ('5-1-1', 'نقشه کاربری اراضی پیشنهادی - واحد همسایگی اول', 'U1'),
 ('5-1-2', 'نقشه کاربری اراضی پیشنهادی - واحد همسایگی دوم', 'U2'),
 ('5-1-3', 'نقشه کاربری اراضی پیشنهادی - کل محله', 'ALL'),
 ('5-2', 'شبکه ارتباطی پیشنهادی محله', 'NET'),
 ('5-3', 'زیرپهنه‌بندی مسکونی پیشنهادی محله', 'ZON'),
 ('5-4', 'تعداد طبقات پیشنهادی محله', 'FLR'),
]
UNIT_NAME = {'U1': 'واحد همسایگی اول', 'U2': 'واحد همسایگی دوم', 'ALL': 'کل محله'}
ZONE_RGB = {'R1': (255, 245, 185), 'R2': (255, 215, 100), 'R3': (240, 150, 50)}
FLR_RGB = {0: (240, 240, 240), 1: (215, 232, 250), 2: (160, 200, 240), 3: (110, 160, 225),
           4: (255, 225, 150), 5: (250, 175, 90), 7: (220, 85, 55)}
GREY = (236, 236, 236)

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
        f = self.T if sheet else self.M_
        ap = {'MC': MTextEntityAlignment.MIDDLE_CENTER, 'MR': MTextEntityAlignment.MIDDLE_RIGHT,
              'ML': MTextEntityAlignment.MIDDLE_LEFT, 'TR': MTextEntityAlignment.TOP_RIGHT,
              'TC': MTextEntityAlignment.TOP_CENTER, 'TL': MTextEntityAlignment.TOP_LEFT}[align]
        at = {'layer': lay, 'style': 'FA', 'char_height': h}
        if color is not None: at['color'] = color
        if width: at['width'] = width
        if rot: at['rotation'] = rot
        m = self.msp.add_mtext(s, dxfattribs=at)
        m.set_location(f(x, y), attachment_point=ap)
        return m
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
    # title block (right-bottom)
    x0, x1 = 1060, SW - 20
    sh.rect(x0, 20, x1, 250, 'FRAME', lineweight=50)
    for y in (70, 120, 170, 210):
        sh.pline([(x0, y), (x1, y)], 'FRAME', sheet=True)
    sh.text('طرح آماده‌سازی زمین - محله پیشنهادی', x1 - 15, 230, 11, 'TITLE', 'MR')
    sh.text(f'بند {fa(code.replace("-", "-"))}', x0 + 15, 230, 11, 'TITLE', 'ML')
    sh.text(title, x1 - 15, 190, 12, 'TITLE', 'MR')
    sh.text(extra, x1 - 15, 145, 8, 'TEXT', 'MR')
    sh.text('مقیاس: ۱:۲۰۰۰ (کاغذ A1)     واحد: متر', x1 - 15, 95, 7, 'TEXT', 'MR')
    sh.text('مبنا: پلان طرح کارفرما؛ ابعاد، جمعیت و ضوابط بر اساس فرضیات اعلام‌شده', x1 - 15, 45, 6, 'TEXT', 'MR')
    sh.text('شماره نقشه: ' + fa(code), x0 + 15, 95, 7, 'TEXT', 'ML')
    sh.text('تاریخ: آذر ۱۴۰۵', x0 + 15, 45, 6, 'TEXT', 'ML')
    # north arrow
    nx, ny = 960, 1060
    sh.pline([(nx, ny + 40), (nx - 14, ny - 20), (nx, ny - 8), (nx, ny + 40)], 'FRAME', close=True, sheet=True)
    h = sh.msp.add_hatch(dxfattribs={'layer': 'FRAME'}); h.set_solid_fill(color=7, rgb=(30, 30, 30))
    h.paths.add_polyline_path([sh.T(nx, ny + 40), sh.T(nx + 14, ny - 20), sh.T(nx, ny - 8)], is_closed=True)
    sh.pline([(nx, ny + 40), (nx + 14, ny - 20), (nx, ny - 8)], 'FRAME', close=True, sheet=True)
    sh.text('N', nx, ny + 58, 14, 'FRAME', 'MC')
    sh.text('شمال (فرضی)', nx, ny - 38, 6, 'FRAME', 'MC')
    # scale bar (0-200 m)
    bx0, by = 120, 230
    for i in range(4):
        x = bx0 + i * 50
        if i % 2 == 0:
            sh.fillrect(x, by, x + 50, by + 8, 'FRAME', (40, 40, 40))
        else:
            sh.rect(x, by, x + 50, by + 8, 'FRAME')
        sh.text(fa(i * 50), x, by - 10, 6, 'FRAME', 'MC')
    sh.text(fa(200) + ' متر', bx0 + 200, by - 10, 6, 'FRAME', 'MC')
    sh.text(title, (MAP_OX + 744 / 2) + 0, SH - 60, 18, 'TITLE', 'MC')

def draw_site_outline(sh):
    sh.outline(SITE, 'SITE-BOUNDARY', lw=70)

def draw_roads_base(sh, colored=True, grey=False):
    for s in M['streets']:
        rgb = USES[s['use']][1] if not grey else (225, 225, 225)
        sh.hatch(s['poly'], f'ROAD-{s["use"]}', rgb, outline=False)
    # road edges
    sh.outline(M['roads'], 'ROAD-EDGE', color=8)

OPEN_USES = ('GRN', 'OPN')
def is_open(p):
    return p['use'] in ('GRN', 'OPN', 'PLY', 'SQR') or p['id'] in ('S1', 'S2')
def ordered():
    return [p for p in M['parcels'] if p['use'] in OPEN_USES] + [p for p in M['parcels'] if p['use'] not in OPEN_USES]

def landuse_map(sh, unit):
    for p in ordered():
        if unit in ('U1', 'U2'):
            gin = p['poly'].intersection(U[unit]); gout = p['poly'].difference(U[unit])
            if gout.area > 0.5:
                sh.hatch(gout, 'LU-OTHER-UNIT', GREY, olay='LU-OTHER-UNIT-LINE', ocolor=8)
            g = gin
        else:
            g = p['poly']
        if g.area > 0.5:
            sh.hatch(g, 'LU-' + p['use'], USES[p['use']][1], olay='PARCEL', ocolor=7)
    for s in M['streets']:
        if unit in ('U1', 'U2'):
            gin = s['poly'].intersection(U[unit]); gout = s['poly'].difference(U[unit])
            sh.hatch(gout, 'LU-OTHER-UNIT', (246, 246, 246), outline=False)
            sh.hatch(gin, 'ROAD-' + s['use'], USES[s['use']][1], outline=False)
        else:
            sh.hatch(s['poly'], 'ROAD-' + s['use'], USES[s['use']][1], outline=False)
    draw_site_outline(sh)
    # unit boundary
    for u in ('U1', 'U2'):
        sh.outline(U[u], 'UNIT-BOUNDARY', color=1, lw=50)
    # labels
    short = {'RES': 'مسکونی', 'COM': 'تجاری', 'EDK': 'کودکستان', 'EDP': 'دبستان', 'EDS': 'دبیرستان', 'REL': 'مسجد',
             'CUL': 'فرهنگی', 'HEA': 'درمانی', 'SPO': 'ورزشی', 'GRN': 'پارک', 'PLY': 'بازی', 'SQR': 'میدان',
             'ADM': 'انتظامی', 'UTL': 'تأسیسات', 'PRK': 'پارکینگ', 'OPN': ''}
    for p in M['parcels']:
        g = p['poly'] if unit == 'ALL' else p['poly'].intersection(U[unit])
        if g.area < 300 or (p['use'] == 'OPN') or (p['use'] == 'GRN' and g.area < 2500):
            continue
        if p['id'] in ('S1', 'S2'):
            continue
        x, y = label_point(g)
        sh.text(short[p['use']], x, y + 3.5, 5.5, 'LABEL', 'MC', sheet=False)
        sh.text(fa(round(g.area)), x, y - 4.5, 4.2, 'LABEL', 'MC', sheet=False, color=8)
    # unit names
    sh.text('واحد همسایگی ۱', *P(250, 140), 9, 'UNIT-LABEL', 'MC', sheet=False, color=1)
    sh.text('واحد همسایگی ۲', *P(430, 770), 9, 'UNIT-LABEL', 'MC', sheet=False, color=1)

def table(sh, x1, ytop, cols, rows, head, rowh=13, h=5.5, fills=None, title=None):
    """cols: list of (title, width); x1 right edge; rows: list of lists (first item rightmost col)"""
    if title:
        sh.text(title, x1, ytop + 14, 8, 'TABLE-TEXT', 'MR')
    W = sum(w for _, w in cols)
    x0 = x1 - W
    y = ytop
    # header
    sh.fillrect(x0, y - rowh * 1.4, x1, y, 'TABLE-HEAD', (225, 230, 240))
    xr = x1
    for (t, w) in cols:
        sh.text(t, xr - w / 2, y - rowh * 0.7, h * 0.95, 'TABLE-TEXT', 'MC')
        xr -= w
    y -= rowh * 1.4
    for i, r in enumerate(rows):
        bold = r and str(r[0]).startswith('جمع')
        if bold:
            sh.fillrect(x0, y - rowh, x1, y, 'TABLE-HEAD', (240, 240, 240))
        xr = x1
        for j, ((t, w), v) in enumerate(zip(cols, r)):
            if fills and j == 0 and fills[i] is not None:
                sh.fillrect(xr - w + 3, y - rowh + 3, xr - 3, y - 3, 'TABLE-SWATCH', fills[i])
            elif j == 0 and fills is not None:
                pass
            else:
                al = 'MR' if (j == (1 if fills else 0)) else 'MC'
                xx = xr - 4 if al == 'MR' else xr - w / 2
                sh.text(str(v), xx, y - rowh / 2, h, 'TABLE-TEXT', al)
            xr -= w
        y -= rowh
    # grid
    yb = y
    sh.rect(x0, yb, x1, ytop, 'TABLE')
    xr = x1
    for (_, w) in cols[:-1]:
        xr -= w
        sh.pline([(xr, yb), (xr, ytop)], 'TABLE', sheet=True)
    yy = ytop - rowh * 1.4
    while yy > yb + 0.1:
        sh.pline([(x0, yy), (x1, yy)], 'TABLE', sheet=True)
        yy -= rowh
    return yb

def landuse_table(sh, unit):
    pop = POP[unit]
    tot = sum(A[unit].values())
    rows, fills = [], []
    for c in USE_ORDER:
        a = A[unit][c]
        if a < 1:
            continue
        rows.append(['', USES[c][0], fa(round(a)), fa(100 * a / tot, 1), fa(a / pop, 2), fa(USES[c][2])])
        fills.append(USES[c][1])
    rows.append(['', 'جمع کل', fa(round(tot)), fa(100.0, 1), fa(tot / pop, 2), ''])
    fills.append(None)
    cols = [('', 28), ('کاربری', 175), ('مساحت (مترمربع)', 92), ('درصد', 55), ('سرانه (م.م/نفر)', 82), ('سرانه مرجع رایج', 92)]
    x1 = SW - 40
    yb = table(sh, x1, 1090, cols, rows, None, rowh=13.5, h=5.6, fills=fills,
               title=f'جدول سطوح و سرانه کاربری‌ها - {UNIT_NAME[unit]}')
    info = [f'جمعیت پیشنهادی: {fa(pop)} نفر  ({fa(round(pop / HH_SIZE))} خانوار با بعد {fa("3.3")})',
            f'مساحت: {fa(tot / 10000, 2)} هکتار     تراکم ناخالص جمعیت: {fa(pop / (tot / 10000))} نفر در هکتار',
            f'تراکم خالص مسکونی: {fa(pop / (A[unit]["RES"] / 10000))} نفر در هکتار']
    for i, s in enumerate(info):
        sh.text(s, x1, yb - 16 - i * 13, 6.2, 'TABLE-TEXT', 'MR')
    notes = ['یادداشت‌ها:',
             '۱- خدمات سطح محله (ورزشی، دبیرستان، مرکز تجاری، مرکز بهداشت، انتظامی و فرهنگی) در یکی از دو واحد',
             '   مستقر شده و به کل جمعیت محله خدمات می‌دهد؛ سرانه کل در جدول بند ۵-۱-۳ آمده است.',
             '۲- سرانه مرجع: محدوده رایج در طرح‌های تفصیلی شهرهای ایران؛ با ضوابط طرح تفصیلی شهر مربوط تطبیق شود.',
             '۳- معابر و فضاهای باز تا محور مرز دو واحد، بین دو واحد تقسیم شده‌اند.']
    for i, s in enumerate(notes):
        sh.text(s, x1, yb - 64 - i * 11, 5.2, 'NOTE', 'MR')

# --------------- sheet 5-2 network ---------------
def network_map(sh):
    # external peripheral road (context, outside site)
    outer = SITE.buffer(28, join_style=2).difference(SITE.buffer(2, join_style=2))
    sh.hatch(outer, 'NET-EXTERNAL', (245, 245, 245), outline=True, olay='NET-EXTERNAL-LINE', ocolor=8)
    for p in ordered():
        col = (250, 228, 228) if p['use'] not in ('GRN', 'OPN', 'PLY', 'SQR') else (232, 244, 226)
        sh.hatch(p['poly'], 'BASE-PARCEL', col, olay='BASE-PARCEL-LINE', ocolor=8)
    for s in M['streets']:
        rgb = {'COL': (215, 80, 60), 'LOC': (245, 175, 70), 'PED': (90, 170, 90)}[s['use']]
        sh.hatch(s['poly'], 'NET-' + s['use'], rgb, outline=False)
    draw_site_outline(sh)
    # centerlines
    for s in M['streets']:
        geoms = [s['line']] if s['line'].geom_type in ('LineString', 'LinearRing') else list(getattr(s['line'], 'geoms', []))
        for g in geoms:
            if g.length > 0:
                sh.pline(list(g.coords), 'NET-AXIS', linetype='CENTER', color=7, ltscale=0.5)
    sh.text('خیابان شریانی درجه ۲ پیرامونی (فرضی - خارج از محدوده طرح)', *P(560, 22), 6, 'LABEL', 'MC', sheet=False, rot=8.5)
    # width labels
    done = set()
    for s in M['streets']:
        g = s['line']
        if g.is_empty or s['id'] in done:
            continue
        geoms = [g] if g.geom_type in ('LineString', 'LinearRing') else list(g.geoms)
        seg = max(geoms, key=lambda q: q.length)
        if seg.length < 40:
            continue
        mid = seg.interpolate(0.5, normalized=True)
        c = list(seg.coords)
        # find segment containing mid
        best = None
        for a, b in zip(c[:-1], c[1:]):
            l = LineString([a, b])
            if l.distance(mid) < 0.01:
                best = (a, b)
        a, b = best or (c[0], c[1])
        ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        if ang > 90: ang -= 180
        if ang < -90: ang += 180
        wtxt = {'COL': '۱۴ متری', 'LOC': '۱۰ متری', 'PED': 'پیاده ۶ متری'}[s['use']]
        if s['id'] == 'R0': wtxt = 'میدان - ۱۰ متری'
        sh.text(wtxt, mid.x, mid.y, 4.2, 'NET-LABEL', 'MC', sheet=False, rot=ang)
    for (x, y) in CUL_DE_SACS:
        c = sh.M_(x, y)
        sh.msp.add_circle(c, 5, dxfattribs={'layer': 'NET-CULDESAC', 'color': 1, 'lineweight': 50})
        sh.text('بن‌بست', x, y + 10, 4.5, 'NET-LABEL', 'MC', sheet=False, color=1)
    # roundabout label
    cx, cy = RING_C
    sh.text('میدان مرکز محله', cx, cy, 6, 'LABEL', 'MC', sheet=False)

def network_table(sh):
    rows, fills = [], []
    tot_area = 0
    clsname = {'COL': 'معبر جمع‌کننده (فرعی درجه ۱)', 'LOC': 'معبر محلی دسترسی', 'PED': 'پیاده‌راه / مسیر دوچرخه'}
    rgb = {'COL': (215, 80, 60), 'LOC': (245, 175, 70), 'PED': (90, 170, 90)}
    width = {'COL': '۱۴', 'LOC': '۱۰', 'PED': '۶'}
    speed = {'COL': '۵۰', 'LOC': '۳۰', 'PED': '-'}
    for c in ('COL', 'LOC', 'PED'):
        L = sum(s['line'].length for s in M['streets'] if s['use'] == c)
        a = sum(s['poly'].area for s in M['streets'] if s['use'] == c)
        tot_area += a
        rows.append(['', clsname[c], width[c], fa(round(L)), fa(round(a)), fa(100 * a / SITE.area, 1), speed[c]])
        fills.append(rgb[c])
    rows.append(['', 'جمع', '', fa(round(sum(s['line'].length for s in M['streets']))), fa(round(tot_area)),
                 fa(100 * tot_area / SITE.area, 1), ''])
    fills.append(None)
    cols = [('', 28), ('سلسله‌مراتب معبر', 160), ('عرض (متر)', 55), ('طول محور (متر)', 80), ('مساحت (مترمربع)', 85),
            ('درصد از محله', 70), ('سرعت طرح km/h', 70)]
    x1 = SW - 40
    yb = table(sh, x1, 1090, cols, rows, None, rowh=15, h=5.6, fills=fills, title='جدول مشخصات شبکه ارتباطی پیشنهادی')
    notes = ['اصول طراحی شبکه:',
             '- دسترسی سواره اصلی از خیابان‌های پیرامونی و از طریق چهار معبر جمع‌کننده ۱۴ متری به مرکز محله.',
             '- میدان مرکز محله (دایره طرح) گره اصلی شبکه و محل تجمع خدمات است.',
             '- معابر محلی ۱۰ متری دسترسی مستقیم به بلوک‌ها را تأمین می‌کنند؛ دو معبر بن‌بست کوتاه با علامت مشخص شده.',
             '- پیاده‌راه‌های ۶ متری، مدارس، پارک‌ها و فضاهای بازی را بدون عبور از معابر جمع‌کننده به هم وصل می‌کنند.',
             '- مقطع نمونه ۱۴ متری: ۲×۳٫۵ سواره + ۲×۱ پارک حاشیه‌ای (بخشی) + ۲×۲٫۵ پیاده‌رو و درخت‌کاری.',
             '- مقطع نمونه ۱۰ متری: ۶ سواره دوطرفه + ۲×۲ پیاده‌رو.',
             '- عرض‌ها پیشنهادی است و باید با ضوابط طرح تفصیلی و نظر کارفرما تطبیق یابد.']
    for i, s in enumerate(notes):
        sh.text(s, x1, yb - 20 - i * 12, 5.4, 'NOTE', 'MR')
    # legend extra
    ly = yb - 20 - len(notes) * 12 - 20
    sh.text('خط محور معبر', x1 - 40, ly, 5.5, 'NOTE', 'MR')
    sh.pline([(x1 - 30, ly), (x1, ly)], 'NET-AXIS', sheet=True, linetype='CENTER', ltscale=0.5)
    sh.msp.add_circle(sh.T(x1 - 140, ly), 5, dxfattribs={'layer': 'NET-CULDESAC', 'color': 1})
    sh.text('انتهای بن‌بست', x1 - 150, ly, 5.5, 'NOTE', 'MR')

# --------------- sheet 5-3 zones ---------------
def zone_map(sh):
    for p in ordered():
        if p['use'] == 'RES':
            sh.hatch(p['poly'], 'ZONE-' + p['zone'], ZONE_RGB[p['zone']], olay='PARCEL', ocolor=7)
        else:
            col = (232, 244, 226) if p['use'] in ('GRN', 'OPN', 'PLY', 'SQR') else (225, 225, 225)
            sh.hatch(p['poly'], 'ZONE-NONRES', col, olay='BASE-PARCEL-LINE', ocolor=8)
    for s in M['streets']:
        sh.hatch(s['poly'], 'ROAD-' + s['use'], (250, 250, 250), outline=False)
    sh.outline(M['roads'], 'ROAD-EDGE', color=8)
    draw_site_outline(sh)
    for u in ('U1', 'U2'):
        sh.outline(U[u], 'UNIT-BOUNDARY', color=1, lw=50)
    for p in M['parcels']:
        if p['use'] == 'RES':
            x, y = label_point(p['poly'])
            sh.text(p['zone'], x, y + 3, 7, 'LABEL', 'MC', sheet=False)
            sh.text(ZONES[p['zone']][0], x, y - 5.5, 4.2, 'LABEL', 'MC', sheet=False)
        elif p['poly'].area > 1000 and p['use'] not in ('GRN', 'OPN', 'SQR', 'PLY'):
            x, y = label_point(p['poly'])
            sh.text('خدمات', x, y, 4.5, 'LABEL', 'MC', sheet=False, color=8)

def zone_table(sh):
    rows, fills = [], []
    for z in ('R1', 'R2', 'R3'):
        nm, fl, cov = ZONES[z]
        a = ZA['ALL'][z]
        gfa = a * cov * fl
        popz = gfa / GFA_PER_CAPITA
        rows.append(['', f'{nm} ({z})', fa(round(a)), fa(100 * a / A['ALL']['RES'], 1), fa(round(cov * 100)), fa(fl),
                     fa(round(cov * fl * 100)), fa(round(gfa / (HH_SIZE * GFA_PER_CAPITA))), fa(round(popz / 10) * 10),
                     fa(round(popz / (a / 1e4)))])
        fills.append(ZONE_RGB[z])
    a = A['ALL']['RES']; gfa = CAP['ALL']['gfa']
    rows.append(['', 'جمع مسکونی', fa(round(a)), fa(100.0, 1), '', '', fa(round(100 * gfa / a)),
                 fa(round(gfa / (HH_SIZE * GFA_PER_CAPITA))), fa(round(CAP['ALL']['pop'] / 10) * 10),
                 fa(round(CAP['ALL']['pop'] / (a / 1e4)))])
    fills.append(None)
    cols = [('', 26), ('زیرپهنه', 105), ('مساحت (م.م)', 70), ('درصد', 45), ('سطح اشغال٪', 55), ('طبقات', 42),
            ('تراکم ساختمانی٪', 68), ('واحد مسکونی', 60), ('جمعیت', 55), ('تراکم خالص نفر/هکتار', 72)]
    x1 = SW - 32
    yb = table(sh, x1, 1090, cols, rows, None, rowh=15, h=5.2, fills=fills, title='جدول مشخصات زیرپهنه‌های مسکونی پیشنهادی')
    notes = ['ضوابط پیشنهادی زیرپهنه‌ها:',
             f'- زیرپهنه تراکم کم (R1): حداکثر ۴ طبقه روی پیلوت، سطح اشغال ۶۰٪، لبه‌های غربی و آرام محله.',
             f'- زیرپهنه تراکم متوسط (R2): حداکثر ۵ طبقه روی پیلوت، سطح اشغال ۶۰٪، بدنه اصلی مسکونی.',
             f'- زیرپهنه تراکم زیاد (R3): حداکثر ۷ طبقه روی پیلوت، سطح اشغال ۵۰٪، مجاور معابر جمع‌کننده و مجموعه ورزشی.',
             f'- مبنای برآورد: {fa(36)} مترمربع زیربنای ناخالص برای هر نفر و بعد خانوار {fa("3.3")} نفر.',
             f'- جمعیت پیشنهادی محله (گرد شده): {fa(POP["ALL"])} نفر؛ واحد ۱: {fa(POP["U1"])} و واحد ۲: {fa(POP["U2"])} نفر.',
             '- پارکینگ هر واحد مسکونی در پیلوت یا زیرزمین همان قطعه تأمین شود.']
    for i, s in enumerate(notes):
        sh.text(s, x1, yb - 20 - i * 12, 5.4, 'NOTE', 'MR')
    # legend non-res
    ly = yb - 20 - len(notes) * 12 - 22
    sh.fillrect(x1 - 26, ly - 6, x1, ly + 6, 'TABLE-SWATCH', (225, 225, 225))
    sh.text('کاربری‌های خدماتی (غیرمسکونی)', x1 - 32, ly, 5.5, 'NOTE', 'MR')
    sh.fillrect(x1 - 26, ly - 26, x1, ly - 14, 'TABLE-SWATCH', (232, 244, 226))
    sh.text('فضای سبز، باز و میدان', x1 - 32, ly - 20, 5.5, 'NOTE', 'MR')

# --------------- sheet 5-4 floors ---------------
def floors_map(sh):
    for p in ordered():
        f = p['floors'] or 0
        if is_open(p):
            sh.hatch(p['poly'], 'FLR-OPEN', (232, 244, 226), olay='BASE-PARCEL-LINE', ocolor=8)
            continue
        sh.hatch(p['poly'], f'FLR-{f}', FLR_RGB[f], olay='PARCEL', ocolor=7)
    for s in M['streets']:
        sh.hatch(s['poly'], 'ROAD-' + s['use'], (250, 250, 250), outline=False)
    sh.outline(M['roads'], 'ROAD-EDGE', color=8)
    draw_site_outline(sh)
    for p in M['parcels']:
        if is_open(p) or p['poly'].area < 300:
            continue
        x, y = label_point(p['poly'])
        f = p['floors']
        sh.text('P' if f == 0 else fa(f), x, y + 1.5, 9 if f else 7, 'LABEL', 'MC', sheet=False)
        sh.text('طبقه' if f else 'هم‌سطح', x, y - 7, 4, 'LABEL', 'MC', sheet=False, color=8)

def floors_table(sh):
    rows, fills = [], []
    groups = {}
    for p in M['parcels']:
        if is_open(p):
            continue
        groups.setdefault(p['floors'], []).append(p)
    desc = {0: 'پارکینگ عمومی هم‌سطح', 1: 'کودکستان، ورزشی، تأسیسات', 2: 'آموزشی، مذهبی، درمانی، فرهنگی، اداری، تجاری روزانه',
            3: 'تجاری - خدماتی محله', 4: 'مسکونی R1', 5: 'مسکونی R2', 7: 'مسکونی R3'}
    tot_land = tot_gfa = 0
    for f in sorted(groups):
        ps = groups[f]
        a = sum(p['poly'].area for p in ps)
        cov = ZONES[ps[0]['zone']][2] if ps[0]['use'] == 'RES' else (0.0 if f == 0 else 0.6)
        if f == 1 and any(p['use'] == 'SPO' for p in ps):
            cov = 0.5
        gfa = a * cov * max(f, 0)
        tot_land += a; tot_gfa += gfa
        rows.append(['', fa(f) + ' طبقه' if f else 'هم‌سطح', desc[f], fa(len(ps)), fa(round(a)), fa(round(gfa))])
        fills.append(FLR_RGB[f])
    rows.append(['', 'جمع', '', fa(sum(len(v) for v in groups.values())), fa(round(tot_land)), fa(round(tot_gfa))])
    fills.append(None)
    cols = [('', 26), ('تعداد طبقات', 70), ('کاربری‌ها', 230), ('تعداد قطعه', 52), ('مساحت زمین (م.م)', 82), ('زیربنای تقریبی (م.م)', 92)]
    x1 = SW - 32
    yb = table(sh, x1, 1090, cols, rows, None, rowh=15, h=5.2, fills=fills, title='جدول تعداد طبقات پیشنهادی')
    avg = CAP['ALL']['gfa'] / sum(a * ZONES[z][2] for z, a in ZA['ALL'].items())
    notes = ['یادداشت‌ها:',
             '- تعداد طبقات بدون احتساب پیلوت و زیرزمین است.',
             f'- میانگین وزنی طبقات مسکونی: {fa(avg, 1)} طبقه؛ تراکم ساختمانی کل محله: {fa(100 * tot_gfa / SITE.area)}٪ (ناخالص).',
             '- بلندترین بلوک‌ها (۷ طبقه) در شمال و شرق محله و مجاور معابر ۱۴ متری قرار گرفته‌اند تا سایه‌اندازی',
             '  بر فضاهای باز و مدارس کمینه شود؛ لبه غربی با ۴ طبقه به بافت پیرامون پیوند می‌خورد.',
             '- سطح اشغال خدمات ۶۰٪ (ورزشی ۵۰٪) فرض شده است.']
    for i, s in enumerate(notes):
        sh.text(s, x1, yb - 20 - i * 12, 5.4, 'NOTE', 'MR')

LAYERS = {
 'FRAME': 7, 'TITLE': 7, 'TEXT': 7, 'NOTE': 8, 'LABEL': 7, 'UNIT-LABEL': 1, 'TABLE': 7, 'TABLE-TEXT': 7,
 'TABLE-HEAD': 9, 'TABLE-SWATCH': 7, 'SITE-BOUNDARY': 1, 'UNIT-BOUNDARY': 1, 'PARCEL': 7, 'ROAD-EDGE': 8,
 'NET-AXIS': 7, 'NET-LABEL': 7, 'NET-CULDESAC': 1, 'BASE-PARCEL': 9, 'BASE-PARCEL-LINE': 8,
}

def setup_layers(doc):
    for k, c in LAYERS.items():
        layer(doc, k, c, 'DASHED' if k == 'UNIT-BOUNDARY' else 'CONTINUOUS')

def draw(doc, msp, which, ox, oy):
    code, title, kind = which
    sh = Sheet(doc, msp, ox, oy)
    if kind in ('U1', 'U2', 'ALL'):
        pop = POP[kind]
        landuse_map(sh, kind)
        landuse_table(sh, kind)
        extra = f'{UNIT_NAME[kind]} - جمعیت {fa(pop)} نفر - مساحت {fa(sum(A[kind].values()) / 1e4, 2)} هکتار'
    elif kind == 'NET':
        network_map(sh); network_table(sh); extra = 'سلسله‌مراتب و عرض معابر'
    elif kind == 'ZON':
        zone_map(sh); zone_table(sh); extra = 'زیرپهنه‌های R1 / R2 / R3'
    else:
        floors_map(sh); floors_table(sh); extra = 'تعداد طبقات هر بلوک (بدون پیلوت)'
    frame(sh, code, title, extra)
    sh.text('مرز واحد همسایگی', 0, 0, 0.01, 'NOTE') if False else None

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
    return full, singles

if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser('~/workspace/karlancer/land-preparation-plan/work/dxf')
    full, singles = build_all(out)
    print(full); print('\n'.join(singles))
    print('POP', POP)
