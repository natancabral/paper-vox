"""Command line: python -m pdf_translate [files.pdf] [options]"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

from tqdm import tqdm

from .backends import LANG_MENU, LANGS, make_backend
from .compress import compress_pdf, parse_ratio, report as compress_report
from .ebook import write_ebook
from .extract import extract_blocks, fitz
from .ocr import Ocr, is_image_only, ocr_blocks, pages_to_ocr, scanned_at_start
from . import audio as tts
from .links import assign_owners, collect_links, linkify, relocate, underline_rects
from .markdown import add_banner, banner_text, is_cover, assemble, body_size, heading_levels, image_elements, md_to_pdf, merge_images, page_elements
from .render import render_page
from .summarize import split_chapters, summarize
from .tables import find_page_tables, inside

ROOT = Path(__file__).resolve().parent.parent


def load_env() -> None:
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                if v.strip():
                    os.environ.setdefault(k.strip(), v.strip().strip("'\""))


def parse_pages(spec: str | None, total: int) -> list[int]:
    if not spec or spec.strip().lower() in ("all", "todas", "todos", "tudo", "*"):
        return list(range(total))
    pages: set[int] = set()
    for part in spec.split(","):
        a, _, b = part.strip().partition("-")
        if not a.strip() and not b.strip():
            continue
        lo, hi = int(a or 1), int(b or (total if "-" in part else a))
        pages.update(range(lo - 1, min(hi, total)))
    return sorted(p for p in pages if p >= 0)


URL_RE = re.compile(r"(https?://\S+|www\.\S+|doi:\S+|\b[\w.+-]+@[\w-]+\.[\w.-]+)", re.I)


def split_urls(text: str) -> list[tuple[str, bool]]:
    """[(segment, is_url)]; trailing punctuation stays out of the URL."""
    out, pos = [], 0
    for m in URL_RE.finditer(text):
        url = m.group(0).rstrip(".,;:)'\"”")
        end = m.start() + len(url)
        if m.start() > pos:
            out.append((text[pos:m.start()], False))
        out.append((url, True))
        pos = end
    if pos < len(text):
        out.append((text[pos:], False))
    return out or [(text, False)]


def str2bool(v: str) -> bool:
    s = v.strip().lower()
    if s in {"1", "true", "yes", "y", "on"}:
        return True
    if s in {"0", "false", "no", "n", "off"}:
        return False
    raise argparse.ArgumentTypeError(f"expected true or false, got '{v}'")


def page_blocks(page, links, ocr, ocr_pages):
    """(blocks, obstacles, erase context). Image-only pages are read with OCR when it is enabled."""
    if ocr is not None and page.number in ocr_pages:
        blocks, ctx = ocr_blocks(page, ocr)
        return blocks, [], ctx
    blocks, obstacles = extract_blocks(page, [lk.rect for lk in links])
    return blocks, obstacles, None


def load_cache(path: Path) -> dict:
    """The saved translations; an unreadable file (e.g. a run stopped while saving) is ignored, never fatal."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_cache(path: Path, data: dict) -> None:
    """Saves the cache safely, also when several terminals translate the same document at once:
    - what other runs saved meanwhile is merged in first (and kept in `data`), so nobody erases anybody's work;
    - each process writes its own temporary file, then renames it: Ctrl+C never leaves a half-written cache."""
    path.parent.mkdir(parents=True, exist_ok=True)
    for k, v in load_cache(path).items():
        data.setdefault(k, v)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    for attempt in range(5):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:  # Windows: another process is reading the file right now
            time.sleep(0.1 * (attempt + 1))
    tmp.unlink(missing_ok=True)  # the cache is only a speed-up: never stop the translation for it


PREFETCH_CHUNK = 1500  # sentences per call: big enough to fill the GPU batches, small enough to save progress often


