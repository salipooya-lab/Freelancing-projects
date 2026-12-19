# AutoCAD-safe Persian text: split every line into single-direction runs, place each run as its own
# TEXT entity (right-to-left), no ZWNJ, no auto-wrapping. Also: convert text to filled outlines.
import os, re, math
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.basePen import BasePen

class FlatPen(BasePen):
    def __init__(self, out, n=4, glyphSet=None):
        super().__init__(glyphSet); self.out = out; self.n = n
    def _moveTo(self, p): self.out.moveTo(p)
    def _lineTo(self, p): self.out.lineTo(p)
    def _qCurveToOne(self, p1, p2):
        p0 = self._getCurrentPoint()
        for i in range(1, self.n + 1):
            t = i / self.n; a = (1 - t) ** 2; b = 2 * (1 - t) * t; c = t * t
            self.out.lineTo((a * p0[0] + b * p1[0] + c * p2[0], a * p0[1] + b * p1[1] + c * p2[1]))
    def _curveToOne(self, p1, p2, p3):
        p0 = self._getCurrentPoint()
        for i in range(1, self.n + 1):
            t = i / self.n; m = 1 - t
            self.out.lineTo((m**3*p0[0]+3*m*m*t*p1[0]+3*m*t*t*p2[0]+t**3*p3[0], m**3*p0[1]+3*m*m*t*p1[1]+3*m*t*t*p2[1]+t**3*p3[1]))
    def _closePath(self): self.out.closePath()
    def _endPath(self): self.out.endPath()
import pathops
from ezdxf.enums import TextEntityAlignment

FONT_PATH = os.path.expanduser('~/.local/share/fonts/Vazirmatn-Regular.ttf')
_blob = hb.Blob.from_file_path(FONT_PATH)
_face = hb.Face(_blob)
_font = hb.Font(_face)
_tt = TTFont(FONT_PATH)
_gs = _tt.getGlyphSet()
_order = _tt.getGlyphOrder()
UPM = _tt['head'].unitsPerEm
# text height h == height of Persian alef
_alef = _tt['glyf'][_tt.getBestCmap()[ord('ا')]]
ALEF_H = _alef.yMax - max(0, _alef.yMin)
K = 1.0 / ALEF_H            # model units per font unit, per unit text height

FIX = {'حمل‌ونقل': 'حمل و نقل', 'حمل‌و‌نقل': 'حمل و نقل'}
def clean(s):
    for a, b in FIX.items():
        s = s.replace(a, b)
    s = s.replace('\u200c', ' ').replace('\u0640', '').replace('\u200f', '').replace('\u200e', '')
    s = s.replace('\u2068', '').replace('\u2069', '')
    return re.sub(r'  +', '  ', s)

def cls(ch):
    o = ord(ch)
    if ch.isspace():
        return 'S'
    if ch.isdigit() or ('a' <= ch.lower() <= 'z'):
        return 'N'
    if ch in '٫٬٪%':
        return 'N'
    if 0x0600 <= o <= 0x06FF or 0xFB50 <= o <= 0xFEFF:
        return 'A'
    return 'O'

MIRROR = {'(': ')', ')': '(', '«': '»', '»': '«', '[': ']', ']': '[', '<': '>', '>': '<', '≥': '≤', '≤': '≥'}

def runs(s):
    """logical string -> list of (text, kind, space_before) in visual right-to-left order."""
    s = clean(s).strip()
    c = [cls(ch) for ch in s]
    n = len(s)
    # neutrals glued between two N chars (no spaces) join the number run: 1:2000, 2×3, R111/R112
    for i in range(1, n - 1):
        if c[i] == 'O' and c[i - 1] == 'N' and c[i + 1] == 'N' and s[i] in ':/.,×x+-=_':
            c[i] = 'N'
    out = []; i = 0; sp = False
    while i < n:
        k = c[i]
        if k == 'S':
            sp = True; i += 1; continue
        if k == 'A':
            j = i
            while j < n:
                if c[j] == 'A':
                    j += 1
                elif c[j] == 'S':
                    m = j
                    while m < n and c[m] == 'S':
                        m += 1
                    if m < n and c[m] == 'A':
                        j = m
                    else:
                        break
                else:
                    break
            out.append((s[i:j], 'A', sp))
        elif k == 'N':
            j = i
            while j < n and c[j] == 'N':
                j += 1
            out.append((s[i:j], 'N', sp))
        else:
            j = i + 1
            out.append((MIRROR.get(s[i], s[i]), 'O', sp))
        sp = False; i = j
    return out

