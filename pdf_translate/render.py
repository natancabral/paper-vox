"""Erases the original text (keeping images/graphics) and writes the translation in the same place."""
from __future__ import annotations

import unicodedata
from pathlib import Path

from .extract import Block, fitz

BASE14 = {  # (serif, mono) -> [regular, bold, italic, bold-italic]
    (False, False): ["helv", "hebo", "heit", "hebi"],
    (True, False): ["tiro", "tibo", "tiit", "tibi"],
    (False, True): ["cour", "cobo", "coit", "cobi"],
    (True, True): ["cour", "cobo", "coit", "cobi"],
}
FALLBACK_FILES = {  # TTF fonts with broad Unicode coverage (Greek letters, symbols)
    (False, False): ["DejaVuSans", "LiberationSans"],
    (True, False): ["DejaVuSerif", "LiberationSerif"],
    (False, True): ["DejaVuSansMono", "LiberationMono"],
}
STYLE_SUFFIX = ["", "-Bold", "-Oblique", "-BoldOblique"]
SEARCH_DIRS = [
    Path(__file__).resolve().parent.parent / "fonts",
    Path("/usr/share/fonts"), Path("/usr/local/share/fonts"), Path.home() / ".fonts",
    Path.home() / ".local/share/fonts", Path("/Library/Fonts"), Path("/System/Library/Fonts"),
    Path("C:/Windows/Fonts"),
]
REPLACE = {"−": "-", "‑": "-", "\u00a0": " ", "\u2009": " ", "\u200b": "", "∼": "~", "’": "'", "‘": "'"}

_font_cache: dict = {}


def _find_ttf(family: str, style: int) -> str | None:
    key = (family, style)
    if key not in _font_cache:
        found = None
        names = {f"{family}{STYLE_SUFFIX[style]}.ttf".lower(), f"{family}{STYLE_SUFFIX[style].replace('Oblique', 'Italic')}.ttf".lower()}
        if style == 0:
            names.add(f"{family}-Regular.ttf".lower())
        for d in SEARCH_DIRS:
            if d.is_dir():
                for p in d.rglob("*.ttf"):
                    if p.name.lower() in names:
                        found = str(p)
                        break
            if found:
                break
        _font_cache[key] = found
    return _font_cache[key]


def _cp1252_ok(text: str) -> bool:
    try:
        text.encode("cp1252")
        return True
    except UnicodeEncodeError:
        return False


def _sanitize(text: str) -> str:
    """Replaces characters the base font lacks with the closest equivalent."""
    out = []
    for c in text:
        c = REPLACE.get(c, c)
        if _cp1252_ok(c):
            out.append(c)
        else:
            d = unicodedata.normalize("NFKD", c).encode("ascii", "ignore").decode()
            out.append(d or "?")
    return "".join(out)


PREFERRED = {  # Liberation fonts are metric-compatible with Times/Arial/Courier (same look as most papers)
    (False, False): "LiberationSans",
    (True, False): "LiberationSerif",
    (False, True): "LiberationMono",
    (True, True): "LiberationMono",
}


def _has_all_glyphs(path: str, text: str) -> bool:
    font = fitz.Font(fontfile=path)
    return all(c.isspace() or font.has_glyph(ord(c)) for c in text)


_fobj_cache: dict = {}


def _fobj(name: str, path: str | None = None):
    key = path or name
    if key not in _fobj_cache:
        _fobj_cache[key] = fitz.Font(fontfile=path) if path else fitz.Font(name)
    return _fobj_cache[key]


