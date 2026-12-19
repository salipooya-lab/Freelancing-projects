# Render DXF sheets to PNG for visual QA (Persian shaped only in the render copy)
import sys, os
import ezdxf
from ezdxf import recover
from ezdxf.addons.drawing import RenderContext, Frontend
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
from ezdxf.addons.drawing.config import Configuration, BackgroundPolicy
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import arabic_reshaper
from bidi.algorithm import get_display
import re

def shape(s):
    out = []
    for line in s.split('\\P'):
        out.append(get_display(arabic_reshaper.reshape(line)) if re.search('[\u0600-\u06FF]', line) else line)
    return '\\P'.join(out)

def render(path, png, dpi=150, w_in=None):
    doc = ezdxf.readfile(path)
    aud = doc.audit()
    st = doc.styles.get('FA'); st.dxf.font = 'Vazirmatn-Regular.ttf'
    msp = doc.modelspace()
    for e in msp.query('MTEXT'):
        e.text = shape(e.text)
    for e in msp.query('TEXT'):
        e.dxf.text = shape(e.dxf.text)
    ext = ezdxf.bbox.extents(msp)
    W = ext.size.x; H = ext.size.y
    w_in = w_in or 33.1
    fig = plt.figure(figsize=(w_in, w_in * H / W))
    ax = fig.add_axes([0, 0, 1, 1])
    cfg = Configuration(background_policy=BackgroundPolicy.WHITE)
    Frontend(RenderContext(doc), MatplotlibBackend(ax), config=cfg).draw_layout(msp)
    ax.set_xlim(ext.extmin.x, ext.extmax.x); ax.set_ylim(ext.extmin.y, ext.extmax.y)
    fig.set_size_inches(w_in, w_in * H / W)
    fig.savefig(png, dpi=dpi)
    plt.close(fig)
    return len(aud.errors), len(aud.fixes)

if __name__ == '__main__':
    for p in sys.argv[2:]:
        out = os.path.join(sys.argv[1], os.path.basename(p).replace('.dxf', '.png'))
        print(p, render(p, out, dpi=int(os.environ.get('DPI', 100))), out)
