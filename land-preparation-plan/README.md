# Land Preparation Plan (neighbourhood, section 5)

v2 (2026-12-18): rebuilt on the employer's parcel CAD file («پارسل بندی.dwg», metres; converted with LibreDWG,
parsed into `scripts/poly_A.json` = site boundary + 162 parcel polygons, copy A of the duplicated geometry).
Generates an AutoCAD DXF drawing set: land use + the employer's 12-row population/area/per-capita table for
neighbourhood unit 1, unit 2 and the whole محله (5-1-1..5-1-3), circulation network (5-2: collector 18 m,
local 10 m, pedestrian 6 m), residential sub-zones R111/R112/R121/R122/R133 from the employer's zone table (5-3)
and floors (5-4); an overlay of our layers on the employer's own DWG coordinates; Excel tables; a Persian note;
strongly watermarked previews (`previews_strong.py`).

Results: site 258,455 m2; population 4,600 (U1 2,570 / U2 2,030; 4.5 persons per dwelling).

Run with `PYTHONPATH=~/workspace/pylib` (ezdxf, shapely, openpyxl, python-docx, arabic-reshaper, python-bidi):
`python3 scripts/dxfbuild.py <outdir>` (needs work/emp/parcel.dxf for the overlay), then `scripts/render.py`,
`scripts/excel.py`, `scripts/docnote.py`, `scripts/previews_strong.py`.
Land-use programme, streets and unit boundary live in `scripts/model.py`. The employer's reference books are not included.

v3 (2026-12-19, after final delivery):
- `scripts/cadtext.py`: AutoCAD-safe Persian text. ZWNJ → space, kashida/bidi marks removed, every line split into
  single-direction runs (Persian / number-Latin / neutral) placed right-to-left as separate TEXT entities (FIT between
  measured points, widths from HarfBuzz + Vazirmatn), manual line wrapping, no MTEXT. `dxfbuild.py --outline` instead
  writes every run as filled HATCH glyph outlines (layer TEXT-OUTLINE; HarfBuzz shaping + skia-pathops overlap removal).
- `scripts/report.py`: Word report of chapter 4 (vision/goals, content in `report_build/ch4_content.json`) and chapter 5
  (land use per unit + محله, network, residential sub-zones, floors) with tables from the model and the map renders;
  PDF via LibreOffice; also separate chapter files. Needs fonts B Nazanin + Vazirmatn and uharfbuzz, skia-pathops.
- `scripts/docnote_final.py`: final assumptions note.
