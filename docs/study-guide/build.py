"""Builds the CQRS & Event-Driven study guide PDF.

    python3 docs/study-guide/build.py

Steps: Markdown chapters -> one HTML file -> Chromium PDF (pass 1) ->
read page of every heading -> fill TOC page numbers -> Chromium PDF (pass 2).
"""
import html
import pathlib
import re
import subprocess
import sys

import markdown
from pygments.formatters import HtmlFormatter
from pypdf import PdfReader

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path.insert(0, str(HERE))
from figures import render as render_fig  # noqa: E402

OUT_HTML = HERE / "build" / "guide.html"
OUT_PDF = REPO / "docs" / "CQRS-EventDriven-DotNet-Study-Guide.pdf"

LANG = {".cs": "csharp", ".json": "json", ".csproj": "xml", ".slnx": "xml", ".http": "http"}


def include_file(m):
    spec = m.group(1)
    path, _, rng = spec.partition("#")
    p = REPO / path
    text = p.read_text(encoding="utf-8-sig")
    lines = text.splitlines()
    if rng:
        a, b = rng.lstrip("L").split("-")
        lines = lines[int(a) - 1:int(b)]
    body = "\n".join(lines).rstrip()
    lang = LANG.get(p.suffix, "text")
    return f'<div class="src">File: {html.escape(path)}</div>\n\n```{lang}\n{body}\n```\n'


def fig_html(m):
    name, _, caption = m.group(1).partition("|")
    return (
        f'<figure class="fig">{render_fig(name)}'
        f'<figcaption>{html.escape(caption)}</figcaption></figure>'
    )


def convert(md_text):
    md_text = re.sub(r"\{\{file:([^}]+)\}\}", include_file, md_text)
    # Q&A shorthand:  ??? question \n answer... \n ???
    md_text = re.sub(
        r"^\?\?\? (.+?)\n(.*?)\n\?\?\?$",
        lambda m: f'<div class="qa" markdown="1">\n<div class="q">{html.escape(m.group(1))}</div>\n\n{m.group(2)}\n\n</div>',
        md_text, flags=re.M | re.S)
    md_text = re.sub(r"^\{\{fig:([^}]+)\}\}$", lambda m: f'<div class="figph">{m.group(1)}</div>', md_text, flags=re.M)
    out = markdown.markdown(
        md_text,
        extensions=["fenced_code", "tables", "codehilite", "attr_list", "md_in_html", "sane_lists"],
        extension_configs={"codehilite": {"guess_lang": False, "css_class": "hl"}},
    )
    out = re.sub(r'<div class="figph">([^<]+)</div>', lambda m: fig_html(m), out)
    return out


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def build_html(page_numbers=None):
    page_numbers = page_numbers or {}
    chapters = sorted((HERE / "chapters").glob("*.md"))
    body_parts, toc = [], []
    for ci, path in enumerate(chapters, 1):
        h = convert(path.read_text(encoding="utf-8"))
        sec = [0]

        def h1(m, ci=ci):
            title = re.sub("<.*?>", "", m.group(1))
            cid = f"ch{ci}"
            toc.append((1, cid, f"{ci}. {title}"))
            return (f'<h1 id="{cid}"><span class="chno">Chapter {ci}</span>{m.group(1)}</h1>')

        def h2(m, ci=ci):
            sec[0] += 1
            title = re.sub("<.*?>", "", m.group(1))
            sid = f"ch{ci}-{sec[0]}-{slug(title)[:40]}"
            toc.append((2, sid, f"{ci}.{sec[0]} {html.unescape(title)}"))
            return f'<h2 id="{sid}">{ci}.{sec[0]} {m.group(1)}</h2>'

        h = re.sub(r"<h1>(.*?)</h1>", h1, h, count=1)
        h = re.sub(r"<h2>(.*?)</h2>", h2, h)
        body_parts.append(f'<section class="chapter">{h}</section>')

    toc_html = ['<section class="toc"><h1 class="tochead">Table of Contents</h1><ul>']
    for lvl, tid, title in toc:
        pn = page_numbers.get(tid, "")
        toc_html.append(
            f'<li class="l{lvl}"><a href="#{tid}"><span class="t">{html.escape(title)}</span>'
            f'<span class="dots"></span><span class="pn">{pn}</span></a></li>'
        )
    toc_html.append("</ul></section>")

    css = (HERE / "style.css").read_text() + HtmlFormatter(style="friendly").get_style_defs(".hl")
    cover = (HERE / "cover.html").read_text()
    doc = (
        "<!DOCTYPE html><html><head><meta charset='utf-8'>"
        "<title>CQRS, MediatR, Redis &amp; RabbitMQ in .NET — Study Guide</title>"
        f"<style>{css}</style></head><body>{cover}{''.join(toc_html)}{''.join(body_parts)}</body></html>"
    )
    OUT_HTML.parent.mkdir(exist_ok=True)
    OUT_HTML.write_text(doc, encoding="utf-8")
    return [t[1] for t in toc]


def render_pdf():
    subprocess.run(["node", str(HERE / "render.mjs"), str(OUT_HTML), str(OUT_PDF)], check=True)


def heading_pages(ids):
    reader = PdfReader(str(OUT_PDF))
    page_index = {p.indirect_reference.idnum: i for i, p in enumerate(reader.pages)}
    found = {}
    for name, dest in reader.named_destinations.items():
        key = name.lstrip("/")
        try:
            found[key] = page_index[dest.page.idnum] + 1
        except Exception:
            pass
    missing = [i for i in ids if i not in found]
    if missing:
        print("WARNING: no destination for", missing[:10], file=sys.stderr)
    return found


if __name__ == "__main__":
    ids = build_html({})
    # placeholder numbers of the final width so the TOC does not reflow between passes
    build_html({i: "000" for i in ids})
    render_pdf()
    pages = heading_pages(ids)
    build_html(pages)
    render_pdf()
    print("pages:", len(PdfReader(str(OUT_PDF)).pages), "->", OUT_PDF)
