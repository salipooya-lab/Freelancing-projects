# Excel workbook of tables (v2: employer's «جدول.pdf» structure)
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from dxfbuild import M, A, G, DU, POP, ZA, ZDU, USES, USE_ORDER, ACTIVITY, ZONES, ZONE_ORDER, SITE, HH_SIZE, STD_1389, \
    is_open, UNIT_NAME, PLAZA_R
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

thin = Side(style='thin', color='777777')
B = Border(left=thin, right=thin, top=thin, bottom=thin)
HF = PatternFill('solid', fgColor='C8DCF0')
AF = PatternFill('solid', fgColor='E2ECF8')
SF = PatternFill('solid', fgColor='EBEBEB')
FN = 'Tahoma'
CEN = Alignment(horizontal='center', vertical='center', wrap_text=True)
RGT = Alignment(horizontal='right', vertical='center', wrap_text=True)

def styled(ws, r, c, v, bold=False, fill=None, al=CEN, size=10):
    cell = ws.cell(r, c, v)
    cell.font = Font(name=FN, bold=bold, size=size); cell.alignment = al; cell.border = B
    if fill: cell.fill = fill
    return cell

def box(ws, r0, c0, r1, c1, v, **kw):
    for r in range(r0, r1 + 1):
        for c in range(c0, c1 + 1):
            ws.cell(r, c).border = B
            if kw.get('fill'): ws.cell(r, c).fill = kw['fill']
    if (r0, c0) != (r1, c1):
        ws.merge_cells(start_row=r0, start_column=c0, end_row=r1, end_column=c1)
    return styled(ws, r0, c0, v, **kw)

TNO = {'U1': 1, 'U2': 2, 'ALL': 3}
def use_sheet(wb, u, title):
    ws = wb.create_sheet(title); ws.sheet_view.rightToLeft = True
    pop = POP[u]; tot = sum(A[u].values())
    # columns: A ردیف, B نام کاربری, C نام فعالیت, D مساحت همکف, E درصد, F مجموع با طبقات, G سرانه, (H مرجع ۱۳۸۹ - outside table)
    box(ws, 1, 1, 1, 7, f'جدول شماره {TNO[u]}- جمعیت، سطوح و سرانه کاربری‌های پیشنهادی {UNIT_NAME[u]}', bold=True, fill=HF, size=11)
    box(ws, 2, 1, 3, 1, 'ردیف', bold=True, fill=HF)
    box(ws, 2, 2, 3, 2, 'نام کاربری', bold=True, fill=HF)
    box(ws, 2, 3, 3, 3, 'نام فعالیت', bold=True, fill=HF)
    pn = 'محله' if u == 'ALL' else UNIT_NAME[u]
    box(ws, 2, 4, 2, 7, f'جمعیت پیشنهادی {pn}: {pop:,} نفر', bold=True, fill=HF)
    for k, t in enumerate(['مساحت کاربری (مساحت همکف) - مترمربع', 'درصد کاربری (نسبت مساحت همکف به مساحت کل)',
                           'مجموع مساحت کاربری (با احتساب تعداد طبقات) - مترمربع', 'سرانه (مترمربع بر نفر)']):
        box(ws, 3, 4 + k, 3, 4 + k, t, bold=True, fill=HF)
    box(ws, 2, 8, 3, 8, 'مرجع: سرانه مصوبه ۱۳۸۹ (سطح شهر، شهرهای بیش از ۱ میلیون نفر)', bold=True, fill=SF)
    def nums(codes):
        a = sum(A[u][c] for c in codes); g = sum(G[u][c] for c in codes)
        if a < 1: return ['-', '-', '-', '-']
        return [round(a), round(100 * a / tot, 2), round(g), round(a / pop, 2)]
    r = 4
    single = ['RES', 'COM', 'EDU', 'HEA', 'SPO', 'REL', 'CUL', 'UTL', 'EQP', 'TOU', 'GRN']
    for i, c in enumerate(single):
        f = AF if i % 2 else None
        vals = [i + 1, USES[c][0], ACTIVITY[c]] + nums([c])
        for k, v in enumerate(vals):
            styled(ws, r, k + 1, v, bold=(k == 1), fill=f, al=RGT if k == 2 else CEN)
        styled(ws, r, 8, STD_1389.get(c, ''), fill=SF)
        r += 1
    box(ws, r, 1, r + 3, 1, 12)
    box(ws, r, 2, r + 3, 2, 'حمل‌ونقل و انبارداری', bold=True)
    box(ws, r, 8, r + 3, 8, STD_1389['TRN'], fill=SF)
    for j, c in enumerate(['ROAD', 'PRK', 'STN']):
        for k, v in enumerate([ACTIVITY[c]] + nums([c])):
            styled(ws, r, 3 + k, v, al=RGT if k == 0 else CEN, fill=AF if j % 2 == 0 else None)
        r += 1
    for k, v in enumerate(['جمع'] + nums(['ROAD', 'PRK', 'STN'])):
        styled(ws, r, 3 + k, v, bold=True, fill=SF)
    r += 1
    styled(ws, r, 1, '')
    box(ws, r, 2, r, 3, 'جمع کل', bold=True, size=11)
    for k, v in enumerate(nums(USE_ORDER)):
        styled(ws, r, 4 + k, v, bold=True)
    r += 1
    box(ws, r, 1, r, 7, 'مأخذ: نگارندگان', fill=HF)
    r += 2
    std = '۴۰۰ تا ۶۰۰ خانوار (۱٬۸۰۰ تا ۲٬۵۰۰ نفر)' if u != 'ALL' else '۷۰۰ تا ۱٬۲۵۰ خانوار (۳٬۵۰۰ تا ۵٬۵۰۰ نفر)'
    notes = [f'تعداد واحد مسکونی (خانوار): {round(DU[u])} - معیار: {std}',
             f'مساحت: {tot / 1e4:.2f} هکتار - تراکم ناخالص جمعیتی: {round(pop / (tot / 1e4))} نفر در هکتار - تراکم خالص مسکونی: {round(pop / (A[u]["RES"] / 1e4))} نفر در هکتار',
             '۱- سرانه = مساحت همکف (زمین) ÷ جمعیت، مطابق تعریف سرانه زمین در مصوبه شورای عالی شهرسازی و معماری ۱۳۸۹.',
             '۲- مجموع مساحت با احتساب طبقات = مساحت زمین × سطح اشغال × تعداد طبقات؛ برای پارک، معابر، پارکینگ و ایستگاه روباز = مساحت زمین.',
             '۳- جمعیت = تعداد واحد (تراکم واحد در هکتار زیرپهنه‌ها، نگاره ۴-۵) × بعد خانوار ۴٫۵ نفر (جدول تقسیمات کالبدی).',
             '۴- ستون مرجع (H) خارج از جدول اصلی و فقط برای مقایسه است؛ سرانه‌های مصوبه در سطح کل شهر تعریف شده‌اند.']
    for n in notes:
        ws.cell(r, 1, n).font = Font(name=FN, color='555555'); r += 1
    for col, w in zip('ABCDEFGH', [7, 20, 62, 16, 18, 20, 12, 22]):
        ws.column_dimensions[col].width = w
    ws.row_dimensions[3].height = 48
    return ws

