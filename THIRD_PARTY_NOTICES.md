# Third-party notices

PaperVox's own code is under the [MIT License](LICENSE). It depends on third-party libraries, models, voices and fonts that
keep **their own licenses**. This file lists them. It is informational, **not legal advice**: before redistributing PaperVox
(an installer, an executable, a Docker image, a web service) read each license and comply with it.

The library licenses below were read from the metadata of the packages installed in `.venv` (versions in the second column) and
cross-checked with `pip-licenses`, which also covers the indirect dependencies (see the section further down).
Model and voice licenses were read from their model cards. Items marked *(check)* could not be confirmed automatically.

## What triggers obligations

| Situation | What it means |
|---|---|
| Using PaperVox yourself, installing the libraries with `pip` | No redistribution: the licenses below are simply accepted when you install each package. |
| Publishing this source repository (no libraries, no models inside) | Only PaperVox's own MIT code and the bundled fonts are redistributed. |
| **Bundling** the libraries or models (installer, `.exe`, Docker image) | You redistribute them: the copyleft licenses (AGPL, GPL, LGPL) and the attribution licenses (CC-BY) apply to you. |
| **Offering PaperVox as an online service** | PyMuPDF is AGPL-3.0: the AGPL requires offering the source code of the whole service to its users, unless you buy a commercial license. |
| Commercial use | Check every item marked *non-commercial* or *copyleft*, and the voice licenses. |

## Python libraries