def pick_font(page, b: Block, text: str):
    """Returns (font name, text suitable for that font, fitz.Font used for measuring).

    Order: Liberation (same family as the original, when installed) -> base-14 (cp1252 text only)
    -> DejaVu/Liberation with wider Unicode coverage -> closest ASCII as a last resort.
    """
    style = (1 if b.bold else 0) + (2 if b.italic else 0)
    clean = text.translate({ord(k): v for k, v in REPLACE.items()})
    family = PREFERRED[(b.serif, b.mono)]
    path = _find_ttf(family, style) or _find_ttf(family, 0)
    if path and _has_all_glyphs(path, clean):
        name = f"{family}-{style}"
        page.insert_font(fontname=name, fontfile=path)
        return name, clean, _fobj(name, path)
    if _cp1252_ok(clean):
        base = BASE14[(b.serif, b.mono)][style]
        return base, clean, _fobj(base)
    key = (b.serif and not b.mono, b.mono)
    for fam in FALLBACK_FILES.get(key, FALLBACK_FILES[(False, False)]):
        path = _find_ttf(fam, style) or _find_ttf(fam, 0)
        if path and _has_all_glyphs(path, clean):
            name = f"{fam}-{style}"
            page.insert_font(fontname=name, fontfile=path)
            return name, clean, _fobj(name, path)
    base = BASE14[(b.serif, b.mono)][style]
    return base, _sanitize(clean), _fobj(base)


def _free_bottom(b: Block, others: list, page_rect) -> float:
    limit = page_rect.y1 - 18
    for r in others:
        if r.y0 >= b.bbox.y1 - 1 and r.x0 < b.bbox.x1 and r.x1 > b.bbox.x0:
            limit = min(limit, r.y0 - 1)
    return max(limit, b.bbox.y1)


def _free_right(b: Block, others: list, page_rect) -> float:
    """How far the block may grow to the right: up to the page margin or the next thing on the same lines."""
    limit = page_rect.x1 - 40
    band_bottom = b.bbox.y1 + b.size
    for r in others:
        vertical = r.y0 < band_bottom and r.y1 > b.bbox.y0
        if vertical and r.x0 >= b.bbox.x1 - 1:
            limit = min(limit, r.x0 - 2)
    return limit


def _try(page, rect, text, font, size, b: Block, line_ratio: float | None = None) -> bool:
    kw = dict(fontsize=size, fontname=font, color=b.color, align=b.align)
    try:
        rc = page.insert_textbox(rect, text, lineheight=line_ratio or b.line_ratio, **kw)
    except TypeError:
        rc = page.insert_textbox(rect, text, **kw)
    return rc >= 0


def place(page, b: Block, text: str, others: list):
    """--page-adapt mode: everything stays in place; the font shrinks (up to -50%) only as much as needed.
    Returns (font size used, overflowed, rect used)."""
    font, text, _ = pick_font(page, b, text)
    one_line = b.size * 1.25  # a single line needs at least this much height or textbox refuses it
    rect = fitz.Rect(b.bbox.x0, b.bbox.y0, b.bbox.x1 + 1, max(b.bbox.y1 + 0.5, b.bbox.y0 + one_line))
    ext = fitz.Rect(rect.x0, rect.y0, rect.x1, _free_bottom(b, others, page.rect))

    def sizes(lo: float):
        s = b.size
        while s >= b.size * lo:
            yield round(s, 2)
            s -= max(0.25, b.size * 0.02)

    for r, lo in ((rect, 0.9), (ext, 0.9), (ext, 0.5)):
        for s in sizes(lo):
            if _try(page, r, text, font, s, b):
                return s, False, r
    words = text.split()  # last resort: trim the end so nothing falls outside the box
    s = b.size * 0.5
    while words:
        words = words[: int(len(words) * 0.9)]
        if _try(page, ext, " ".join(words) + "…", font, s, b):
            return s, True, ext
    return 0.0, True, ext


def _count_lines(text: str, fobj, size: float, width: float) -> int:
    """Greedy word wrap, same idea as insert_textbox, used to know how tall the translation will be."""
    space = fobj.text_length(" ", fontsize=size)
    total = 0
    for para in text.split("\n"):
        n, cur = 1, 0.0
        for w in para.split():
            wl = fobj.text_length(w, fontsize=size)
            if cur == 0:
                cur = wl
            elif cur + space + wl <= width:
                cur += space + wl
            else:
                n, cur = n + 1, wl
            while cur > width:  # a word wider than the box is broken
                n, cur = n + 1, cur - width
        total += n
    return total


