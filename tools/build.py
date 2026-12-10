#!/usr/bin/env python3
"""Build and validate the four CV PDFs and the portfolio site from src/experience.json.

Outputs (in docs/):
  Seth-Chan-CV.pdf             General CV (education, leadership, ventures, skills)
  Seth-Chan-CV-Technical.pdf   Technical CV (also written to Seth-Chan-CV-Extended.pdf,
                               the URL the earlier extended CV used)
  Seth-Chan-CV-Founder.pdf     Founder CV
  Seth-Chan-CV-Research.pdf    Research CV
  index.html + assets/         the portfolio website

Which entries each CV shows, and in which order, is set in experience.json under
"cvs". Each entry holds one wording per audience under "bullets".

Usage:
  tools/build.py                       build everything into docs/
  tools/build.py --style DIR --out DIR build only the PDFs with another
                                       LaTeX style (design exploration)
"""

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src"
SITE = ROOT / "docs"
BUILD = ROOT / ".build"
BUNDLE = "https://relay.fullyjustified.net/default_bundle_v33.tar"
DATABASE = SOURCE / "experience.json"
PAGES = {}  # page count of each built CV, for the website's download list
TEX_ESCAPES = str.maketrans({
    "\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "#": r"\#",
    "$": r"\$", "%": r"\%", "&": r"\&", "_": r"\_",
    "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
})


# ---------------------------------------------------------------- content


def entry(db, entry_id):
    try:
        return db["entries"][entry_id]
    except KeyError:
        raise SystemExit(f"Unknown entry id in experience.json: {entry_id!r}") from None


def bullets(item, audience):
    """The entry's wording for one audience. Education entries may have none."""
    found = item["bullets"].get(audience, item["bullets"].get("default"))
    if found is None:
        if item["kind"] == "education":
            return []
        raise SystemExit(f"{item['name']} has no {audience!r} wording in experience.json.")
    return found


def role(item, audience):
    return item.get("roles", {}).get(audience, item.get("role", ""))


def plain_markers(db, name):
    """Text that must appear, in order, in the extracted PDF text."""
    person = db["person"]
    markers = [person["name"], person["location"]]
    for section in db["cvs"][name]["sections"]:
        markers.append(section["heading"])
        markers.extend(entry(db, entry_id)["name"] for entry_id in section.get("entries", []))
    return markers


def expected_urls(db, name):
    urls = {link["url"] for link in db["person"]["links"]} | {db["person"]["portfolio"]}
    for section in db["cvs"][name]["sections"]:
        for entry_id in section.get("entries", []):
            if entry(db, entry_id).get("url"):
                urls.add(entry(db, entry_id)["url"])
    return urls


# ---------------------------------------------------------------- LaTeX


def tex(text):
    return text.translate(TEX_ESCAPES)


def cmd(command, *args):
    return "\\" + command + "".join("{" + arg + "}" for arg in args)


def tex_link(label, url):
    return cmd("href", tex(url), tex(label))


def render_tex(db, name):
    person, cv = db["person"], db["cvs"][name]
    links = [tex_link(link["short"], link["url"]) for link in person["links"]]
    links.append(tex_link(person["portfolio"].removeprefix("https://").rstrip("/"), person["portfolio"]))
    lines = [
        cmd("CVSetup", tex(person["name"]), tex(cv["label"])),
        cmd("CVHeader", tex(person["name"]), tex(cv["headline"]), tex(person["location"]),
            r"\CVLinkSep{}".join(links), tex(cv["summary"])),
    ]
    for section in cv["sections"]:
        lines.append(cmd("CVSection", tex(section["heading"])))
        for entry_id in section.get("entries", []):
            item = entry(db, entry_id)
            title = tex_link(item["name"], item["url"]) if item.get("url") else tex(item["name"])
            lines.append(cmd("CVEntry", title, tex(role(item, name)), tex(item.get("date", "")), tex(item.get("place", ""))))
            text = bullets(item, name)
            if len(text) == 1:
                lines.append(cmd("CVText", tex(text[0])))
            elif text:
                lines.append(r"\begin{CVItems}")
                lines.extend(r"\item " + tex(bullet) for bullet in text)
                lines.append(r"\end{CVItems}")
            lines.append(r"\CVEntryEnd")
        if section.get("rows"):
            lines.append(r"\begin{CVRows}")
            lines.extend(cmd("CVRow", tex(row["label"]), tex(row["value"])) for row in db["skills"][section["rows"]])
            lines.append(r"\end{CVRows}")
        lines.append(r"\CVSectionEnd")
    return "\n".join(lines) + "\n"


