"""Translation backends. All expose translate(texts, context) -> list of texts."""
from __future__ import annotations

import json
import os
import re
import urllib.request

LANGS = {
    "pt-br": "Brazilian Portuguese (pt-BR)",
    "es": "Spanish (neutral, international: avoid regionalisms)",
    "pt-pt": "European Portuguese (pt-PT)",
    "fr": "French",
}
# Menu shown by the CLI: code -> label
LANG_MENU = {
    "pt-br": "Português (Brasil)",
    "es": "Español (global)",
    "pt-pt": "Português (Portugal)",
    "fr": "Français",
}

# Local models (Marian/OPUS-MT, ~465 MB each, downloaded on first use): code -> (model, target-language token)
MARIAN = {
    "pt-br": ("Helsinki-NLP/opus-mt-tc-big-en-pt", ">>pob<<"),
    "pt-pt": ("Helsinki-NLP/opus-mt-tc-big-en-pt", ">>por<<"),  # same model as pt-br: no extra download
    "es": ("Helsinki-NLP/opus-mt-tc-big-en-es", ""),
    "fr": ("Helsinki-NLP/opus-mt-tc-big-en-fr", ""),
}

_ABBR = r"(?<!\bet al)(?<!\bFig)(?<!\bFigs)(?<!\bEq)(?<!\bEqs)(?<!\be\.g)(?<!\bi\.e)(?<!\bvs)(?<!\bcf)(?<!\bNo)(?<!\bDr)(?<!\bRef)"
SENT_RE = re.compile(_ABBR + r"(?<=[.!?])\s+(?=[A-Z\[(“\"])")


def split_sentences(text: str) -> list[str]:
    return [s for s in SENT_RE.split(text) if s.strip()] or [text]


class Backend:
    name = "base"
    supports_chat = False
    batchable = False  # True: translating many pages in one call is faster than page by page (local model)

    def translate(self, texts: list[str], context: str = "") -> list[str]:
        raise NotImplementedError