def make_translator(doc, backend, cache_file: Path, use_cache: bool):
    """Returns translate_cached(texts); translations are saved to disk so a re-run resumes where it stopped.
    translate_cached.prefetch(texts) translates everything that is missing in a few large batches (local model only)."""
    cache: dict[str, str] = load_cache(cache_file) if use_cache else {}
    key = lambda t: hashlib.sha1(t.encode()).hexdigest()
    first = doc[0].get_text()[:1500].strip()  # start of the paper: gives the translator context

    def segments_of(texts) -> list[str]:
        parts = {t: split_urls(t) for t in dict.fromkeys(texts)}
        return [seg for ps in parts.values() for seg, is_url in ps if not is_url and re.search(r"[^\W\d_]{2,}", seg)]

    def prefetch(texts) -> None:
        if not getattr(backend, "batchable", False):
            return
        missing = [s for s in dict.fromkeys(segments_of(texts)) if key(s) not in cache]
        if not missing:
            return
        for i in tqdm(range(0, len(missing), PREFETCH_CHUNK), desc="Translating", unit="batch"):
            chunk = missing[i : i + PREFETCH_CHUNK]
            for sg, tr in zip(chunk, backend.translate([m.strip() for m in chunk], first)):
                cache[key(sg)] = tr
            save_cache(cache_file, cache)

    def translate_cached(texts: list[str]) -> list[str]:
        """Translates texts; URLs/e-mails/DOIs stay untouched (models tend to mangle them)."""
        parts = {t: split_urls(t) for t in dict.fromkeys(texts)}
        missing = [s for s in dict.fromkeys(segments_of(texts)) if key(s) not in cache]
        if missing:
            for sg, tr in zip(missing, backend.translate([m.strip() for m in missing], first)):
                cache[key(sg)] = tr
            save_cache(cache_file, cache)

        def render(t: str) -> str:
            out = []
            for seg, is_url in parts[t]:
                if is_url or key(seg) not in cache:
                    out.append(seg)
                else:  # keep the whitespace around the segment
                    lead, trail = seg[: len(seg) - len(seg.lstrip())], seg[len(seg.rstrip()):]
                    tr = cache[key(seg)].strip()
                    if tr.endswith(".") and not re.search(r"[.!?:;]$", seg.strip()):
                        tr = tr[:-1]  # models add a full stop to bare fragments such as "See"
                    out.append(lead + tr + trail)
            return "".join(out)

        return [render(t) for t in texts]

    translate_cached.prefetch = prefetch
    return translate_cached


class CachedChat:
    """Wraps an LLM backend so summary requests are cached too (long runs can be resumed)."""

    def __init__(self, backend, cache_file: Path, use_cache: bool):
        self.backend, self.file = backend, cache_file.with_suffix(".summary.json")
        self.cache = load_cache(self.file) if use_cache else {}

    def complete(self, system: str, user: str) -> str:
        k = hashlib.sha1((system + "\x00" + user).encode()).hexdigest()
        if k not in self.cache:
            self.cache[k] = self.backend.complete(system, user)
            save_cache(self.file, self.cache)
        return self.cache[k]

    def translate(self, texts, context=""):
        return self.backend.translate(texts, context)