def plain(wb, title, head, rows, widths, notes=()):
    ws = wb.create_sheet(title); ws.sheet_view.rightToLeft = True
    ws.append([title]); ws['A1'].font = Font(name=FN, bold=True, size=12)
    ws.append([]); ws.append(head)
    for c in ws[3]:
        c.font = Font(name=FN, bold=True); c.fill = HF; c.border = B; c.alignment = CEN
    for rr in rows:
        ws.append(rr)
        for c in ws[ws.max_row]:
            c.font = Font(name=FN, bold=str(rr[0]).startswith('جمع')); c.border = B
            c.alignment = CEN if c.column > 1 else RGT
    for i, w in enumerate(widths):
        ws.column_dimensions[chr(65 + i)].width = w
    if notes:
        ws.append([])
        for n in notes:
            ws.append([n]); ws.cell(ws.max_row, 1).font = Font(name=FN, color='555555')
    return ws

def main(out):
    wb = Workbook(); wb.remove(wb.active)
    for u, t in (('U1', '5-1-1 واحد همسایگی ۱'), ('U2', '5-1-2 واحد همسایگی ۲'), ('ALL', '5-1-3 کل محله')):
        use_sheet(wb, u, t)
    nm = {'COL': 'خیابان جمع و پخش‌کننده', 'LOC': 'خیابان محلی (فرعی)', 'PED': 'پیاده‌راه و مسیر دوچرخه'}
    sec = {'COL': '۱۲ سواره + ۲×۳ پیاده‌رو', 'LOC': '۵٫۵ سواره + ۲×۲٫۲۵ پیاده‌رو', 'PED': 'پیاده و دوچرخه'}
    sp = {'COL': 50, 'LOC': 30, 'PED': '-'}
    rows = []
    for c in ('COL', 'LOC', 'PED'):
        ss = [s for s in M['streets'] if s['cls'] == c]
        L = sum(s['line'].length for s in ss); a = sum(s['poly'].area for s in ss)
        rows.append([nm[c], ss[0]['width'], sec[c], sp[c], round(L), round(a), round(100 * a / SITE.area, 2)])
    rows.append(['جمع', '', '', '', sum(r[4] for r in rows), sum(r[5] for r in rows), round(sum(r[6] for r in rows), 2)])
    plain(wb, '5-2 شبکه ارتباطی', ['سلسله‌مراتب', 'عرض (متر)', 'مقطع عرضی', 'سرعت طرح (km/h)', 'طول محور (متر)', 'مساحت (مترمربع)', 'درصد از محله'],
          rows, [26, 10, 26, 14, 14, 16, 12],
          ['مأخذ عرض و مقطع: کتاب «شبکه ارتباطی در طراحی شهری» (جمع‌کننده ص۸۸، محلی ص۷۷، سلسله‌مراتب دسترسی ص۹۶).'])
    rows = [[s['id'], nm[s['cls']], s['width'], round(s['line'].length), round(s['poly'].area)] for s in M['streets']]
    plain(wb, '5-2 فهرست معابر', ['کد معبر', 'نوع', 'عرض', 'طول محور', 'مساحت (بدون همپوشانی تقاطع)'], rows, [10, 26, 8, 12, 26],
          [f'R0 = حلقه میدان مرکز محله؛ شعاع میدان سبز حدود {PLAZA_R:.1f} متر.'])
    rows = []
    for z in ZONE_ORDER:
        a = ZA['ALL'][z]
        if a < 1: continue
        n, fl, cov, dph, mn, sw = ZONES[z]
        rows.append([z, n, round(a), round(100 * a / A['ALL']['RES'], 2), cov * 100, fl, round(cov * fl * 100), mn, dph,
                     round(ZDU['ALL'][z]), round(ZDU['ALL'][z] * HH_SIZE)])
    rows.append(['جمع', '', round(A['ALL']['RES']), 100, '', '', '', '', '', round(DU['ALL']), POP['ALL']])
    plain(wb, '5-3 زیرپهنه مسکونی', ['کد', 'عنوان', 'مساحت', 'درصد', 'سطح اشغال٪', 'حداکثر طبقات', 'تراکم ساختمانی٪', 'حداقل قطعه', 'واحد در هکتار', 'تعداد واحد', 'جمعیت'],
          rows, [8, 26, 12, 8, 10, 10, 12, 10, 10, 10, 10], ['ضوابط از جدول «مشخصات زیر پهنه‌ها» (نگاره ۴-۵) ارائه‌شده کارفرما.'])
    rows = []
    for p in M['parcels']:
        if p['use'] == 'GRN' and p['id'][0] == 'G':
            continue
        u = 'U1' if p['poly'].intersection(M['units']['U1']).area > p['poly'].area / 2 else 'U2'
        rows.append([p['id'], UNIT_NAME[u], USES[p['use']][0], p.get('note', ''), round(p['poly'].area), p['zone'] or '',
                     p['floors'], round(p['cov'] * 100), round(p['poly'].area * p['cov'] * p['floors'])])
    plain(wb, '5-4 قطعات و طبقات', ['کد قطعه', 'واحد همسایگی', 'کاربری', 'توضیح', 'مساحت (مترمربع)', 'زیرپهنه', 'تعداد طبقات', 'سطح اشغال٪', 'زیربنا'],
          rows, [10, 18, 20, 40, 14, 10, 10, 10, 12],
          ['کد قطعه: D = بلوک‌های نقشه پارسل‌بندی کارفرما (شماره‌گذاری از شمال به جنوب) - شماره قطعه در بلوک؛ S = مربع‌های داخل بلوک؛ C1 = میدان مرکزی.'])
    ws = wb.create_sheet('مبانی و فرضیات'); ws.sheet_view.rightToLeft = True
    for line in ASSUMP:
        ws.append([line]); ws.cell(ws.max_row, 1).font = Font(name=FN)
    ws.column_dimensions['A'].width = 130
    wb.save(out)

