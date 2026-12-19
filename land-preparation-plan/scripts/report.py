# Word report: chapter 4 (vision & goals) + chapter 5 (land preparation plan), Persian RTL
import sys, os, re, json
sys.path.insert(0, os.path.dirname(__file__))
from dxfbuild import M, A, G, DU, POP, ZA, ZDU, USES, USE_ORDER, ACTIVITY, ZONES, ZONE_ORDER, SITE, HH_SIZE, \
    STD_1389, PLAZA_R, UNIT_NAME, is_open, U
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.text import WD_BREAK
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

ROOT = os.path.expanduser('~/workspace/karlancer/land-preparation-plan')
FD = str.maketrans('0123456789', '۰۱۲۳۴۵۶۷۸۹')
def fa(x, nd=0):
    if isinstance(x, str):
        return x.translate(FD)
    s = f'{x:,.{nd}f}'.replace(',', '٬').replace('.', '٫')
    return s.translate(FD)

FA_FONT, LAT_FONT = 'B Nazanin', 'Times New Roman'
BODY = 13
LAT_RE = re.compile(r'([A-Za-z][A-Za-z0-9_\-/.=]*)')

def _rpr(r, size, bold, latin):
    rp = r._r.get_or_add_rPr()
    f = OxmlElement('w:rFonts')
    for k in ('w:ascii', 'w:hAnsi'):
        f.set(qn(k), LAT_FONT)
    f.set(qn('w:cs'), FA_FONT)
    rp.insert(0, f)
    if bold:
        rp.append(OxmlElement('w:b')); rp.append(OxmlElement('w:bCs'))
    if not latin:
        rp.append(OxmlElement('w:rtl'))
    sz = OxmlElement('w:sz'); sz.set(qn('w:val'), str(int((size - 2 if latin else size) * 2))); rp.append(sz)
    sc = OxmlElement('w:szCs'); sc.set(qn('w:val'), str(int(size * 2))); rp.append(sc)

def add_runs(p, text, size=BODY, bold=False):
    for part in LAT_RE.split(text):
        if not part:
            continue
        latin = bool(LAT_RE.fullmatch(part))
        segs = part.split('\n')
        for i, sg in enumerate(segs):
            if i:
                p.add_run().add_break()
            if sg:
                r = p.add_run(sg)
                _rpr(r, size, bold, latin)
    return p

def para_fmt(p, align='right', before=0, after=4, line=1.15, keep=False):
    pPr = p._p.get_or_add_pPr()
    pPr.append(OxmlElement('w:bidi'))
    jc = OxmlElement('w:jc')
    # bidi paragraph: Word/LibreOffice read jc=left as the leading (right) edge
    jc.set(qn('w:val'), {'right': 'left', 'center': 'center', 'justify': 'both', 'left': 'right'}[align])
    pPr.append(jc)
    pf = p.paragraph_format
    pf.space_before = Pt(before); pf.space_after = Pt(after); pf.line_spacing = line
    if keep:
        pf.keep_with_next = True
    return p

def P(doc, text, size=BODY, bold=False, align='justify', after=6, before=0, style=None, keep=False, line=1.2):
    p = doc.add_paragraph(style=style) if style else doc.add_paragraph()
    para_fmt(p, align, before, after, line, keep)
    add_runs(p, text, size, bold)
    return p

def H(doc, text, level):
    size = {1: 18, 2: 15, 3: 14}[level]
    p = doc.add_paragraph(style=f'Heading {level}')
    para_fmt(p, 'right', 14 if level == 1 else 10, 6, 1.1, True)
    add_runs(p, text, size, True)
    HEADS.append((level, text))
    return p
HEADS = []

def bullet(doc, text):
    return P(doc, '- ' + text, after=3)

def shade(cell, hexcol):
    tcPr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement('w:shd'); sh.set(qn('w:val'), 'clear'); sh.set(qn('w:color'), 'auto'); sh.set(qn('w:fill'), hexcol)
    tcPr.append(sh)

def cell_text(cell, text, size=11, bold=False, align='center', fill=None):
    cell.text = ''
    p = cell.paragraphs[0]
    para_fmt(p, align, 1, 1, 1.0)
    add_runs(p, str(text), size, bold)
    if fill:
        shade(cell, fill)
    tcPr = cell._tc.get_or_add_tcPr()
    va = OxmlElement('w:vAlign'); va.set(qn('w:val'), 'center'); tcPr.append(va)

def table(doc, caption, headers, rows, widths, size=10.5, head_fill='C8DCF0', merges=(), bold_rows=(), aligns=None,
          source='مأخذ: نگارندگان', fills=None):
    P(doc, caption, 12, True, 'center', after=3, before=6, keep=True)
    t = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    t.style = 'Table Grid'
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    tblPr = t._tbl.tblPr
    tblPr.append(OxmlElement('w:bidiVisual'))
    for i, (hd, w) in enumerate(zip(headers, widths)):
        cell_text(t.cell(0, i), hd, size, True, 'center', head_fill)
    for r, row in enumerate(rows, 1):
        for c, v in enumerate(row):
            al = (aligns[c] if aligns else 'center')
            fl = (fills or {}).get((r - 1, c)) or ('EBEBEB' if r - 1 in bold_rows else None)
            cell_text(t.cell(r, c), v, size, r - 1 in bold_rows, al, fl)
    if widths is None:
        widths = [16.4 / len(headers)] * len(headers)
    sc = 16.4 / sum(widths)
    widths = [w * sc for w in widths]
    t.autofit = False
    lay = OxmlElement('w:tblLayout'); lay.set(qn('w:type'), 'fixed'); tblPr.append(lay)
    tw = tblPr.find(qn('w:tblW'))
    if tw is None:
        tw = OxmlElement('w:tblW'); tblPr.append(tw)
    tw.set(qn('w:w'), str(int(sum(widths) / 2.54 * 1440))); tw.set(qn('w:type'), 'dxa')
    for i, w in enumerate(widths):
        t.columns[i].width = Cm(w)
    for row in t.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Cm(w)
        trPr = row._tr.get_or_add_trPr()
        cs = OxmlElement('w:cantSplit'); trPr.append(cs)
    hdr = t.rows[0]._tr.get_or_add_trPr(); th = OxmlElement('w:tblHeader'); hdr.append(th)
    for (r0, c0, r1, c1) in merges:
        a = t.cell(r0, c0); b = t.cell(r1, c1)
        txt = a.text
        m = a.merge(b)
        # keep only first paragraph text
        for extra in m.paragraphs[1:]:
            extra._p.getparent().remove(extra._p)
    if source:
        P(doc, source, 10.5, False, 'right', after=10, before=2)
    return t

