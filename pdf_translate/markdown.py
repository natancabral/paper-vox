"""Builds Markdown from the extracted blocks (headings by font size, lists, code, images) and renders Markdown to PDF."""
from __future__ import annotations

import html
import re
from collections import Counter

from .extract import LIST_RE, Block, fitz
from .tables import md_table

SENTENCE_END = re.compile(r"[.!?:;”\")\]]$")
BULLET_STRIP = re.compile(r"^([•▪●■◦*\-–—]|\(?[a-z][.)])\s+")
NUMBERED = re.compile(r"^\(?(\d+)[.)]\s+(.*)$", re.S)


def body_size(pages_blocks: list[list[Block]]) -> float:
    """Most common font size, weighted by amount of text: that is the body text."""
    c: Counter = Counter()
    for blocks in pages_blocks:
        for b in blocks:
            if len(b.text) > 20:
                c[round(b.size * 2) / 2] += len(b.text)
    return c.most_common(1)[0][0] if c else 11.0


def heading_levels(pages_blocks: list[list[Block]], body: float) -> dict:
    sizes = sorted({round(b.size * 2) / 2 for blocks in pages_blocks for b in blocks
                    if b.size >= body * 1.18 and len(b.text) < 160 and b.translate}, reverse=True)
    return {s: min(i + 1, 4) for i, s in enumerate(sizes)}


def image_elements(page, assets_dir, rel_dir: str, counter: list, compress: float | None = None) -> list[dict]:
    """Saves each picture of the page as PNG (or, with compress=ratio, a smaller JPEG) and returns elements positioned by y."""
    out = []
    for b in page.get_text("dict")["blocks"]:
        if b["type"] != 1:
            continue
        r = fitz.Rect(b["bbox"])
        if r.width < 40 or r.height < 40:
            continue
        assets_dir.mkdir(parents=True, exist_ok=True)
        counter[0] += 1
        if compress:
            from .compress import settings
            dpi, quality = settings(compress)
            name = f"img{counter[0]:04d}.jpg"
            (assets_dir / name).write_bytes(page.get_pixmap(clip=r, dpi=min(150, dpi), alpha=False).tobytes("jpeg", jpg_quality=quality))
        else:
            name = f"img{counter[0]:04d}.png"
            page.get_pixmap(clip=r, dpi=150).save(assets_dir / name)
        out.append({"kind": "img", "text": f"{rel_dir}/{name}", "y0": r.y0})
    return out


def page_elements(page, blocks: list[Block], final: dict, body: float, levels: dict, learn: bool = False,
                  originals: dict | None = None) -> list[dict]:
    """final: {id(block): text to emit}. Returns a list of elements in reading order.
    learn=True keeps the ORIGINAL text in each element and puts the translation in element['tr'] (bilingual study mode)."""
    H = page.rect.height
    out = []

    def add(el: dict) -> None:
        if tr and el["kind"] in ("h", "li", "p"):
            el["tr"] = tr
        out.append(el)

    for b in blocks:
        text = final.get(id(b), b.text).strip()
        tr = ""
        if learn and id(b) in final:
            text, tr = (originals or {}).get(id(b), b.text).strip(), text
        if not text:
            continue
        if (b.bbox.y1 < 0.07 * H or b.bbox.y0 > 0.93 * H) and len(text) < 80:
            continue  # running header / page number
        if not b.translate and not b.mono and b.size < body * 0.8:
            continue  # footnote numbers and the like
        if b.mono:
            add({"kind": "code", "text": text, "y0": b.bbox.y0})
        elif round(b.size * 2) / 2 in levels:
            add({"kind": "h", "level": levels[round(b.size * 2) / 2], "text": re.sub(r"\s+", " ", text), "y0": b.bbox.y0})
        elif b.bullet is not None or LIST_RE.match(b.text):
            m = NUMBERED.match(text)
            marker, rest = (f"{m.group(1)}. ", m.group(2)) if m else ("- ", BULLET_STRIP.sub("", text))
            add({"kind": "li", "marker": marker, "text": rest, "y0": b.bbox.y0})
        elif b.bold and b.n_lines == 1 and len(text) <= 70 and not text.endswith(".") and b.size >= body * 0.95:
            add({"kind": "h", "level": 4, "text": text, "y0": b.bbox.y0})
        else:
            add({"kind": "p", "text": text, "y0": b.bbox.y0})
    return out


def merge_images(elems: list[dict], images: list[dict]) -> list[dict]:
    for im in images:
        i = next((k for k, e in enumerate(elems) if e["y0"] > im["y0"]), len(elems))
        elems.insert(i, im)
    return elems


def assemble(pages: list[list[dict]], tag: str = "") -> str:
    """Joins pages into Markdown; a paragraph cut by a page break is stitched back together.
    Elements that carry a translation ('tr') are followed by a blockquote: > [tag] translation."""
    flat: list[dict] = []
    for elems in pages:
        for i, e in enumerate(elems):
            prev = flat[-1] if flat else None
            if (i == 0 and e["kind"] == "p" and prev and prev["kind"] == "p"
                    and not SENTENCE_END.search(prev["text"]) and e["text"][:1].islower()):
                prev["text"] += " " + e["text"]
                if prev.get("tr") or e.get("tr"):
                    prev["tr"] = (prev.get("tr", "") + " " + e.get("tr", "")).strip()
            else:
                flat.append(dict(e))
    lines: list[str] = []
    prev_kind = None
    for e in flat:
        k = e["kind"]
        if lines and not (k == "li" and prev_kind == "li"):
            lines.append("")
        if k == "h":
            lines.append("#" * e["level"] + " " + e["text"])
        elif k == "li":
            lines.append(e["marker"] + e["text"])
        elif k == "code":
            lines.append("```\n" + e["text"] + "\n```")
        elif k == "img":
            lines.append(f"![]({e['text']})")
        elif k == "table":
            lines.append(md_table(e["rows"]))  # tables keep their original text
        else:
            lines.append(e["text"])
        prev_kind = k
        if e.get("tr"):
            lines += ["", "> " + (f"[{tag}] " if tag else "") + e["tr"]]
            prev_kind = "tr"
    return "\n".join(lines).strip() + "\n"