def _overlap_x(r, x0: float, x1: float) -> bool:
    return min(r.x1, x1) - max(r.x0, x0) > 0.3 * min(r.x1 - r.x0, x1 - x0)


def _plan(page, todo: list, fixed: list, g: float) -> tuple[list, int]:
    """Computes where every block goes. g < 1 tightens line spacing and paragraph gaps uniformly."""
    placed: list[tuple] = []  # (original bbox, x0, x1, new bottom)
    plans: list[tuple] = []
    page_limit = page.rect.y1 - 24
    bad = 0
    for b, t in todo:
        font, text, fobj = pick_font(page, b, t)
        x0, x1 = b.bbox.x0, b.bbox.x1 + 1
        if b.align == 0 and b.n_lines == 1:  # a lone line: widen instead of wrapping
            others = fixed + [o.bbox for o, _ in todo if o is not b]
            x1 = max(x1, _free_right(b, others, page.rect))
        lines = _count_lines(text, fobj, b.size, x1 - x0 - 1)
        ratio = min(b.line_ratio, max(1.25, b.line_ratio * g))
        height = lines * b.size * ratio

        top = b.bbox.y0
        above = [p for p in placed if _overlap_x(p[0], x0, x1) and p[0].y0 < b.bbox.y0 + 1]
        if above:
            ob, _, _, nb = max(above, key=lambda p: p[3])
            gap = max(0.25 * b.size, 0.5 * g * (b.bbox.y0 - ob.y1))  # paragraph gap is the first thing to give
            top = max(top, nb + gap)

        limit = page_limit
        for r in fixed:  # images / rules / untranslated blocks below this one are barriers
            if not _overlap_x(r, x0, x1):
                continue
            if r.y0 >= b.bbox.y1 - 2:
                limit = min(limit, r.y0 - 1)
            elif r.y0 <= b.bbox.y0 + 1 and r.y1 >= b.bbox.y1 - 1 and r.height > 10:  # inside a box: stay inside
                limit = min(limit, r.y1 - 2)
        if top + height > limit:
            bad += 1
        plans.append((b, text, font, x0, x1, top, height, ratio))
        placed.append((b.bbox, x0, x1, top + height))
    return plans, bad


def layout_fixed(page, todo: list, fixed: list) -> int:
    """Default mode: font size stays exactly as in the original, and so does the line spacing, as long as it fits.
    When a translation needs more lines than the original, the blocks below it in the same column are pushed
    down (paragraph gaps shrink first). If the page still runs out of room, line spacing and gaps are tightened
    by the same factor on the whole page, so it stays visually consistent.
    Returns (blocks that could not be placed without overlap, {id(block): final rect})."""
    todo = sorted(todo, key=lambda bt: (bt[0].bbox.y0, bt[0].bbox.x0))
    best = None
    for g in (1.0, 0.95, 0.9, 0.85, 0.8, 0.75, 0.7):
        plans, bad = _plan(page, todo, fixed, g)
        if best is None or bad < best[1]:
            best = (plans, bad)
        if bad == 0:
            break
    plans, bad = best
    rects: dict = {}
    for b, text, font, x0, x1, top, height, ratio in plans:
        rects[id(b)] = fitz.Rect(x0, top, x1, top + height + b.size)
        drawn = False
        for extra in (0.35, 1.35, 2.35):  # slack in case our wrap differs from PyMuPDF's by a line
            rect = fitz.Rect(x0, top, x1, top + height + b.size * extra)
            try:
                rc = page.insert_textbox(rect, text, fontsize=b.size, fontname=font, color=b.color,
                                         align=b.align, lineheight=ratio)
            except TypeError:
                rc = page.insert_textbox(rect, text, fontsize=b.size, fontname=font, color=b.color, align=b.align)
            if rc >= 0:
                drawn = True
                break
        if not drawn:
            bad += 1
    return bad, rects