class DummyBackend(Backend):
    """Layout testing only: returns the (lengthened) original text, no translation."""

    name = "dummy"

    def translate(self, texts, context=""):
        return [t + " " + t[: max(1, len(t) // 5)] for t in texts]


_LOADED: dict = {}


class MarianBackend(Backend):
    """Local translation, works offline after the first download (~800 MB)."""

    def __init__(self, target: str, model: str | None = None, batch_size: int = 16):
        if target not in MARIAN:
            raise SystemExit(f"The 'marian' backend only supports {list(MARIAN)}. Use --backend ollama or claude for '{target}'.")
        import torch
        from transformers import MarianMTModel, MarianTokenizer

        default_model, self.prefix = MARIAN[target]
        name = model or default_model
        self.name = f"marian-{name.split('/')[-1]}"
        self.torch = torch
        mps = getattr(torch.backends, "mps", None)
        self.device = "cuda" if torch.cuda.is_available() else "mps" if (mps and mps.is_available()) else "cpu"
        if name not in _LOADED:  # pt-br and pt-pt share one model: load it once
            m = MarianMTModel.from_pretrained(name)
            if self.device == "cuda":
                m = m.half()  # fp16: ~2x faster, fits easily in 6 GB
            try:
                m = m.to(self.device).eval()
            except Exception:  # an unsupported accelerator must never stop the translation: fall back to the CPU
                self.device, m = "cpu", m.float().to("cpu").eval()
            _LOADED[name] = (MarianTokenizer.from_pretrained(name), m, self.device)
            print(f"Marian ({name}) running on {self.device}")
        self.tok, self.model, self.device = _LOADED[name]  # the device the model really ended up on
        self.batch_size = self._pick_batch(batch_size)

    batchable = True

    def _pick_batch(self, base: int) -> int:
        """Sentences per batch. Measured on a 6 GB laptop GPU: 16 is the fastest; 64 is ~40% slower and 128 ~80% slower
        (beam search saturates the card, and long batches add padding). A bigger card may like more: PAPERVOX_BATCH=N.
        _run halves the batch by itself if the GPU runs out of memory."""
        try:
            return max(1, int(os.environ.get("PAPERVOX_BATCH", "")))
        except ValueError:
            return base

    @staticmethod
    def _clean(src: str, tr: str) -> str:
        # on short titles the model sometimes returns "Original (Translation)": keep only the translation
        m = re.fullmatch(re.escape(src.strip()) + r"\s*\((.+)\)\s*", tr.strip(), re.S)
        return m.group(1) if m else tr

    def _run(self, sents: list[str]) -> list[str]:
        out = [""] * len(sents)
        order = sorted(range(len(sents)), key=lambda i: len(sents[i]))
        i = 0
        while i < len(order):
            idx = order[i : i + self.batch_size]
            try:
                enc = self.tok(
                    [f"{self.prefix} {sents[j]}".strip() for j in idx],
                    return_tensors="pt", padding=True, truncation=True, max_length=512,
                ).to(self.device)
                with self.torch.inference_mode():
                    gen = self.model.generate(**enc, num_beams=4, max_new_tokens=512, max_length=None)
            except self.torch.cuda.OutOfMemoryError:
                if self.device != "cuda" or self.batch_size <= 1:
                    raise
                self.torch.cuda.empty_cache()
                self.batch_size = max(1, self.batch_size // 2)  # not enough memory: smaller batches from now on
                continue
            for j, t in zip(idx, self.tok.batch_decode(gen, skip_special_tokens=True)):
                out[j] = self._clean(sents[j], t)
            i += len(idx)
        return out

    def translate(self, texts, context=""):
        parts = [split_sentences(t) for t in texts]
        flat = [s for p in parts for s in p]
        done = iter(self._run(flat))
        return [" ".join(next(done) for _ in p) for p in parts]


class LLMBackend(Backend):
    """Base for LLMs: translates a whole page per call, using document context."""

    def __init__(self, target: str):
        self.lang = LANGS.get(target, target)

    def _chat(self, system: str, user: str) -> str:
        raise NotImplementedError

    supports_chat = True

    def complete(self, system: str, user: str) -> str:
        """Free-form request (used for summaries)."""
        return self._chat(system, user).strip()

    def ensure_ready(self) -> None:
        pass

    def _system(self) -> str:
        return (
            f"You are an expert translator of scientific articles from English to {self.lang}. "
            "Translate so each paragraph reads naturally and makes sense in the context of the paper, "
            "using the correct technical terminology used by academics in that language. "
            "Keep unchanged: citation markers like [12] or (Silva et al., 2020), numbers, equations, "
            "math symbols, variable names, units, URLs, code, acronyms and proper nouns. "
            "Do not add explanations, notes or commentary."
        )

    def _one(self, text: str, context: str) -> str:
        user = (
            f"Context (beginning of the paper):\n{context}\n\n"
            f"Translate this fragment. Reply with ONLY the translation:\n{text}"
        )
        return self._chat(self._system(), user).strip()

    def _many(self, texts: list[str], context: str) -> list[str]:
        user = (
            f"Context (beginning of the paper):\n{context}\n\n"
            f"Below is a JSON array of {len(texts)} consecutive text fragments from one page of the paper. "
            "Neighbouring fragments are context for each other. Translate each fragment, keeping order "
            f"and count (do not merge or split). Reply with ONLY a JSON array of {len(texts)} strings.\n\n"
            + json.dumps(texts, ensure_ascii=False)
        )
        raw = self._chat(self._system(), user)
        a, b = raw.find("["), raw.rfind("]")
        data = json.loads(raw[a : b + 1])
        if not (isinstance(data, list) and len(data) == len(texts) and all(isinstance(x, str) for x in data)):
            raise ValueError("response not in expected format")
        return data

    def translate(self, texts, context=""):
        out: list[str] = []
        i = 0
        while i < len(texts):  # batches of ~6000 characters
            j, size = i, 0
            while j < len(texts) and (j == i or size + len(texts[j]) < 6000):
                size += len(texts[j])
                j += 1
            chunk = texts[i:j]
            try:
                out += self._many(chunk, context)
            except Exception:
                out += [self._one(t, context) for t in chunk]
            i = j
        return out


class OllamaBackend(LLMBackend):
    def __init__(self, target: str, model: str | None = None):
        super().__init__(target)
        self.model = model or "qwen2.5:7b"
        self.name = f"ollama-{self.model}"
        self.url = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
        if not self.url.startswith("http"):
            self.url = "http://" + self.url

    def ensure_ready(self):
        try:
            with urllib.request.urlopen(f"{self.url}/api/tags", timeout=10) as r:
                names = [m["name"] for m in json.load(r).get("models", [])]
        except Exception:
            raise SystemExit(f"Ollama was not found at {self.url}.\n"
                             "Summaries need a chat model. Options:\n"
                             f"  1) install Ollama (free, Linux/macOS/Windows): https://ollama.com , then run: ollama pull {self.model}\n"
                             "  2) use Claude instead: --backend claude (needs ANTHROPIC_API_KEY in .env)\n"
                             "If Ollama is installed, start it first (ollama serve).")
        if not any(n == self.model or n.split(":")[0] == self.model for n in names):
            raise SystemExit(f"Model '{self.model}' is not installed. Run: ollama pull {self.model}\n"
                             f"(installed: {', '.join(names) or 'none'})")

    def _chat(self, system, user):
        body = json.dumps({
            "model": self.model, "stream": False, "options": {"temperature": 0.2, "num_ctx": 16384},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }).encode()
        req = urllib.request.Request(f"{self.url}/api/chat", body, {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=600) as r:
            return json.load(r)["message"]["content"]


class ClaudeBackend(LLMBackend):
    def __init__(self, target: str, model: str | None = None):
        super().__init__(target)
        import anthropic

        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise SystemExit("Set ANTHROPIC_API_KEY (in the environment or in the .env file).")
        self.model = model or "claude-sonnet-5-5"
        self.name = f"claude-{self.model}"
        self.client = anthropic.Anthropic()

    def _chat(self, system, user):
        msg = self.client.messages.create(
            model=self.model, max_tokens=8192, system=system,
            messages=[{"role": "user", "content": user}],
        )
        return "".join(b.text for b in msg.content if b.type == "text")


def make_backend(kind: str, target: str, model: str | None) -> Backend:
    if kind == "marian":
        return MarianBackend(target, model)
    if kind == "ollama":
        return OllamaBackend(target, model)
    if kind == "claude":
        return ClaudeBackend(target, model)
    if kind == "dummy":
        return DummyBackend()
    raise SystemExit(f"Unknown backend: {kind}")
