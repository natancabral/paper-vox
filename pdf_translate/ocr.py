"""OCR for scanned pages (pages that are only a picture, with no text layer).

Engine: RapidOCR running PaddleOCR PP-OCR models through ONNX (pip only, no system program, same runtime as the voices):
  1. a detection model finds where each line of text is on the page image;
  2. a recognition model reads every line into text (plus a small classifier that straightens upside-down lines).
The recognised lines become the same Block objects the PDF text layer would give, so translation, Markdown, summary and audio
work unchanged. For the translated PDF the old pixels are erased (filled with the paper colour) before the translation is drawn.
"""
from __future__ import annotations

import logging
import re
import statistics

import numpy as np

from .extract import Block, fitz, is_translatable, merge_paragraphs

NO_TEXT = 25  # fewer characters than this = no text layer
BULLET_RE = re.compile(r"^[•·●▪◦■*]\s*")


def has_text_layer(page) -> bool:
    return len(page.get_text().strip()) >= NO_TEXT


def is_image_only(page) -> bool:
    """No text layer and a picture that covers a good part of the page (a blank page is not a scan)."""
    if has_text_layer(page):
        return False
    area = page.rect.width * page.rect.height
    covered = sum(fitz.Rect(i["bbox"]).get_area() for i in page.get_image_info())
    return covered >= 0.3 * area


def scanned_at_start(doc, pages: list[int], n: int = 3) -> list[int]:
    """The first n selected pages, when ALL of them are image-only; otherwise an empty list."""
    head = pages[:n]
    return head if head and all(is_image_only(doc[p]) for p in head) else []


def pages_to_ocr(doc, pages: list[int]) -> list[int]:
    """Image-only pages worth reading. In a book that has text almost everywhere, a lone full-page picture on
    page 1 is a cover, not a scan: it is left alone."""
    todo = [p for p in pages if is_image_only(doc[p])]
    if todo and todo[0] == 0 and len(todo) < 0.5 * len(pages):
        todo = todo[1:]
    return todo


class Ocr:
    def __init__(self):
        logging.getLogger("RapidOCR").setLevel(logging.ERROR)
        try:
            from rapidocr import RapidOCR
        except ImportError:
            raise SystemExit("OCR is not installed: pip install rapidocr")
        self.engine = RapidOCR()

    def read(self, page, dpi: int = 200):
        pix = page.get_pixmap(dpi=dpi, colorspace=fitz.csRGB, alpha=False)
        img = np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.w, 3)
        res = self.engine(img, use_det=True, use_cls=True, use_rec=True)  # explicit: a re-read call must not change the mode
        scale = dpi / 72
        lines = []
        if res is not None and res.boxes is not None and res.txts is not None:
            for box, txt, score in zip(res.boxes, res.txts, res.scores):
                xs, ys = [p[0] for p in box], [p[1] for p in box]
                r = fitz.Rect(min(xs) / scale, min(ys) / scale, max(xs) / scale, max(ys) / scale)
                txt = str(txt).strip()
                if score < 0.9 and r.width > 4:  # weak reading: try again on an enlarged crop, keep the better one
                    t2, s2 = _reread(self, img, r, scale)
                    if s2 > score:
                        txt, score = t2, s2
                if score >= 0.6 and txt:
                    lines.append((r, txt))
        return lines, img, scale


def _lum(a: np.ndarray) -> np.ndarray:
    return a[..., 0] * 0.299 + a[..., 1] * 0.587 + a[..., 2] * 0.114


def ink_color(img: np.ndarray, r, scale: float) -> tuple:
    """Colour of the text: mean of the darkest pixels inside the line."""
    reg = img[max(int(r.y0 * scale), 0):int(r.y1 * scale) + 1, max(int(r.x0 * scale), 0):int(r.x1 * scale) + 1]
    if reg.size == 0:
        return (0.0, 0.0, 0.0)
    lum = _lum(reg.astype(np.float32))
    dark = reg[lum <= np.percentile(lum, 12)]
    return tuple(float(v) / 255 for v in dark.reshape(-1, 3).mean(0))


def paper_color(img: np.ndarray, r, scale: float) -> tuple:
    """Colour of the paper behind the text: median of the brightest pixels around and inside the area."""
    pad = 3
    reg = img[max(int(r.y0 * scale) - pad, 0):int(r.y1 * scale) + pad, max(int(r.x0 * scale) - pad, 0):int(r.x1 * scale) + pad]
    if reg.size == 0:
        return (1.0, 1.0, 1.0)
    lum = _lum(reg.astype(np.float32))
    bright = reg[lum >= np.percentile(lum, 60)]
    return tuple(float(v) / 255 for v in np.median(bright.reshape(-1, 3), axis=0))


