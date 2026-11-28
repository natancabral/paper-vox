"""Summaries by chapter (map-reduce): each chapter is summarised on its own, then an overview is written from them."""
from __future__ import annotations

import re

from tqdm import tqdm

from .backends import LANGS

CHUNK_CHARS = 9000  # keeps every request well inside a 16k-token context


def split_chapters(doc, pages: list[int], page_text: dict[int, str]) -> list[tuple[str, list[int]]]:
    """[(title, [page indexes])]. Uses the PDF bookmarks; falls back to chunks of ~10 pages."""
    toc = [(lvl, t, p - 1) for lvl, t, p in doc.get_toc(simple=True) if p - 1 in pages]
    for level in (1, 2, 3):  # first bookmark level that gives a sensible number of chapters
        marks = [(t, p) for lvl, t, p in toc if lvl == level]
        if len(marks) >= 3:
            break
    else:
        marks = []
    chapters: list[tuple[str, list[int]]] = []
    if marks:
        marks.sort(key=lambda m: m[1])
        if marks[0][1] > pages[0]:
            marks.insert(0, ("Front matter", pages[0]))
        for i, (title, start) in enumerate(marks):
            end = marks[i + 1][1] if i + 1 < len(marks) else pages[-1] + 1
            chapters.append((title, [p for p in pages if start <= p < end]))
    else:
        for i in range(0, len(pages), 10):
            grp = pages[i:i + 10]
            chapters.append((f"Pages {grp[0] + 1}-{grp[-1] + 1}", grp))
    return [(t, ps) for t, ps in chapters if sum(len(page_text.get(p, "")) for p in ps) > 400]


def chunk(text: str, limit: int = CHUNK_CHARS) -> list[str]:
    parts, cur = [], ""
    for para in re.split(r"\n{2,}", text):
        if cur and len(cur) + len(para) > limit:
            parts.append(cur)
            cur = ""
        while len(para) > limit:  # a single huge paragraph
            parts.append(para[:limit])
            para = para[limit:]
        cur += ("\n\n" if cur else "") + para
    if cur.strip():
        parts.append(cur)
    return parts


def summarize(backend, title: str, doc_chapters: list[tuple[str, str]], target: str) -> str:
    """doc_chapters: [(chapter title, chapter text in the source language)] -> Markdown summary in `target`."""
    lang = LANGS.get(target, target)
    system = (
        f"You are a careful academic assistant. You write summaries in {lang} for a student who studies from this text. "
        "Be faithful to the source: never invent facts, numbers or citations. Keep technical terms accurate "
        "(keep the English term in parentheses the first time when it helps). Use Markdown."
    )
    chapter_summaries: list[tuple[str, str]] = []
    for ctitle, text in tqdm(doc_chapters, desc="Summarising chapters", unit="chapter"):
        partials = []
        for part in chunk(text):
            partials.append(backend.complete(system, (
                f"Summarise this part of the chapter \"{ctitle}\" in {lang}. Capture the main ideas, definitions, methods, "
                "results and any numbers that matter. Use 5-10 concise bullet points.\n\n" + part)))
        body = partials[0] if len(partials) == 1 else backend.complete(system, (
            f"Below are partial summaries of the chapter \"{ctitle}\". Merge them into ONE coherent chapter summary in {lang}: "
            "a short paragraph of what the chapter is about, then bullet points of the key ideas, then (if present) a line "
            "'Why it matters'. Remove repetition.\n\n" + "\n\n".join(partials)))
        chapter_summaries.append((ctitle, body))

    joined = "\n\n".join(f"### {t}\n{b}" for t, b in chapter_summaries)
    overview = backend.complete(system, (
        f"Using the chapter summaries below of the document \"{title}\", write in {lang}: (1) an 'Overview' of 1-2 paragraphs "
        "with the purpose and the central argument; (2) 'Key takeaways' as 5-8 bullets; (3) 'Who should read it'. "
        "Use these exact Markdown headings: '## Overview', '## Key takeaways', '## Who should read it'.\n\n" + joined[:24000]))
    titles = backend.translate([t for t, _ in chapter_summaries], "")
    out = [f"# {title}", "", overview, "", "## Chapter summaries", ""]
    for (_, body), ttl in zip(chapter_summaries, titles):
        out += [f"### {ttl.strip()}", "", body.strip(), ""]
    return "\n".join(out).strip() + "\n"
