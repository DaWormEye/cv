# CV

[Website](https://dawormeye.github.io/cv/) · [General CV](https://dawormeye.github.io/cv/Seth-Chan-CV.pdf) · [Technical CV](https://dawormeye.github.io/cv/Seth-Chan-CV-Technical.pdf) · [Founder CV](https://dawormeye.github.io/cv/Seth-Chan-CV-Founder.pdf) · [Research CV](https://dawormeye.github.io/cv/Seth-Chan-CV-Research.pdf)

One experience database, `src/experience.json`, builds four CVs and the portfolio website.

| CV | File | Audience |
| --- | --- | --- |
| General | `Seth-Chan-CV.pdf` | Ventures, leadership, education, work experience and skills, balanced |
| Technical | `Seth-Chan-CV-Technical.pdf` | Engineering, AI, research and infrastructure. Also written to `Seth-Chan-CV-Extended.pdf`, the URL the earlier extended CV used. |
| Founder | `Seth-Chan-CV-Founder.pdf` | Ventures, product, commercial work and leadership |
| Research | `Seth-Chan-CV-Research.pdf` | Financial modelling, machine learning, methods and academic results |

Earlier versions are kept in `archive/` (the 8 December 2026 PDFs and their source).

## Update the content

1. Edit `src/experience.json`.
   - `entries` holds one record per experience: verified `facts`, guardrail `notes`, and one wording per audience under `bullets` (`general`, `technical`, `founder`, `research`, `web`, or `default`).
   - `cvs` sets each CV's headline, summary, page limit and the entries each section shows, in order. Select per audience; do not add every entry to every CV.
   - `skills` holds the skill rows each CV uses.
   - `web` holds portfolio-only content: intro, featured projects, project cards, the leadership section, experience lists and portraits.
   - Unverified items and private notes belong in `private/EXPERIENCE-DATABASE.md`, which Git ignores.
2. Open a pull request or push to `main`. The **Build and deploy CV** workflow checks every PDF: page limit, A4 size, ordered text extraction and link annotations. It also checks the site's anchors, assets and alt text. Successful builds on `main` deploy to GitHub Pages.

## Layout

| File | Purpose |
| --- | --- |
| `src/experience.json` | The experience database and CV selections |
| `src/cv.sty` | LaTeX style (Inter, Swiss gutter grid) shared by all four CVs. `tools/build.py` writes the `.tex` from the database. |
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