def compile_pdf(db, variant, style_dir, work):
    shutil.copyfile(style_dir / "cv.sty", work / "cv.sty")
    (work / f"{variant}.tex").write_text(
        "\\documentclass[a4paper]{article}\n"
        "\\usepackage{cv}\n"
        "\\begin{document}\n"
        f"\\input{{{variant}-content.tex}}\n\\end{{document}}\n",
        encoding="utf-8",
    )
    (work / f"{variant}-content.tex").write_text(render_tex(db, variant), encoding="utf-8")
    environment = os.environ | {"SOURCE_DATE_EPOCH": "1767225600", "XDG_CACHE_HOME": str(BUILD / "cache")}
    compiler = BUILD / "toolchain" / "tectonic"
    if not compiler.is_file():
        raise SystemExit("Run tools/install-tectonic.sh first.")
    subprocess.run(
        [str(compiler), "--untrusted", "--bundle", BUNDLE, "--keep-logs", f"{variant}.tex"],
        cwd=work, env=environment, check=True, stdout=subprocess.DEVNULL,
    )
    log = (work / f"{variant}.log").read_text(encoding="utf-8", errors="replace")
    overflows = re.findall(r"Overfull \\[hv]box[^\n]*", log)
    if overflows:
        raise SystemExit(f"LaTeX layout overflow in the {variant} CV:\n" + "\n".join(overflows))
    return work / f"{variant}.pdf"


def validate_pdf(pdf, db, variant):
    reader = PdfReader(pdf)
    limit = db["cvs"][variant]["max_pages"]
    if len(reader.pages) > limit:
        raise SystemExit(f"The {variant} CV must fit {limit} A4 page(s). Found {len(reader.pages)}.")
    for page in reader.pages:
        if abs(float(page.mediabox.width) - 595.28) > 1 or abs(float(page.mediabox.height) - 841.89) > 1:
            raise SystemExit("Every CV page must be A4 portrait.")
    # Spaces are ignored: text extraction splits kerned pairs such as "Y outh".
    folded = "".join("".join(page.extract_text().split()) for page in reader.pages).casefold()
    cursor = 0
    for marker in plain_markers(db, variant):
        marker = "".join(marker.split())
        position = folded.find(marker.casefold(), cursor)
        if position < 0:
            raise SystemExit(f"{variant} CV text is missing or out of order at {marker!r}.")
        cursor = position + len(marker)
    actual = set()
    for page in reader.pages:
        for reference in page.get("/Annots", []) or []:
            action = reference.get_object().get("/A", {})
            if action.get("/URI"):
                actual.add(str(action["/URI"]))
    wanted = expected_urls(db, variant)
    if actual != wanted:
        raise SystemExit(f"{variant} CV links differ from the content: {sorted(actual ^ wanted)}")
    return len(reader.pages)


# ---------------------------------------------------------------- website


def esc(text):
    return html.escape(text, quote=True)


def web_link(label, url, cls=""):
    attr = f' class="{cls}"' if cls else ""
    external = "" if url.startswith(("#", "Seth-Chan")) else ' rel="noopener"'
    return f'<a{attr} href="{esc(url)}"{external}>{esc(label)}</a>'


def picture(image, sizes, cls="", loading="eager", position=None):
    style = f' style="object-position:{esc(position)}"' if position else ""
    srcset = f' srcset="{esc(image["srcset"])}" sizes="{esc(sizes)}"' if image.get("srcset") else ""
    return (
        f'<img class="{cls}" src="{esc(image["src"])}"{srcset} alt="{esc(image["alt"])}"'
        f' loading="{loading}" decoding="async"{style}>'
    )


