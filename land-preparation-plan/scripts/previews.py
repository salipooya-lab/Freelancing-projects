import sys, os, glob
from PIL import Image, ImageDraw, ImageFont
import arabic_reshaper
from bidi.algorithm import get_display
FONT = os.path.expanduser('~/.local/share/fonts/Vazirmatn-Bold.ttf')
from PIL import features
RAQM = features.check('raqm')
def sh(s): return s if RAQM else get_display(arabic_reshaper.reshape(s))
src, dst = sys.argv[1], sys.argv[2]
os.makedirs(dst, exist_ok=True)
names = {'5-1-1': 'کاربری واحد اول', '5-1-2': 'کاربری واحد دوم', '5-1-3': 'کاربری کل محله',
         '5-2': 'شبکه ارتباطی', '5-3': 'زیرپهنه مسکونی', '5-4': 'تعداد طبقات'}
pdf_pages = []
for f in sorted(glob.glob(os.path.join(src, 'Sheet_*.png'))):
    code = os.path.basename(f)[6:-4]
    im = Image.open(f).convert('RGB')
    pdf_pages.append(im.copy())
    W, H = im.size
    im = im.resize((W * 2400 // W, H * 2400 // W)); W, H = im.size
    layer = Image.new('RGBA', (W * 2, H * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    fnt = ImageFont.truetype(FONT, 70, layout_engine=ImageFont.Layout.RAQM if RAQM else ImageFont.Layout.BASIC)
    txt = sh('نمونه - فقط جهت نمایش') + '   SAMPLE   ' + sh('کپی و استفاده ممنوع') + '   '
    for y in range(0, H * 2, 210):
        d.text(((y // 210) % 2 * -300, y), txt * 6, font=fnt, fill=(200, 30, 30, 70))
    layer = layer.rotate(28, center=(W, H)).crop((W // 2, H // 2, W // 2 + W, H // 2 + H))
    out = Image.alpha_composite(im.convert('RGBA'), layer).convert('RGB')
    out.save(os.path.join(dst, f'Preview_{code}.jpg'), quality=82)
if len(sys.argv) > 3:
    pdf_pages[0].save(sys.argv[3], save_all=True, append_images=pdf_pages[1:], resolution=110)
print('done')
