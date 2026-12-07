#!/usr/bin/env python3
"""Build and validate the PDF and HTML from the shared CV content."""

import html
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from string import Template

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src"
SITE = ROOT / "docs"
BUILD = ROOT / ".build"
PDF_NAME = "Seth-Chan-CV.pdf"
BUNDLE = "https://relay.fullyjustified.net/default_bundle_v33.tar"
TEX_ESCAPES = str.maketrans({
    "\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "#": r"\#",
    "$": r"\$", "%": r"\%", "&": r"\&", "_": r"\_",
    "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
})


def tex(text):
    return text.translate(TEX_ESCAPES)


def tex_command(command, *args):
    return "\\" + command + "".join("{" + arg + "}" for arg in args)


def tex_link(label, url):
    return tex_command("href", tex(url), tex(label))


def render_tex(cv):
    links = r"\CVLinkSep{}".join(tex_link(link["label"], link["url"]) for link in cv["links"])
    lines = [tex_command(
        "CVHeader", tex(cv["name"]), tex(cv["title"]), tex(cv["location"]),
        links, tex(cv["summary"]),
    )]
    for section in cv["sections"]:
        lines.append(tex_command("CVSection", tex(section["heading"])))
        for index, entry in enumerate(section.get("entries", [])):
            if index:
                lines.append(r"\CVEntrySpace")
            name = tex(entry["name"])
            if entry.get("url"):
                name = tex_link(entry["name"], entry["url"])
            lines.append(tex_command("CVEntry", name, tex(entry.get("role", "")), tex(entry.get("date", ""))))
            if entry.get("description"):
                lines.append(tex(entry["description"]) + r"\par")
            if entry.get("bullets"):
                lines.append(r"\begin{cvbullets}")
                lines.extend(r"\item " + tex(bullet) for bullet in entry["bullets"])
                lines.append(r"\end{cvbullets}")
        for row in section.get("rows", []):
            label = tex_command("textbf", tex(row["label"])) + r"\enspace " if row.get("label") else ""
            lines.append(label + tex(row["value"]) + r"\par")
    return "\n".join(lines) + "\n"


def web_link(label, url):
    return f'<a href="{html.escape(url)}">{html.escape(label)}</a>'


def web_entry(entry):
    name = web_link(entry["name"], entry["url"]) if entry.get("url") else html.escape(entry["name"])
    role = f' <span class="role">{html.escape(entry["role"])}</span>' if entry.get("role") else ""
    date = f'<p class="date">{html.escape(entry["date"])}</p>' if entry.get("date") else ""
    description = f'<p>{html.escape(entry["description"])}</p>' if entry.get("description") else ""
    bullets = ""
    if entry.get("bullets"):
        items = "".join(f"<li>{html.escape(bullet)}</li>" for bullet in entry["bullets"])
        bullets = f"<ul>{items}</ul>"
    return (
        '<div class="entry"><div class="entry-header">'
        f'<h3>{name}{role}</h3>{date}</div>{description}{bullets}</div>'
    )


def web_section(section):
    heading = html.escape(section["heading"])
    section_id = re.sub(r"[^a-z0-9]+", "-", section["heading"].lower()).strip("-")
    entries = [web_entry(entry) for entry in section.get("entries", [])]
    facts = []
    for row in section.get("rows", []):
        value = html.escape(row["value"])
        if row.get("label"):
            facts.append(f'<div class="fact"><dt>{html.escape(row["label"])}</dt><dd>{value}</dd></div>')
        else:
            entries.append(f"<p>{value}</p>")
    if facts:
        entries.append("<dl>" + "".join(facts) + "</dl>")
    body = "\n      ".join(entries)
    return (
        f'<section aria-labelledby="{section_id}">\n'
        f'      <h2 id="{section_id}">{heading}</h2>\n'
        f'      {body}\n    </section>'
    )


def render_html(cv):
    template = Template((SOURCE / "index.html").read_text(encoding="utf-8"))
    return template.substitute(
        name=html.escape(cv["name"]), title=html.escape(cv["title"]),
        location=html.escape(cv["location"]), summary=html.escape(cv["summary"]),
        description=html.escape(cv["summary"]), pdf=PDF_NAME,
        links="".join(f'<li>{web_link(link["label"], link["url"])}</li>' for link in cv["links"]),
        sections="\n    ".join(web_section(section) for section in cv["sections"]),
    )


def validate_pdf(pdf, cv):
    reader = PdfReader(pdf)
    if len(reader.pages) != 1:
        raise SystemExit(f"The CV must fit on one page. Found {len(reader.pages)} pages.")
    page = reader.pages[0]
    if abs(float(page.mediabox.width) - 595.28) > 1 or abs(float(page.mediabox.height) - 841.89) > 1:
        raise SystemExit("The CV page must be A4 in portrait orientation.")

    extracted = " ".join(page.extract_text().split())
    markers = [cv["name"], cv["title"], cv["location"]]
    expected_urls = {link["url"] for link in cv["links"]}
    for section in cv["sections"]:
        markers.append(section["heading"])
        for entry in section.get("entries", []):
            markers.append(entry["name"])
            if entry.get("url"):
                expected_urls.add(entry["url"])
    cursor = 0
    for marker in markers:
        position = extracted.find(marker, cursor)
        if position < 0:
            raise SystemExit(f"PDF text is missing or out of order at {marker!r}.")
        cursor = position + len(marker)

    actual_urls = set()
    for reference in page.get("/Annots", []):
        action = reference.get_object().get("/A", {})
        if action.get("/URI"):
            actual_urls.add(str(action["/URI"]))
    if actual_urls != expected_urls:
        raise SystemExit(f"PDF links differ from the content: {actual_urls ^ expected_urls}")


def main():
    cv = json.loads((SOURCE / "content.json").read_text(encoding="utf-8"))
    compiler = BUILD / "toolchain" / "tectonic"
    if not compiler.is_file():
        raise SystemExit("Run tools/install-tectonic.sh first.")
    environment = os.environ | {
        "SOURCE_DATE_EPOCH": "1767225600",
        "XDG_CACHE_HOME": str(BUILD / "cache"),
    }
    with tempfile.TemporaryDirectory(prefix="cv-", dir=BUILD) as directory:
        work = Path(directory)
        for name in ("cv.tex", "style.sty"):
            shutil.copyfile(SOURCE / name, work / name)
        (work / "content.tex").write_text(render_tex(cv), encoding="utf-8")
        subprocess.run(
            [str(compiler), "--untrusted", "--bundle", BUNDLE, "--keep-logs", "cv.tex"],
            cwd=work, env=environment, check=True,
        )
        log = (work / "cv.log").read_text(encoding="utf-8", errors="replace")
        overflows = re.findall(r"Overfull \\[hv]box[^\n]*", log)
        if overflows:
            raise SystemExit("LaTeX layout overflow:\n" + "\n".join(overflows))
        validate_pdf(work / "cv.pdf", cv)
        (work / "index.html").write_text(render_html(cv), encoding="utf-8")
        (work / "cv.pdf").replace(SITE / PDF_NAME)
        (work / "index.html").replace(SITE / "index.html")
    print(f"Built docs/index.html and docs/{PDF_NAME} (one A4 page).")


if __name__ == "__main__":
    main()