def merge_same(rows, col):
    """vertical merges for identical consecutive values in column col (rows indices are data rows)."""
    out = []; i = 0
    while i < len(rows):
        j = i
        while j + 1 < len(rows) and rows[j + 1][col] == rows[i][col]:
            j += 1
        if j > i:
            out.append((i + 1, col, j + 1, col))
            for k in range(i + 1, j + 1):
                rows[k][col] = ''
        i = j + 1
    return out

def page_break(doc):
    p = doc.add_paragraph(); p.add_run().add_break(WD_BREAK.PAGE)

def set_section(sec, landscape=False, first=False):
    sec.orientation = WD_ORIENT.LANDSCAPE if landscape else WD_ORIENT.PORTRAIT
    w, h = Cm(21.0), Cm(29.7)
    sec.page_width, sec.page_height = (h, w) if landscape else (w, h)
    m = Cm(1.6) if landscape else Cm(2.3)
    sec.left_margin = sec.right_margin = m
    sec.top_margin = sec.bottom_margin = Cm(1.6) if landscape else Cm(2.2)
    sp = sec._sectPr
    if not first:
        sec.different_first_page_header_footer = False
    if sp.find(qn('w:bidi')) is None:
        sp.append(OxmlElement('w:bidi'))

def map_page(doc, img, caption):
    sec = doc.add_section(WD_SECTION.NEW_PAGE); set_section(sec, True)
    p = doc.add_paragraph(); para_fmt(p, 'center', 0, 2, 1.0)
    p.add_run().add_picture(img, height=Cm(15.6))
    P(doc, caption, 12, True, 'center', after=0)
    sec = doc.add_section(WD_SECTION.NEW_PAGE); set_section(sec, False)

def footer_page_numbers(doc):
    sec = doc.sections[0]
    sec.different_first_page_header_footer = True
    p = sec.footer.paragraphs[0]
    para_fmt(p, 'center', 0, 0, 1.0)
    r = p.add_run(); _rpr(r, 11, False, False)
    for kind, txt in (('begin', None), (None, ' PAGE '), ('end', None)):
        if kind:
            fc = OxmlElement('w:fldChar'); fc.set(qn('w:fldCharType'), kind); r._r.append(fc)
        else:
            it = OxmlElement('w:instrText'); it.set(qn('xml:space'), 'preserve'); it.text = txt; r._r.append(it)

def styles(doc):
    st = doc.styles['Normal']
    st.font.name = LAT_FONT; st.font.size = Pt(BODY)
    rpr = st.element.get_or_add_rPr()
    rf = rpr.find(qn('w:rFonts'))
    if rf is None:
        rf = OxmlElement('w:rFonts'); rpr.append(rf)
    rf.set(qn('w:cs'), FA_FONT); rf.set(qn('w:ascii'), LAT_FONT); rf.set(qn('w:hAnsi'), LAT_FONT)
    for lv in (1, 2, 3):
        hs = doc.styles[f'Heading {lv}']
        hs.font.color.rgb = RGBColor(0, 0, 0)
        hs.font.name = LAT_FONT
        r = hs.element.get_or_add_rPr()
        rf = r.find(qn('w:rFonts'))
        if rf is None:
            rf = OxmlElement('w:rFonts'); r.append(rf)
        for k in ('w:ascii', 'w:hAnsi', 'w:eastAsia', 'w:cs'):
            rf.set(qn(k), FA_FONT if k == 'w:cs' else LAT_FONT)
        for k in ('w:asciiTheme', 'w:hAnsiTheme', 'w:eastAsiaTheme', 'w:cstheme'):
            if rf.get(qn(k)) is not None:
                del rf.attrib[qn(k)]

# ------------------------------------------------------------------ data helpers
def tot(u):
    return sum(A[u].values())

def use_rows(u):
    pop = POP[u]; T = tot(u)
    def nums(codes):
        a = sum(A[u][c] for c in codes); g = sum(G[u][c] for c in codes)
        if a < 1:
            return ['-', '-', '-', '-']
        return [fa(round(a)), fa(100 * a / T, 1), fa(round(g)), fa(a / pop, 2)]
    rows = []
    single = ['RES', 'COM', 'EDU', 'HEA', 'SPO', 'REL', 'CUL', 'UTL', 'EQP', 'TOU', 'GRN']
    for i, c in enumerate(single):
        rows.append([fa(i + 1), USES[c][0], ACTIVITY[c]] + nums([c]))
    for c in ('ROAD', 'PRK', 'STN'):
        rows.append([fa(12), 'حمل‌ونقل و انبارداری', ACTIVITY[c]] + nums([c]))
    rows.append([fa(12), 'حمل‌ونقل و انبارداری', 'جمع'] + nums(['ROAD', 'PRK', 'STN']))
    rows.append(['', 'جمع کل', 'جمع کل'] + nums(USE_ORDER))
    return rows

def use_table(doc, u, no):
    rows = use_rows(u)
    n = len(rows)
    nm = 'محله (واحد همسایگی ۱ و ۲)' if u == 'ALL' else UNIT_NAME[u]
    pn = 'محله' if u == 'ALL' else UNIT_NAME[u]
    cap = f'جدول شماره {fa(no)}- جمعیت، سطوح و سرانه کاربری‌های پیشنهادی {nm} - جمعیت پیشنهادی {pn}: {fa(POP[u])} نفر'
    hd = ['ردیف', 'نام کاربری', 'نام فعالیت', 'مساحت کاربری (مساحت همکف) مترمربع', 'درصد کاربری (نسبت مساحت همکف به مساحت کل)',
          'مجموع مساحت کاربری (با احتساب تعداد طبقات) مترمربع', 'سرانه (مترمربع بر نفر)']
    merges = [(12, 0, 15, 0), (12, 1, 15, 1), (n, 1, n, 2)]
    fills = {(i, c): 'E2ECF8' for i in range(n) if i % 2 for c in range(7)}
    table(doc, cap, hd, rows, [1.0, 2.4, 5.6, 2.0, 2.0, 2.4, 1.6], 9.5, merges=merges, bold_rows=(n - 2, n - 1),
          aligns=['center', 'center', 'right', 'center', 'center', 'center', 'center'], fills=fills)