def _unify_sizes(sizes: list[float], lengths: list[int]) -> list[float]:
    """Body text is one size: the median over the long lines. Lines within 25% of it are body text; larger ones
    (headings) are grouped with their neighbours."""
    long_ = [sz for sz, n in zip(sizes, lengths) if n > 25] or sizes
    body = round(statistics.median(long_) * 2) / 2
    out = [body if 0.8 * body <= sz <= 1.25 * body else sz for sz in sizes]
    big = sorted({i for i, sz in enumerate(out) if sz != body}, key=lambda i: out[i])
    group: list[int] = []
    for i in big + [None]:
        if group and (i is None or out[i] > 1.12 * out[group[-1]]):
            med = round(statistics.median(out[j] for j in group) * 2) / 2
            for j in group:
                out[j] = med
            group = []
        if i is not None:
            group.append(i)
    return out


def _reread(ocr: "Ocr", img: np.ndarray, r, scale: float) -> tuple[str, float]:
    """A line read with low confidence is read again from a 2x enlarged crop of just that line."""
    import cv2

    y0, y1 = max(int(r.y0 * scale) - 6, 0), int(r.y1 * scale) + 6
    x0, x1 = max(int(r.x0 * scale) - 6, 0), int(r.x1 * scale) + 6
    crop = cv2.resize(img[y0:y1, x0:x1], None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    res = ocr.engine(crop, use_det=False, use_cls=False, use_rec=True)
    if res is not None and res.txts and res.scores:
        return str(res.txts[0]).strip(), float(res.scores[0])
    return "", 0.0


def ocr_blocks(page, ocr: Ocr) -> tuple[list[Block], dict]:
    """Blocks (paragraphs) read by OCR + what is needed to erase the old pixels."""
    lines, img, scale = ocr.read(page)
    W = page.rect.width
    if sum(1 for r, _ in lines if r.x1 < 0.56 * W) >= 8 and sum(1 for r, _ in lines if r.x0 > 0.44 * W) >= 8:
        lines.sort(key=lambda t: (0 if (t[0].x0 + t[0].x1) / 2 < W / 2 else 1, t[0].y0))  # two columns: left, then right
    else:
        lines.sort(key=lambda t: (round(t[0].y0 / 4), t[0].x0))
    bullets: dict[int, tuple] = {}
    for i, (r, t) in enumerate(lines):
        m = BULLET_RE.match(t)
        if m and len(t) > m.end() + 2:
            nxt = next((lines[j][0] for j in range(i + 1, min(i + 3, len(lines)))
                        if lines[j][0].x0 > r.x0 + 6 and abs(lines[j][0].y0 - r.y1) < r.height * 2.2), None)
            text_x0 = nxt.x0 if nxt else r.x0 + 1.4 * r.height
            h = r.height * 0.13  # the dot is about a quarter of the line height (radius ~ 13%)
            bullets[i] = (fitz.Rect(r.x0, (r.y0 + r.y1) / 2 - h, r.x0 + 2 * h, (r.y0 + r.y1) / 2 + h), text_x0, t[m.end():].strip())
    for i, (rect, x0, rest) in bullets.items():
        r = lines[i][0]
        lines[i] = (fitz.Rect(x0, r.y0, r.x1, r.y1), rest)
    sizes = _unify_sizes([max(r.height / 1.18, 4.0) for r, _ in lines], [len(t) for _, t in lines])
    blocks = [Block(bbox=r, text=t, size=sz, color=ink_color(img, r, scale), bold=False, italic=False, serif=True, mono=False,
                    align=0, line_ratio=1.2, translate=is_translatable(t), n_lines=1, x1s=[r.x1])
              for (r, t), sz in zip(lines, sizes)]
    # footnote marks / stray symbols sit between two lines of a paragraph and would cut it in two: keep them out of the flow
    for i, (rect, _, _) in bullets.items():  # remember where each bullet was, to erase it and redraw it beside its item
        blocks[i].bullet = (rect, blocks[i].color, 0.0)
    marks = [b for b in blocks if not b.translate and b.bbox.width < 0.1 * W and len(b.text) <= 6
             and not re.search(r"[^\W\d_]{2,}", b.text)]  # no real word: a footnote mark, not a tail like "do so."
    flow = [b for b in blocks if b not in marks]
    return merge_paragraphs(flow, W) + marks, {"img": img, "scale": scale}