def shape(text, rtl):
    buf = hb.Buffer(); buf.add_str(text); buf.guess_segment_properties()
    buf.direction = 'rtl' if rtl else 'ltr'
    hb.shape(_font, buf, {})
    return buf.glyph_infos, buf.glyph_positions

def width(text, kind='A'):
    _, pos = shape(text, kind == 'A')
    return sum(p.x_advance for p in pos) * K

SPACE = width(' ', 'N')

def layout(s, h):
    """-> (list of (text, kind, x_left_rel, x_right_rel)), total width ; x measured leftwards from right edge 0."""
    rs = runs(s)
    items = []; x = 0.0
    for idx, (t, k, sp) in enumerate(rs):
        if idx:
            x += (SPACE if sp else 0.06) * h
        w = width(t, k) * h
        items.append((t, k, -(x + w), -x))
        x += w
    return items, x

def wrap(s, h, maxw):
    """greedy word wrap of a logical line using measured widths."""
    words = clean(s).split(' ')
    lines = []; cur = ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if cur and layout(t, h)[1] > maxw:
            lines.append(cur); cur = w
        else:
            cur = t
    if cur:
        lines.append(cur)
    return lines

# ----------------------------------------------------------------- outline geometry
def outline_loops(text, kind, h, tol_pts=None):
    if tol_pts is None:
        tol_pts = 2 if h < 5.5 else 3
    """loops (list of [(x,y)]) of the shaped run, origin at left baseline, in model units."""
    infos, pos = shape(text, kind == 'A')
    path = pathops.Path()
    pen = FlatPen(path.getPen(), tol_pts, _gs)
    x = 0
    sc = K * h
    for inf, p in zip(infos, pos):
        gname = _order[inf.codepoint]
        tp = TransformPen(pen, (sc, 0, 0, sc, (x + p.x_offset) * sc, p.y_offset * sc))
        _gs[gname].draw(tp)
        x += p.x_advance
    try:
        path.simplify(fix_winding=True)
    except Exception:
        pass
    rec = RecordingPen(); path.draw(rec)
    loops = []; cur = []; last = None
    for op, args in rec.value:
        if op == 'moveTo':
            cur = [args[0]]; last = args[0]
        elif op == 'lineTo':
            cur.append(args[0]); last = args[0]
        elif op == 'qCurveTo':
            pts = list(args)
            # implied on-curve points between consecutive off-curve points
            on = last
            offs = pts[:-1]; end = pts[-1]
            segs = []
            for i, off in enumerate(offs):
                nxt = end if i == len(offs) - 1 else ((off[0] + offs[i + 1][0]) / 2, (off[1] + offs[i + 1][1]) / 2)
                segs.append((on, off, nxt)); on = nxt
            for p0, p1, p2 in segs:
                for t in [i / tol_pts for i in range(1, tol_pts + 1)]:
                    a = (1 - t) ** 2; b = 2 * (1 - t) * t; c_ = t * t
                    cur.append((a * p0[0] + b * p1[0] + c_ * p2[0], a * p0[1] + b * p1[1] + c_ * p2[1]))
            last = end
        elif op == 'curveTo':
            p0 = last; p1, p2, p3 = args
            for t in [i / tol_pts for i in range(1, tol_pts + 1)]:
                mt = 1 - t
                cur.append((mt**3 * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t**3 * p3[0],
                            mt**3 * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t**3 * p3[1]))
            last = p3
        elif op in ('closePath', 'endPath'):
            if len(cur) >= 3:
                loops.append(cur)
            cur = []
    return loops, x * sc