def std_compare_rows():
    rows = []
    judge = {}
    for c in ['RES', 'COM', 'EDU', 'HEA', 'SPO', 'REL', 'CUL', 'UTL', 'EQP', 'TOU', 'GRN']:
        rows.append([USES[c][0], fa(A['ALL'][c] / POP['ALL'], 2), STD_1389[c]])
    a = sum(A['ALL'][c] for c in ('ROAD', 'PRK', 'STN'))
    rows.append(['حمل‌ونقل و انبارداری', fa(a / POP['ALL'], 2), STD_1389['TRN']])
    return rows

EVAL = {
 'مسکونی': 'کمتر از عدد سطح شهر؛ ناشی از تراکم متوسط تا زیاد محله و تعریف عدد مرجع به‌عنوان میانگین کل شهر',
 'تجاری-خدماتی': 'کمتر؛ فقط تجاری روزانه و محله‌ای تأمین شده و تجاری ناحیه و شهر در سطوح بالاتر قرار دارد',
 'آموزشی': 'در محدوده مرجع',
 'درمانی': 'کمتر؛ درمانگاه و خانه بهداشت محله‌ای تأمین شده و بیمارستان در سطح شهر است',
 'ورزشی': 'بیشتر از مرجع؛ مجموعه ورزشی محله و زمین ورزشی واحد ۲',
 'مذهبی': 'مطابق مرجع',
 'فرهنگی و هنری': 'کمتر؛ فرهنگسرا، خانه فرهنگ و کانون پرورش فکری محله‌ای تأمین شده است',
 'تأسیسات شهری': 'کمتر؛ تأسیسات اصلی شهر (تصفیه‌خانه، مخازن اصلی) در سطح شهر است',
 'تجهیزات شهری': 'نزدیک به مرجع',
 'تفریحی-گردشگری': 'در محدوده مرجع',
 'پارک و فضای سبز': 'بیشتر از حداقل مرجع',
 'حمل‌ونقل و انبارداری': 'کمتر؛ معابر شریانی پیرامون محله و پایانه‌ها جزو محدوده طرح نیستند',
}

def network_rows():
    nm = {'COL': 'خیابان جمع و پخش‌کننده', 'LOC': 'خیابان محلی (فرعی)', 'PED': 'پیاده‌راه و مسیر دوچرخه'}
    sec = {'COL': '۱۲ متر سواره و دو پیاده‌رو ۳ متری', 'LOC': '۵٫۵ متر سواره و دو پیاده‌رو ۲٫۲۵ متری', 'PED': 'پیاده و دوچرخه، بدون سواره'}
    sp = {'COL': '۵۰', 'LOC': '۳۰', 'PED': '-'}
    rows = []; tl = ta = 0
    for c in ('COL', 'LOC', 'PED'):
        ss = [s for s in M['streets'] if s['cls'] == c]
        L = sum(s['line'].length for s in ss); a = sum(s['poly'].area for s in ss)
        tl += L; ta += a
        rows.append([nm[c], fa(ss[0]['width']), sec[c], sp[c], fa(len(ss)), fa(round(L)), fa(round(a)), fa(100 * a / SITE.area, 1)])
    rows.append(['جمع', '', '', '', fa(len(M['streets'])), fa(round(tl)), fa(round(ta)), fa(100 * ta / SITE.area, 1)])
    return rows

def zone_rows():
    rows = []; totA = A['ALL']['RES']
    for z in ZONE_ORDER:
        a = ZA['ALL'][z]
        if a < 1:
            continue
        nm, fl, cov, dph, mn, sw = ZONES[z]
        du = ZDU['ALL'][z]
        rows.append([z, nm, fa(round(a)), fa(100 * a / totA, 1), fa(round(cov * 100)), fa(fl), fa(round(cov * fl * 100)),
                     fa(mn), fa(dph), fa(round(du)), fa(round(du * HH_SIZE))])
    rows.append(['', 'جمع مسکونی', fa(round(totA)), fa(100.0, 1), '', '', '', '', fa(round(DU['ALL'] / (totA / 1e4))),
                 fa(round(DU['ALL'])), fa(POP['ALL'])])
    return rows

def floor_rows():
    groups = {}
    for p in M['parcels']:
        if is_open(p):
            continue
        groups.setdefault(p['floors'], []).append(p)
    rows = []; tl = tg = n = 0
    for f in sorted(groups):
        ps = groups[f]; uses = []
        for p in ps:
            nm = (p['zone'] and f'مسکونی {p["zone"]}') or USES[p['use']][0]
            if nm not in uses:
                uses.append(nm)
        a = sum(p['poly'].area for p in ps); g = sum(p['poly'].area * p['cov'] * p['floors'] for p in ps)
        tl += a; tg += g; n += len(ps)
        rows.append([fa(f) + ' طبقه' if f else 'همکف (روباز)', '، '.join(uses), fa(len(ps)), fa(round(a)), fa(round(g))])
    rows.append(['جمع', '', fa(n), fa(round(tl)), fa(round(tg))])
    resfoot = sum(ZA['ALL'][z] * ZONES[z][2] for z in ZONES)
    return rows, G['ALL']['RES'] / resfoot, 100 * tg / SITE.area

def services(u):
    out = []
    for p in M['parcels']:
        if p['use'] in ('RES', 'GRN', 'ROAD'):
            continue
        uu = 'U1' if p['poly'].intersection(U['U1']).area > p['poly'].area / 2 else 'U2'
        if uu == u:
            nm = p.get('note') or USES[p['use']][0]
            nm = re.sub(r' - واحد [۱۲]$', '', nm)
            if nm not in out:
                out.append(nm)
    return out

