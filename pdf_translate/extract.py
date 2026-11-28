"""Extracts text blocks from a page, together with their style information."""
from __future__ import annotations

import re
import statistics
from collections import Counter
from dataclasses import dataclass, field

try:
    import pymupdf as fitz
except ImportError:  # older versions
    import fitz

URL_RE = re.compile(r"(https?://|www\.|doi:|arxiv:)\S+|\S+@\S+\.\S+", re.I)
WORD_RE = re.compile(r"[^\W\d_]{3,}")


@dataclass
class Block:
    bbox: "fitz.Rect"
    text: str
    size: float
    color: tuple
    bold: bool
    italic: bool
    serif: bool
    mono: bool
    align: int  # 0 left, 1 center, 2 right, 3 justified
    line_ratio: float  # line spacing / font size
    translate: bool
    n_lines: int = 1
    x1s: list = field(default_factory=list)  # right edge of each source line
    merged: bool = False
    bullet: tuple | None = None  # (rect, fill colour, dy) of a drawn list bullet next to the first line


def is_translatable(text: str) -> bool:
    t = text.strip()
    letters = sum(c.isalpha() for c in t)
    compact = len(re.sub(r"\s", "", t))
    if letters < 3 or letters / max(compact, 1) < 0.5:
        return False
    if not WORD_RE.search(t):
        return False
    if URL_RE.fullmatch(t):
        return False
    return True


def _join_lines(lines: list[str]) -> str:
    out = ""
    for ln in lines:
        ln = ln.replace("\xad", "").strip()
        if not ln:
            continue
        if not out:
            out = ln
        elif out.endswith("-") and len(out) > 1 and out[-2].isalpha() and ln[0].islower():
            out = out[:-1] + ln  # remove end-of-line hyphenation
        else:
            out += " " + ln
    return out


def _spread(values: list[float]) -> float:
    return (max(values) - min(values)) if values else 0.0


def _align(lines: list[dict], bbox, page_width: float) -> int:
    n = len(lines)
    x0s = [l["bbox"][0] for l in lines]
    x1s = [l["bbox"][2] for l in lines]
    centers = [(a + b) / 2 for a, b in zip(x0s, x1s)]
    page_center = page_width / 2
    if n == 1:
        centered = abs(centers[0] - page_center) < 0.02 * page_width
        return 1 if centered and (bbox[2] - bbox[0]) < 0.8 * page_width else 0
    if _spread(centers) < 2 and _spread(x0s) > 2:
        return 1
    if _spread(x1s) < 2 and _spread(x0s) > 2:
        return 2
    body = x0s[1:] if n >= 3 else x0s  # the first line may be indented
    if _spread(body) < 2:
        if n >= 3:
            full = sum(1 for x in x1s[:-1] if x >= bbox[2] - 2)
            if full / (n - 1) >= 0.7:
                return 3
        return 0
    return 0


def split_columns(b: dict) -> list[dict]:
    """A table row comes out of PyMuPDF as ONE line with a wide gap between cells. Split such blocks into one
    block per column so cells are translated (and written) separately."""
    lines = [l for l in b["lines"] if any(s["text"].strip() for s in l["spans"])]
    cells: list[tuple[dict, list]] = []  # (line, [segments])
    split = False
    for l in lines:
        spans = [s for s in l["spans"] if s["text"].strip()]
        size = max(s["size"] for s in spans)
        segs: list[list] = []
        for s in spans:
            if segs and s["bbox"][0] - segs[-1][-1]["bbox"][2] > 1.2 * size:
                segs.append([s])
                split = True
            else:
                if not segs:
                    segs.append([])
                segs[-1].append(s)
        cells.append((l, segs))
    for i, (la, _) in enumerate(cells):  # two lines on the same row, side by side (table cells)
        for lb, _ in cells[i + 1:]:
            ya, yb = la["bbox"], lb["bbox"]
            overlap = min(ya[3], yb[3]) - max(ya[1], yb[1])
            if overlap > 0.6 * min(ya[3] - ya[1], yb[3] - yb[1]) and (yb[0] > ya[2] + 4 or ya[0] > yb[2] + 4):
                split = True
    if not split:
        return [b]
    columns: list[dict] = []  # each: {"x0":..., "lines": [...]}
    for l, segs in cells:
        for seg in segs:
            x0 = min(s["bbox"][0] for s in seg)
            size = max(s["size"] for s in seg)
            line = {
                "bbox": (x0, min(s["bbox"][1] for s in seg), max(s["bbox"][2] for s in seg), max(s["bbox"][3] for s in seg)),
                "spans": seg, "dir": l["dir"],
            }
            col = next((c for c in columns if abs(c["x0"] - x0) < 1.5 * size), None)
            if col is None:
                col = {"x0": x0, "lines": []}
                columns.append(col)
            col["lines"].append(line)
    out = []
    for c in columns:
        xs = [l["bbox"] for l in c["lines"]]
        out.append({"type": 0, "lines": c["lines"],
                    "bbox": (min(x[0] for x in xs), min(x[1] for x in xs), max(x[2] for x in xs), max(x[3] for x in xs))})
    return out


