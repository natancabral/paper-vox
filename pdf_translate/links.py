"""Hyperlinks: the PDF keeps a clickable area (and often a drawn underline) at the ORIGINAL position of the link text.
After translation the words move, so we find the translated anchor text and recreate the link there."""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass

from .backends import split_sentences
from .extract import Block, fitz

SUPPORTED = {fitz.LINK_URI, fitz.LINK_GOTO, fitz.LINK_GOTOR, fitz.LINK_NAMED, fitz.LINK_LAUNCH}


@dataclass
class Link:
    info: dict  # as returned by page.get_links()
    rect: "fitz.Rect"
    anchor: str  # text under the link in the original
    owner: Block | None = None  # translated block that contains it


def collect_links(page) -> list[Link]:
    out = []
    for l in page.get_links():
        if l.get("kind") not in SUPPORTED:
            continue
        r = fitz.Rect(l["from"])
        if r.is_empty or r.width < 1:
            continue
        out.append(Link(l, r, " ".join(page.get_textbox(r).split())))
    return out


def underline_rects(page, link_rects: list) -> list:
    """Thin drawn lines right under link text (the usual link underline)."""
    found = []
    if not link_rects:
        return found
    try:
        drawings = page.get_drawings()
    except Exception:
        return found
    for d in drawings:
        r = fitz.Rect(d["rect"])
        if r.height > 2.5 or r.width < 3:
            continue
        for lr in link_rects:
            if r.x0 >= lr.x0 - 3 and r.x1 <= lr.x1 + 3 and lr.y0 + 0.4 * lr.height <= r.y0 <= lr.y1 + 4:
                found.append(r)
                break
    return found


def assign_owners(links: list[Link], blocks: list[Block]) -> None:
    for lk in links:
        c = fitz.Point((lk.rect.x0 + lk.rect.x1) / 2, (lk.rect.y0 + lk.rect.y1) / 2)
        if any(not b.translate and (b.bbox + (-2, -2, 2, 2)).contains(c) for b in blocks):
            lk.owner = None  # e.g. a footnote number in its own block: it stays (with its link) where it is
            continue
        lk.owner = next((b for b in blocks if b.translate and (b.bbox + (-2, -2, 2, 2)).contains(c)), None)


def _norm(s: str) -> str:
    return re.sub(r"\W", "", s.lower())


def _find(words: list, cands: list[str], used: set) -> list:
    """Rectangles (one per text line) of the words that best match one of the candidate anchor texts."""
    ws = [(i, _norm(w[4])) for i, w in enumerate(words)]
    ws = [(i, n) for i, n in ws if n]
    for cand in cands:
        toks = [_norm(t) for t in cand.split() if _norm(t)]
        if not toks:
            continue
        n = len(toks)
        pick = None
        for s in range(len(ws) - n + 1):  # exact run of words
            if [x[1] for x in ws[s:s + n]] == toks and not any(x[0] in used for x in ws[s:s + n]):
                pick = ws[s:s + n]
                break
        if pick is None:  # fuzzy: translation of the anchor alone can differ from its translation in context
            best, target = 0.0, " ".join(toks)
            for size in {max(1, n - 1), n, n + 1}:
                for s in range(len(ws) - size + 1):
                    win = ws[s:s + size]
                    if any(x[0] in used for x in win):
                        continue
                    score = difflib.SequenceMatcher(None, target, " ".join(x[1] for x in win)).ratio()
                    if score > best:
                        best, pick = score, win
            if best < (0.75 if n == 1 else 0.6):
                pick = None
        if pick:
            idx = [x[0] for x in pick]
            used.update(idx)
            lines: dict = {}
            for i in idx:
                w = words[i]
                key = (w[5], w[6])
                r = fitz.Rect(w[:4])
                lines[key] = lines[key] | r if key in lines else r
            return list(lines.values())
    return []


def relocate(page, links: list[Link], rects: dict, anchors_tr: dict, texts: dict | None = None) -> int:
    """Deletes the stale links and recreates them over the translated anchor. Returns how many were not found."""
    mine = [(i, lk) for i, lk in enumerate(links) if lk.owner is not None]
    for _, lk in mine:
        try:
            page.delete_link(lk.info)
        except Exception:
            pass
    missing, used = 0, set()
    for i, lk in mine:
        rect = rects.get(id(lk.owner))
        if rect is None:
            missing += 1
            continue
        words = page.get_text("words", clip=fitz.Rect(rect) + (-2, -2, 2, 2))
        found = _find(words, [anchors_tr.get(i, ""), lk.anchor], used)
        if not found and texts and id(lk.owner) in texts:  # sentence / position based, then map text words -> page words
            source, translated = texts[id(lk.owner)]
            span = locate_span(translated, anchors_tr.get(i, ""), lk.anchor, source, [])
            if span:
                first = len(translated[:span[0]].split())
                count = max(1, len(translated[span[0]:span[1]].split()))
                if abs(len(words) - len(translated.split())) <= 3 and first + count <= len(words):
                    idx = list(range(first, first + count))
                    lines: dict = {}
                    for w in (words[x] for x in idx):
                        r = fitz.Rect(w[:4])
                        lines[(w[5], w[6])] = lines[(w[5], w[6])] | r if (w[5], w[6]) in lines else r
                    found = list(lines.values())
        if not found:
            missing += 1
            continue
        for r in found:
            d = {k: v for k, v in lk.info.items() if k not in ("xref", "id", "from")}
            d["from"] = r
            page.insert_link(d)
    return missing


