#!/usr/bin/env python3
"""Rasterise PDFs to PNG for visual review: render_pages.py OUT.png PDF [PDF ...] [--dpi N]."""
import sys
from pathlib import Path
import pymupdf
from PIL import Image

args = sys.argv[1:]
dpi = 110
if "--dpi" in args:
    i = args.index("--dpi"); dpi = int(args[i + 1]); del args[i:i + 2]
out, pdfs = Path(args[0]), args[1:]
pages = []
for pdf in pdfs:
    for page in pymupdf.open(pdf):
        pix = page.get_pixmap(dpi=dpi)
        pages.append(Image.frombytes("RGB", (pix.width, pix.height), pix.samples))
gap = 24
width = sum(p.width for p in pages) + gap * (len(pages) + 1)
height = max(p.height for p in pages) + 2 * gap
sheet = Image.new("RGB", (width, height), (120, 120, 120))
x = gap
for p in pages:
    sheet.paste(p, (x, gap)); x += p.width + gap
sheet.save(out)
print(out, sheet.size)