def web_featured(item):
    index = esc(item["index"])
    parts = [
        f'<article class="feature feature--{esc(item["id"])}" id="{esc(item["id"])}" aria-labelledby="{esc(item["id"])}-title">',
        '<header class="feature__head">',
        f'<p class="feature__index" aria-hidden="true">{index}</p>',
        f'<p class="kicker">{esc(item["kicker"])}</p>',
        f'<h3 class="feature__title" id="{esc(item["id"])}-title">{esc(item["title"])}</h3>',
        f'<p class="feature__lede">{esc(item["lede"])}</p>',
        "</header>",
    ]
    if item.get("facts"):
        facts = "".join(
            f'<div class="fact"><dt>{esc(fact["label"])}</dt><dd>{esc(fact["value"])}</dd></div>'
            for fact in item["facts"]
        )
        parts.append(f'<dl class="facts">{facts}</dl>')
        if item.get("facts_note"):
            parts.append(f'<p class="facts__note">{esc(item["facts_note"])}</p>')
    if item.get("images"):
        figures = "".join(
            f'<figure class="screen screen--{i}">'
            f'<img src="{esc(image["src"])}" alt="{esc(image["alt"])}" loading="eager" decoding="async" width="1800" height="1026">'
            f'<figcaption>{esc(image["caption"])}</figcaption></figure>'
            for i, image in enumerate(item["images"])
        )
        parts.append(f'<div class="screens">{figures}</div>')
    if item.get("areas"):
        areas = "".join(
            f'<li><h4>{esc(area["title"])}</h4><p>{esc(area["text"])}</p></li>' for area in item["areas"]
        )
        parts.append(f'<ul class="areas" aria-label="What I built">{areas}</ul>')
    if item.get("image") or item.get("body"):
        body = [f'<p>{esc(item["body"])}</p>'] if item.get("body") else []
        if item.get("timeline"):
            steps = "".join(
                f'<li><span class="when">{esc(step["when"])}</span><span>{esc(step["what"])}</span></li>'
                for step in item["timeline"]
            )
            body.append(f'<ol class="timeline">{steps}</ol>')
        if item.get("stack"):
            body.append(f'<p class="stack">{esc(item["stack"])}</p>')
        if item.get("credit"):
            body.append(f'<p class="credit">{esc(item["credit"])}</p>')
        media = ""
        if item.get("image"):
            image = item["image"]
            media = (
                f'<figure class="feature__media">{picture(image, "(min-width: 900px) 45vw, 100vw", position=image.get("position"))}</figure>'
            )
        parts.append(f'<div class="feature__body">{media}<div class="feature__text">{"".join(body)}</div></div>')
    if item.get("links"):
        links = "".join(f"<li>{web_link(link['label'] + ' →', link['url'])}</li>" for link in item["links"])
        parts.append(f'<ul class="feature__links">{links}</ul>')
    parts.append("</article>")
    return "\n".join(parts)


def web_text(item):
    return item["bullets"].get("web") or item["bullets"].get("general") or bullets(item, "technical")


def web_entry(item):
    name = web_link(item["name"], item["url"]) if item.get("url") else esc(item["name"])
    meta = " · ".join(esc(part) for part in (item.get("role"), item.get("place")) if part)
    items = "".join(f"<li>{esc(bullet)}</li>" for bullet in web_text(item))
    return (
        '<li class="entry">'
        f'<p class="entry__date">{esc(item.get("date", ""))}</p>'
        f'<div class="entry__main"><h4>{name}</h4><p class="entry__meta">{meta}</p>'
        f'{"<ul>" + items + "</ul>" if items else ""}</div></li>'
    )


def card(meta, title, text):
    return f'<li class="card"><p class="card__meta">{esc(meta)}</p><h4>{esc(title)}</h4><p>{esc(text)}</p></li>'


def cv_files(db):
    return [cv["pdf"] for cv in db["cvs"].values()] + [a for cv in db["cvs"].values() for a in cv.get("aliases", [])]