| Package | Version tested | License | Notes |
|---|---|---|---|
| [PyMuPDF](https://pymupdf.readthedocs.io/) (`pymupdf`) | 2.2 | **AGPL-3.0** or Artifex Commercial License | Strong copyleft; see the table above. A commercial license is sold by [Artifex](https://artifex.com/). |
| [piper-tts](https://github.com/OHF-voice/piper1-gpl) | 1.8.0 | **GPL-3.0-or-later** | Copyleft |
| [mutagen](https://mutagen.readthedocs.io/) | 1.48.1 | **GPL-2.0-or-later** | Copyleft |
| [lameenc](https://github.com/chrisstaite/lameenc) | 1.9.0 | **LGPL-3.0-or-later** | Wraps the LAME encoder |
| [phonemizer-fork](https://github.com/thewh1teagle/phonemizer) | 3.3.1 | **GPL-3.0-or-later** | Installed with `kokoro-onnx` |
| [espeakng-loader](https://github.com/thewh1teagle/espeakng-loader) | 0.2.4 | MIT (the loader itself) | The package ships the **eSpeak NG** library and data, which are **GPL-3.0** upstream *(not declared in the package metadata)* |
| [pymupdf4llm](https://pypi.org/project/pymupdf4llm/), [pymupdf_layout](https://pypi.org/project/pymupdf-layout/) | 2.2 | *(check)* — no license in the package metadata | Installed automatically as dependencies of PyMuPDF 2.2. PaperVox does **not** import them. Read the Artifex terms before redistributing, or pin an older `pymupdf` |
| [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx) | 0.4.7 | MIT | |
| [onnxruntime](https://onnxruntime.ai/) | 1.32.0 | MIT | |
| [PyTorch](https://pytorch.org/) (`torch`) | 2.15.0 | BSD-3-Clause and others (Apache-2.0, MIT, Zlib…) | |
| [Transformers](https://github.com/huggingface/transformers) | 5.24.1 | Apache-2.0 | |
| [SentencePiece](https://github.com/google/sentencepiece) | 0.2.3 | Apache-2.0 | |
| [SacreMoses](https://github.com/hplt-project/sacremoses) | 0.2.0 | MIT | |
| [anthropic](https://github.com/anthropics/anthropic-sdk-python) | 2.14.0 | Apache-2.0 | Optional backend |
| [RapidOCR](https://rapidai.github.io/RapidOCRDocs) | 3.10.0 | Apache-2.0 | |
| [opencv-python-headless](https://github.com/opencv/opencv-python) | 5.1.0.95 | Apache-2.0 (wheels also include LGPL/other components of OpenCV's dependencies) | |
| [NumPy](https://numpy.org/) | 2.5.5 | BSD-3-Clause and others | |
| [tqdm](https://tqdm.github.io/) | 4.70.1 | MPL-2.0 and MIT | |

## Indirect dependencies (from `pip-licenses`)

Installed automatically by the libraries above. Grouped by license family.

| License family | Packages |
|---|---|
| Permissive (MIT, BSD, Apache-2.0, ISC, PSF) | protobuf, requests, urllib3, idna, huggingface_hub, safetensors, tokenizers, hf-xet, regex, packaging, Jinja2, MarkupSafe, sympy, mpmath, networkx, fsspec, filelock, joblib, click, rich, typer, pydantic, anyio, httpx2, h11, PyYAML, fonttools, shapely, soundfile, pillow (MIT-CMU), cffi, psutil, triton, and others of the same kind |
| Weak copyleft (MPL-2.0) | **certifi**, **tqdm** (MPL-2.0 and MIT): file-level copyleft, only matters if you modify and redistribute these files |
| Weak copyleft (LGPL-3.0) | **lameenc** |
| Strong copyleft (GPL, AGPL) | **PyMuPDF** (AGPL-3.0), **piper-tts** (GPL-3.0), **phonemizer-fork** (GPL-3.0), **mutagen** (GPL-2.0+) |
| **NVIDIA proprietary** | `nvidia-*`, `cuda-toolkit`, `cuda-bindings`, `nvidia-cusparselt`: the CUDA libraries that PyTorch installs on Linux/Windows with an NVIDIA GPU. They are governed by NVIDIA's license and are **not open source**; fine to install for your own use, but check NVIDIA's terms before bundling them in an installer or image |
| Development only | [resvg-py](https://resvg-py.readthedocs.io/) (MIT), used only by `assets/make_logo.py`; not needed to run PaperVox |

The full list can be reproduced with:

```bash
pip install pip-licenses
pip-licenses --format=markdown --with-urls --order=license
```

## Models (downloaded on first use, never stored in this repository)

| Model | Used for | License |
|---|---|---|
| [Helsinki-NLP/opus-mt-tc-big-en-pt](https://huggingface.co/Helsinki-NLP/opus-mt-tc-big-en-pt), `-es`, `-fr` | Translation | **CC-BY-4.0** (attribution required) |
| [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) v1.0 | Voice | Apache-2.0 |
| PaddleOCR PP-OCR models (through RapidOCR) | OCR of scanned PDFs | Apache-2.0 *(check)* |
| [Qwen2.5-7B-Instruct](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct) (default Ollama model) | Optional translation and summaries | Apache-2.0 (other Qwen sizes may differ) |
| Claude (Anthropic API) | Optional translation and summaries | [Anthropic's terms](https://www.anthropic.com/legal) |

## Piper voices (downloaded on first use)

Source: [rhasspy/piper-voices](https://huggingface.co/rhasspy/piper-voices). Each voice has its own dataset license.

| Voice | Language | Dataset license |
|---|---|---|
| `en_US-lessac-medium` | English | **Lessac Technologies / Blizzard 2013 license**: a custom license, [read it here](https://www.cstr.ed.ac.uk/projects/blizzard/2013/lessac_blizzard2013/license.html) before commercial use |
| `pt_BR-faber-medium` | Portuguese (Brazil) | CC0 |
| `pt_PT-tugão-medium` | Portuguese (Portugal) | CC0 |
| `es_ES-davefx-medium` | Spanish | CC0 |
| `fr_FR-siwis-medium` | French | **CC-BY-4.0** (attribution: SIWIS database, University of Edinburgh) |

## Fonts (included in `fonts/`)

[Liberation Fonts](https://github.com/liberationfonts), SIL Open Font License 1.1. The license text is in
[fonts/LICENSE-Liberation.txt](fonts/LICENSE-Liberation.txt) and must stay with the fonts if you redistribute them.

## Logo

The wordmark in `assets/` is drawn from the outlines of DejaVu Serif (Bitstream Vera / DejaVu license, permissive).
`assets/make_logo.py` regenerates it.

## Not affiliated

PaperVox is an independent project. It is **not affiliated with, endorsed by or sponsored by** Helsinki-NLP, the Piper and
Kokoro projects, Artifex (PyMuPDF), Ollama, Alibaba (Qwen), Anthropic or any other author listed here.