MAPS = os.path.join(ROOT, 'delivery_v2', 'png_report')

# ------------------------------------------------------------------ document
def cover(doc):
    for _ in range(5):
        P(doc, '', after=6)
    P(doc, 'به نام خدا', 16, True, 'center', after=40)
    P(doc, 'طرح آماده‌سازی زمین محله پیشنهادی', 26, True, 'center', after=18)
    P(doc, 'گزارش فصل چهارم و پنجم', 20, True, 'center', after=30)
    P(doc, 'فصل چهارم: چشم‌انداز و اهداف', 16, False, 'center', after=6)
    P(doc, 'فصل پنجم: ارائه طرح آماده‌سازی زمین', 16, False, 'center', after=60)
    P(doc, '', after=60)
    P(doc, 'آذر ۱۴۰۵', 14, False, 'center', after=0)
    page_break(doc)

def toc(doc, pages):
    P(doc, 'فهرست مطالب', 18, True, 'center', after=12)
    t = doc.add_table(rows=len(HEAD_LIST), cols=2)
    t._tbl.tblPr.append(OxmlElement('w:bidiVisual'))
    for i, (lv, txt) in enumerate(HEAD_LIST):
        c0, c1 = t.cell(i, 0), t.cell(i, 1)
        c0.text = ''; c1.text = ''
        p = c0.paragraphs[0]; para_fmt(p, 'right', 1, 1, 1.0)
        p.paragraph_format.right_indent = None
        ind = OxmlElement('w:ind'); ind.set(qn('w:right'), str((lv - 1) * 400)); p._p.get_or_add_pPr().append(ind)
        add_runs(p, txt, 12.5 if lv == 1 else 11.5, lv == 1)
        p = c1.paragraphs[0]; para_fmt(p, 'center', 1, 1, 1.0)
        add_runs(p, fa(pages.get(txt, 0)) if pages.get(txt) else '', 12, lv == 1)
        c0.width = Cm(14.5); c1.width = Cm(1.8)
    # borderless with dotted bottom lines
    tblPr = t._tbl.tblPr
    b = OxmlElement('w:tblBorders')
    for side in ('top', 'left', 'bottom', 'right', 'insideV'):
        e = OxmlElement(f'w:{side}'); e.set(qn('w:val'), 'nil'); b.append(e)
    e = OxmlElement('w:insideH'); e.set(qn('w:val'), 'dotted'); e.set(qn('w:sz'), '4'); e.set(qn('w:color'), '999999'); b.append(e)
    tblPr.append(b)
    page_break(doc)

HEAD_LIST = []

def chapter4(doc, d):
    H(doc, d['title'].replace('فصل ۴ - ', 'فصل چهارم: '), 1)
    tables = []
    for s in d['sections']:
        title = (s['num'] + '- ' + s['title']) if s['num'] else s['title']
        H(doc, title, 2)
        for t in s.get('paragraphs', []):
            P(doc, t)
        subs = s.get('subsections', [])
        tabs = s.get('tables', [])
        for i, ss in enumerate(subs):
            H(doc, ss['num'] + '- ' + ss['title'], 3)
            for t in ss.get('paragraphs', []):
                P(doc, t)
            if ss.get('statement'):
                p = P(doc, 'بیانیه چشم‌انداز: ' + ss['statement'], bold=False)
                pPr = p._p.get_or_add_pPr()
                shd = OxmlElement('w:shd'); shd.set(qn('w:val'), 'clear'); shd.set(qn('w:fill'), 'EEF3FA'); pPr.append(shd)
            if len(tabs) == len(subs):
                tb = tabs[i]
                rows = [list(r) for r in tb['rows']]
                mg = merge_same(rows, 0)
                table(doc, tb['caption'], tb['headers'], rows, [3.0, 5.2, 8.4], 10.5, merges=mg,
                      aligns=['center', 'right', 'right'], source=tb.get('source', 'مأخذ: نگارندگان'))
        if tabs and len(tabs) != len(subs):
            for tb in tabs:
                rows = [list(r) for r in tb['rows']]
                w = [2.6, 6.8, 7.2] if len(tb['headers']) == 3 else None
                table(doc, tb['caption'], tb['headers'], rows, w, 10.5, aligns=['center', 'right', 'right'],
                      source=tb.get('source', 'مأخذ: نگارندگان'))

