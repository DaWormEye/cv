# CV

[Website](https://dawormeye.github.io/cv/) · [Download PDF](https://dawormeye.github.io/cv/Seth-Chan-CV.pdf)

## Update the CV

1. Edit `src/content.json`. An entry can include a role, date, link, description, or list of bullets. The same content feeds the website and PDF.
2. Open a pull request or push to `main`. The **Build and deploy CV** workflow checks the A4 page count, text extraction and PDF links. Successful builds on `main` deploy both formats to GitHub Pages at the same URLs.

The LaTeX layout lives in `src/cv.tex` and `src/style.sty`. The site uses `src/index.html` and `docs/styles.css`.

## Preview locally

With Python 3.11+ on Apple Silicon macOS or x86-64 Linux, run these commands from the repository root:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r tools/requirements.txt
tools/install-tectonic.sh
.venv/bin/python tools/build.py
.venv/bin/python -m http.server 8000 --bind 127.0.0.1 --directory docs
```

Open [the local preview](http://127.0.0.1:8000/). The PDF is at `docs/Seth-Chan-CV.pdf`. The first build downloads the pinned Tectonic release and the required files from its versioned TeX Live bundle. All build tools and generated output stay within the checkout.

GitHub Pages uses **GitHub Actions** as its publishing source in the repository settings.

## License

Build code and layout templates are MIT-licensed. The CV text, personal information, and generated CV and portfolio content are reserved to their author.
