# Land Preparation Plan (neighbourhood, section 5)

Python scripts that trace the employer's neighbourhood site plan image and generate an AutoCAD DXF drawing set:
land use + area/per-capita tables for two neighbourhood units and the whole neighbourhood (5-1-1..5-1-3),
circulation network (5-2), residential sub-zones (5-3) and number of floors (5-4), plus Excel tables,
a Persian assumptions note and watermarked previews.

Run with `PYTHONPATH=~/workspace/pylib` (ezdxf 1.4.5, shapely, opencv-python-headless, arabic-reshaper, python-bidi):
`python3 scripts/dxfbuild.py <outdir>` then `scripts/render.py`, `scripts/excel.py`, `scripts/docnote.py`, `scripts/previews.py`.
Assumptions (scale 0.75 m/px, population 5,800, unit split) live in `scripts/model.py`.