def render_page(page, blocks: list[Block], translations: list[str], obstacles: list, adapt: bool = False,
                underlines: list | None = None, erase: dict | None = None) -> tuple[int, dict]:
    """Returns (how many blocks did not fit cleanly, {id(block): rect where it was written}).
    erase: for a scanned page (OCR), {"img", "scale"}: the old words are pixels, so they are painted over with the paper colour."""
    todo = [(b, t) for b, t in zip([b for b in blocks if b.translate], translations) if t.strip()]
    bullets = [b for b, _ in todo if b.bullet]
    removal = list(underlines or []) + [b.bullet[0] for b in bullets]
    if removal:  # link underlines and list bullets are drawings at the old position: remove them, redraw later
        for r in removal:
            page.add_redact_annot(r + (-0.5, -0.5, 0.5, 0.5), fill=False)
        try:
            page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE, graphics=fitz.PDF_REDACT_LINE_ART_REMOVE_IF_COVERED,
                                  text=getattr(fitz, "PDF_REDACT_TEXT_NONE", 1))
        except (TypeError, AttributeError):
            pass
    for b, _ in todo:
        if erase:
            from .ocr import paper_color

            r = fitz.Rect(b.bbox.x0 - 1.5, b.bbox.y0 - 1.5, b.bbox.x1 + 1.5, b.bbox.y1 + 1.5)
            page.add_redact_annot(r, fill=paper_color(erase["img"], b.bbox, erase["scale"]))
            if b.bullet:  # the old bullet is pixels too
                br = fitz.Rect(b.bullet[0]) + (-1.5, -1.5, 1.5, 1.5)
                page.add_redact_annot(br, fill=paper_color(erase["img"], br, erase["scale"]))
        else:
            r = fitz.Rect(b.bbox.x0 + 0.3, b.bbox.y0 + 0.3, b.bbox.x1 - 0.3, b.bbox.y1 - 0.3)
            page.add_redact_annot(r, fill=False)  # no fill: the original background stays
    kw = {"images": fitz.PDF_REDACT_IMAGE_PIXELS if erase else fitz.PDF_REDACT_IMAGE_NONE}
    if hasattr(fitz, "PDF_REDACT_LINE_ART_NONE"):
        kw["graphics"] = fitz.PDF_REDACT_LINE_ART_NONE
    try:
        page.apply_redactions(**kw)
    except TypeError:
        page.apply_redactions(images=kw["images"])
    fixed = [b.bbox for b in blocks if not b.translate] + list(obstacles)
    if not adapt:
        overflow, rects = layout_fixed(page, todo, fixed)
    else:
        overflow, rects = 0, {}
        for b, t in todo:
            _, bad, r = place(page, b, t, fixed + [x.bbox for x, _ in todo if x is not b])
            overflow += bad
            rects[id(b)] = r
    _draw_bullets(page, bullets, rects)
    return overflow, rects


def _draw_bullets(page, bullets: list, rects: dict) -> None:
    """Redraws each list bullet next to the FIRST line of its (moved) item, same shape size and colour."""
    for b in bullets:
        rect = rects.get(id(b))
        if rect is None:
            continue
        words = page.get_text("words", clip=fitz.Rect(rect) + (-1, -1, 1, 1))
        if not words:
            continue
        top = min(w[1] for w in words)
        line = [w for w in words if abs(w[1] - top) < 2]
        r, fill, dy = b.bullet
        cy = (min(w[1] for w in line) + max(w[3] for w in line)) / 2 + dy
        page.draw_circle(fitz.Point((r.x0 + r.x1) / 2, cy), (r.x1 - r.x0) / 2, color=None, fill=fill)
