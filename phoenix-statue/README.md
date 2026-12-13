# Phoenix Statue 3D Reconstruction

Parametric reconstruction of the patinated bronze phoenix statue from a single
reference image. Bird circumscribed circle (outer ring) diameter 140 mm;
overall 134 x 100 x 215 mm; 35 named, separable parts for sand-cast brass,
with a laser-cut sheet alternative for the flat parts.

- `build_phoenix.py` — builds all solids (build123d), exports STEP + STL parts
- `make_outputs.py` — Rhino 3DM (extrusions + profiles + meshes) and DXF laser layout
- `make_pdf.py` — dimension / exploded assembly drawings PDF (Persian)
- `render2.py` — software-rendered preview images from the STL parts