def chapter5(doc):
    T = SITE.area
    nlots = sum(1 for p in M['parcels'] if p['block'])
    H(doc, 'فصل پنجم: ارائه طرح آماده‌سازی زمین', 1)
    H(doc, '۵- ارائه طرح آماده‌سازی زمین', 2)
    P(doc, f'در این فصل، بر پایه چشم‌انداز و اهداف تدوین‌شده در فصل چهارم، طرح آماده‌سازی زمین محله پیشنهادی ارائه می‌شود. '
           f'محدوده طرح {fa(round(T))} مترمربع (حدود {fa(T / 1e4, 2)} هکتار) مساحت دارد و بر اساس نقشه پارسل‌بندی، در {fa(27)} بلوک '
           f'و {fa(nlots)} قطعه تفکیک شده است. خروجی‌های این فصل شامل کاربری زمین پیشنهادی برای دو واحد همسایگی و کل محله همراه با '
           'جدول سطوح و سرانه‌ها، شبکه ارتباطی پیشنهادی، زیرپهنه‌های مسکونی و تعداد طبقات پیشنهادی است. نقشه‌های هر بخش در قالب '
           'نقشه‌های A1 با مقیاس ۱:۲۰۰۰ تهیه شده و تصویر آن‌ها در انتهای هر بخش آمده است.')
    H(doc, 'مبانی، منابع و فرض‌های طرح', 3)
    P(doc, 'طرح بر پایه منابع زیر تهیه شده است:', after=3)
    for t in ['نقشه پارسل‌بندی محدوده با واحد متر، به‌عنوان مبنای هندسی تمام نقشه‌ها و محاسبات سطوح؛ قطعات این نقشه بدون تغییر حفظ شده‌اند.',
              'مصوبه شورای عالی شهرسازی و معماری ایران درباره تعریف کاربری‌ها و سرانه‌های آن‌ها (۱۳۸۹) برای تعریف کاربری‌ها و سرانه‌های مرجع.',
              'جدول تقسیمات کالبدی پیشنهادی و منابع سرانه کاربری‌های شهری برای اندازه واحد همسایگی (۴۰۰ تا ۶۰۰ خانوار)، محله (۷۰۰ تا ۱۲۵۰ خانوار) و بعد خانوار ۴٫۵ نفر.',
              'منابع طراحی شبکه ارتباطی در طراحی شهری برای سلسله‌مراتب، عرض و مقطع عرضی معابر.',
              'جدول مشخصات زیرپهنه‌های مسکونی (نگاره ۴-۵) برای سطح اشغال، حداکثر طبقات، حداقل قطعه و تراکم واحد در هکتار.']:
        bullet(doc, t)
    P(doc, 'فرض‌های طرح به شرح زیر است:', after=3, before=4)
    for t in ['مرز دو واحد همسایگی از محور معبر جمع‌کننده غربی، شمال میدان مرکزی و معبر جمع‌کننده شمال‌شرقی می‌گذرد؛ واحد همسایگی ۱ در شمال و واحد همسایگی ۲ در جنوب محله قرار دارد. معابر و فضاهای باز تا محور مرز بین دو واحد تقسیم شده‌اند.',
              f'مرکز محله به‌صورت میدان سبز با شعاع حدود {fa(round(PLAZA_R))} متر و یک حلقه دسترسی ۱۰ متری طراحی شده است.',
              'جهت شمال بالای نقشه پارسل‌بندی در نظر گرفته شده است.',
              'برای مقایسه سرانه‌ها از ستون شهرهای بیش از یک میلیون نفر در مصوبه ۱۳۸۹ استفاده شده است.',
              'سرانه هر کاربری برابر مساحت همکف (زمین) آن تقسیم بر جمعیت است. ستون «مجموع مساحت با احتساب طبقات» از حاصل‌ضرب مساحت زمین در سطح اشغال و تعداد طبقات به دست آمده و برای پارک، معابر، پارکینگ و ایستگاه روباز برابر مساحت زمین است.',
              'سطح اشغال کاربری‌های خدماتی ۵۰ درصد و ورزشی ۳۵ درصد فرض شده است.',
              'جمعیت هر واحد از حاصل‌ضرب مساحت زیرپهنه‌های مسکونی در تراکم واحد در هکتار هر زیرپهنه و بعد خانوار ۴٫۵ نفر به دست آمده است.']:
        bullet(doc, t)

    # ---------------- 5-1
    H(doc, '۵-۱- کاربری زمین پیشنهادی', 2)
    P(doc, 'کاربری زمین پیشنهادی بر اساس الگوی واحد همسایگی تدوین شده است. هر واحد همسایگی خدمات روزانه خود شامل مهدکودک، دبستان، مسجد، '
           'بوستان کودک و تجاری روزانه را در شعاع پیاده‌روی ساکنان در اختیار دارد و خدمات سطح محله، شامل مجموعه ورزشی، درمانگاه، فرهنگسرا، '
           'مرکز تجاری-خدماتی، مهمان‌پذیر و آتش‌نشانی، پیرامون میدان مرکزی و در امتداد معابر جمع‌کننده مستقر شده‌اند تا از هر دو واحد دسترسی مناسب داشته باشند. '
           'فضاهای باز میان بلوک‌ها به‌صورت یک شبکه پیوسته پارک و فضای سبز طراحی شده‌اند که مدارس، بوستان‌های کودک و میدان مرکزی را به هم پیوند می‌دهد.')
    P(doc, 'جدول سطوح و سرانه‌ها برای هر واحد همسایگی و کل محله در قالب دوازده ردیف کاربری مصوب، با ستون‌های مساحت همکف، درصد از مساحت کل، '
           'مجموع مساحت با احتساب طبقات و سرانه تهیه شده است. جمع جدول دو واحد همسایگی دقیقاً برابر جدول کل محله است.')
    tno = 1; mno = 1
    for u, num, ttl in (('U1', '۵-۱-۱', 'سطوح، سرانه و نقشه کاربری زمین واحد همسایگی اول'),
                        ('U2', '۵-۱-۲', 'سطوح، سرانه و نقشه کاربری زمین واحد همسایگی دوم')):
        H(doc, f'{num}- {ttl}', 3)
        Tu = tot(u); pop = POP[u]
        P(doc, f'{UNIT_NAME[u]} با مساحت {fa(round(Tu))} مترمربع ({fa(Tu / 1e4, 2)} هکتار) در {"شمال" if u == "U1" else "جنوب"} محله قرار دارد. '
               f'جمعیت پیشنهادی این واحد {fa(pop)} نفر در {fa(round(DU[u]))} خانوار است که در محدوده استاندارد واحد همسایگی (۴۰۰ تا ۶۰۰ خانوار) قرار می‌گیرد. '
               f'تراکم ناخالص جمعیتی {fa(pop / (Tu / 1e4))} نفر در هکتار و تراکم خالص مسکونی {fa(pop / (A[u]["RES"] / 1e4))} نفر در هکتار است.')
        P(doc, f'کاربری مسکونی {fa(100 * A[u]["RES"] / Tu, 1)} درصد، پارک و فضای سبز {fa(100 * A[u]["GRN"] / Tu, 1)} درصد و شبکه معابر '
               f'{fa(100 * A[u]["ROAD"] / Tu, 1)} درصد از مساحت این واحد را تشکیل می‌دهند. سرانه مسکونی {fa(A[u]["RES"] / pop, 2)}، '
               f'سرانه آموزشی {fa(A[u]["EDU"] / pop, 2)} و سرانه پارک و فضای سبز {fa(A[u]["GRN"] / pop, 2)} مترمربع بر نفر است.')
        sv = services(u)
        P(doc, 'خدمات مستقر در این واحد عبارت‌اند از: ' + '؛ '.join(sv) + '.')
        if u == 'U1':
            P(doc, 'مجموعه ورزشی محله در شمال‌شرق این واحد و کنار معبر جمع‌کننده قرار گرفته و به کل محله خدمت می‌دهد؛ به همین دلیل سرانه ورزشی واحد ۱ '
                   'بیشتر از واحد ۲ است. مسجد و فرهنگسرای محله نیز در بلوک‌های مجاور میدان مرکزی و محور پیاده مستقر شده‌اند.')
        else:
            P(doc, 'درمانگاه و مرکز بهداشت محله، مرکز تجاری-خدماتی رو به میدان، مهمان‌پذیر، کانون پرورش فکری کودکان و ایستگاه آتش‌نشانی در این واحد '
                   'مستقر شده‌اند و به کل محله خدمت می‌دهند. ایستگاه اتوبوس و تاکسی و پارکینگ‌های عمومی در جنوب واحد و کنار معبر پیرامونی قرار دارند.')
        use_table(doc, u, f'۵-{tno}'); tno += 1
        map_page(doc, os.path.join(MAPS, f'Sheet_5-1-{1 if u == "U1" else 2}.jpg'),
                 f'نقشه شماره ۵-{fa(mno)}- نقشه کاربری اراضی پیشنهادی {UNIT_NAME[u]}'); mno += 1

    H(doc, '۵-۱-۳- سطوح، سرانه و نقشه کاربری زمین کل محله', 3)
    pop = POP['ALL']
    P(doc, f'محله پیشنهادی با مساحت {fa(round(T))} مترمربع ({fa(T / 1e4, 2)} هکتار) جمعیتی برابر {fa(pop)} نفر در {fa(round(DU["ALL"]))} خانوار را در خود جای می‌دهد '
           f'که در محدوده استاندارد محله (۷۰۰ تا ۱۲۵۰ خانوار) قرار دارد. تراکم ناخالص جمعیتی محله {fa(pop / (T / 1e4))} نفر در هکتار و تراکم خالص مسکونی '
           f'{fa(pop / (A["ALL"]["RES"] / 1e4))} نفر در هکتار است.')
    P(doc, f'سهم کاربری مسکونی {fa(100 * A["ALL"]["RES"] / T, 1)} درصد، پارک و فضای سبز {fa(100 * A["ALL"]["GRN"] / T, 1)} درصد، شبکه معابر '
           f'{fa(100 * A["ALL"]["ROAD"] / T, 1)} درصد و مجموع کاربری‌های خدماتی (تجاری، آموزشی، درمانی، ورزشی، مذهبی، فرهنگی، تأسیسات، تجهیزات و گردشگری) '
           f'{fa(100 * sum(A["ALL"][c] for c in ("COM", "EDU", "HEA", "SPO", "REL", "CUL", "UTL", "EQP", "TOU")) / T, 1)} درصد است. '
           f'مجموع مساحت ساخته‌شده با احتساب طبقات {fa(round(sum(G["ALL"][c] for c in USE_ORDER if c not in ("GRN", "ROAD", "PRK", "STN"))))} مترمربع است.')
    use_table(doc, 'ALL', f'۵-{tno}'); tno += 1
    P(doc, 'در جدول زیر سرانه‌های پیشنهادی کل محله با سرانه‌های مرجع مصوبه ۱۳۸۹ مقایسه شده‌اند. باید توجه داشت که سرانه‌های مصوبه در سطح کل شهر '
           'تعریف شده‌اند و بخشی از آن‌ها مربوط به خدمات سطح ناحیه، منطقه و شهر است که در مقیاس یک محله مستقر نمی‌شوند؛ بنابراین کمتر بودن برخی سرانه‌ها '
           'در سطح محله، به معنای کمبود خدمات روزانه ساکنان نیست.')
    rows = std_compare_rows()
    rows = [r + [EVAL[r[0]]] for r in rows]
    table(doc, f'جدول شماره ۵-{fa(tno)}- مقایسه سرانه‌های پیشنهادی محله با سرانه‌های مرجع مصوبه ۱۳۸۹', ['کاربری', 'سرانه پیشنهادی (مترمربع بر نفر)',
          'سرانه مرجع مصوبه ۱۳۸۹', 'ارزیابی'], rows, [3.2, 2.6, 2.6, 8.2], 10.5, aligns=['center', 'center', 'center', 'right'],
          source='مأخذ: مصوبه شورای عالی شهرسازی و معماری ۱۳۸۹ و محاسبات نگارندگان'); tno += 1
    P(doc, 'مهم‌ترین ویژگی‌های کاربری زمین پیشنهادی محله عبارت‌اند از:', after=3)
    for t in ['سرانه پارک و فضای سبز (' + fa(A['ALL']['GRN'] / pop, 2) + ' مترمربع) بیش از دو برابر حداقل مرجع است و فضاهای باز میان بلوک‌ها یک شبکه سبز پیوسته تشکیل می‌دهند.',
              'سرانه مسکونی (' + fa(A['ALL']['RES'] / pop, 2) + ' مترمربع) کمتر از عدد سطح شهر است، زیرا محله با تراکم متوسط تا زیاد طراحی شده و عدد مرجع میانگین کل شهر است.',
              'هر واحد همسایگی مهدکودک، دبستان، مسجد، بوستان کودک و تجاری روزانه مستقل دارد و خدمات سطح محله پیرامون میدان مرکزی متمرکز شده‌اند.',
              'کاربری‌های پرتردد مانند مرکز تجاری، درمانگاه و ایستگاه حمل‌ونقل عمومی کنار معابر جمع‌کننده و میدان قرار گرفته‌اند تا ترافیک عبوری وارد معابر محلی نشود.']:
        bullet(doc, t)
    map_page(doc, os.path.join(MAPS, 'Sheet_5-1-3.jpg'), f'نقشه شماره ۵-{fa(mno)}- نقشه کاربری اراضی پیشنهادی کل محله'); mno += 1

    # ---------------- 5-2
    H(doc, '۵-۲- شبکه ارتباطی پیشنهادی محله', 2)
    nr = network_rows()
    P(doc, 'شبکه ارتباطی محله بر اساس سلسله‌مراتب دسترسی طراحی شده است. معابر جمع‌کننده، محله را به معابر پیرامونی و میدان مرکزی متصل می‌کنند؛ '
           'خیابان‌های محلی دسترسی مستقیم بلوک‌ها را تأمین می‌کنند و پیاده‌راه‌ها مدارس، مهدکودک‌ها و بوستان‌ها را بدون عبور از معابر پرتردد به هم پیوند می‌دهند. '
           'تمام معابر در فضاهای میان بلوک‌های نقشه پارسل‌بندی ترسیم شده‌اند و هیچ قطعه‌ای تغییر نکرده است.')
    for t in ['خیابان جمع و پخش‌کننده: عرض ۱۸ متر شامل ۱۲ متر سواره و دو پیاده‌رو ۳ متری، سرعت طرح ۵۰ کیلومتر بر ساعت؛ مناسب برای دسترسی حداکثر حدود ۱۵۰۰ واحد مسکونی.',
              'خیابان محلی (فرعی): عرض ۱۰ متر شامل ۵٫۵ متر سواره و دو پیاده‌رو ۲٫۲۵ متری، سرعت طرح ۳۰ کیلومتر بر ساعت؛ دسترسی بلوک‌ها و قطعات.',
              'پیاده‌راه و مسیر دوچرخه: عرض ۶ متر، بدون تردد سواره، برای اتصال خدمات آموزشی و فضاهای سبز.',
              f'میدان مرکز محله: میدان سبز با شعاع حدود {fa(round(PLAZA_R))} متر که با یک حلقه دسترسی ۱۰ متری احاطه شده و گره اصلی شبکه و محل استقرار خدمات مرکزی است.',
              f'تعداد واحدهای مسکونی محله حدود {fa(round(DU["ALL"]))} واحد است که با ظرفیت معابر جمع‌کننده پیشنهادی سازگار است.']:
        bullet(doc, t)
    table(doc, f'جدول شماره ۵-{fa(tno)}- مشخصات شبکه ارتباطی پیشنهادی محله',
          ['سلسله‌مراتب معبر', 'عرض (متر)', 'مقطع عرضی', 'سرعت طرح (کیلومتر بر ساعت)', 'تعداد معبر', 'طول محور (متر)', 'مساحت (مترمربع)', 'درصد از مساحت محله'],
          nr, [3.4, 1.4, 3.8, 1.8, 1.3, 1.7, 1.9, 1.6], 10, bold_rows=(len(nr) - 1,),
          aligns=['right', 'center', 'right', 'center', 'center', 'center', 'center', 'center']); tno += 1
    P(doc, f'مجموع مساحت شبکه معابر داخل محدوده {nr[-1][6]} مترمربع معادل {nr[-1][7]} درصد مساحت محله است. معبر پیرامونی موجود، خارج از محدوده طرح قرار دارد '
           'و در محاسبات سطوح منظور نشده است؛ دسترسی بلوک‌های لبه از همین معبر تأمین می‌شود.')
    map_page(doc, os.path.join(MAPS, 'Sheet_5-2.jpg'), f'نقشه شماره ۵-{fa(mno)}- شبکه ارتباطی پیشنهادی محله'); mno += 1

    # ---------------- 5-3
    H(doc, '۵-۳- زیرپهنه پیشنهادی مسکونی محله', 2)
    zr = zone_rows()
    P(doc, 'اراضی مسکونی محله بر اساس جدول مشخصات زیرپهنه‌ها به پنج زیرپهنه تقسیم شده‌اند. ضوابط هر زیرپهنه شامل سطح اشغال، حداکثر طبقات، '
           'حداقل مساحت قطعه و تراکم واحد در هکتار عیناً از جدول مرجع گرفته شده و جمعیت محله از همین تراکم‌ها محاسبه شده است.')
    for t in ['R111 و R112 (تراکم خیلی کم و کم، ۳ و ۴ طبقه): لبه جنوبی و غربی محله و بلوک‌های مجاور مدارس، روی قطعات کوچک‌تر نقشه پارسل‌بندی.',
              'R121 (تراکم متوسط، ۵ طبقه): بدنه اصلی مسکونی هر دو واحد همسایگی.',
              'R122 (تراکم متوسط رو به بالا، ۶ طبقه): بلوک‌های مجاور میدان مرکزی و محور پیاده و قطعاتی که از حداقل قطعه R121 کوچک‌ترند.',
              'R133 (تراکم زیاد، ۹ طبقه): قطعات بزرگ شمال‌شرقی کنار مجموعه ورزشی و معبر جمع‌کننده، به‌گونه‌ای که سایه آن‌ها روی مدارس و بوستان‌های کودک نیفتد.',
              'هر قطعه‌ای که از حداقل قطعه زیرپهنه خود کوچک‌تر بوده، به زیرپهنه‌ای با حداقل قطعه کمتر منتقل شده است.',
              'پارکینگ هر واحد مسکونی در پیلوت یا زیرزمین همان قطعه تأمین می‌شود.']:
        bullet(doc, t)
    table(doc, f'جدول شماره ۵-{fa(tno)}- مشخصات زیرپهنه‌های مسکونی پیشنهادی محله',
          ['کد', 'عنوان زیرپهنه', 'مساحت (مترمربع)', 'درصد', 'سطح اشغال (درصد)', 'حداکثر طبقات', 'تراکم ساختمانی (درصد)', 'حداقل قطعه (مترمربع)',
           'واحد در هکتار', 'تعداد واحد', 'جمعیت (نفر)'], zr, [1.2, 3.0, 1.6, 1.5, 1.3, 1.2, 1.4, 1.4, 1.3, 1.3, 1.4], 9.5,
          bold_rows=(len(zr) - 1,)); tno += 1
    P(doc, f'بیشترین سهم اراضی مسکونی به زیرپهنه R121 با {fa(100 * ZA["ALL"]["R121"] / A["ALL"]["RES"], 1)} درصد اختصاص دارد و زیرپهنه تراکم زیاد R133 '
           f'فقط {fa(100 * ZA["ALL"]["R133"] / A["ALL"]["RES"], 1)} درصد اراضی مسکونی را در بر می‌گیرد. به این ترتیب، ترکیبی از گونه‌های مسکن با تراکم‌های مختلف '
           'در محله فراهم شده که با اهداف محور مسکن در فصل چهارم سازگار است.')
    map_page(doc, os.path.join(MAPS, 'Sheet_5-3.jpg'), f'نقشه شماره ۵-{fa(mno)}- زیرپهنه‌بندی مسکونی پیشنهادی محله'); mno += 1

    # ---------------- 5-4
    H(doc, '۵-۴- تعداد طبقات پیشنهادی محله', 2)
    fr, avg, far = floor_rows()
    P(doc, 'تعداد طبقات هر قطعه بر اساس زیرپهنه مسکونی آن و نوع کاربری خدماتی تعیین شده است. تعداد طبقات بدون احتساب پیلوت و زیرزمین است. '
           'کاربری‌های خدماتی محله‌ای به‌طور عمده یک تا دو طبقه و مرکز تجاری و مهمان‌پذیر رو به میدان سه و چهار طبقه پیشنهاد شده‌اند؛ '
           'پارکینگ‌ها و ایستگاه حمل‌ونقل عمومی روباز و هم‌سطح زمین هستند.')
    table(doc, f'جدول شماره ۵-{fa(tno)}- تعداد طبقات پیشنهادی محله', ['تعداد طبقات', 'کاربری‌ها', 'تعداد قطعه', 'مساحت زمین (مترمربع)', 'زیربنای کل (مترمربع)'],
          fr, [2.4, 7.6, 1.8, 2.4, 2.4], 10.5, bold_rows=(len(fr) - 1,), aligns=['center', 'right', 'center', 'center', 'center']); tno += 1
    P(doc, f'میانگین وزنی طبقات مسکونی محله {fa(avg, 1)} طبقه و تراکم ساختمانی ناخالص کل محله {fa(far)} درصد است. بلندترین بلوک‌ها (۹ طبقه) در شمال‌شرق محله '
           'و کنار مجموعه ورزشی و معبر جمع‌کننده قرار گرفته‌اند تا سایه آن‌ها روی مدارس و بوستان‌های کودک نیفتد و لبه‌های جنوبی و غربی محله با ارتفاع کم (۳ و ۴ طبقه) '
           'به بافت پیرامون متصل می‌شوند.')
    map_page(doc, os.path.join(MAPS, 'Sheet_5-4.jpg'), f'نقشه شماره ۵-{fa(mno)}- تعداد طبقات پیشنهادی محله'); mno += 1

    H(doc, 'جمع‌بندی فصل پنجم', 3)
    P(doc, f'طرح آماده‌سازی زمین پیشنهادی، محله‌ای با {fa(POP["ALL"])} نفر جمعیت در دو واحد همسایگی را در محدوده‌ای به مساحت {fa(T / 1e4, 2)} هکتار سازمان می‌دهد. '
           'خدمات روزانه هر واحد در فاصله پیاده‌روی ساکنان قرار گرفته، خدمات سطح محله پیرامون میدان مرکزی متمرکز شده، شبکه معابر با سلسله‌مراتب روشن از ورود ترافیک عبوری '
           'به داخل واحدها جلوگیری می‌کند و شبکه پیوسته فضای سبز و پیاده‌راه‌ها، مدارس و بوستان‌ها را به هم متصل می‌کند. ترکیب پنج زیرپهنه مسکونی و توزیع سنجیده تعداد طبقات، '
           'تنوع گونه‌های مسکن و کیفیت محیطی محله را تأمین می‌کند و پاسخ کالبدی چشم‌انداز و اهداف فصل چهارم است.')