def extract_blocks(page, link_rects: list | None = None) -> tuple[list[Block], list]:
    """Returns (text blocks, rectangles of images/other blocks used for collision checks)."""
    d = page.get_text("dict")
    blocks: list[Block] = []
    obstacles: list = []
    try:
        drawings = page.get_drawings()
    except Exception:
        drawings = []
    bullets = []  # small filled shapes (list bullets are usually drawn, not typed)
    for dr in drawings:
        r = fitz.Rect(dr["rect"])
        if 2 <= r.width <= 8 and 2 <= r.height <= 8 and dr.get("fill") is not None:
            bullets.append((r, dr["fill"]))
    raw = []
    for b in d["blocks"]:
        raw.extend(split_columns(b) if b["type"] == 0 else [b])
    for b in raw:
        if b["type"] != 0:
            obstacles.append(fitz.Rect(b["bbox"]))
            continue
        lines = [l for l in b["lines"] if any(s["text"].strip() for s in l["spans"])]
        if not lines:
            continue
        bbox = fitz.Rect(b["bbox"])
        horizontal = all(abs(l["dir"][0] - 1) < 0.1 for l in lines)
        text = _join_lines(["".join(s["text"] for s in l["spans"]) for l in lines])

        counter: Counter = Counter()
        plain: Counter = Counter()  # spans that are not links: links are coloured/italic, the paragraph is not
        for l in lines:
            for s in l["spans"]:
                key = (round(s["size"], 1), s["font"], s["color"], s["flags"])
                n = len(s["text"].strip())
                counter[key] += n
                cx, cy = (s["bbox"][0] + s["bbox"][2]) / 2, (s["bbox"][1] + s["bbox"][3]) / 2
                if not any(lr.x0 <= cx <= lr.x1 and lr.y0 <= cy <= lr.y1 for lr in link_rects or []):
                    plain[key] += n
        (size, font, color, flags), _ = (plain or counter).most_common(1)[0]
        fname = font.lower()
        bold = bool(flags & 16) or "bold" in fname or "black" in fname
        italic = bool(flags & 2) or "italic" in fname or "oblique" in fname
        mono = bool(flags & 8) or any(k in fname for k in ("mono", "courier", "consol"))
        serif = bool(flags & 4) or any(
            k in fname for k in ("times", "serif", "roman", "minion", "garamond", "palatino", "cmr", "nimbusrom")
        )

        ratio = 1.2
        if len(lines) >= 2:
            ys = [l["spans"][0]["origin"][1] for l in lines]
            pitches = [b - a for a, b in zip(ys, ys[1:]) if b - a > 0.5]
            if pitches:
                ratio = min(max(statistics.median(pitches) / size, 1.0), 2.4)

        bullet = None
        l0 = lines[0]["bbox"]
        for r, fill in bullets:
            cy = (r.y0 + r.y1) / 2
            if r.x1 <= l0[0] + 1 and l0[0] - r.x1 < 30 and l0[1] - 2 <= cy <= l0[3] + 2:
                bullet = (r, fill, cy - (l0[1] + l0[3]) / 2)
                break
        blocks.append(
            Block(
                bbox=bbox,
                text=text,
                size=size,
                color=fitz.sRGB_to_pdf(color),
                bold=bold,
                italic=italic,
                serif=serif,
                mono=mono,
                align=_align(lines, b["bbox"], page.rect.width),
                line_ratio=ratio,
                translate=horizontal and is_translatable(text),
                n_lines=len(lines),
                x1s=[l["bbox"][2] for l in lines],
                bullet=bullet,
            )
        )
    try:  # rules and boxes: text pushed down must not cross them
        from .links import underline_rects

        page_area = page.rect.width * page.rect.height
        underlines = underline_rects(page, link_rects or [])
        for dr in drawings:
            r = fitz.Rect(dr["rect"])
            if any(abs(r.x0 - u.x0) < 0.5 and abs(r.y0 - u.y0) < 0.5 for u in underlines):
                continue  # a link underline, not a layout rule
            if r.width > 40 and (r.height <= 3 or r.height > 10) and r.width * r.height < 0.9 * page_area:
                obstacles.append(r)
    except Exception:
        pass
    return merge_paragraphs(_fix_single_line_align(blocks, page.rect.width), page.rect.width), obstacles


