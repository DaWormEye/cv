#!/usr/bin/env python3
"""Build and validate both CV PDFs and the portfolio site from src/content.json.

Outputs (in docs/):
  Seth-Chan-CV.pdf             one A4 page, for applications and hackathons
  Seth-Chan-CV-Extended.pdf    two A4 pages, technical
  index.html + assets/         the portfolio website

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
VARIANTS = {
    "short": {"pdf": "Seth-Chan-CV.pdf", "pages": 1, "label": "One-page CV"},
    "long": {"pdf": "Seth-Chan-CV-Extended.pdf", "pages": 2, "label": "Extended technical CV"},
}
TEX_ESCAPES = str.maketrans({
    "\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "#": r"\#",
    "$": r"\$", "%": r"\%", "&": r"\&", "_": r"\_",
    "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
})


# ---------------------------------------------------------------- content


def included(item, variant):
    only = item.get("only")
    return only is None or only == variant


def entries_for(section, variant):
    result = []
    for entry in section.get("entries", []):
        if not included(entry, variant):
            continue
        if variant == "short" and "short" not in entry and "note" not in entry:
            continue
        result.append(entry)
    return result


def bullets_for(entry, variant):
    return entry.get(variant) or entry.get("long" if variant == "short" else "short") or []


def plain_markers(cv, variant):
    """Text that must appear, in order, in the extracted PDF text."""
    person = cv["person"]
    markers = [person["name"], person["location"]]
    for section in cv["sections"]:
        if not included(section, variant):
            continue
        markers.append(section["heading"])
        markers.extend(entry["name"] for entry in entries_for(section, variant))
    return markers


def expected_urls(cv, variant):
    urls = {link["url"] for link in cv["person"]["links"]}
    if variant == "long":
        urls.add(cv["person"]["portfolio"])
    for section in cv["sections"]:
        if included(section, variant):
            urls.update(entry["url"] for entry in entries_for(section, variant) if entry.get("url"))
    return urls


# ---------------------------------------------------------------- LaTeX


def tex(text):
    return text.translate(TEX_ESCAPES)


def cmd(command, *args):
    return "\\" + command + "".join("{" + arg + "}" for arg in args)


def tex_link(label, url):
    return cmd("href", tex(url), tex(label))


def render_tex(cv, variant):
    person = cv["person"]
    links = [tex_link(link["short"], link["url"]) for link in person["links"]]
    if variant == "long":
        links.append(tex_link(person["portfolio"].removeprefix("https://").rstrip("/"), person["portfolio"]))
    lines = [
        cmd("CVSetup", tex(person["name"]), tex(VARIANTS[variant]["label"])),
        cmd("CVHeader", tex(person["name"]), tex(person["headline"]), tex(person["location"]),
            r"\CVLinkSep{}".join(links), tex(cv["summary"][variant])),
    ]
    for section in cv["sections"]:
        if not included(section, variant):
            continue
        entries = entries_for(section, variant)
        rows = section.get("rows", [])
        if not entries and not rows:
            continue
        if variant == "long" and section.get("long_break"):
            lines.append(r"\CVPageBreak")
        lines.append(cmd("CVSection", tex(section["heading"])))
        compact = section["id"] in ("projects", "education")
        for entry in entries:
            name = tex_link(entry["name"], entry["url"]) if entry.get("url") else tex(entry["name"])
            role = tex(entry.get("role", ""))
            if entry.get("note"):
                role = role + (", " if role else "") + tex(entry["note"])
            lines.append(cmd("CVEntry", name, role, tex(entry.get("date", "")), tex(entry.get("place", ""))))
            bullets = bullets_for(entry, variant) if "note" not in entry else []
            if compact or len(bullets) == 1:
                lines.extend(cmd("CVText", tex(bullet)) for bullet in bullets)
            elif bullets:
                lines.append(r"\begin{CVItems}")
                lines.extend(r"\item " + tex(bullet) for bullet in bullets)
                lines.append(r"\end{CVItems}")
            lines.append(r"\CVEntryEnd")
        if rows:
            lines.append(r"\begin{CVRows}")
            lines.extend(cmd("CVRow", tex(row.get("label", "")), tex(row["value"])) for row in rows)
            lines.append(r"\end{CVRows}")
        lines.append(r"\CVSectionEnd")
    return "\n".join(lines) + "\n"


def compile_pdf(cv, variant, style_dir, work):
    shutil.copyfile(style_dir / "cv.sty", work / "cv.sty")
    (work / f"{variant}.tex").write_text(
        "\\documentclass[a4paper]{article}\n"
        f"\\newcommand\\CVVariant{{{variant}}}\n\\usepackage{{cv}}\n"
        "\\begin{document}\n"
        f"\\input{{{variant}-content.tex}}\n\\end{{document}}\n",
        encoding="utf-8",
    )
    (work / f"{variant}-content.tex").write_text(render_tex(cv, variant), encoding="utf-8")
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


def validate_pdf(pdf, cv, variant):
    reader = PdfReader(pdf)
    expected = VARIANTS[variant]["pages"]
    if len(reader.pages) != expected:
        raise SystemExit(f"The {variant} CV must be {expected} A4 page(s). Found {len(reader.pages)}.")
    for page in reader.pages:
        if abs(float(page.mediabox.width) - 595.28) > 1 or abs(float(page.mediabox.height) - 841.89) > 1:
            raise SystemExit("Every CV page must be A4 portrait.")
    text = " ".join(" ".join(page.extract_text().split()) for page in reader.pages)
    folded = text.casefold()
    cursor = 0
    for marker in plain_markers(cv, variant):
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
    wanted = expected_urls(cv, variant)
    if actual != wanted:
        raise SystemExit(f"{variant} CV links differ from the content: {sorted(actual ^ wanted)}")
    return text


# ---------------------------------------------------------------- website


def esc(text):
    return html.escape(text, quote=True)


def web_link(label, url, cls=""):
    attr = f' class="{cls}"' if cls else ""
    external = "" if url.startswith(("#", "Seth-Chan")) else ' rel="noopener"'
    return f'<a{attr} href="{esc(url)}"{external}>{esc(label)}</a>'


def picture(image, sizes, cls="", loading="lazy", position=None):
    style = f' style="object-position:{esc(position)}"' if position else ""
    srcset = f' srcset="{esc(image["srcset"])}" sizes="{esc(sizes)}"' if image.get("srcset") else ""
    return (
        f'<img class="{cls}" src="{esc(image["src"])}"{srcset} alt="{esc(image["alt"])}"'
        f' loading="{loading}" decoding="async"{style}>'
    )


def section_by_id(cv, section_id):
    return next(section for section in cv["sections"] if section["id"] == section_id)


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
            f'<img src="{esc(image["src"])}" alt="{esc(image["alt"])}" loading="lazy" decoding="async" width="1800" height="1026">'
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


def web_entry(entry):
    name = web_link(entry["name"], entry["url"]) if entry.get("url") else esc(entry["name"])
    meta = " · ".join(esc(part) for part in (entry.get("role"), entry.get("place")) if part)
    bullets = entry.get("long") or entry.get("short") or []
    items = "".join(f"<li>{esc(bullet)}</li>" for bullet in bullets)
    note = f'<p class="entry__note">{esc(entry["note"])}</p>' if entry.get("note") else ""
    return (
        '<li class="entry">'
        f'<p class="entry__date">{esc(entry.get("date", ""))}</p>'
        f'<div class="entry__main"><h4>{name}</h4><p class="entry__meta">{meta}</p>{note}'
        f'{"<ul>" + items + "</ul>" if items else ""}</div></li>'
    )


def render_html(cv):
    person, web = cv["person"], cv["web"]
    portraits = web["portraits"]
    nav = "".join(
        f'<li><a href="#{target}">{label}</a></li>'
        for target, label in (("work", "Work"), ("expertise", "Expertise"), ("experience", "Experience"), ("contact", "Contact"))
    )
    links = "".join(f"<li>{web_link(link['label'], link['url'])}</li>" for link in person["links"])
    now = "".join(
        f'<div><dt>{esc(item["label"])}</dt><dd>{esc(item["value"])}</dd></div>' for item in web["now"]
    )
    featured = "\n".join(web_featured(item) for item in web["featured"])
    more = "".join(
        f'<li class="card"><p class="card__meta">{esc(item["meta"])}</p><h4>{esc(item["title"])}</h4><p>{esc(item["text"])}</p></li>'
        for item in web["more"]
    )
    skills = "".join(
        f'<div class="skill"><dt>{esc(row["label"])}</dt><dd>{esc(row["value"])}</dd></div>'
        for row in section_by_id(cv, "skills")["rows"]
    )
    experience = "".join(web_entry(entry) for entry in section_by_id(cv, "experience")["entries"])
    ventures = "".join(web_entry(entry) for entry in section_by_id(cv, "ventures")["entries"])
    hackathons = "".join(web_entry(entry) for entry in section_by_id(cv, "hackathons")["entries"])
    education = "".join(web_entry(entry) for entry in section_by_id(cv, "education")["entries"])
    languages = esc(section_by_id(cv, "education")["rows"][0]["value"])
    downloads = "".join(
        f'<li><a class="download" href="{info["pdf"]}" download><span class="download__label">{esc(info["label"])}</span>'
        f'<span class="download__meta">PDF · {info["pages"]} page{"s" if info["pages"] > 1 else ""}</span></a></li>'
        for info in VARIANTS.values()
    )
    template = (SOURCE / "index.html").read_text(encoding="utf-8")
    values = {
        "name": esc(person["name"]),
        "headline": esc(person["headline"]),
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
        "experience": experience,
        "ventures": ventures,
        "hackathons": hackathons,
        "education": education,
        "languages": languages,
        "downloads": downloads,
        "short_pdf": VARIANTS["short"]["pdf"],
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


def build_pdfs(cv, style_dir, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    BUILD.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="cv-", dir=BUILD) as directory:
        work = Path(directory)
        for variant, info in VARIANTS.items():
            pdf = compile_pdf(cv, variant, style_dir, work)
            shutil.copyfile(pdf, BUILD / f"last-{variant}.pdf")
            validate_pdf(pdf, cv, variant)
            shutil.copyfile(pdf, out_dir / info["pdf"])
            pages = info["pages"]
            print(f"Built {out_dir.name}/{info['pdf']} ({pages} A4 page{'s' if pages > 1 else ''}).")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--style", type=Path, help="directory holding an alternative cv.sty")
    parser.add_argument("--out", type=Path, help="output directory for --style builds")
    args = parser.parse_args()
    cv = json.loads((SOURCE / "content.json").read_text(encoding="utf-8"))
    if args.style:
        build_pdfs(cv, args.style.resolve(), (args.out or args.style).resolve())
        return
    build_pdfs(cv, SOURCE, SITE)
    for folder in ("assets", "fonts"):
        target = SITE / folder
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(SOURCE / folder, target)
    shutil.copyfile(SOURCE / "site.css", SITE / "styles.css")
    page = render_html(cv)
    (SITE / "index.html").write_text(page, encoding="utf-8")
    validate_html(page)
    print("Built docs/index.html, docs/styles.css, docs/assets/ and docs/fonts/.")


if __name__ == "__main__":
    main()