def build(out, pages=None, parts=('4', '5')):
    global HEADS
    HEADS.clear()
    doc = Document()
    styles(doc)
    set_section(doc.sections[0], False, True)
    footer_page_numbers(doc)
    ch4 = json.load(open(os.path.join(ROOT, 'report_build', 'ch4_content.json')))
    if pages is not None:
        cover(doc)
        toc(doc, pages)
    if '4' in parts:
        chapter4(doc, ch4)
        if '5' in parts:
            page_break(doc)
    if '5' in parts:
        chapter5(doc)
    doc.save(out)
    return list(HEADS)


def pdf(docx, outdir):
    import subprocess
    subprocess.run(['soffice', '--headless', '--convert-to', 'pdf', '--outdir', outdir, docx], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return os.path.join(outdir, os.path.basename(docx)[:-5] + '.pdf')

def find_pages(pdfp, heads, skip):
    import subprocess
    n = int(re.search(r'Pages:\s+(\d+)', subprocess.run(['pdfinfo', pdfp], capture_output=True, text=True).stdout).group(1))
    texts = []
    for i in range(1, n + 1):
        t = subprocess.run(['pdftotext', '-f', str(i), '-l', str(i), pdfp, '-'], capture_output=True, text=True).stdout
        texts.append(re.sub(r'[\s\u200c\u202a-\u202eال]+', '', t))
    pages = {}; last = skip
    for lv, h in heads:
        key = re.sub(r'[\s\u200c]+', '', re.sub(r'^[۰-۹\-]+\s*', '', h))
        key = key.replace('فصلچهارم:', '').replace('فصلپنجم:', '')
        key = re.sub('[ال]', '', key)
        for i in range(last, n):
            if key[:14] in texts[i]:
                pages[h] = i + 1; last = i; break
    return pages, n

if __name__ == '__main__':
    out = sys.argv[1]
    os.makedirs(os.path.dirname(out), exist_ok=True)
    tmp = '/tmp/rep_dry.docx'
    heads = build(tmp)
    HEAD_LIST[:] = heads
    build(out, pages={})
    pp = pdf(out, os.path.dirname(out))
    pages, n = find_pages(pp, heads, 2)
    miss = [h for _, h in heads if h not in pages]
    print('missing', miss)
    build(out, pages=pages)
    pp = pdf(out, os.path.dirname(out))
    pages2, n2 = find_pages(pp, heads, 2)
    print('pages', n2, 'stable', pages2 == pages)
    d = os.path.dirname(out)
    for nm, parts in (('فصل_۴_چشم_انداز_و_اهداف.docx', ('4',)), ('فصل_۵_ارائه_طرح_آماده_سازی_زمین.docx', ('5',))):
        f = os.path.join(d, nm); build(f, None, parts); q = pdf(f, d)
        print(nm, find_pages(q, [], 0)[1])
