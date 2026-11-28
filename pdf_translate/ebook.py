"""E-book output (EPUB): an open standard read by most e-readers and reading apps, written with the standard library only."""
from __future__ import annotations

import html
import mimetypes
import re
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from .markdown import md_to_html

CSS = """body{font-family:serif;line-height:1.4;margin:0 4%}
h1{font-size:1.6em;margin:1.2em 0 .6em;page-break-before:always}
h2{font-size:1.3em;margin:1em 0 .5em} h3{font-size:1.1em} h4{font-size:1em}
p{margin:.5em 0;text-align:justify} a{color:#1a4fa0}
blockquote{color:#333333;margin:.1em 0 .9em 0;padding-left:.7em;border-left:3px solid #b0b0b0}
img{max-width:100%;height:auto;display:block;margin:.8em auto}
table{border-collapse:collapse;width:100%;margin:.8em 0;font-size:.85em}
th,td{border:1px solid #999999;padding:.25em .4em;text-align:left;vertical-align:top;word-wrap:break-word}
th{background-color:#eef0f5}
"""

def _language(target: str) -> str:
    return {"pt-br": "pt-BR", "pt-pt": "pt-PT"}.get(target.lower(), target.split("-")[0].lower() or "en")


def _split_chapters(md: str, title: str) -> list[tuple[str, str]]:
    """[(chapter title, Markdown)]: split at '# ' headings, or at '## ' when there are fewer than two."""
    lines = md.splitlines()
    marker = "# " if sum(l.startswith("# ") for l in lines) >= 2 else "## "
    chapters: list[tuple[str, list[str]]] = [(title, [])]
    for line in lines:
        if line.startswith(marker):
            chapters.append((line.lstrip("#").strip() or title, [line]))
        else:
            chapters[-1][1].append(line)
    out = [(t, "\n".join(body)) for t, body in chapters if "".join(body).strip()]
    return out or [(title, md)]


def _xhtml(title: str, body: str, lang: str) -> str:
    return ('<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n'
            f'<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="{lang}" xml:lang="{lang}">\n'
            f'<head><meta charset="utf-8"/><title>{html.escape(title)}</title><link rel="stylesheet" href="style.css"/></head>\n'
            f"<body>\n{body}\n</body>\n</html>\n")


def write_epub(md: str, path: Path, title: str, target: str, assets_dir: Path | None = None) -> Path:
    """Writes `md` (the Markdown this project produces) as an EPUB 3 file with a table of contents.
    Pictures are read from `assets_dir`; when the text starts with a picture, it becomes the cover."""
    lang = _language(target)
    images = sorted(p for p in assets_dir.iterdir() if p.is_file()) if assets_dir and assets_dir.is_dir() else []
    image_name = {p.name: f"images/{p.name}" for p in images}
    used = set(re.findall(r"!\[[^\]]*\]\([^)]*?([^/)\\]+)\)", md))
    images = [p for p in images if p.name in used]

    def fix_src(m: re.Match) -> str:
        return f'src="{image_name.get(Path(m.group(1)).name, m.group(1))}"'

    chapters = _split_chapters(md, title)
    pages = [(f"chap{i:03d}.xhtml", t, re.sub(r'src="([^"]+)"', fix_src, md_to_html(body)))
             for i, (t, body) in enumerate(chapters, 1)]

    cover = None
    first = re.match(r"\s*!\[[^\]]*\]\([^)]*?([^/)\\]+)\)", md)
    if first and any(p.name == first.group(1) for p in images):
        cover = first.group(1)

    uid = f"urn:uuid:{uuid.uuid4()}"
    manifest = ['<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
                '<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>',
                '<item id="css" href="style.css" media-type="text/css"/>']
    manifest += [f'<item id="c{i}" href="{name}" media-type="application/xhtml+xml"/>' for i, (name, _, _) in enumerate(pages, 1)]
    for i, p in enumerate(images, 1):
        mt = mimetypes.guess_type(p.name)[0] or "image/png"
        prop = ' properties="cover-image"' if p.name == cover else ""
        manifest.append(f'<item id="img{i}" href="images/{p.name}" media-type="{mt}"{prop}/>')
    cover_meta = f'<meta name="cover" content="img{[p.name for p in images].index(cover) + 1}"/>' if cover else ""
    opf = ('<?xml version="1.0" encoding="utf-8"?>\n'
           '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid" xml:lang="' + lang + '">\n'
           '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">\n'
           f'<dc:identifier id="bookid">{uid}</dc:identifier>\n<dc:title>{html.escape(title)}</dc:title>\n'
           f'<dc:language>{lang}</dc:language>\n<dc:creator>PaperVox</dc:creator>\n'
           f'<meta property="dcterms:modified">{datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}</meta>\n{cover_meta}\n'
           "</metadata>\n<manifest>\n" + "\n".join(manifest) + "\n</manifest>\n<spine toc=\"ncx\">\n" +
           "\n".join(f'<itemref idref="c{i}"/>' for i in range(1, len(pages) + 1)) + "\n</spine>\n</package>\n")

    toc_items = "\n".join(f'<li><a href="{name}">{html.escape(t)}</a></li>' for name, t, _ in pages)
    nav = _xhtml(title, f'<nav epub:type="toc" id="toc"><h1>{html.escape(title)}</h1>\n<ol>\n{toc_items}\n</ol></nav>', lang)
    ncx = ('<?xml version="1.0" encoding="utf-8"?>\n<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">\n'
           f'<head><meta name="dtb:uid" content="{uid}"/></head>\n<docTitle><text>{html.escape(title)}</text></docTitle>\n<navMap>\n' +
           "\n".join(f'<navPoint id="n{i}" playOrder="{i}"><navLabel><text>{html.escape(t)}</text></navLabel><content src="{name}"/></navPoint>'
                     for i, (name, t, _) in enumerate(pages, 1)) + "\n</navMap>\n</ncx>\n")
    container = ('<?xml version="1.0"?>\n<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">\n'
                 '<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles>\n</container>\n')

    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip", compress_type=zipfile.ZIP_STORED)  # must be first, uncompressed
        z.writestr("META-INF/container.xml", container, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/content.opf", opf, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/nav.xhtml", nav, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/toc.ncx", ncx, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/style.css", CSS, compress_type=zipfile.ZIP_DEFLATED)
        for name, t, body in pages:
            z.writestr(f"OEBPS/{name}", _xhtml(t, body, lang), compress_type=zipfile.ZIP_DEFLATED)
        for p in images:
            z.write(p, f"OEBPS/images/{p.name}", compress_type=zipfile.ZIP_DEFLATED)
    return path


def write_ebook(md: str, out_base: Path, title: str, target: str, assets_dir: Path | None = None) -> Path:
    """Writes `md` as `<out_base>.epub` and returns the path."""
    return write_epub(md, out_base.parent / (out_base.name + ".epub"), title, target, assets_dir)