# ---------------------------------------------------------------- Markdown -> PDF (for summaries)

def _inline(t: str) -> str:
    t = html.escape(t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)", r"<i>\1</i>", t)
    t = re.sub(r"`(.+?)`", r"<code>\1</code>", t)
    return re.sub(r"\[(.+?)\]\((.+?)\)", r'<a href="\2">\1</a>', t)


def md_to_html(md: str) -> str:
    out, para, ul, ol = [], [], False, False
    tbl: list[list[str]] = []  # rows of the Markdown table being read; None marks the |---| separator

    def flush_table():
        if not tbl:
            return
        rows = [r for r in tbl if r is not None]
        header = len(tbl) > 1 and tbl[1] is None
        cell = lambda c, tag: "<" + tag + ">" + _inline(c.replace("\\|", "|")) + "</" + tag + ">"
        out.append("<table>")
        for i, r in enumerate(rows):
            out.append("<tr>" + "".join(cell(c, "th" if header and i == 0 else "td") for c in r) + "</tr>")
        out.append("</table>")
        tbl.clear()

    def close():
        nonlocal ul, ol
        if para:
            out.append("<p>" + _inline(" ".join(para)) + "</p>")
            para.clear()
        if ul:
            out.append("</ul>"); ul = False
        if ol:
            out.append("</ol>"); ol = False

    for raw in md.splitlines():
        line = raw.rstrip()
        if re.match(r"^\s*\|.*\|\s*$", line):
            close()
            cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip()[1:-1])]
            tbl.append(None if all(re.fullmatch(r":?-{3,}:?", c) for c in cells) else cells)
            continue
        flush_table()
        q = re.match(r"^>\s?(.*)", line)
        im = re.match(r"^!\[[^\]]*\]\((.+?)\)\s*$", line.strip())
        m = re.match(r"^(#{1,6})\s+(.*)", line)
        b = re.match(r"^\s*[-*•]\s+(.*)", line)
        n = re.match(r"^\s*\d+[.)]\s+(.*)", line)
        if q:
            close(); out.append(f'<blockquote>{_inline(q.group(1))}</blockquote>')
        elif im:
            close(); out.append(f'<p><img src="{html.escape(im.group(1))}" style="width:60%"/></p>')
        elif m:
            close(); out.append(f"<h{len(m.group(1))}>{_inline(m.group(2))}</h{len(m.group(1))}>")
        elif b:
            if para: close()
            if ol: close()
            if not ul: out.append("<ul>"); ul = True
            out.append(f"<li>{_inline(b.group(1))}</li>")
        elif n:
            if para: close()
            if ul: close()
            if not ol:
                out.append(f'<ol start="{re.match(r"^\s*(\d+)", line).group(1)}">'); ol = True
            out.append(f"<li>{_inline(n.group(1))}</li>")
        elif not line.strip():
            close()
        else:
            if ul or ol: close()
            para.append(line.strip())
    close()
    flush_table()
    return "\n".join(out)


def md_to_pdf(md: str, path, base_dir=None) -> None:
    css = ("body{font-family:serif;font-size:11pt;line-height:1.35} h1{font-size:20pt} h2{font-size:15pt;margin-top:14pt}"
           " h3{font-size:12.5pt;margin-top:10pt} p{margin:4pt 0} li{margin:2pt 0} a{color:#1a4fa0}"
           " blockquote{color:#333333;margin:1pt 0 8pt 0;padding-left:8pt;border-left:2pt solid #b0b0b0}"
           " table{border-collapse:collapse;margin:6pt 0} th,td{border:0.5pt solid #999999;padding:2pt 4pt;font-size:9.5pt}"
           " th{background-color:#eef0f5}")
    archive = fitz.Archive(str(base_dir)) if base_dir else None
    story = fitz.Story(html=md_to_html(md), user_css=css, archive=archive)
    writer = fitz.DocumentWriter(str(path))
    mediabox = fitz.paper_rect("a4")
    where = mediabox + (50, 50, -50, -50)
    more = 1
    while more:
        dev = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(dev)
        writer.end_page()
    writer.close()


# ---------------------------------------------------------------- study edition: cover + banner

def is_cover(page) -> bool:
    """A cover is a page that is (almost) one picture, or has almost no text."""
    area = page.rect.width * page.rect.height
    pics = sum(fitz.Rect(b["bbox"]).get_area() for b in page.get_text("dict")["blocks"] if b["type"] == 1)
    return pics >= 0.6 * area or len(page.get_text().strip()) < 120


def banner_text(target: str) -> str:
    return f"LEARNING AND READING EDITION  -  original paragraph + [{target}] translation below it"


def add_banner(page, text: str, height: float = 24) -> None:
    """Black strip with white text over the top of an existing page (the page itself is not changed otherwise)."""
    r = fitz.Rect(0, 0, page.rect.width, height)
    page.draw_rect(r, color=None, fill=(0, 0, 0))
    page.insert_textbox(r + (6, 7, -6, 0), text, fontsize=9, fontname="helv", color=(1, 1, 1), align=1)