def render_html(db):
    person, web = db["person"], db["web"]
    portraits = web["portraits"]
    nav = "".join(
        f'<li><a href="#{target}">{label}</a></li>'
        for target, label in (("work", "Work"), ("expertise", "Expertise"), ("leadership", "Leadership"),
                              ("experience", "Experience"), ("contact", "Contact"))
    )
    links = "".join(f"<li>{web_link(link['label'], link['url'])}</li>" for link in person["links"])
    now = "".join(
        f'<div><dt>{esc(item["label"])}</dt><dd>{esc(item["value"])}</dd></div>' for item in web["now"]
    )
    featured = "\n".join(web_featured(item) for item in web["featured"])
    more = "".join(
        card(web["more_meta"][entry_id], entry(db, entry_id)["name"], web_text(entry(db, entry_id))[0])
        for entry_id in web["more"]
    )
    skills = "".join(
        f'<div class="skill"><dt>{esc(row["label"])}</dt><dd>{esc(row["value"])}</dd></div>'
        for row in db["skills"]["technical"]
    )
    lead = web["leadership"]
    leadership_facts = "".join(
        f'<div class="fact"><dt>{esc(fact["label"])}</dt><dd>{esc(fact["value"])}</dd></div>' for fact in lead["facts"]
    )
    leadership_cards = "".join(
        card(c["meta"], c["title"], c["text"] if "text" in c else " ".join(web_text(entry(db, c["id"]))))
        for c in lead["cards"]
    )
    experience = "".join(
        f'<h3 class="list-title">{esc(group["title"])}</h3>'
        f'<ol class="entries">{"".join(web_entry(entry(db, entry_id)) for entry_id in group["entries"])}</ol>'
        for group in web["experience_lists"]
    )
    downloads = []
    for cv in db["cvs"].values():
        pages = PAGES.get(cv["pdf"], cv["max_pages"])
        downloads.append(
            f'<li><a class="download" href="{cv["pdf"]}" download><span class="download__label">{esc(cv["label"])}</span>'
            f'<span class="download__meta">PDF · {pages} page{"s" if pages > 1 else ""}</span></a></li>'
        )
    template = (SOURCE / "index.html").read_text(encoding="utf-8")
    values = {
        "name": esc(person["name"]),
        "headline": esc(web["headline"]),
        "location": esc(person["location"]),
        "description": esc(web["description"]),
        "portfolio": esc(person["portfolio"]),
        "nav": nav,
        "links": links,
        "intro": esc(web["intro"]),
        "intro_detail": esc(web["intro_detail"]),
        "now": now,
        "hero_image": picture(portraits["hero"], "(min-width: 900px) 42vw, 100vw", cls="hero__img", loading="eager"),
        "about_image": picture(portraits["about"], "(min-width: 900px) 34vw, 100vw", cls="about__img"),
        "experience_image": picture(portraits["experience"], "(min-width: 900px) 28vw, 100vw", cls="experience__img"),
        "how": esc(web["how"]),
        "featured": featured,
        "more": more,
        "skills": skills,
        "leadership_title": esc(lead["title"]),
        "leadership_facts": leadership_facts,
        "leadership_cards": leadership_cards,
        "experience_lists": experience,
        "languages": esc(person["languages"]),
        "downloads": "".join(downloads),
        "general_pdf": db["cvs"]["general"]["pdf"],
    }

    def substitute(match):
        key = match.group(1)
        if key not in values:
            raise SystemExit(f"index.html uses an unknown placeholder: {key}")
        return values[key]

    return re.sub(r"\{\{(\w+)\}\}", substitute, template)


def validate_html(page):
    for target in re.findall(r'href="#([^"]+)"', page):
        if f'id="{target}"' not in page:
            raise SystemExit(f"Website link to #{target} has no target.")
    for source in re.findall(r'(?:src|href)="((?:assets|fonts)/[^"]+|Seth-Chan[^"]+|styles\.css)"', page):
        if not (SITE / source).is_file():
            raise SystemExit(f"Website refers to a missing file: {source}")
    for source in re.findall(r'srcset="([^"]+)"', page):
        for candidate in source.split(","):
            path = candidate.strip().split(" ")[0]
            if not (SITE / path).is_file():
                raise SystemExit(f"Website srcset refers to a missing file: {path}")
    for match in re.findall(r"<img [^>]*>", page):
        if ' alt="' not in match:
            raise SystemExit(f"Image without alt text: {match[:80]}")


# ---------------------------------------------------------------- main


def build_pdfs(db, style_dir, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    BUILD.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="cv-", dir=BUILD) as directory:
        work = Path(directory)
        for variant, cv in db["cvs"].items():
            pdf = compile_pdf(db, variant, style_dir, work)
            shutil.copyfile(pdf, BUILD / f"last-{variant}.pdf")
            pages = validate_pdf(pdf, db, variant)
            PAGES[cv["pdf"]] = pages
            for name in [cv["pdf"], *cv.get("aliases", [])]:
                shutil.copyfile(pdf, out_dir / name)
            print(f"Built {out_dir.name}/{cv['pdf']} ({cv['label']}, {pages} A4 page{'s' if pages > 1 else ''}).")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--style", type=Path, help="directory holding an alternative cv.sty")
    parser.add_argument("--out", type=Path, help="output directory for --style builds")
    args = parser.parse_args()
    db = json.loads(DATABASE.read_text(encoding="utf-8"))
    if args.style:
        build_pdfs(db, args.style.resolve(), (args.out or args.style).resolve())
        return
    for stale in SITE.glob("Seth-Chan-CV*.pdf"):
        if stale.name not in cv_files(db):
            stale.unlink()
    build_pdfs(db, SOURCE, SITE)
    for folder in ("assets", "fonts"):
        target = SITE / folder
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(SOURCE / folder, target)
    shutil.copyfile(SOURCE / "site.css", SITE / "styles.css")
    page = render_html(db)
    (SITE / "index.html").write_text(page, encoding="utf-8")
    validate_html(page)
    print("Built docs/index.html, docs/styles.css, docs/assets/ and docs/fonts/.")


if __name__ == "__main__":
    main()
