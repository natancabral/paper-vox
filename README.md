<div align="center">

<p align="center"><img src="assets/logo.svg" alt="PaperVox" width="600"></p>

<h1 align="center">Study scientific papers in your language — and listen to them</h1>

<p align="center"><b>Private, offline, no cloud.</b></p>

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python](https://img.shields.io/badge/python-3.10%2B-4f46e5)
![Platforms](https://img.shields.io/badge/Linux%20%C2%B7%20Windows%20%C2%B7%20macOS-informational)
![Local](https://img.shields.io/badge/runs-100%25%20local-0d9488)

[Quick start](#quick-start) · [Models](#models-used-at-a-glance) · [How it works](#how-it-works) · [Audio](#audio) · [Documentation](docs/technical.md)

**English** · [Português](README.pt-br.md) · [Español](README.es.md) · [Français](README.fr.md)

</div>

---

> [!IMPORTANT]
> **For study use only, and only for scientific articles.** PaperVox is a personal study aid. Use it only on documents you have
> **permission** to process: your own, in the **public domain**, or under a **license that allows** translation and adaptation.
> The author is **not responsible** for how the tool is used. See [Intended use and copyright](#intended-use-and-copyright).

<p align="center"><img src="docs/demo.gif" alt="Original page vs. translated page, same layout" width="420"></p>

<table>
<tr><td align="center" width="50%"><img src="docs/screenshots/en.png" alt="Original (EN)"><br><sub>Original (EN)</sub></td><td align="center" width="50%"><img src="docs/screenshots/pt-br.png" alt="Translated (pt-BR), same layout"><br><sub>Translated (pt-BR), same layout</sub></td></tr>
<tr><td align="center" width="50%"><img src="docs/screenshots/study-pt-br.png" alt="Study edition (pt-BR)"><br><sub>Study edition (pt-BR)</sub></td><td align="center" width="50%"><img src="docs/screenshots/study-fr.png" alt="Study edition (fr)"><br><sub>Study edition (fr)</sub></td></tr>
</table>

<p align="center"><sub>Sample files: [docs/examples](docs/examples)</sub></p>

## Quick start

**macOS / Linux** (Terminal)

```bash
./install.sh --download-model     # once: creates .venv, installs everything
cp my-paper.pdf pdf/              # put your PDFs in the "pdf" folder
./start.sh                        # it asks what you want, then works
```

**Windows** (Command Prompt or PowerShell)

```bat
install.bat gpu                   REM once; NVIDIA GPU (without a GPU: install.bat)
copy my-paper.pdf pdf\
start.bat
```

> [!TIP]
> **NVIDIA GPU on Windows:** run `install.bat gpu`. PyPI ships a CPU-only PyTorch for Windows, so without it the translation runs on the CPU (much slower). The startup line shows which one is used: `running on cuda` or `running on cpu`.
> In **PowerShell**, type `.\install.bat gpu` and `.\start.bat`.

Results appear in `output/`, named `<file> - <language> - <timestamp>`.


## What it is

**PaperVox** turns a scientific paper or book in English into a document you can **study in your own language** — and **listen to**. It translates the PDF keeping its layout (images, columns, tables, links and the font size), builds study editions with the original and the translation side by side, writes chapter summaries and reads everything aloud, chapter by chapter, with voices that run on your own computer.

Use it to study, to prepare classes, to read a paper on the bus — any time you want to understand a text in another language **without sending it to an online service**.

> **About the translation:** the default model is a local neural translator that works sentence by sentence. It is very good for study, but it is not a sworn translation: for jargon-heavy texts try `--backend ollama` or `--backend claude`, and always review the result.

## Features

- **Translated PDF, same layout** — same images, positions, colors and the **same font size**; only the words change. Links, bullets, tables, bookmarks and metadata come along.
- **Study edition** — each original paragraph followed by its translation (`[pt-br] …`, `#333333`); the cover stays untouched.
- **Markdown** — a clean `.md` with headings, lists, code, pictures and links.
- **E-book** — an **EPUB** (open standard, read by most e-readers and reading apps) with table of contents and pictures.
- **Chapter summaries** — an overview plus one summary per chapter, with Ollama or Claude.
- **Audio** — one **MP3 per chapter**, reading the translation, the original or both, with local voices (Piper or Kokoro).
- **OCR for scanned PDFs** — pages that are only pictures are read with OCR; if the first pages look like a scan it warns you (`--ocr` / `--no-ocr`).
- **Four languages** — Português (pt-br), Português (pt-pt), Español (global), Français.
- **100% local** — nothing leaves your computer (Claude is optional).
- **A menu that asks** — language, output, audio and pages; `-y` skips the questions.
- **Linux, macOS and Windows** — a script for each, fonts included.
- **Resumes where it stopped** — translations are cached per file, language and model.

## Models used, at a glance

Every model runs **on your machine**. Sizes are one-time downloads.

| Job | Model | How it works, in simple words | Size |
|---|---|---|---|
| **Translation** | **OPUS-MT** (Marian), [`opus-mt-tc-big-en-pt` / `-es` / `-fr`](https://huggingface.co/Helsinki-NLP) | A neural network trained on millions of human-translated sentences. It reads one English sentence and writes it in your language, trying 4 candidate versions and keeping the best. | ~465 MB per language |
| **Better context** (optional) | A chat model: **Ollama** (default `qwen2.5:7b`) or **Claude** | A large language model that reads the whole page and the start of the paper, so terms stay consistent. | ~4.7 GB / cloud |
| **OCR** (scans) | **RapidOCR** with **PaddleOCR PP-OCRv6** (detector + recognizer + angle classifier), ONNX | Two small networks: the first finds where each line of text is on the page picture; the second reads each line into letters. Weak lines are read again, enlarged. | ~32 MB, inside the pip package |
| **Summaries** | The same chat model (Ollama / Claude) | Reads each chapter and writes its key points, then writes an overview from all the chapter summaries. | – |
| **Voice: Piper** | VITS voices: `en_US-lessac`, `pt_BR-faber`, `pt_PT-tugão`, `es_ES-davefx`, `fr_FR-siwis` | Turns the text into sounds (phonemes) and a small neural voice speaks them. Fast, runs well on the CPU. | ~63 MB per voice |
| **Voice: Kokoro** | **Kokoro-82M** (int8, ONNX) | The same idea with a larger, more expressive network (82 million parameters): more natural rhythm and intonation. | ~120 MB |
| **Page layout** | *no AI model* | Rules and measurements with PyMuPDF: it measures the text with the real font, pushes content down and never writes over a picture. | – |

## How it works

```mermaid
flowchart LR
  A[Your PDF] --> B{Text layer?}
  B -- yes --> C[Read blocks<br/>PyMuPDF]
  B -- no, a scan --> O[OCR<br/>PaddleOCR models]
  O --> C
  C --> D[Translate<br/>OPUS-MT, local]
  D --> E[PDF, same layout]
  D --> F[Study edition<br/>Markdown]
  D --> G[Audio, MP3 per chapter<br/>Piper / Kokoro]
  C --> H[Chapter summaries<br/>chat model]
```

The detailed path, with the libraries behind each step, is in [Under the hood](#under-the-hood--a-mini-article).

## The menu

`start` asks you, before doing anything: the **language(s)**, **what to generate** (translation, translation with a smaller font, study edition,
summary, audio), the **output format** (**PDF, Markdown or EPUB**, for any of them except audio), whether to read scanned pages with **OCR**,
and the **pages**. Audio is a separate step: choose **Audio** in the menu (it reuses the saved translation). Anything you pass on the command line is not asked again; `-y` skips every question.

<p align="center"><img src="docs/screenshots/terminal.png" alt="The terminal asks what you want, then works" width="760"><br><sub>The terminal asks what you want, then works</sub></p>

```bash
./start.sh -y -t pt-br,fr --pages=1-5          # two languages, pages 1-5, no questions
./start.sh --learn-language                     # study edition: original + translation
./start.sh --md                                 # Markdown instead of PDF
./start.sh --ebook                             # EPUB e-book
./start.sh --compress 0.5                      # shrink the PDF result (0.5, 50 or 50%)
./pdf-compress.sh pdf/book.pdf -r 0.3          # only compress a PDF (pdf-compress.bat on Windows)
./start.sh --audio-only --audio kokoro --voice male   # audio with the male Kokoro voice (pm_alex)
./start.sh --audio-only --audio chatterbox     # most natural voice (GPU); ~7 GB, asks before downloading
./start.sh --summary --backend ollama           # chapter summaries (needs a chat model)
./start.sh --audio kokoro --audio-source both   # MP3 per chapter: original, then translation
./start.sh --audio piper --audio-only -y -t es  # only the audio
./start.sh --ocr                                # read pages that are only pictures (scans)
./start.sh --no-ocr                             # ignore the "this looks like a scan" warning
```

On Windows use `start.bat` instead of `./start.sh`.

**Scanned PDFs.** If the first three pages are only pictures (no text layer), PaperVox warns you before doing anything and asks whether to run **OCR**. In scripts (`-y`) it stops with a clear message until you pass `--ocr` (read them) or `--no-ocr` (ignore the warning and continue). In a normal book, a lone cover picture is left alone.


## Audio

| Engine | Size | Notes |
|---|---|---|
| **Piper** | ~63 MB per voice | Fast, runs well on the CPU. Voices: en, pt-br, pt-pt, es, fr |
| **Kokoro** | ~120 MB | More natural. Voices: en, pt-br, es, fr (pt-pt uses the Brazilian voice) |

Voices download once to `~/.cache/pdf-translate/audio`. Chapters come from the PDF bookmarks; the cover, credits, code, formulas,
URLs and citations like `[12]` are not read. No `ffmpeg` is needed.


## Under the hood — a mini article

<p align="center"><img src="docs/pipeline.svg" width="900" alt="The path of a document through PaperVox"></p>

A scientific paper is two things at once: **words** and a **drawing**. Translating the words is the easy part today; the hard part is
putting the new words back without wrecking the drawing: the figures, the columns, the tables, the links. PaperVox therefore treats a
PDF as a layout to preserve and a text to understand, and works in five steps.

**1 · Read and understand.** *PyMuPDF* returns every text block with its position, font, size and color. Many PDFs (converted ebooks, for
example) store each line as its own block, so consecutive lines are merged back into paragraphs; table rows are split into one block per
cell; list bullets (drawn dots, not text) are detected and tied to their item; links and their underlines are recorded. Pages that are only a picture (scans) are first read with OCR: a detection model finds each text line, a recognition model reads it, and the lines become the same blocks as a real text layer.

**2 · Translate.** Each paragraph is split into sentences and translated by the local **OPUS-MT** model of the language you chose (a Marian
Transformer run with PyTorch on CUDA, Apple MPS or the CPU). The language decides the model (en→pt, en→es, en→fr) and, for Portuguese, a
target token that separates Brazil (`>>pob<<`) from Portugal (`>>por<<`). URLs, e-mails and code never reach the translator. Optionally, a
chat model (Ollama or Claude) translates a whole page using the start of the paper as context. Results are cached per file, language and
model, so an interrupted run resumes where it stopped.

**3 · Put it back (PDF).** The old text is erased with PDF redaction set not to touch pictures or vector graphics. A small layout engine
measures how many lines each translation needs with the real font metrics (the bundled Liberation fonts) and writes it at the original
size; when the text grows, the blocks below are pushed down, never over a picture or a rule. Bullets are redrawn beside their item, links
are recreated over the translated words, and the title, bookmarks and metadata are translated too.

**4 · Study edition and Markdown.** The same elements become a Markdown document: headings detected by font size, lists, code, pictures
exported as PNG and links as `[text](url)`. In the study edition every original paragraph is followed by its translation (`[pt-br] …`,
`#333333`) and the result is rendered to a flowing PDF with PyMuPDF's *Story* (HTML to PDF). The cover is copied untouched from the
original, with a black strip on top.

**5 · Summaries and audio.** Summaries read the **original** text with a chat model: chapters come from the PDF bookmarks, each chapter is
summarized (long ones in chunks, then merged, a map-reduce) and an overview is written from the chapter summaries. Audio splits each chapter
into short sentences, speaks them with **Piper** or **Kokoro** (one voice per language; in "both" mode the English voice reads the original
and the target-language voice the translation), evens out the loudness and encodes one 64 kbps MP3 per chapter, with tags.

### The path, feature by feature

| Feature | Path | Models | Main libraries | Output |
|---|---|---|---|---|
| Scanned PDF | OCR (detect lines → read → re-read weak lines) → blocks → the same path; the old pixels are painted over with the paper color | PaddleOCR PP-OCRv6 | rapidocr, onnxruntime, opencv | same as the feature chosen |
| Translated PDF | read → merge lines → translate → erase old text → layout → relink | OPUS-MT | PyMuPDF, transformers, PyTorch | PDF |
| Language choice | menu or `-t` picks the model, the Portuguese variant token and the voice | OPUS-MT en→pt / es / fr | transformers | – |
| Study edition | read → translate → original + translation → HTML → *Story* → PDF (cover copied) | OPUS-MT | PyMuPDF, transformers | PDF or `.md` |
| Markdown | read → translate → headings, lists, pictures → `.md` | OPUS-MT | PyMuPDF | `.md` |
| Summary | read (original) → chapters → chat model per chapter → overview | Ollama chat model or Claude | `urllib` (Ollama), `anthropic` | PDF or `.md` |
| Audio | read → (translate) → chapters → sentences → voice → loudness → MP3 | Piper or Kokoro (+ OPUS-MT) | piper-tts, kokoro-onnx, onnxruntime, numpy, lameenc, mutagen | MP3 per chapter |


### Python libraries

| Library | What it does here |
|---|---|
| `pymupdf` | reads and rewrites PDFs: text blocks, fonts, links, drawings, redaction, drawing text, *Story* (HTML → PDF), page copying |
| `torch`, `transformers` | run the Marian translation models |
| `sentencepiece`, `sacremoses` | tokenization for the Marian models |
| `anthropic` | Claude backend (optional) |
| `piper-tts`, `onnxruntime` | Piper voices |
| `kokoro-onnx` (+ `espeakng-loader`, `phonemizer-fork`) | Kokoro voices |
| `rapidocr`, `opencv-python-headless` | OCR for scanned pages (PaddleOCR models through ONNX) |
| `numpy` | audio arrays: resampling and loudness |
| `lameenc`, `mutagen` | MP3 encoding and ID3 tags |
| `tqdm` | progress bars |
| standard library | `urllib` (Ollama and downloads), `difflib` (matching links to words), `json`/`hashlib` (cache), `re` |

Nothing heavy lives in the project folder: models and voices are downloaded once, only for what you use.


## Platform support

| | Linux | macOS | Windows 10/11 |
|---|---|---|---|
| Status | developed and tested (Ubuntu) | expected to work, **not tested yet** | expected to work, **not tested yet** |
| Scripts | `install.sh`, `start.sh` | same | `install.bat`, `start.bat` |
| Acceleration | NVIDIA GPU (CUDA) or CPU | Apple Silicon GPU (MPS) or CPU | NVIDIA GPU (`install.bat gpu`) or CPU |
| Fonts | bundled (Liberation) | bundled | bundled |

- Needs **Python 3.10 – 3.13** (3.12 is the safest choice for PyTorch).
- The fonts, UTF-8 handling and the voice engines are cross-platform by design (no `ffmpeg`, no system packages).
- On Windows, the default PyTorch wheel from PyPI is CPU-only: use `install.bat gpu` for an NVIDIA card (`install.bat` alone also detects it through `nvidia-smi`). With an older NVIDIA driver, run `set PAPERVOX_TORCH_INDEX=https://download.pytorch.org/whl/cu126` first. To check: `.venv\Scripts\python.exe -c "import torch; print(torch.cuda.is_available())"` should print `True`.
- If something fails on macOS or Windows, please open an issue with the error text.


## Good to know

- Scanned PDFs (pictures only) are read with `--ocr`. OCR is very good on clean printed text; photos of pages, handwriting and heavy noise are harder, so check those pages.
- Portuguese is ~15% longer than English: by default the font size never changes and the following text is pushed down;
  `--page-adapt` shrinks the font instead.
- The local translator works sentence by sentence and can pick the wrong sense of a word. For jargon-heavy texts, try
  `--backend ollama` or `--backend claude`. Always review: this is a study aid, not a certified translation.


## AI in this project

- **AI inside PaperVox:** neural networks do the heavy work, all run on your machine: OPUS-MT (translation), Piper and Kokoro (voices), RapidOCR (scans) and, optionally, an Ollama or Claude chat model for context-aware translation and summaries. Details in [Models used](#models-used-at-a-glance).
- **AI-assisted development:** this project was written with the help of AI coding assistants (Claude, by Anthropic), with the code reviewed and tested by the author.
- **Limits:** AI translations and summaries can be wrong. Treat the output as a study aid and check important passages against the original.

## Intended use and copyright

PaperVox is meant **only for personal study of scientific articles**: reading, understanding and listening to texts.

- **Allowed** only with **authorization** from the rights holder, for works in the **public domain**, or under a **license that
  permits** translation and adaptation (for example Creative Commons BY or BY-NC, observing their conditions; BY-ND does not allow sharing
  adaptations). Free access on the internet does not mean the work is free to translate or share.
- Do not publish, share, distribute or sell the generated PDFs, Markdown files, e-books (EPUB), summaries or audio of works you have no right to use.
- It is not meant for books or other kinds of works.
- **The author takes no responsibility for how the tool is used.** The author does not host, supply or encourage the use of protected
  content. Each user answers for their own use and for the laws of their country.
- These are the author's terms of use for the tool, in addition to the MIT License of the code. The software is provided "as is", without
  warranty of any kind.

## Privacy

Translation, summaries and audio run **locally** unless you choose Claude. `.gitignore` excludes every `*.pdf` and `*.mp3`, so your
documents are never committed.

## License

The MIT License. See [LICENSE](LICENSE).

Third-party software and models keep their own licenses (for example PyMuPDF is AGPL-3.0, Piper is GPL-3.0, Kokoro is Apache-2.0, the
OPUS-MT models are CC-BY-4.0 and the bundled Liberation fonts are SIL OFL). Check them before redistributing this project together with
its dependencies.

Full list with versions and links: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Author

<table>
  <tr>
    <td>
      <img src="https://github.com/natancabral.png?s=100" width="100"/>
    </td>
    <td>
      Natan Cabral<br />
      <a href="mailto:natancabral@hotmail.com">natancabral@hotmail.com</a><br />
      <a href="https://github.com/natancabral/">https://github.com/natancabral/</a>
    </td>
  </tr>
</table>

> **Notice:** this is an independent project, **not affiliated with** the authors of the models and libraries it uses (Helsinki-NLP, Piper, Kokoro, PyMuPDF, Ollama, Anthropic). Each one has its own license.
