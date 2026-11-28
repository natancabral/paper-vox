"""Tables for the reflowable outputs (Markdown, EPUB, study edition): found with PyMuPDF, kept in the original language."""
from __future__ import annotations

import re
from dataclasses import dataclass

from .extract import fitz


@dataclass
class PageTable:
    rect: "fitz.Rect"
    rows: list[list[str]]


MIN_DRAWINGS = 2      # a table is found by its drawn rules or shaded rows: at least two of them
MIN_SHORT_LINES = 8   # ...and by its cells: many short lines of text
SHORT_LINE = 40       # characters


def _maybe_table(page) -> bool:
    """Cheap test (~1 ms) run before find_tables (~0.2 s per page): pages of running text are skipped."""
    if len(page.get_cdrawings()) < MIN_DRAWINGS:
        return False
    short = 0
    for b in page.get_text("blocks"):
        if b[6] == 0:  # text block
            short += sum(1 for ln in b[4].splitlines() if 0 < len(ln.strip()) <= SHORT_LINE)
            if short >= MIN_SHORT_LINES:
                return True
    return False


def _clean(cell) -> str:
    return re.sub(r"\s+", " ", cell or "").strip()


def _valid(rows: list[list[str]]) -> list[list[str]] | None:
    """The cleaned rows when they look like a real table, else None."""
    rows = [r for r in rows if any(r)]  # drop rows without any text
    if len(rows) < 2 or max((len(r) for r in rows), default=0) < 2:
        return None
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    keep = [k for k in range(width) if any(r[k] for r in rows)]  # drop columns without any text
    rows = [[r[k] for k in keep] for r in rows]
    if len(keep) < 2:
        return None
    cells = [c for r in rows for c in r]
    filled = [c for c in cells if c]
    if len(filled) < 0.4 * len(cells) or sum(map(len, filled)) / len(filled) > 150:
        return None  # mostly empty, or cells hold whole paragraphs: a layout box, not a table
    return rows


def find_page_tables(page) -> list[PageTable]:
    """Real tables of the page (ruled or shaded rows). Boxes of running text that merely look like a table are skipped.
    'lines_strict' is tried first: on shaded tables the plain 'lines' strategy often merges the page margins into the table."""
    try:
        if not _maybe_table(page):
            return []
    except Exception:
        return []
    page_area = page.rect.width * page.rect.height
    for strategy in ("lines_strict", "lines"):
        out = []
        try:
            found = page.find_tables(strategy=strategy).tables
        except Exception:  # old PyMuPDF without find_tables, or a page it cannot parse: no tables, never an error
            return []
        for t in found:
            try:
                rows = _valid([[_clean(c) for c in row] for row in t.extract()])
            except Exception:
                continue
            rect = fitz.Rect(t.bbox)
            if rows and rect.width * rect.height <= 0.85 * page_area:
                out.append(PageTable(rect, rows))
        if out:
            return out
    return []


def inside(block_rect, table_rect) -> bool:
    """True when most of the text block lies within the table."""
    r = fitz.Rect(block_rect)
    area = r.width * r.height
    if area <= 0:
        return table_rect.contains(r.tl)
    common = r & (table_rect + (-2, -2, 2, 2))
    return not common.is_empty and common.width * common.height >= 0.5 * area


def md_table(rows: list[list[str]]) -> str:
    """GitHub-style Markdown table; the first row is the header."""
    width = max(len(r) for r in rows)
    cell = lambda c: re.sub(r"\s+", " ", c or "").strip().replace("|", "\\|")
    lines = ["| " + " | ".join(cell(c) for c in r + [""] * (width - len(r))) + " |" for r in rows]
    lines.insert(1, "| " + " | ".join(["---"] * width) + " |")
    return "\n".join(lines)
