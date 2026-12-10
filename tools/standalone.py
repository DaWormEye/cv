#!/usr/bin/env python3
"""Write one self-contained HTML file of the built portfolio, for review.

Inlines docs/styles.css, the fonts and the images as data URIs, so the page renders
anywhere: a file preview, an email attachment, a browser with no folder access.
Run after tools/build.py:

  tools/standalone.py [OUT]     default: review/Seth-Chan-Portfolio.html
"""

import base64
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "docs"
TYPES = {".webp": "image/webp", ".woff2": "font/woff2", ".pdf": "application/pdf"}


def data_uri(path):
    return f"data:{TYPES[path.suffix]};base64," + base64.b64encode(path.read_bytes()).decode()


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "review" / "Seth-Chan-Portfolio.html"
    page = (SITE / "index.html").read_text(encoding="utf-8")
    css = (SITE / "styles.css").read_text(encoding="utf-8")
    css = re.sub(r'url\("(fonts/[^"]+)"\)', lambda m: f'url("{data_uri(SITE / m.group(1))}")', css)
    page = re.sub(r'<link rel="preload"[^>]*>\s*', "", page)
    page = page.replace('<link rel="stylesheet" href="styles.css">', f"<style>{css}</style>")
    # One image size is enough for review; drop srcset and inline the smaller file where one exists.
    page = re.sub(r' srcset="[^"]*" sizes="[^"]*"', "", page)

    def image(match):
        path = SITE / match.group(1)
        smaller = path.with_name(path.stem + "-900" + path.suffix)
        return f'src="{data_uri(smaller if smaller.is_file() else path)}"'

    page = re.sub(r'src="(assets/[^"]+)"', image, page)
    # The CV PDFs stay in docs/; point at them from wherever the file is written.
    relative = Path(__import__("os").path.relpath(SITE, out.parent))
    page = re.sub(r'href="(Seth-Chan-CV[^"]*\.pdf)"', lambda m: f'href="{(relative / m.group(1)).as_posix()}"', page)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    print(f"Wrote {out.relative_to(ROOT)} ({out.stat().st_size // 1024} KiB).")


if __name__ == "__main__":
    main()
