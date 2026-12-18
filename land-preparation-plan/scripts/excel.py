# Excel workbook of tables
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from dxfbuild import M, A, CAP, POP, ZA, USES, USE_ORDER, ZONES, SITE, HH_SIZE, GFA_PER_CAPITA, is_open
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

UN = {'U1': 'واحد همسایگی اول', 'U2': 'واحد همسایگی دوم', 'ALL': 'کل محله'}
thin = Side(style='thin', color='999999')
B = Border(left=thin, right=thin, top=thin, bottom=thin)
HF = PatternFill('solid', fgColor='DCE3F0')
FN = 'Tahoma'

def sheet(wb, title, head, rows, widths, note=None):
    ws = wb.create_sheet(title)
    ws.sheet_view.rightToLeft = True
    ws.append([title]); ws['A1'].font = Font(name=FN, bold=True, size=13)
    ws.append([])
    ws.append(head)
    for c in ws[3]:
        c.font = Font(name=FN, bold=True); c.fill = HF; c.border = B
        c.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
    for r in rows:
        ws.append(r)
        for c in ws[ws.max_row]:
            c.font = Font(name=FN, bold=str(r[0]).startswith('جمع')); c.border = B
            c.alignment = Alignment(horizontal='center' if c.column > 1 else 'right')
    for i, w in enumerate(widths):
        ws.column_dimensions[chr(65 + i)].width = w
    if note:
        ws.append([]); ws.append([note]); ws.cell(ws.max_row, 1).font = Font(name=FN, italic=True, color='666666')
    return ws