ASSUMP = [
 'مبانی (از اطلاعات ارائه‌شده کارفرما):',
 f'- هندسه: نقشه «پارسل بندی.dwg» کارفرما (واحد متر)؛ مساحت محدوده {SITE.area:,.0f} مترمربع ({SITE.area / 1e4:.2f} هکتار)؛ {sum(1 for p in M["parcels"] if p["block"])} قطعه در ۲۷ بلوک و ۵ مربع.',
 '- قالب جدول: «جدول.pdf» کارفرما (۱۲ ردیف کاربری).',
 '- سرانه‌ها: مصوبه شورای عالی شهرسازی و معماری ۱۳۸۹ (جدول ۳) و کتاب سرانه کاربری‌های شهری (اندازه واحد همسایگی و محله).',
 '- شبکه: کتاب «شبکه ارتباطی در طراحی شهری» (جمع‌کننده ۱۸ متر، محلی ۱۰ متر).',
 '- زیرپهنه‌ها: جدول «مشخصات زیر پهنه‌ها» (نگاره ۴-۵)؛ بعد خانوار ۴٫۵ نفر: «جدول ۱- تقسیمات کالبدی پیشنهادی».',
 'فرضیات باقی‌مانده (قابل اصلاح):',
 '- مرز دو واحد همسایگی پیشنهاد مشاور است (در اطلاعات کارفرما مشخص نشده).',
 '- دایره مرکزی تصویر (در DWG نیست) به‌عنوان میدان سبز مرکز محله با شعاع حدود ۳۲ متر.',
 '- جهت شمال: بالای نقشه کارفرما.',
 '- شهر طرح مشخص نیست؛ برای مقایسه از ستون شهرهای بیش از یک میلیون نفر مصوبه ۱۳۸۹ استفاده شد.',
 '- سرانه بر مبنای مساحت زمین (همکف) محاسبه شده است.',
 f'- جمعیت: واحد ۱ = {POP["U1"]}، واحد ۲ = {POP["U2"]}، کل = {POP["ALL"]} نفر ({round(DU["ALL"])} خانوار).',
]

if __name__ == '__main__':
    main(sys.argv[1])
    print('ok')
