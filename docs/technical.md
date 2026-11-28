# Technical reference (how it works, models, options)

> Back to the [README](../README.md).


This project is meant for **translating scientific articles and papers for study purposes**. It translates **English → Portuguese (pt-BR), Portuguese (Portugal), Spanish or French** and produces a new PDF with the **same layout**:
images, graphics, backgrounds, positions, colors and font sizes are kept; only the text is replaced.

```
pdf/paper.pdf  ──►  output/paper - pt-br - 20261128-143015.pdf   (name - language - timestamp)
```

> **Your PDFs are never committed.** `.gitignore` excludes every `*.pdf` (plus the contents of `pdf/` and `output/`),
> so inputs and translated files cannot be pushed by accident. Only translate documents you are allowed to use.

## How it works

```
 PDF ─► extract text blocks ─► translate paragraphs ─► erase old text ─► write translation ─► new PDF
        (position, size,        (AI model, with          (images and       (same box, color,
         color, bold/italic)     context)                 graphics kept)    style; font shrinks
                                                                            only if needed)
```

1. **Extraction** (`extract.py`): [PyMuPDF](https://pymupdf.readthedocs.io) reads every page and returns text blocks with
   their bounding box, font size, color, bold/italic/serif/monospace flags, line spacing and alignment
   (left / center / right / justified). Lines of a paragraph are joined and end-of-line hyphenation is removed,
   so the model sees complete sentences.
2. **Metadata and bookmarks**: the document title, subject, keywords and the bookmark/outline entries (e.g. "Preface", chapter
   titles) are translated too; author, creator and producer are kept.
3. **Filtering**: blocks that are formulas, mostly numbers/symbols, URLs/DOIs or rotated text (e.g. the arXiv side stamp)
   are left untouched.
4. **Translation** (`backends.py`): each paragraph is translated as a whole, never word by word, so the text makes sense
   in context (see the models below). Results are cached in `output/.cache/`.
5. **Rendering** (`render.py`): the original text is removed with PDF *redaction* configured **not** to touch images or
   vector graphics, then the translation is written back with the same color, alignment and an equivalent font.
   Portuguese is ~15% longer than English, so there are two layout modes (see below).

### Layout and font size: `--page-adapt`

- **Default (no flag): the font size is always identical to the original** (good for Kindle and other readers), and so is the
  line spacing. The program measures how many lines the translation needs; if it needs more than the original, the blocks
  below it in the same column are **pushed down** (the gap between paragraphs shrinks first). Images, rules and boxes are
  barriers: text never crosses them. If the page still runs out of room, line spacing and gaps are tightened by the same
  factor on the **whole page**, so it stays uniform. Blocks that still cannot fit are reported
  (`page N: X block(s) did not fit`).
- **`--page-adapt`** (or `--page-adapt=true`): everything stays in its original place and the font is shrunk only as much as
  needed (up to −50%). No block moves, but sizes can vary slightly between paragraphs.

Other things the extractor handles: lines stored as separate blocks (converted ebooks) are merged into paragraphs; table rows
are split into one block per cell; URLs, e-mails and DOIs are kept out of the translator (models tend to mangle them).

## Models used

You choose the translator with `--backend`. All of them only translate text; layout handling is done by PyMuPDF.

### `marian` (default) — local, offline

- **Models:** [`opus-mt-tc-big-en-pt`](https://huggingface.co/Helsinki-NLP/opus-mt-tc-big-en-pt) (pt-br and pt-pt), `-en-es` (es), `-en-fr` (fr), all from `Helsinki-NLP`
  (OPUS-MT "tc-big").
- **What it is:** a neural machine translation model with the *Marian* Transformer-big architecture (~230M parameters),
  trained by the University of Helsinki on the OPUS parallel corpora. It runs through Hugging Face `transformers` +
  PyTorch, on GPU if available, otherwise CPU.
- **GPU:** with an NVIDIA GPU (and the default `./install.sh`, without `--cpu`) it runs on CUDA in fp16, typically 10x+ faster than CPU. The program prints `Marian running on cuda` or `cpu` at start.
- **Download:** ~465 MB per language model, once, to `~/.cache/huggingface`. After that it works without internet.
- **Brazilian vs. European Portuguese:** the model needs a target-variant token; the project prepends `>>pob<<`
  (pt-BR) or `>>por<<` (pt-PT) to every sentence.
- **Context:** the model translates sentence by sentence (paragraphs are split into sentences, with a small list of
  abbreviations like *et al.*, *Fig.*, *e.g.* that are not treated as sentence ends). It does not see neighboring
  paragraphs, so terminology may vary slightly across the document.
- **Post-processing:** on short titles it sometimes returns `Original (Translation)`; the project keeps only the translation.

### `ollama` — local LLM, uses context

- Any chat model served by [Ollama](https://ollama.com); default `qwen2.5:7b` (change with `--model`, e.g. `llama3.1:8b`).
- Receives the **beginning of the paper** plus **all paragraphs of the page** in a single request (as a JSON list),
  with instructions to keep citations, numbers, equations, units, acronyms and proper nouns unchanged and to use correct
  academic terminology. This gives more consistent and context-aware translations than `marian`.
- If the model returns a malformed answer, the page falls back to paragraph-by-paragraph translation.

### `claude` — Anthropic API

- Default model `claude-sonnet-5-5` (change with `--model`). Same strategy as `ollama` (paper start + page context).
- Requires `ANTHROPIC_API_KEY` in `.env`. Paid per use; best quality.

### `dummy`

- Does not translate; returns a longer copy of the text. Only to test the layout engine quickly.

| Backend | Needs | Context | Quality | Cost |
|---|---|---|---|---|
| `marian` | just `install.sh` | sentence | good | free, offline |
| `ollama` | Ollama running | page + paper start | very good (depends on model) | free, local |
| `claude` | API key | page + paper start | best | pay per use |

## Markdown and summaries

```bash
./start.sh --md                                       # translated Markdown (.md) instead of a PDF
./start.sh --summary --backend ollama -m qwen2.5:7b   # summary by chapter, as a PDF
./start.sh --md --summary --backend ollama            # summary as Markdown
./start.sh --md --pages=9-30                          # only some pages
```

- **`--md`** writes `<name> - <language> - <timestamp>.md`: headings (detected by font size), paragraphs (paragraphs cut by a page
  break are stitched back), bullet and numbered lists, code blocks (never translated), links as `[text](url)`, and the pictures
  exported to a `*_assets/` folder. Running headers and page numbers are dropped.
- **`--learn-language`** (aliases `--lean-language`, `--bilingual`) builds a **study edition**: each original paragraph, heading or list item is
  followed by its translation, prefixed with the language (`[pt-br] ...`) and set in `#333333` (a quote block in Markdown). It is a
  flowing document (PDF, or `.md` with `--md`), not the original page layout, because the text doubles in size.
  The **cover is kept exactly as it is** (the original first page, its own page, never translated) with a black strip at the top saying
  it is the learning edition. Pages before the first bookmark (credits, copyright) are also left untranslated, and links stay on the
  original paragraph.
- **`--summary`** needs a chat model (`--backend ollama` or `claude`; the local `marian` model translates but cannot summarise).
  The text is split into **chapters** (using the PDF bookmarks, or blocks of ~10 pages when there are none). Each chapter is
  summarised on its own (long chapters in chunks, then merged), and an **overview + key takeaways** is written from the chapter
  summaries. Output: `<name> - <language> - summary - <timestamp>.pdf`, or `.md` when combined with `--md`.
  Summary requests are cached, so an interrupted run resumes where it stopped.
- Suggested local models for `--summary` (6 GB GPU): `qwen2.5:7b` (best quality, may spill to CPU) or `qwen2.5:3b` / `llama3.2:3b`
  (faster, fits in VRAM). `ollama pull <model>` first. For long books, `claude` is the most faithful.

## Audio (MP3 per chapter)

`./start.sh` also asks whether to read the document aloud, and with which local voice model (or none). Everything runs on your
machine, with no internet after the first download of the voices (`~/.cache/pdf-translate/audio`).

| Engine | Size | Notes |
|---|---|---|
| `piper` | ~63 MB per voice | fast (CPU), decent quality. Voices: en, pt-br, pt-pt, es, fr |
| `kokoro` | ~120 MB (int8 model + voices) | more natural, a bit slower. Voices: en, pt-br, es, fr (pt-pt uses the Brazilian voice) |

```bash
./start.sh --audio piper                           # document + audio (reads the translation)
./start.sh --audio kokoro --audio-source both      # original paragraph, then its translation (study)
./start.sh --audio piper --audio-only -y -t pt-br  # only the audio, no questions
```

`--audio-source`: `translation` (default), `original` or `both` (each paragraph in English, then in the target language, each
with its own voice). Output: a folder `<name> - <language> - audio - <timestamp>/` with `01 - <chapter>.mp3`, … (64 kbps mono, with
title/album/track tags). Chapters come from the PDF bookmarks (or blocks of ~10 pages). Cover, credits and copyright pages, code,
formulas, URLs and citations like `[12]` are not read. Rough numbers measured here: Piper reads ~5 sentences per second on CPU;
a 1-page preface took ~16 s and became ~1.5 minutes of audio per language.

## Installation

Requires Python 3.10+ with `venv` (Ubuntu/Debian: `sudo apt install python3-venv`).

```bash
./install.sh                    # creates .venv and installs dependencies
./install.sh --cpu              # CPU-only PyTorch (smaller download, but MUCH slower; only if you have no NVIDIA GPU)
./install.sh --download-model   # also pre-downloads the local model
```

## Usage

Run `./start.sh` in a terminal and it **asks**, before translating: the language(s) (`pt-br`, `es` global Spanish, `pt-pt`, `fr`),
what to generate (same-layout PDF, `--page-adapt`, study edition, Markdown or summary) and which pages. Anything you pass on the
command line is not asked again, and `-y` / `--yes` skips every question (use it in scripts). Hardware (GPU/CPU) is never asked:
it is detected automatically.


1. Put your PDFs in `pdf/`.
2. Run:

```bash
./start.sh
```

3. Find the results in `output/<name> - <language> - <YYYYMMDD-HHMMSS>.pdf` (the timestamp keeps every run, nothing is overwritten).

Useful options:

```bash
./start.sh pdf/paper.pdf                         # a single file
./start.sh --pages 1-3,5                         # only some pages (quick test)
./start.sh --page-adapt                          # allow shrinking the font to keep text in place
./start.sh --page-adapt=true                     # same thing
./start.sh --backend ollama --model qwen2.5:7b   # local LLM
./start.sh --backend claude                      # Claude (needs ANTHROPIC_API_KEY)
./start.sh --no-cache                            # redo the translations
./start.sh -t pt-br,fr -y                        # two languages, no questions
./start.sh --learn-language                      # original paragraph + translation below
./start.sh --md                                  # Markdown instead of PDF
./start.sh --summary --backend ollama            # chapter-by-chapter summary
```

Target languages (`-t/--target`, comma separated, e.g. `-t pt-br,fr`): `pt-br`, `es` (global Spanish), `pt-pt`, `fr`.
Each language produces its own file (`<name> - <language> - <timestamp>`) and its own cache.

### Disk weight of the languages

Nothing heavy lives in the project folder (it is just code). The local models are downloaded **once, only for the languages you use**
(about 465 MB each) into the Hugging Face cache (`~/.cache/huggingface`): `pt-br` and `pt-pt` share one model, `es` and `fr` one each.
All four languages together are about 1.4 GB. Pre-download with `./install.sh --download-model=pt,es,fr`, and delete the cache folder
to reclaim the space.

## Project structure

```
pdf/              input PDFs
output/           translated PDFs (and .cache/ with saved translations)
fonts/            (optional) extra TTF fonts for Greek letters/symbols
pdf_translate/    source code
  extract.py        text blocks + style extraction
  backends.py       translation backends (marian, ollama, claude, dummy)
  render.py         erase old text, fit and write the translation
  cli.py            command line
install.sh        installs everything
start.sh          runs the translation
```

## Limitations

- **Fonts:** the text is written with **Liberation Sans/Serif/Mono** (metric-compatible with Arial/Times/Courier, the usual look of
  papers) when they are installed (`/usr/share/fonts/truetype/liberation/` on Linux). Embedded PDF fonts are subsets and cannot
  be reused for new text. Without Liberation, the base Helvetica/Times is used; characters outside Latin-1 fall back to DejaVu.
  Put any `.ttf` in `fonts/` to override the search.
- **Tight pages in default mode:** since the font size never changes, pages with images, boxes or a full column of text may not have
  room to push blocks down; spacing is tightened (down to 1.25) and the remaining blocks are reported. Use `--page-adapt` for those.
- **Inline formatting:** an italic/bold phrase in the middle of a paragraph is translated as its own fragment, so the sentence can read
  slightly worse. Link underlines drawn in the original stay at the original position.
- **Lines stored as separate blocks:** some PDFs (converted ebooks) store every line as its own block. Consecutive lines with the same
  style, line pitch and left edge are merged into one paragraph before translating, so sentences are not cut in the middle.
  A line ending in `?`/`:`/`!` followed by a capital letter is treated as a new list item, so short lists keep their structure.
  The merge is heuristic: unusual layouts may still be split or joined differently from the original.
- **Translation quality (`marian`):** the local model translates sentence by sentence and can pick the wrong sense of a word
  (e.g. "application" as "inscrição" in a list item). For books and papers with lots of jargon, `--backend ollama` or `claude` read better.
- **Source-layout artifacts:** the red underlines and strike-throughs in the sample come from the original PDF and are kept.
- **Inline formatting** (one bold or italic word in the middle of a paragraph, superscripts) becomes the dominant style of the block.
- **Formulas** and blocks with little text are intentionally not translated.
- **Scanned PDFs** (images without a text layer) are not supported; run OCR first (e.g. `ocrmypdf`).
- Always review the result: this is a study aid, not a certified translation.
