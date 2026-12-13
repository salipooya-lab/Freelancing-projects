import os, sys, json, math
sys.path.append(os.path.expanduser("~/workspace/pylib"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Polygon as MplPoly, Circle, Rectangle, Arc
import arabic_reshaper
from bidi.algorithm import get_display

OUT = os.path.expanduser("~/workspace/karlancer/phoenix-statue/final")
REF = "/home/hatch/workspace/browser_downloads/sess-4236529398/browser-download-20261213T103819.648497424Z-0-Patinated_Bronze_Phoenix_Emblem.png"
outlines = json.load(open(os.path.join(OUT, "outlines.json")))
info = json.load(open(os.path.join(OUT, "parts_info.json")))
plt.rcParams["font.family"] = "Vazirmatn"

def fa(s):
    return get_display(arabic_reshaper.reshape(s))

def catmull(pts, samples=10):
    out = []; n = len(pts)
    for i in range(n):
        p0, p1, p2, p3 = pts[i-1], pts[i], pts[(i+1) % n], pts[(i+2) % n]
        for j in range(samples):
            t = j / samples; t2, t3 = t*t, t*t*t
            out.append(tuple(0.5*((2*p1[k]) + (-p0[k]+p2[k])*t +
                             (2*p0[k]-5*p1[k]+4*p2[k]-p3[k])*t2 +
                             (-p0[k]+3*p1[k]-3*p2[k]+p3[k])*t3) for k in range(2)))
    return out

POLY = ("13_beak", "14", "17")
def draw_outline(ax, name, dx=0, dz=0, fc="#bfe3d8", ec="#20584a", alpha=0.85, lw=0.8):
    pts = outlines[name]
    poly = pts if name.startswith(POLY) else catmull(pts, 8)
    ax.add_patch(MplPoly([(x+dx, z+dz) for x, z in poly], closed=True,
                         facecolor=fc, edgecolor=ec, alpha=alpha, lw=lw))

def draw_ring(ax, dx=0, dz=0, fc="none", ec="#20584a", lw=1.2):
    for rad in (70, 61):
        ax.add_patch(Arc((dx, 118+dz), 2*rad, 2*rad, theta1=-122, theta2=74,
                         edgecolor=ec, lw=lw))
    for ang in (74, -122):
        a = math.radians(ang)
        ax.plot([dx+61*math.cos(a), dx+70*math.cos(a)],
                [118+dz+61*math.sin(a), 118+dz+70*math.sin(a)], color=ec, lw=lw)

def draw_base(ax, dx=0, dz=0, ec="#20584a"):
    # front profile of stepped base + column (widths = diameters)
    prof = [(-50, 0), (50, 0), (50, 9), (45, 12.5), (38, 12.5), (38, 19),
            (33.5, 22.5), (17, 22.5), (10.5, 30), (9.5, 34), (7, 43),
            (11.5, 44), (11.5, 57), (-11.5, 57), (-11.5, 44), (-7, 43),
            (-9.5, 34), (-10.5, 30), (-17, 22.5), (-33.5, 22.5), (-38, 19),
            (-38, 12.5), (-45, 12.5), (-50, 9)]
    ax.add_patch(MplPoly([(x+dx, z+dz) for x, z in prof], closed=True,
                         facecolor="#d8ece5", edgecolor=ec, lw=0.9))

NAMES = sorted(k for k in info if not k.startswith("_"))
pdf = PdfPages(os.path.join(OUT, "Phoenix_Statue_drawings.pdf"))

# ---- page 1: cover / comparison
fig = plt.figure(figsize=(11.7, 8.3))
fig.suptitle(fa("بازسازی سه‌بعدی تندیس سیمرغ برنزی — نقشه‌های ابعادی و انفجاری مونتاژ"),
             fontsize=16, fontweight="bold")
ax1 = fig.add_axes([0.04, 0.12, 0.28, 0.72]); ax1.imshow(plt.imread(REF)); ax1.axis("off")
ax1.set_title(fa("تصویر مرجع کارفرما"), fontsize=11)
ax2 = fig.add_axes([0.34, 0.12, 0.28, 0.72])
ax2.imshow(plt.imread(os.path.join(OUT, "preview_front.png"))); ax2.axis("off")
ax2.set_title(fa("نمای جلوی مدل سه‌بعدی"), fontsize=11)
ax3 = fig.add_axes([0.64, 0.12, 0.32, 0.72])
ax3.imshow(plt.imread(os.path.join(OUT, "preview_perspective.png"))); ax3.axis("off")
ax3.set_title(fa("نمای سه‌ربع مدل"), fontsize=11)
fig.text(0.5, 0.045, fa("مبنای ابعاد: قطر دایره محاطی پرنده (قوس بیرونی) ۱۴۰ میلی‌متر — ارتفاع کل ۲۱۵، عرض کل ۱۳۴، عمق پایه ۱۰۰ میلی‌متر — واحد همه نقشه‌ها میلی‌متر است."),
         ha="center", fontsize=10.5)
pdf.savefig(fig); plt.close(fig)

# ---- page 2: dimension drawing
fig, axes = plt.subplots(1, 2, figsize=(11.7, 8.3), gridspec_kw={"width_ratios": [1.6, 1]})
fig.suptitle(fa("نقشه ابعادی — نمای جلو و نمای جانبی (لایه‌بندی عمق)"), fontsize=15, fontweight="bold")
ax = axes[0]
draw_base(ax); draw_ring(ax)
for n in outlines:
    draw_outline(ax, n, alpha=0.55)
ax.add_patch(Circle((38, 136), 7, facecolor="#f3d9a4", edgecolor="#8a6420", lw=0.8))
for (x, z, rr) in [(24.7, 144.5, 3.3), (29.8, 150.3, 1.9), (20.3, 152.5, 1.6), (21, 157.6, 1.7)]:
    ax.add_patch(Circle((x, z), rr, facecolor="#d9a441", edgecolor="#8a6420", lw=0.6))
ax.plot([0], [118], marker="+", color="red", ms=12)
# dimensions
def dim_v(ax, x, z0, z1, label):
    ax.annotate("", xy=(x, z0), xytext=(x, z1),
                arrowprops=dict(arrowstyle="<->", color="#333", lw=0.9))
    ax.text(x-2, (z0+z1)/2, label, rotation=90, va="center", ha="right", fontsize=9)
def dim_h(ax, z, x0, x1, label):
    ax.annotate("", xy=(x0, z), xytext=(x1, z),
                arrowprops=dict(arrowstyle="<->", color="#333", lw=0.9))
    ax.text((x0+x1)/2, z+2.5, label, va="bottom", ha="center", fontsize=9)
dim_v(ax, -82, 0, 215, "215")
dim_v(ax, 84, 0, 118, "118")
dim_h(ax, -16, -64, 70, "134")
dim_h(ax, -30, -50, 50, "Ø100")
ax.annotate(fa("قوس بیرونی Ø140 / داخلی Ø122، ضخامت ۸"), xy=(66, 150), xytext=(2, 202),
            fontsize=9.5, arrowprops=dict(arrowstyle="->", color="#333", lw=0.8))
ax.annotate(fa("مرکز دایره مبنا"), xy=(0, 118), xytext=(-58, 128), fontsize=9.5,
            arrowprops=dict(arrowstyle="->", color="#333", lw=0.8))
ax.set_xlim(-95, 95); ax.set_ylim(-42, 228); ax.set_aspect("equal")
ax.set_xlabel("X (mm)"); ax.set_ylabel("Z (mm)"); ax.grid(alpha=0.2)
# side view: depth layers
ax = axes[1]
layers = [(n, info[n]["y_center"], info[n]["thickness"]) for n in NAMES
          if info[n]["y_center"] is not None and info[n]["thickness"]]
for i, (n, yc, t) in enumerate(layers):
    ax.add_patch(Rectangle((yc - t/2, i), t, 0.72, facecolor="#bfe3d8", edgecolor="#20584a", lw=0.6))
    ax.text(19, i + 0.36, n, fontsize=6.2, va="center")
ax.axvline(0, color="red", lw=0.8, ls="--")
ax.set_xlim(-16, 58); ax.set_ylim(-1, len(layers))
ax.set_xlabel(fa("عمق Y (میلی‌متر) — جلو سمت راست")); ax.set_yticks([])
ax.grid(axis="x", alpha=0.2)
pdf.savefig(fig); plt.close(fig)

# ---- page 3: exploded assembly + parts table
fig = plt.figure(figsize=(11.7, 8.3))
fig.suptitle(fa("نقشه انفجاری مونتاژ و جدول قطعات"), fontsize=15, fontweight="bold")
ax = fig.add_axes([0.03, 0.06, 0.52, 0.86])
EXP = {"06_rear_crescent": (-34, 16), "07_main_crescent": (-20, 10),
       "08_crescent_band": (-8, 5), "09_inner_flame": (6, 22),
       "10_body": (0, 0), "11_breast": (14, 6), "12_head": (26, 14),
       "13_beak": (42, 14), "16_front_wing": (-4, -16)}
draw_base(ax, 0, -26); draw_ring(ax, 30, 0)
ax.text(102, 118, "05", fontsize=9, ha="center", fontweight="bold")
ax.text(0, -34, "01-04", fontsize=9, ha="center", fontweight="bold")
for n in outlines:
    if n.startswith("14"):
        dx, dz = 16, 30
    elif n.startswith("17"):
        dx, dz = -30, -22
    else:
        dx, dz = EXP.get(n, (0, 0))
    draw_outline(ax, n, dx, dz, alpha=0.75)
    pts = outlines[n]
    cx = sum(p[0] for p in pts)/len(pts) + dx; cz = sum(p[1] for p in pts)/len(pts) + dz
    ax.text(cx, cz, n[:3].rstrip("abcd"), fontsize=8, ha="center", fontweight="bold",
            bbox=dict(boxstyle="circle,pad=0.18", fc="white", ec="#20584a", lw=0.6))
ax.add_patch(Circle((38+20, 136+20), 7, facecolor="#f3d9a4", edgecolor="#8a6420"))
ax.text(58, 156, "15", fontsize=8, ha="center", fontweight="bold")
for (x, z, rr) in [(24.7, 144.5, 3.3), (29.8, 150.3, 1.9), (20.3, 152.5, 1.6), (21, 157.6, 1.7)]:
    ax.add_patch(Circle((x+4, z+34), rr, facecolor="#d9a441", edgecolor="#8a6420", lw=0.6))
ax.text(28, 196, "20", fontsize=8, ha="center", fontweight="bold")
ax.set_xlim(-120, 135); ax.set_ylim(-48, 262); ax.set_aspect("equal"); ax.axis("off")
# table
ax = fig.add_axes([0.56, 0.05, 0.42, 0.88]); ax.axis("off")
rows = []
for n in NAMES:
    t = info[n]["thickness"]
    rows.append([n, fa(info[n]["fa"]), (f"{t:g}" if t else "—"),
                 "×".join(str(v) for v in info[n]["size_mm"])])
tab = ax.table(cellText=rows,
               colLabels=["code", fa("نام قطعه"), fa("ضخامت"), fa("ابعاد کلی")],
               loc="upper center", cellLoc="center")
tab.auto_set_font_size(False); tab.set_fontsize(6.4); tab.scale(1, 1.06)
pdf.savefig(fig); plt.close(fig)

# ---- page 4: manufacturing notes
fig = plt.figure(figsize=(11.7, 8.3)); ax = fig.add_axes([0.05, 0.05, 0.9, 0.9]); ax.axis("off")
ax.set_title(fa("یادداشت‌های ساخت و مونتاژ — قابلیت اجرا"), fontsize=15, fontweight="bold", pad=18)
notes = [
 "روش اصلی: ریخته‌گری برنج با قالب ماسه‌ای، قطعه‌قطعه. حداقل ضخامت دیواره در مدل ۳٫۲ میلی‌متر است (پرهای تاج) و بقیه قطعات ۳٫۶ تا ۱۳ میلی‌متر ضخامت دارند؛ برای ماسه‌کاری مناسب است.",
 "مدل با ابعاد خالص نهایی داده شده؛ برای ساخت مدل ریخته‌گری، انقباض برنج حدود ۱٫۵ درصد و شیب خروج (درافت) ۲ درجه روی سطوح جانبی توسط مدل‌ساز اعمال شود. لبه‌های تیز نوک هلال‌ها و منقار پیش از قالب‌گیری با شعاع ۰٫۵ تا ۱ میلی‌متر گرد شوند.",
 "پایه زیرین و میانی توخالی طراحی شده‌اند (دیواره حدود ۴ تا ۵ میلی‌متر) تا وزن و هزینه ریخته‌گری کم شود؛ صفحه زیر پایه جداگانه برش می‌خورد و پس از پرداخت، زیر پایه نصب می‌شود.",
 "اتصالات: پنج پین و پیچ ام۴ (قطعات گروه ۲۱) با سوراخ عبوری قطر ۴٫۵ میلی‌متر در قوس، دم، بدنه، بال و سر پیش‌بینی شده؛ سر پیچ‌ها پشت کار قرار می‌گیرد تا نمای جلو تمیز بماند. بقیه قطعات هم‌پوشان با لحیم نقره یا جوش برنج به هم متصل می‌شوند.",
 "گوی‌های تزئینی در تصویر مرجع شناورند؛ برای قابلیت ساخت، هر گوی با پایه باریک پشتی (قطر ۲٫۳ میلی‌متر) به هلال داخلی متصل شده تا در ریخته‌گری و مونتاژ نگه داشته شود.",
 "روش جایگزین برش لیزری: فایل DXF شامل پروفیل همه قطعات تخت است؛ ورق برنج ۳ میلی‌متری برش بخورد و هر قطعه به تعداد لایه نوشته‌شده روی نقشه روی هم چسبانده/لحیم شود تا ضخامت مدل به دست آید. جبران پهنای برش (کرف) دستگاه و حداقل پل ۱٫۵ میلی‌متر رعایت شود. قطعات حجمی (پایه، ستون، بدنه، سینه، گوی‌ها) در روش لیزری هم ریخته‌گری یا تراشکاری می‌شوند.",
 "ترتیب مونتاژ: ۱) پایه‌ها و ستون و براکت، ۲) قوس بیرونی و پین براکت، ۳) هلال‌ها از عقب به جلو، ۴) بدنه و سینه، ۵) سر، منقار، پرهای تاج و چشم، ۶) بال جلو و پرهای دم، ۷) دیسک خورشیدی و گوی‌ها، ۸) پرداخت، پتینه‌کاری سبز و برجسته‌کاری لبه‌ها.",
 f"برآورد وزن برنج خالص مدل حدود {info['_assembly']['brass_mass_kg']} کیلوگرم است (بدون راهگاه و اضافه‌تراش). پیش از ریخته‌گری نهایی، چاپ سه‌بعدی یک نمونه از فایل STL مونتاژی برای کنترل تناسبات و اتصالات توصیه می‌شود.",
 "محدودیت بازسازی: مدل از روی یک تصویر ساخته شده؛ نمای پشت و عمق دقیق لایه‌ها از روی سایه و هم‌پوشانی قطعات در تصویر استنتاج شده و به‌صورت لایه‌ای متقارن طراحی شده است. هر اصلاح ابعادی کارفرما روی فایل‌های STEP و 3DM قابل اعمال است، چون قطعات جدا و نام‌دارند.",
 "فایل‌های تحویلی: STEP (مدل اصلی جامد و قابل ویرایش، ۳۵ قطعه نام‌دار)، 3DM (قطعات تخت به‌صورت اکستروژن راینو + منحنی پروفیل قابل ویرایش، قطعات حجمی به‌صورت مش نام‌دار)، STL جدا برای هر قطعه و STL مونتاژی، DXF برش لیزری، و همین نقشه PDF.",
]
y = 0.94
for s in notes:
    # wrap by words for RTL block
    words = s.split(); lines = []; cur = ""
    for w in words:
        if len(cur) + len(w) > 118:
            lines.append(cur); cur = w
        else:
            cur = (cur + " " + w).strip()
    lines.append(cur)
    for ln in lines:
        ax.text(0.99, y, fa(ln), fontsize=10.5, ha="right", va="top")
        y -= 0.028
    y -= 0.016
pdf.savefig(fig); plt.close(fig)
pdf.close()
print("pdf done", os.path.getsize(os.path.join(OUT, "Phoenix_Statue_drawings.pdf")))
