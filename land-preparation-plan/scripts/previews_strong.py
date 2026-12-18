import sys, os, glob
from PIL import Image, ImageDraw, ImageFont, features
import arabic_reshaper
from bidi.algorithm import get_display
FONT = os.path.expanduser('~/.local/share/fonts/Vazirmatn-Bold.ttf')
RAQM = features.check('raqm')
LE = ImageFont.Layout.RAQM if RAQM else ImageFont.Layout.BASIC
def sh(s): return s if RAQM else get_display(arabic_reshaper.reshape(s))
src, dst = sys.argv[1], sys.argv[2]
os.makedirs(dst, exist_ok=True)
def band(W, H, angle, size, step, alpha, color, offset):
    layer = Image.new('RGBA', (W*2, H*2), (0,0,0,0)); d = ImageDraw.Draw(layer)
    f = ImageFont.truetype(FONT, size, layout_engine=LE)
    t = sh('نمونه - فقط جهت نمایش') + '  •  SAMPLE  •  ' + sh('کپی و استفاده ممنوع') + '  •  '
    for i, y in enumerate(range(0, H*2, step)):
        d.text(((i % 2) * -offset, y), t*8, font=f, fill=color+(alpha,))
    return layer.rotate(angle, center=(W, H)).crop((W//2, H//2, W//2+W, H//2+H))
for fpath in sorted(glob.glob(os.path.join(src, 'Sheet_*.png'))):
    code = os.path.basename(fpath)[6:-4]
    im = Image.open(fpath).convert('RGB')
    W0, H0 = im.size
    im = im.resize((2400, H0*2400//W0)).convert('RGBA'); W, H = im.size
    im = Image.alpha_composite(im, band(W, H, 28, 64, 120, 105, (200,20,20), 350))
    im = Image.alpha_composite(im, band(W, H, -28, 52, 150, 80, (30,30,160), 250))
    # big central stamps
    st = Image.new('RGBA', (W, H), (0,0,0,0)); d = ImageDraw.Draw(st)
    fb = ImageFont.truetype(FONT, 230, layout_engine=LE)
    for cy, txt in ((H*0.3, 'SAMPLE'), (H*0.62, sh('نمونه'))):
        bb = d.textbbox((0,0), txt, font=fb); tw = bb[2]-bb[0]
        d.text(((W-tw)/2, cy), txt, font=fb, fill=(200,0,0,120), stroke_width=6, stroke_fill=(255,255,255,120))
    st = st.rotate(20, center=(W/2, H/2))
    im = Image.alpha_composite(im, st).convert('RGB')
    im.save(os.path.join(dst, f'Preview_{code}.jpg'), quality=80)
print('done')