def locate_span(text: str, anchor_tr: str, anchor: str, source: str, done: list) -> tuple[int, int] | None:
    """Character span of the link text inside the TRANSLATED paragraph.
    1) exact whole-word match of the translated anchor (or the original, for names/URLs);
    2) fuzzy match over runs of words;
    3) same sentence + same relative position + similar text (the translator works sentence by sentence)."""

    def free(a: int, b: int) -> bool:
        return not any(x < b and a < y for x, y in done)

    low = text.lower()
    for cand in (anchor_tr, anchor):
        c = cand.strip().lower()
        if len(c) < 2:
            continue
        start = 0
        while True:
            i = low.find(c, start)
            if i < 0:
                break
            j = i + len(c)
            if (i == 0 or not text[i - 1].isalnum()) and (j >= len(text) or not text[j].isalnum()) and free(i, j):
                return i, j
            start = i + 1

    words = [(m.start(), m.end(), m.group()) for m in re.finditer(r"\S+", text)]
    if anchor_tr.strip():
        toks = [(a, b, _norm(w)) for a, b, w in words if _norm(w)]
        n, target, best, span = len(anchor_tr.split()), _norm(anchor_tr), 0.0, None
        for size in {max(1, n - 1), n, n + 1}:
            for k in range(len(toks) - size + 1):
                win = toks[k:k + size]
                if not free(win[0][0], win[-1][1]):
                    continue
                sc = difflib.SequenceMatcher(None, target, "".join(w[2] for w in win)).ratio()
                if sc > best:
                    best, span = sc, (win[0][0], win[-1][1])
        if span and best >= (0.75 if n == 1 else 0.6):
            return span

    k = source.lower().find(anchor.lower()) if source else -1
    if k < 0:
        return None
    lo, hi, expected = 0, len(text), None
    src_s, tr_s = split_sentences(source), split_sentences(text)
    if len(src_s) == len(tr_s):  # sentence i <-> sentence i
        pos_s = pos_t = 0
        for ss, ts in zip(src_s, tr_s):
            a_, t_ = source.find(ss, pos_s), text.find(ts, pos_t)
            if a_ < 0 or t_ < 0:
                break
            if a_ <= k < a_ + len(ss):
                lo, hi = t_, t_ + len(ts)
                expected = lo + (k + len(anchor) / 2 - a_) / max(len(ss), 1) * len(ts)
                break
            pos_s, pos_t = a_ + len(ss), t_ + len(ts)
    if expected is None:
        expected = (k + len(anchor) / 2) / max(len(source), 1) * len(text)
    cand_words = [w for w in words if lo <= w[0] < hi]
    ref = (anchor_tr or anchor).lower()
    n = max(1, len(ref.split()))
    best, span = -1.0, None
    for size in {max(1, n - 1), n, n + 1}:
        for w in range(len(cand_words) - size + 1):
            win = cand_words[w:w + size]
            if any(re.search(r"[.:;!?”\"]$", x[2]) for x in win[:-1]):
                continue  # do not cross a sentence boundary
            a_, b_ = win[0][0], win[-1][1]
            if not free(a_, b_):
                continue
            dist = abs((a_ + b_) / 2 - expected) / max(hi - lo, 1)
            score = 0.5 * difflib.SequenceMatcher(None, ref, text[a_:b_].lower()).ratio() + 0.5 * max(0.0, 1 - dist * 6)
            if score > best:
                best, span = score, (a_, b_)
    return span


def linkify(text: str, items: list[tuple[str, str, str]], source: str = "") -> str:
    """Markdown links: items are (translated anchor, original anchor, uri)."""
    done: list[tuple[int, int]] = []
    for anchor_tr, anchor, uri in items:
        span = locate_span(text, anchor_tr, anchor, source, done)
        if span is None:
            continue
        i, j = span
        md = f"[{text[i:j]}]({uri.replace(')', '%29').replace(' ', '%20')})"
        shift = len(md) - (j - i)
        text = text[:i] + md + text[j:]
        done = [(x + shift, y + shift) if x > i else (x, y) for x, y in done] + [(i, i + len(md))]
    return text