def main(out):
    wb = Workbook(); wb.remove(wb.active)
    for u, t in (('U1', '5-1-1 واحد اول'), ('U2', '5-1-2 واحد دوم'), ('ALL', '5-1-3 کل محله')):
        tot = sum(A[u].values()); pop = POP[u]
        rows = []
        for c in USE_ORDER:
            a = A[u][c]
            if a < 1: continue
            rows.append([USES[c][0], round(a), round(100 * a / tot, 2), round(a / pop, 2), USES[c][2]])
        rows.append(['جمع کل', round(tot), 100.0, round(tot / pop, 2), ''])
        ws = sheet(wb, t, ['کاربری', 'مساحت (مترمربع)', 'درصد', 'سرانه (مترمربع/نفر)', 'سرانه مرجع رایج'], rows,
                   [32, 16, 10, 18, 18], 'سرانه مرجع: محدوده رایج طرح‌های تفصیلی؛ باید با ضوابط شهر مربوط تطبیق شود.')
        ws.append([f'جمعیت پیشنهادی: {pop} نفر', f'خانوار: {round(pop / HH_SIZE)}', f'مساحت (هکتار): {round(tot / 1e4, 2)}',
                   f'تراکم ناخالص (نفر/هکتار): {round(pop / (tot / 1e4))}', f'تراکم خالص مسکونی: {round(pop / (A[u]["RES"] / 1e4))}'])
    # network
    rows = []
    nm = {'COL': 'معبر جمع‌کننده', 'LOC': 'معبر محلی دسترسی', 'PED': 'پیاده‌راه'}
    w = {'COL': 14, 'LOC': 10, 'PED': 6}
    for c in ('COL', 'LOC', 'PED'):
        L = sum(s['line'].length for s in M['streets'] if s['use'] == c)
        a = sum(s['poly'].area for s in M['streets'] if s['use'] == c)
        rows.append([nm[c], w[c], round(L), round(a), round(100 * a / SITE.area, 2)])
    rows.append(['جمع', '', sum(r[2] for r in rows), sum(r[3] for r in rows), round(sum(r[4] for r in rows), 2)])
    sheet(wb, '5-2 شبکه ارتباطی', ['سلسله‌مراتب', 'عرض (متر)', 'طول محور (متر)', 'مساحت (مترمربع)', 'درصد از محله'], rows, [24, 12, 16, 16, 14])
    # per street
    rows = [[s['id'], nm[s['use']], s['width'], round(s['line'].length), round(s['poly'].area)] for s in M['streets']]
    sheet(wb, '5-2 فهرست معابر', ['کد معبر', 'نوع', 'عرض', 'طول محور', 'مساحت (بدون همپوشانی تقاطع)'], rows, [10, 22, 8, 12, 26])
    # zones
    rows = []
    for z in ('R1', 'R2', 'R3'):
        n, fl, cov = ZONES[z]; a = ZA['ALL'][z]; g = a * cov * fl; p = g / GFA_PER_CAPITA
        rows.append([f'{n} ({z})', round(a), cov * 100, fl, cov * fl * 100, round(g), round(g / (HH_SIZE * GFA_PER_CAPITA)), round(p), round(p / (a / 1e4))])
    sheet(wb, '5-3 زیرپهنه مسکونی', ['زیرپهنه', 'مساحت', 'سطح اشغال٪', 'طبقات', 'تراکم ساختمانی٪', 'زیربنا', 'واحد مسکونی', 'جمعیت (ظرفیت)', 'تراکم خالص'], rows, [22, 12, 12, 8, 16, 12, 14, 14, 12])
    # parcels / floors
    rows = []
    for p in M['parcels']:
        if is_open(p) and p['use'] in ('GRN', 'OPN'):
            continue
        u = 'U1' if p['poly'].intersection(M['units']['U1']).area > p['poly'].area / 2 else 'U2'
        rows.append([p['id'], UN[u], USES[p['use']][0], p.get('note', ''), round(p['poly'].area), p['zone'] or '', p['floors'] if p['floors'] is not None else ''])
    sheet(wb, '5-4 قطعات و طبقات', ['کد قطعه', 'واحد همسایگی', 'کاربری', 'توضیح', 'مساحت (مترمربع)', 'زیرپهنه', 'تعداد طبقات'], rows, [10, 18, 24, 36, 16, 10, 12],
          'کد قطعه مطابق شماره‌گذاری بلوک‌های پلان کارفرما (B0..B23)، S مربع‌های توخالی، C1 دایره مرکزی.')
    # assumptions
    ws = wb.create_sheet('فرضیات'); ws.sheet_view.rightToLeft = True
    for line in ASSUMP:
        ws.append([line]); ws.cell(ws.max_row, 1).font = Font(name=FN)
    ws.column_dimensions['A'].width = 120
    wb.save(out)

ASSUMP = [
 'فرضیات اصلی طرح (قابل اصلاح پس از دریافت اطلاعات کارفرما):',
 f'- مقیاس: هر پیکسل تصویر = ۰٫۷۵ متر؛ مساحت محدوده {SITE.area / 1e4:.2f} هکتار، عرض شرقی-غربی حدود ۷۴۴ متر.',
 '- جهت شمال: بالای تصویر.',
 '- بلوک‌های صورتی = قطعات قابل ساخت؛ مربع‌های توخالی = حیاط/فضای بازی؛ دایره = میدان مرکز محله؛ فضاهای سفید = معابر و فضای سبز/باز.',
 f'- جمعیت: محاسبه از ظرفیت مسکونی ({GFA_PER_CAPITA:.0f} م.م زیربنا برای هر نفر، بعد خانوار {HH_SIZE})؛ واحد ۱: {POP["U1"]}، واحد ۲: {POP["U2"]}، کل: {POP["ALL"]} نفر.',
 '- مرز دو واحد همسایگی: محور معابر جمع‌کننده شرقی، شمالی (کنار میدان) و غربی.',
 '- سرانه‌های مرجع: محدوده رایج طرح‌های تفصیلی ایران؛ ضوابط شهر مربوط باید جایگزین شود.',
]

if __name__ == '__main__':
    main(sys.argv[1])
    print('ok')