def translate_pdf(src: Path, dst: Path, backend, pages_spec: str | None, use_cache: bool, adapt: bool, target: str,
                  ocr=None) -> None:
    doc = fitz.open(src)
    cache_file = dst.parent / ".cache" / f"{src.stem}.{target}.{backend.name}.json"
    translate_cached = make_translator(doc, backend, cache_file, use_cache)

    pages = parse_pages(pages_spec, len(doc))
    ocr_pages = set(pages_to_ocr(doc, pages)) if ocr is not None else set()
    skipped = [p + 1 for p in pages if ocr is None and p not in ocr_pages and is_image_only(doc[p])]
    toc = doc.get_toc(simple=True)  # bookmarks (e.g. "Preface", chapter titles)
    def read_page(pno):
        links = [] if pno in ocr_pages else collect_links(doc[pno])
        blocks, obstacles, erase = page_blocks(doc[pno], links, ocr, ocr_pages)
        assign_owners(links, blocks)
        return links, blocks, obstacles, erase

    prepared = {}
    if getattr(backend, "batchable", False):  # local model: translate the whole selection in large batches first
        todo = []
        for pno in tqdm(pages, desc="Reading", unit="page"):
            prepared[pno] = read_page(pno)
            links, blocks, _, _ = prepared[pno]
            todo += [b.text for b in blocks if b.translate] + [lk.anchor for lk in links if lk.owner is not None]
        translate_cached.prefetch(todo)

    for pno in tqdm(pages, desc=src.name, unit="page"):
        page = doc[pno]
        links, blocks, obstacles, erase = prepared.pop(pno, None) or read_page(pno)
        texts = [b.text for b in blocks if b.translate]
        mine = [(i, lk) for i, lk in enumerate(links) if lk.owner is not None]
        anchors = dict(zip((i for i, _ in mine), translate_cached([lk.anchor for _, lk in mine]))) if mine else {}
        owned = [lk.rect for _, lk in mine]
        translated = translate_cached(texts)
        tb = [b for b in blocks if b.translate]
        bad, rects = render_page(page, blocks, translated, obstacles, adapt, underline_rects(page, owned), erase)
        pair = {id(b): (b.text, t) for b, t in zip(tb, translated)}
        lost = relocate(page, links, rects, anchors, pair) if mine else 0
        if bad:
            tqdm.write(f"  page {pno + 1}: {bad} block(s) did not fit at the original font size (try --page-adapt)")
        if lost:
            tqdm.write(f"  page {pno + 1}: {lost} link(s) could not be placed on the translated text")

    if skipped and len(skipped) < len(pages):
        tqdm.write(f"  {len(skipped)} page(s) without text were left as they are (pictures only; use --ocr to read them): "
                   + ", ".join(map(str, skipped[:12])) + (" …" if len(skipped) > 12 else ""))

    # document metadata: title, subject and keywords are translated; author/creator/producer are kept
    meta = dict(doc.metadata or {})
    fields = [k for k in ("title", "subject", "keywords") if (meta.get(k) or "").strip()]
    if fields:
        for k, v in zip(fields, translate_cached([meta[k].strip() for k in fields])):
            meta[k] = v
        doc.set_metadata(meta)

    if len(pages) < len(doc):  # keep only the requested pages
        doc.select(pages)
        index = {p + 1: i + 1 for i, p in enumerate(pages)}
        toc = [[lvl, t, index[pg]] for lvl, t, pg in toc if pg in index]
    if toc:  # bookmarks: translate titles; levels must not jump by more than 1
        titles = translate_cached([t for _, t, _ in toc])
        fixed, prev = [], 0
        for (lvl, _, pg), t in zip(toc, titles):
            lvl = min(max(lvl, 1), prev + 1)
            fixed.append([lvl, t, pg])
            prev = lvl
        try:
            doc.set_toc(fixed)
        except Exception as e:
            tqdm.write(f"  could not write bookmarks: {e}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    doc.save(dst, garbage=3, deflate=True)
    doc.close()
    print(f"✔ {dst}")


def collect_elements(doc, pages: list[int], translate_cached, learn: bool, summary: bool, images=None,
                     label: str = "Building text", ocr=None, tables: bool = False, compress: float | None = None,
                     keep_front: bool = True) -> dict:
    """{page index: [elements]}: headings, paragraphs, list items, code, tables and pictures in reading order.
    learn=True keeps each original paragraph and adds its translation ('tr'). images=(folder, relative name) saves pictures.
    tables=True builds real tables (kept in the original language) instead of one paragraph per cell."""
    ocr_pages = set(pages_to_ocr(doc, pages)) if ocr is not None else set()
    data = {}
    page_tables: dict[int, list] = {}
    for pno in tqdm(pages, desc="Reading", unit="page"):
        page = doc[pno]
        links = [] if pno in ocr_pages else collect_links(page)
        blocks, _, _ = page_blocks(page, links, ocr, ocr_pages)
        assign_owners(links, blocks)
        for b in blocks:
            if b.mono:
                b.translate = False  # code is never translated
        if tables and pno not in ocr_pages:
            found = find_page_tables(page)
            if found:
                page_tables[pno] = found
                blocks = [b for b in blocks if not any(inside(b.bbox, tb.rect) for tb in found)]  # the table takes their place
        data[pno] = (page, blocks, links)
    all_blocks = [blocks for _, blocks, _ in data.values()]
    body = body_size(all_blocks)
    levels = heading_levels(all_blocks, body)

    front_end = 0  # first page that belongs to the book proper: where the first bookmark points (e.g. "Preface")
    toc_pages = [p - 1 for _, _, p in doc.get_toc(simple=True) if p - 1 in pages]
    if learn and toc_pages and keep_front:
        front_end = min(toc_pages)
    counter = [0]
    elems: dict[int, list[dict]] = {}
    if not summary:  # local model: translate everything that is missing in large batches before building the pages
        todo = []
        for pno in pages:
            if learn and pno < front_end:
                continue
            _, blocks, links = data[pno]
            todo += [b.text for b in blocks if b.translate]
            if not learn:
                todo += [lk.anchor for lk in links if lk.owner is not None and lk.info.get("kind") == fitz.LINK_URI and lk.anchor]
        translate_cached.prefetch(todo)
    for pno in tqdm(pages, desc=label, unit="page"):
        page, blocks, links = data[pno]
        final: dict[int, str] = {}
        originals: dict[int, str] = {}
        in_front = learn and pno < front_end  # cover / title / copyright pages: kept as they are, single language
        if not summary and not in_front:
            tb = [b for b in blocks if b.translate]
            final = {id(b): t for b, t in zip(tb, translate_cached([b.text for b in tb]))}
            owner_text = {id(b): b.text for b in tb}
            owned = [lk for lk in links if lk.owner is not None and lk.info.get("kind") == fitz.LINK_URI and lk.anchor]
            if learn:  # links belong to the ORIGINAL paragraph; the translation stays plain
                by_owner = {}
                for lk in owned:
                    a = lk.anchor.strip("()[]{}<>.,;:“”\"' ")
                    by_owner.setdefault(id(lk.owner), []).append((a, a, lk.info["uri"]))
                for oid, items in by_owner.items():
                    if oid in owner_text:  # the owner may be a block that is not translated or was replaced by a table
                        originals[oid] = linkify(owner_text[oid], items, owner_text[oid])
            elif owned:
                by_owner = {}
                for lk, a_tr in zip(owned, translate_cached([lk.anchor for lk in owned])):
                    by_owner.setdefault(id(lk.owner), []).append((a_tr, lk.anchor, lk.info["uri"]))
                for oid, items in by_owner.items():
                    if oid in final:
                        final[oid] = linkify(final[oid], items, owner_text.get(oid, ""))
        el = page_elements(page, blocks, final, body, levels, learn and not summary and not in_front, originals)
        table_els = [{"kind": "table", "rows": tb.rows, "y0": tb.rect.y0} for tb in page_tables.get(pno, [])]  # not translated
        if table_els:
            el = merge_images(el, table_els)
        if images and not summary:
            el = merge_images(el, image_elements(page, images[0], images[1], counter, compress))
        elems[pno] = el

    return elems


def export_markdown(src: Path, out_base: Path, backend, pages_spec: str | None, use_cache: bool,
                    md: bool, summary: bool, target: str, learn: bool = False, ocr=None, ebook: bool = False,
                    compress: float | None = None) -> None:
    """--md: translated Markdown. --summary: summary by chapters (PDF, or Markdown with --md).
    --learn-language: bilingual study edition (original paragraph + translation below), PDF or Markdown.
    --ebook: the same text as --md, packed as an EPUB e-book (open standard, read by most e-readers and apps)."""
    md = md or ebook  # an e-book is built from the Markdown text
    doc = fitz.open(src)
    pages = parse_pages(pages_spec, len(doc))
    cache_file = out_base.parent / ".cache" / f"{src.stem}.{target}.{backend.name}.json"
    translate_cached = make_translator(doc, backend, cache_file, use_cache)

    slug = re.sub(r"[^\w.-]+", "_", out_base.name)
    assets = out_base.parent / f"{slug}_assets"
    elems = collect_elements(doc, pages, translate_cached, learn and not summary, summary,
                             images=(assets, f"{slug}_assets") if (md or learn) and not summary else None,
                             label="Extracting text" if summary else "Building e-book" if ebook else "Building Markdown" if md else "Building study edition",
                             ocr=ocr, tables=not summary, compress=compress if md else None)  # PDFs are compressed afterwards

    if not summary:
        # study edition: the cover is kept exactly as it is (its own first page), never translated or flowed
        cover = learn and 0 in pages and is_cover(doc[0])
        flow_pages = [p for p in pages if not (cover and p == 0 and not md)]
        if cover and md:
            elems[0] = [e for e in elems[0] if e["kind"] == "img"]  # Markdown: only the cover picture
        text = assemble([elems[p] for p in flow_pages], target if learn else "")
        if learn and not cover:
            text = f"*{banner_text(target)}*\n\n" + text
        out_base.parent.mkdir(parents=True, exist_ok=True)
        if learn and not md:  # flowing PDF; the pictures were only needed to build it
            out = out_base.with_suffix(".pdf")
            flow = out_base.with_suffix(".flow.pdf")
            md_to_pdf(text, flow, base_dir=out_base.parent)
            final = fitz.open()
            if cover:
                final.insert_pdf(doc, from_page=0, to_page=0)  # original cover page, untouched...
                add_banner(final[0], banner_text(target))       # ...except for the black strip at the top
            with fitz.open(flow) as body_pdf:
                final.insert_pdf(body_pdf)
            meta = dict(doc.metadata or {})
            meta["title"] = f"{meta.get('title') or src.stem} (learning edition, {target})"
            final.set_metadata(meta)
            final.save(out, garbage=3, deflate=True)
            final.close()
            flow.unlink(missing_ok=True)
            shutil.rmtree(assets, ignore_errors=True)
        elif ebook:
            title = (doc.metadata or {}).get("title") or src.stem
            if not learn:
                title = backend.translate([title], "")[0].strip() or title
            out = write_ebook(text, out_base, title, target, assets)
            shutil.rmtree(assets, ignore_errors=True)  # the pictures are inside the e-book now
        else:
            out = out_base.with_suffix(".md")
            out.write_text(text, encoding="utf-8")
        print(f"✔ {out}")
        return

    chat = CachedChat(backend, cache_file, use_cache)
    text_of = {p: assemble([elems[p]]) for p in pages}
    chapters = split_chapters(doc, pages, text_of)
    if not chapters:
        raise SystemExit("Not enough text to summarise in the selected pages.")
    title = (doc.metadata or {}).get("title") or src.stem
    print(f"{len(chapters)} chapter(s): " + "; ".join(t for t, _ in chapters[:6]) + (" …" if len(chapters) > 6 else ""))
    title_tr = backend.translate([title], "")[0].strip()
    result = summarize(chat, title_tr, [(t, assemble([elems[p] for p in ps])) for t, ps in chapters], target)
    out_base.parent.mkdir(parents=True, exist_ok=True)
    if ebook:
        out = write_ebook(result, out_base, title_tr or title, target)
    elif md:
        out = out_base.with_suffix(".md")
        out.write_text(result, encoding="utf-8")
    else:
        out = out_base.with_suffix(".pdf")
        md_to_pdf(result, out)
    print(f"✔ {out}")


def export_audio(src: Path, out_dir: Path, backend, pages_spec: str | None, use_cache: bool, target: str,
                 engine_name: str, source: str, stamp: str, ocr=None, voice: str = "female") -> None:
    """One MP3 per chapter. source: 'translation', 'original' or 'both' (original first, then the translation)."""
    doc = fitz.open(src)
    pages = parse_pages(pages_spec, len(doc))
    cache_file = out_dir / ".cache" / f"{src.stem}.{target}.{backend.name}.json"
    translate_cached = make_translator(doc, backend, cache_file, use_cache)
    translated = source != "original"
    front_free = True
    if translated:  # cover, credits and contents before the first bookmark are not translated, so they are not read either
        toc_pages = [p - 1 for _, _, p in doc.get_toc(simple=True) if p - 1 in pages]
        body = [p for p in pages if not toc_pages or p >= min(toc_pages)]
        if body:
            pages = body
        else:  # the selection is only front matter: translate it, otherwise there would be nothing to read
            front_free = False
    # 'original' must NOT go through the translator (collect_elements only keeps the source text when told not to translate);
    # 'translation' and 'both' keep the original in e['text'] and the translation in e['tr']
    elems = collect_elements(doc, pages, translate_cached, learn=translated, summary=not translated, label="Preparing text", ocr=ocr, keep_front=front_free)
    chapters = [(t, ps) for t, ps in split_chapters(doc, pages, {p: assemble([elems[p]]) for p in pages})
                if t.lower() != "front matter"]  # cover, credits and copyright are not read
    if not chapters:
        raise SystemExit("Nothing to read in the selected pages.")
    titles_tr = translate_cached([t for t, _ in chapters]) if translated else [t for t, _ in chapters]

    engine = tts.ENGINES[engine_name](voice)  # voices are downloaded here, on first use
    folder = out_dir / f"{src.stem} - {target} - audio - {stamp}"
    folder.mkdir(parents=True, exist_ok=True)
    meta = doc.metadata or {}
    album = meta.get("title") or src.stem
    rate = 24000
    print(f"{len(chapters)} chapter(s), engine: {engine_name} ({voice} voice), reading: {source}")
    for n, ((title, ps), title_tr) in enumerate(zip(chapters, titles_tr), 1):
        head = {"kind": "h", "level": 1, "text": title, "tr": title_tr if translated and title_tr != title else ""}
        segs = tts.segments([head] + [e for p in ps for e in elems[p]], source, target)
        audio = tts.synthesize_chapter(engine, segs, f"{n:02d}/{len(chapters)} {title[:40]}", rate)
        if len(audio) == 0:
            continue
        name = tts.safe_name(title_tr if source == "translation" else title)
        tts.write_mp3(folder / f"{n:02d} - {name}.mp3", audio, rate,
                      {"title": f"{n:02d}. {name}", "album": album, "track": n, "artist": meta.get("author", "")})
    print(f"✔ {folder}")


def resolve_ocr(src: Path, args, interactive: bool):
    """Returns an OCR engine or None. When the FIRST pages are only pictures (a scan) and OCR was neither enabled
    (--ocr) nor ignored (--no-ocr), it warns: asks in the terminal, or stops with a clear message."""
    with fitz.open(src) as doc:
        pages = parse_pages(args.pages, len(doc))
        head, todo = scanned_at_start(doc, pages), pages_to_ocr(doc, pages)
    if args.no_ocr:
        return None
    if head and not args.ocr:
        msg = f"{src.name}: page(s) {', '.join(str(p + 1) for p in head)} are only pictures (a scan, no text layer)."
        if args.ocr_declined:  # already answered in the menu: just say what happens
            print(f"\nnote: {msg} OCR is off, so they stay as they are (choose OCR in the menu, or use --ocr, to read them).")
            return None
        if not interactive:
            raise SystemExit(msg + "\nThey need OCR to be read. Add --ocr to enable it, or --no-ocr to ignore this warning "
                             "and continue without it.")
        print("\n" + msg)
        if _ask_choice("Read them with OCR?", [("ocr", "Yes, run OCR (--ocr)"),
                                               ("skip", "No, ignore and continue without OCR (--no-ocr)")]) == 1:
            return None
        args.ocr = True  # remembered for the next files
    if args.ocr and todo:
        print(f"OCR: reading {len(todo)} page(s) that have no text layer…")
        return Ocr()
    return None


def _ask(prompt: str, default: str = "") -> str:
    try:
        return input(prompt).strip() or default
    except EOFError:
        return default


def _ask_choice(title: str, options: list[tuple[str, str]], default: int = 1) -> int:
    print(title)
    for i, (_, label) in enumerate(options, 1):
        print(f"  {i}) {label}")
    while True:
        ans = _ask(f"Choose [{default}]: ", str(default))
        if ans.isdigit() and 1 <= int(ans) <= len(options):
            return int(ans) - 1
        print(f"  '{ans}' is not an option.")


def _ask_yes_no(question: str, default: bool = False) -> bool:
    ans = _ask(f"{question} [{'Y/n' if default else 'y/N'}]: ").lower()
    return default if not ans else ans.startswith(("y", "s"))


def choose_targets(spec: str | None, interactive: bool = True) -> list[str]:
    """--target pt-br,fr  or an interactive menu (default pt-br when there is no terminal to ask)."""
    codes = list(LANG_MENU)

    def parse(text: str) -> list[str]:
        out = []
        for tok in re.split(r"[,\s]+", text.strip().lower()):
            if not tok:
                continue
            t = codes[int(tok) - 1] if tok.isdigit() and 1 <= int(tok) <= len(codes) else tok
            if t not in LANG_MENU:
                raise ValueError(tok)
            if t not in out:
                out.append(t)
        return out

    if spec:
        try:
            return parse(spec) or ["pt-br"]
        except ValueError as e:
            raise SystemExit(f"Unknown language '{e}'. Use: {', '.join(codes)}")
    if not interactive:
        return ["pt-br"]
    print("Translate to which language(s)?")
    for i, c in enumerate(codes, 1):
        print(f"  {i}) {c:<6} {LANG_MENU[c]}")
    while True:
        try:
            return parse(_ask("Numbers or codes separated by commas [1]: ", "1"))
        except ValueError as e:
            print(f"  '{e}' is not an option.")


MODES = [  # (key, menu label)
    ("same", "Translation, keeping the SAME font size (default)"),
    ("adapt", "Translation, font may shrink so everything stays in place (--page-adapt)"),
    ("learn", "Study edition: original paragraph + translation below it, '[lang]' in #333333 (--learn-language)"),
    ("summary", "Summary by chapter (--summary)"),
    ("audio", "Audio, as a separate step: one MP3 per chapter, no document; reuses the saved translation (--audio-only)"),
]

FORMATS = [  # asked after the mode, for every mode that makes a document
    ("pdf", "PDF (keeps the page layout where the mode allows it)"),
    ("md", "Markdown (.md): headings, lists and pictures; the text reflows (--md)"),
    ("epub", "EPUB e-book: reads on e-readers and apps; the text reflows (--epub)"),
]

COMPRESS = [  # (ratio, menu label): asked for PDF, Markdown and EPUB (not audio)
    (None, "No (default): full quality, original size"),
    (0.7, "Light: file ~70% of the original size, pictures barely change (--compress 0.7)"),
    (0.5, "Medium: file ~50% of the original size, pictures a bit softer (--compress 0.5)"),
    (0.3, "Strong: file ~30% of the original size, pictures visibly softer (--compress 0.3)"),
    (0.1, "Maximum: smallest file, ~10% of the original size, low-quality pictures (--compress 0.1)"),
]

VOICES = [  # (engine, voice, menu label): Chatterbox is last, it is big and only downloaded after you agree
    ("piper", "female", "Piper: fast, ~63 MB per voice, decent quality"),
    ("kokoro", "female", "Kokoro, female voice (pf_dora): more natural, ~120 MB, a bit slower"),
    ("kokoro", "male", "Kokoro, male voice (pm_alex): more natural, ~120 MB, a bit slower"),
    ("chatterbox", "female", "Chatterbox: the most natural and expressive, needs an NVIDIA GPU; ~7 GB, asks before downloading"),
]


def ask_options(args) -> None:
    """Asks the translation options that were not given on the command line (never hardware settings)."""
    mode_given = any(v is not None for v in (args.page_adapt, args.md, args.summary, args.learn)) or args.audio_only or args.ebook
    if not mode_given:
        key = MODES[_ask_choice("\nWhat do you want to generate?", MODES)][0]
        args.page_adapt, args.learn, args.summary = key == "adapt", key == "learn", key == "summary"
        args.md = args.ebook = False
        if key == "audio":
            args.audio_only = True
        else:
            pick = _ask_choice("\nOutput format?", FORMATS)
            args.md, args.ebook = pick == 1, pick == 2
    if args.audio is None:
        if args.audio_only:  # audio is its own step: the documents above are made without it
            while True:
                engine, voice = VOICES[_ask_choice("\nVoice for the audio (MP3 per chapter)?", [(k, label) for k, _, label in VOICES])][:2]
                if engine == "chatterbox":
                    voice = ["female", "male"][_ask_choice("\nChatterbox voice?", [("female", "Female"), ("male", "Male")])]
                    if not tts.chatterbox_download_ok(True):
                        continue  # not downloaded: choose another voice
                    args.chatterbox_ok = True
                args.audio, args.voice = engine, args.voice or voice
                break
        else:
            args.audio = "none"
    if args.audio in tts.ENGINES and args.audio_source is None:
        args.audio_source = ["translation", "original", "both"][_ask_choice("\nWhat should the audio read?", [
            ("translation", "The translation"),
            ("original", "The original text"),
            ("both", "Both: each paragraph in the original, then its translation (study)"),
        ])]
    if args.summary and args.backend in ("marian", "dummy"):
        print("\nSummaries need a chat model (the local 'marian' model only translates).")
        args.backend = ["ollama", "claude"][_ask_choice("Which one?", [
            ("ollama", "ollama, local (default model qwen2.5:7b; run 'ollama pull qwen2.5:7b' once)"),
            ("claude", "claude, Anthropic API (needs ANTHROPIC_API_KEY in .env)"),
        ])]
    if args.compress is None and not args.audio_only and not (args.summary and (args.md or args.ebook)):  # summaries in Markdown/EPUB have no pictures
        kind = "EPUB" if args.ebook else "Markdown" if args.md else "PDF"
        args.compress = COMPRESS[_ask_choice(f"\nCompress the {kind}? (smaller file = lower picture quality; text stays sharp; the size is approximate)", COMPRESS)][0]
    if not (args.ocr or args.no_ocr):  # OCR is slow: it only runs when chosen here (or with --ocr)
        if _ask_choice("\nRead scanned pages (pictures only, no text) with OCR?", [
            ("no", "No (default, faster)"),
            ("ocr", "Yes, run OCR on pages without text (--ocr, slower)"),
        ]) == 1:
            args.ocr = True
        else:
            args.ocr_declined = True
    if args.pages is None:
        args.pages = _ask("\nPages to process, e.g. 1-5,9 [all]: ") or None


def main() -> None:
    for stream in (sys.stdout, sys.stderr):  # Windows consoles/pipes may use a legacy code page that cannot print "✔"
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    load_env()
    ap = argparse.ArgumentParser(prog="pdf_translate", description="Translates PDFs while preserving the layout.")
    ap.add_argument("files", nargs="*", type=Path, help="PDFs (default: all files in --pdf-dir)")
    ap.add_argument("--pdf-dir", type=Path, default=ROOT / "pdf")
    ap.add_argument("--out-dir", type=Path, default=ROOT / "output")
    ap.add_argument("-t", "--target", help="target language(s), comma separated: " + ", ".join(LANG_MENU) +
                    " (asked interactively when omitted)")
    ap.add_argument("-b", "--backend", default="marian", choices=["marian", "ollama", "claude", "dummy"])
    ap.add_argument("-m", "--model", help="backend model (e.g. qwen2.5:7b, claude-sonnet-5-5)")
    ap.add_argument("-p", "--pages", help="pages, e.g. 1-3,5 (default: all)")
    ap.add_argument(
        "--page-adapt", nargs="?", const=True, default=None, type=str2bool, metavar="BOOL",
        help="allow shrinking the font so text stays in the original place (default: keep the original font size)",
    )
    ap.add_argument("--md", "--markdown", dest="md", nargs="?", const=True, default=None, type=str2bool, metavar="BOOL",
                    help="write a Markdown (.md) file instead of a PDF (pictures go to a *_assets folder)")
    ap.add_argument("--ebook", "--epub", dest="ebook", nargs="?", const=True, default=None, type=str2bool, metavar="BOOL",
                    help="write an EPUB e-book (open standard, for e-readers and reading apps) instead of a PDF. Works with --learn-language and --summary too")
    ap.add_argument("--summary", nargs="?", const=True, default=None, type=str2bool, metavar="BOOL",
                    help="summarise the document chapter by chapter (needs --backend ollama or claude). "
                         "PDF by default; with --md the summary is written as Markdown")
    ap.add_argument("--learn-language", "--lean-language", "--bilingual", dest="learn", nargs="?", const=True, default=None,
                    type=str2bool, metavar="BOOL",
                    help="study edition: each original paragraph followed by its translation ('[pt-br] ...' in #333333). "
                         "Flowing PDF (or Markdown with --md); the original page layout is not kept")
    ap.add_argument("--audio", nargs="?", const="piper", choices=["piper", "kokoro", "chatterbox", "none"], default=None,
                    help="also read the document aloud (one MP3 per chapter) with a local voice model: piper, kokoro or chatterbox (most natural; ~7 GB, downloaded only after you agree)")
    ap.add_argument("--voice", choices=["female", "male"], default=None,
                    help="voice for kokoro and chatterbox: female (default; pf_dora in Portuguese) or male (pm_alex)")
    ap.add_argument("--audio-source", choices=["translation", "original", "both"], default=None,
                    help="what the audio reads: the translation, the original, or both (original then translation)")
    ap.add_argument("--audio-only", action="store_true", help="generate only the audio, no PDF/Markdown")
    ap.add_argument("--compress", nargs="?", const=0.5, default=None, type=parse_ratio, metavar="N",
                    help="shrink the result (PDF, or the pictures of Markdown/EPUB): final size relative to the original, 0.5 or 50 (or 50%%) = half "
                         "(default 0.5 when no value is given). ./pdf-compress.sh compresses any PDF on its own")
    ap.add_argument("--ocr", action="store_true", help="read pages that are only pictures (scans) with OCR")
    ap.add_argument("--no-ocr", action="store_true", help="ignore the scanned-pages warning and continue without OCR")
    ap.add_argument("--no-cache", action="store_true", help="ignore previously cached translations")
    ap.add_argument("-y", "--yes", action="store_true", help="do not ask questions: use the options given (defaults otherwise)")
    ap.set_defaults(ocr_declined=False, chatterbox_ok=False)
    args = ap.parse_args()

    files = args.files or sorted(args.pdf_dir.glob("*.pdf"))
    if not files:
        raise SystemExit(f"No PDF found. Put files in {args.pdf_dir}/")

    interactive = sys.stdin.isatty() and not args.yes
    targets = choose_targets(args.target, interactive)
    if interactive:
        ask_options(args)
    for name in ("page_adapt", "md", "summary", "learn", "ebook"):  # not given and not asked: off
        if getattr(args, name) is None:
            setattr(args, name, False)
    if args.audio_only and args.audio in (None, "none"):
        args.audio = "piper"
    if args.audio == "chatterbox" and not args.chatterbox_ok and not tts.chatterbox_download_ok(interactive):
        raise SystemExit("Chatterbox was not downloaded. Choose another voice (--audio kokoro or piper).")
    if args.page_adapt and (args.learn or args.md or args.ebook):
        print("note: Markdown, EPUB and the study edition are flowing documents, so --page-adapt has no effect.")
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    for target in targets:
        backend = make_backend(args.backend, target, args.model)
        if args.summary:
            if not backend.supports_chat:
                raise SystemExit("--summary needs a chat model: add --backend ollama (e.g. -m qwen2.5:7b) or --backend claude.")
            backend.ensure_ready()
        for f in files:
            ocr = resolve_ocr(f, args, interactive)
            if not args.audio_only:
                label = f"{f.stem} - {target}" + (" - summary" if args.summary else " - learn" if args.learn else "")
                base = args.out_dir / f"{label} - {stamp}"
                if args.md or args.summary or args.learn or args.ebook:
                    export_markdown(f, base, backend, args.pages, not args.no_cache, args.md, args.summary, target, args.learn, ocr,
                                    args.ebook, args.compress)
                else:
                    translate_pdf(f, base.with_suffix(".pdf"), backend, args.pages, not args.no_cache, args.page_adapt, target, ocr)
                if args.compress and not (args.md or args.ebook) and base.with_suffix(".pdf").exists():
                    pdf = base.with_suffix(".pdf")
                    compress_report(pdf.name, *compress_pdf(pdf, pdf, args.compress))
            if args.audio in tts.ENGINES:
                export_audio(f, args.out_dir, backend, args.pages, not args.no_cache, target, args.audio,
                             args.audio_source or "translation", stamp, ocr, args.voice or "female")


if __name__ == "__main__":
    main()