LIST_RE = re.compile(r"^([•▪●■◦*\-–—]|\(?\d+[.)]|\(?[a-z][.)])\s")


def _fix_single_line_align(blocks: list[Block], page_width: float) -> list[Block]:
    """A wide single line near the page center looks "centered" by geometry alone. If it starts at the
    page's usual left margin it is really left-aligned."""
    cand = [round(b.bbox.x0) for b in blocks if b.translate]
    if not cand:
        return blocks
    margin = Counter(cand).most_common(1)[0][0]
    for b in blocks:
        if b.n_lines == 1 and b.align == 1 and abs(b.bbox.x0 - margin) <= 0.02 * page_width:
            b.align = 0
    return blocks


def merge_paragraphs(blocks: list[Block], page_width: float) -> list[Block]:
    """Some PDFs (e.g. converted ebooks) store every line as its own block. Join consecutive lines
    into paragraphs so the translator sees whole sentences."""
    cand = [b for b in blocks if b.translate]
    if not cand:
        return blocks
    def right_edge(x0: float, size: float) -> float:
        """Right edge of the text column that starts near x0 (a table cell is much narrower than the page)."""
        return max((c.bbox.x1 for c in cand if abs(c.size - size) < 0.3 and abs(c.bbox.x0 - x0) <= 2 * size), default=0)

    diffs = [
        y - x for x, y in ((a.bbox.y0, b.bbox.y0) for a, b in zip(blocks, blocks[1:]) if a.translate and b.translate
                           and abs(a.size - b.size) < 0.3)
        if 0 < y - x < 2.5 * cand[0].size
    ]
    markers = [m.bbox for m in blocks if not m.translate and len(m.text.strip()) <= 3]  # bullets, numbers

    def starts_item(b: Block) -> bool:
        """True if a list marker sits just left of this line (the marker is its own block)."""
        return any(
            m.x1 <= b.bbox.x0 + 1 and b.bbox.x0 - m.x1 < 3 * b.size
            and m.y0 < b.bbox.y0 + 0.7 * b.size and m.y1 > b.bbox.y0 - 0.3 * b.size
            for m in markers
        )

    out: list[Block] = []
    last: Block | None = None  # last original block merged into out[-1]
    for b in blocks:
        cur = out[-1] if out else None
        ok = False
        # a short tail such as "do so." is not "translatable" alone, but it is when it continues a paragraph
        continues = b.translate or bool(cur is not None and cur.translate and re.search(r"[^\W\d_]{2,}", b.text))
        if cur is not None and last is not None and continues and cur.translate and abs(b.size - last.size) < 0.3:
            step = b.bbox.y0 - last.bbox.y0
            pitch = statistics.median(diffs) if diffs else step
            ok = (
                (b.bold, b.italic, b.serif, b.mono) == (last.bold, last.italic, last.serif, last.mono)
                and 0.5 * b.size < step <= 1.3 * pitch  # a real next line, same pitch: not a paragraph break
                and -3 * b.size <= b.bbox.x0 - cur.bbox.x0 <= 0.3 * b.size  # same column; next line not indented
                # the previous line is nearly full, or the next word would not have fitted on it (e.g. a long e-mail/URL)
                and (last.bbox.x1 + 0.5 * b.size * len(b.text.split()[0]) >= right_edge(cur.bbox.x0, b.size) - 0.02 * page_width
                     or last.bbox.x1 >= right_edge(cur.bbox.x0, b.size) - 0.18 * page_width)
                and not LIST_RE.match(b.text)
                and not starts_item(b)
                and b.bullet is None  # a drawn bullet marks the start of a list item
                # a question/colon at the end of a line followed by a capital is usually a new list item, not a wrapped line
                and not (re.search(r"[?!:]$", last.text.rstrip()) and b.text.lstrip()[:1].isupper())
            )
        if ok:
            cur.text = _join_lines([cur.text, b.text])
            cur.bbox = cur.bbox | b.bbox
            cur.n_lines += b.n_lines
            cur.x1s += b.x1s
            cur.merged = True
            cur.line_ratio = min(max(step / b.size, 1.0), 2.4)
        else:
            out.append(b)
        last = b
    if diffs:  # single lines have no pitch of their own: use the page's body-text pitch
        pitch = statistics.median(diffs)
        for b in out:
            if b.translate and b.n_lines == 1 and not b.merged and abs(b.size - cand[0].size) < 3:
                b.line_ratio = min(max(pitch / b.size, 1.0), 2.4)
    for b in out:
        if b.merged:  # justified only if the line ends really line up; ragged-right otherwise
            xs = b.x1s[:-1]
            b.align = 3 if len(xs) >= 2 and max(xs) - min(xs) < 3 else 0
    return out
