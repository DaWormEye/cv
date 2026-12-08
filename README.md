# CV

[Website](https://dawormeye.github.io/cv/) · [One-page CV](https://dawormeye.github.io/cv/Seth-Chan-CV.pdf) · [Extended technical CV](https://dawormeye.github.io/cv/Seth-Chan-CV-Extended.pdf)

One content file builds three outputs: a one-page CV, a two-page technical CV and the portfolio website.

## Update the content

1. Edit `src/content.json`.
   - `person` and `summary` hold the header.
   - `sections` hold the CV entries. An entry's `short` and `long` bullet lists feed the two PDFs, and `"only": "long"` limits an entry to the extended CV.
   - `web` holds the portfolio-only content: intro, featured projects, project cards and portrait choices.
2. Open a pull request or push to `main`. The **Build and deploy CV** workflow checks both PDFs: page count (1 and 2), A4 size, ordered text extraction and the link annotations. It also checks the site's anchors, assets and alt text. Successful builds on `main` deploy to GitHub Pages.

## Layout

| File | Purpose |
| --- | --- |
| `src/cv.sty` | LaTeX style (Inter, Swiss gutter grid). `tools/build.py` writes the `.tex` from the content. |
| `src/index.html` | Portfolio template with `{{placeholders}}` filled by `tools/build.py` |
| `src/site.css` | Portfolio styles, copied to `docs/styles.css` |
| `src/assets/` | Web-sized WebP portraits, screenshots and film still |
| `src/fonts/` | Self-hosted Inter and Newsreader subsets (SIL OFL, licences included) |
| `docs/` | Generated output. It is not committed; the workflow rebuilds it. |

## Preview locally

With Python 3.11+ on Apple Silicon macOS or x86-64 Linux, run these commands from the repository root:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r tools/requirements.txt
tools/install-tectonic.sh
.venv/bin/python tools/build.py
.venv/bin/python -m http.server 8000 --bind 127.0.0.1 --directory docs
```

Open [the local preview](http://127.0.0.1:8000/). The PDFs are written to `docs/`. The first build downloads the pinned Tectonic release and the required files from its versioned TeX Live bundle.

## Other tools

- `tools/prepare_images.py` crops and encodes the portraits, screenshots and film still into `src/assets/`. The source photographs stay outside the repository. It needs Pillow, `cwebp` and `ffmpeg`.
- `tools/render_pages.py OUT.png PDF... [--dpi N]` renders PDF pages to a PNG contact sheet for review. It needs PyMuPDF.
- `tools/build.py --style DIR --out DIR` builds only the PDFs with an alternative `cv.sty`, for design experiments.

GitHub Pages uses **GitHub Actions** as its publishing source in the repository settings.

## License

Build code and layout templates are MIT-licensed. Fonts are under the SIL Open Font License. The CV text, photographs, personal information and generated CV and portfolio content are reserved to their author.
