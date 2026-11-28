"""Audio: reads the document aloud, chapter by chapter, with a LOCAL text-to-speech model and writes one MP3 per chapter.

Engines (chosen in the terminal or with --audio piper|kokoro|chatterbox, --voice female|male):
  piper       fast (CPU), ~63 MB per voice, decent quality
  kokoro      more natural, ~120 MB (int8 model + voices), CPU via ONNX
  chatterbox  the most natural and expressive (GPU); ~7 GB, installed in its own environment only after you agree
Voices are downloaded on first use to ~/.cache/pdf-translate/audio.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import urllib.parse
import wave
import urllib.request
from pathlib import Path

import numpy as np
from tqdm import tqdm

CACHE_DIR = Path.home() / ".cache" / "pdf-translate" / "audio"

# language code -> Piper voice (folder on huggingface.co/rhasspy/piper-voices, voice name)
PIPER_VOICES = {
    "en": ("en/en_US/lessac/medium", "en_US-lessac-medium"),
    "pt-br": ("pt/pt_BR/faber/medium", "pt_BR-faber-medium"),
    "pt-pt": ("pt/pt_PT/tugão/medium", "pt_PT-tugão-medium"),
    "es": ("es/es_ES/davefx/medium", "es_ES-davefx-medium"),
    "fr": ("fr/fr_FR/siwis/medium", "fr_FR-siwis-medium"),
}
PIPER_BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main/"

# language code -> ({voice gender: Kokoro voice}, espeak language used for phonemes)
KOKORO_VOICES = {
    "en": ({"female": "af_heart", "male": "am_michael"}, "en-us"),
    "pt-br": ({"female": "pf_dora", "male": "pm_alex"}, "pt-br"),
    "pt-pt": ({"female": "pf_dora", "male": "pm_alex"}, "pt-br"),  # no European Portuguese voice: the Brazilian one is used
    "es": ({"female": "ef_dora", "male": "em_alex"}, "es"),
    "fr": ({"female": "ff_siwis", "male": "ff_siwis"}, "fr-fr"),  # Kokoro has only a female French voice
}
KOKORO_BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
KOKORO_FILES = ("kokoro-v1.0.int8.onnx", "voices-v1.0.bin")


def _download(url: str, dest: Path) -> Path:
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(url, timeout=60) as r, open(tmp, "wb") as f:
        total = int(r.headers.get("Content-Length", 0)) or None
        with tqdm(total=total, unit="B", unit_scale=True, desc=f"Downloading {dest.name}") as bar:
            while chunk := r.read(1 << 20):
                f.write(chunk)
                bar.update(len(chunk))
    tmp.rename(dest)
    return dest


class PiperEngine:
    name = "piper"

    def __init__(self, voice: str = "female"):  # one voice per language: the gender is not chosen
        try:
            from piper import PiperVoice
        except ImportError:
            raise SystemExit("Piper is not installed: pip install piper-tts")
        self.PiperVoice, self.voices = PiperVoice, {}

    def _voice(self, lang: str):
        if lang not in self.voices:
            folder, name = PIPER_VOICES[lang]
            files = []
            for ext in (".onnx", ".onnx.json"):
                url = PIPER_BASE + urllib.parse.quote(f"{folder}/{name}{ext}")
                files.append(_download(url, CACHE_DIR / "piper" / f"{name}{ext}"))
            self.voices[lang] = self.PiperVoice.load(files[0], config_path=files[1])
        return self.voices[lang]

    def say(self, text: str, lang: str) -> tuple[np.ndarray, int]:
        voice = self._voice(lang)
        parts = [c.audio_int16_array for c in voice.synthesize(text)]
        audio = np.concatenate(parts) if parts else np.zeros(0, dtype=np.int16)
        return audio, voice.config.sample_rate


class KokoroEngine:
    name = "kokoro"
    speed = 0.92  # a little slower than 1.0 sounds less hurried and less robotic
    chunk = 380   # sentences are joined up to this length: the model gets context and keeps the intonation flowing

    def __init__(self, voice: str = "female"):
        self.gender = voice
        try:
            from kokoro_onnx import Kokoro
        except ImportError:
            raise SystemExit("Kokoro is not installed: pip install kokoro-onnx")
        model, voices = (_download(KOKORO_BASE + f, CACHE_DIR / "kokoro" / f) for f in KOKORO_FILES)
        self.k = Kokoro(str(model), str(voices))

    def say(self, text: str, lang: str) -> tuple[np.ndarray, int]:
        voices, espeak = KOKORO_VOICES[lang]
        voice = voices.get(self.gender, voices["female"])
        samples, rate = self.k.create(text, voice=voice, speed=self.speed, lang=espeak)
        return (np.clip(samples, -1, 1) * 32767).astype(np.int16), rate


# ------------------------------------------------------------------ Chatterbox (own environment, installed on request)

ROOT = Path(__file__).resolve().parent.parent
CHATTERBOX_VENV = ROOT / ".venv-chatterbox"
CHATTERBOX_PACKAGE = "chatterbox-tts==0.1.7"
CHATTERBOX_PACKAGES_GB = 4.0  # torch with CUDA and the other Python packages
CHATTERBOX_MODEL_GB = 3.1     # ResembleAI/chatterbox multilingual weights (Hugging Face cache)
CHATTERBOX_LANGS = {"en": "en", "pt-br": "pt", "pt-pt": "pt", "es": "es", "fr": "fr"}
# a short sample read by Kokoro gives Chatterbox the voice (female/male) and the accent of each language
REFERENCE_TEXT = {
    "en": "Hello! This is a short sample, read calmly and naturally. It only serves as a reference for the voice.",
    "pt-br": "Olá! Este é um pequeno trecho de exemplo, lido com calma e naturalidade. Ele serve apenas de referência para a voz.",
    "pt-pt": "Olá! Este é um pequeno trecho de exemplo, lido com calma e naturalidade. Ele serve apenas de referência para a voz.",
    "es": "¡Hola! Este es un pequeño fragmento de ejemplo, leído con calma y naturalidad. Solo sirve como referencia para la voz.",
    "fr": "Bonjour ! Voici un court extrait, lu calmement et naturellement. Il sert seulement de référence pour la voix.",
}


def _venv_python(venv: Path) -> Path:
    return venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def _hf_hub() -> Path:
    if os.environ.get("HF_HUB_CACHE"):
        return Path(os.environ["HF_HUB_CACHE"])
    return Path(os.environ.get("HF_HOME") or Path.home() / ".cache" / "huggingface") / "hub"


def chatterbox_missing() -> tuple[float, float]:
    """(GB of Python packages, GB of model) that still have to be downloaded; (0, 0) when ready."""
    packages = 0.0 if (CHATTERBOX_VENV / ".installed").exists() else CHATTERBOX_PACKAGES_GB
    model_dir = _hf_hub() / "models--ResembleAI--chatterbox"
    model = 0.0 if any(model_dir.glob("snapshots/*/t3_*.safetensors")) else CHATTERBOX_MODEL_GB
    return packages, model


def chatterbox_download_ok(interactive: bool) -> bool:
    """Says what Chatterbox still needs to download and, in the terminal, asks first. Nothing is downloaded here."""
    packages, model = chatterbox_missing()
    if not packages and not model:
        return True
    free = min(shutil.disk_usage(p).free for p in (ROOT, _hf_hub().parent if _hf_hub().parent.exists() else Path.home()))
    print(f"\nChatterbox is not downloaded yet. First use downloads about {packages + model:.1f} GB:")
    if packages:
        print(f"  - Python packages (torch with CUDA, ...): ~{packages:.0f} GB, into {CHATTERBOX_VENV.name}/")
    if model:
        print(f"  - the voice model: ~{model:.1f} GB, into {_hf_hub()}")
    print(f"  Free disk space: {free / 1e9:.1f} GB. It runs on the GPU (NVIDIA); on the CPU it is very slow.")
    if free / 1e9 < packages + model + 1:
        print("  warning: there is probably not enough free space.")
    if not interactive:
        print("  (--audio chatterbox was given: downloading.)")
        return True
    try:
        ans = input("Download it now? [y/N]: ").strip().lower()
    except EOFError:
        ans = ""
    return ans.startswith(("y", "s"))


def _install_chatterbox() -> Path:
    """Its own environment, so its pinned packages never change the ones used for translation."""
    py = _venv_python(CHATTERBOX_VENV)
    if (CHATTERBOX_VENV / ".installed").exists():
        return py
    print(f"Installing Chatterbox into {CHATTERBOX_VENV.name}/ (one time) ...")
    base = getattr(sys, "_base_executable", None) or sys.executable
    if not py.exists():
        subprocess.run([base, "-m", "venv", str(CHATTERBOX_VENV)], check=True)
    pip = [str(py), "-m", "pip", "install", "--upgrade"]
    subprocess.run(pip + ["pip"], check=True)
    if os.name == "nt" and shutil.which("nvidia-smi"):  # on Windows the default torch is CPU-only
        subprocess.run(pip + ["torch", "torchaudio", "--index-url", "https://download.pytorch.org/whl/cu128"], check=True)
    torch_pins = [] if os.name == "nt" else ["torch~=2.11.0", "torchaudio~=2.11.0"]  # a torch/torchaudio pair built together
    if subprocess.run(pip + [CHATTERBOX_PACKAGE] + torch_pins).returncode != 0:
        raise SystemExit(f"Could not install Chatterbox. Delete {CHATTERBOX_VENV.name}/ to try again from scratch.")
    (CHATTERBOX_VENV / ".installed").write_text(CHATTERBOX_PACKAGE, encoding="utf-8")
    return py


class ChatterboxEngine:
    """Runs in its own Python (.venv-chatterbox) through a small worker process; the voice comes from a Kokoro sample."""
    name = "chatterbox"
    chunk = 300  # Chatterbox keeps a good intonation up to about this length

    def __init__(self, voice: str = "female"):
        py = _install_chatterbox()
        worker = Path(__file__).with_name("chatterbox_worker.py")
        print("Loading Chatterbox (the first time the model is downloaded) ...")
        self.proc = subprocess.Popen([str(py), "-I", str(worker)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     text=True, encoding="utf-8", bufsize=1)
        reply = self._read()
        if "error" in reply:
            raise SystemExit(f"Chatterbox could not start: {reply['error']}")
        self.gender, self.refs, self.kokoro = voice, {}, None
        self.tmp = CACHE_DIR / "chatterbox"
        self.tmp.mkdir(parents=True, exist_ok=True)

    def _read(self) -> dict:
        line = self.proc.stdout.readline()
        if not line:
            raise SystemExit("Chatterbox stopped unexpectedly (see the messages above).")
        return json.loads(line)

    def _reference(self, lang: str) -> str:
        if lang not in self.refs:
            path = self.tmp / f"reference-{lang}-{self.gender}.wav"
            if not path.exists():
                self.kokoro = self.kokoro or KokoroEngine(self.gender)
                audio, rate = self.kokoro.say(REFERENCE_TEXT[lang], lang)
                with wave.open(str(path), "wb") as w:
                    w.setnchannels(1)
                    w.setsampwidth(2)
                    w.setframerate(rate)
                    w.writeframes(audio.tobytes())
            self.refs[lang] = str(path)
        return self.refs[lang]

    def say(self, text: str, lang: str) -> tuple[np.ndarray, int]:
        out = self.tmp / "piece.raw"
        self.proc.stdin.write(json.dumps({"text": text, "lang": CHATTERBOX_LANGS[lang], "ref": self._reference(lang),
                                          "out": str(out)}) + "\n")
        self.proc.stdin.flush()
        reply = self._read()
        if "error" in reply:
            raise RuntimeError(reply["error"])
        return np.fromfile(out, dtype=np.int16), reply["sr"]

    def __del__(self):
        proc = getattr(self, "proc", None)
        if proc and proc.poll() is None:
            proc.stdin.close()
            proc.wait(timeout=30)


ENGINES = {"piper": PiperEngine, "kokoro": KokoroEngine, "chatterbox": ChatterboxEngine}


# ------------------------------------------------------------------ text preparation

URL_RE = re.compile(r"https?://\S+|www\.\S+|\b[\w.+-]+@[\w-]+\.[\w.-]+")
CITE_RE = re.compile(r"\[\d+(?:[,–-]\s*\d+)*\]")


def speakable(text: str) -> str:
    """Removes what sounds bad when read aloud: URLs, e-mails, [12] citations, markdown marks."""
    t = URL_RE.sub("", text)
    t = CITE_RE.sub("", t)
    t = re.sub(r"[*_`#>]+", "", t)
    t = re.sub(r"\(\s*\)", "", t)
    return re.sub(r"\s+", " ", t).strip()


def sentences(text: str, limit: int = 260, join: int = 0) -> list[str]:
    """Short pieces: TTS models handle sentences better than whole paragraphs.
    join > 0 glues consecutive sentences back together up to that length (smoother intonation on engines that cope)."""
    from .backends import split_sentences

    out: list[str] = []
    for s in split_sentences(text):
        while len(s) > limit:
            cut = max(s.rfind(", ", 0, limit), s.rfind("; ", 0, limit), s.rfind(" ", 0, limit))
            cut = cut if cut > 40 else limit
            out.append(s[:cut + 1].strip())
            s = s[cut + 1:].strip()
        if s:
            out.append(s)
    out = [x for x in out if re.search(r"\w", x)]
    if join:
        merged: list[str] = []
        for x in out:
            if merged and len(merged[-1]) + 1 + len(x) <= join:
                merged[-1] += " " + x
            else:
                merged.append(x)
        out = merged
    return out


def segments(elems: list[dict], source: str, target: str, src_lang: str = "en") -> list[tuple[str, str, float]]:
    """[(text, voice language, pause after in seconds)] for one chapter.
    source: 'translation', 'original' or 'both' (original first, then its translation)."""
    out: list[tuple[str, str, float]] = []
    for e in elems:
        if e["kind"] in ("code", "img"):
            continue
        pause = 1.0 if e["kind"] == "h" else 0.25 if e["kind"] == "li" else 0.5
        original, translated = e["text"], e.get("tr", "")
        if source == "original":
            parts = [(original, src_lang)]
        elif source == "translation":  # blocks that were not translated (names, short labels) are read as they are
            parts = [(translated, target)] if translated else [(original, src_lang)]
        else:
            parts = [(original, src_lang)] + ([(translated, target)] if translated else [])
        for text, lang in parts:
            text = speakable(text)
            if re.search(r"[^\W\d_]{2,}", text):
                out.append((text, lang, pause))
    return out


# ------------------------------------------------------------------ rendering

def _resample(a: np.ndarray, src: int, dst: int) -> np.ndarray:
    if src == dst or len(a) == 0:
        return a
    n = int(len(a) * dst / src)
    return np.interp(np.linspace(0, len(a) - 1, n), np.arange(len(a)), a).astype(np.int16)


def synthesize_chapter(engine, segs: list[tuple[str, str, float]], desc: str, rate: int = 24000) -> np.ndarray:
    chunks: list[np.ndarray] = []
    join = getattr(engine, "chunk", 0)
    total = sum(len(sentences(t, join=join)) for t, _, _ in segs)
    with tqdm(total=total, desc=desc, unit="sent", leave=False) as bar:
        for text, lang, pause in segs:
            for piece in sentences(text, join=join):
                try:
                    audio, sr = engine.say(piece, lang)
                except Exception as exc:  # one bad sentence must not stop a whole chapter
                    tqdm.write(f"  skipped a sentence ({exc.__class__.__name__}): {piece[:50]}…")
                    bar.update(1)
                    continue
                chunks.append(_resample(audio, sr, rate))
                chunks.append(np.zeros(int(0.18 * rate), dtype=np.int16))
                bar.update(1)
            chunks.append(np.zeros(int(pause * rate), dtype=np.int16))
    return normalize(np.concatenate(chunks)) if chunks else np.zeros(0, dtype=np.int16)


def normalize(audio: np.ndarray, target_rms: float = 3500.0) -> np.ndarray:
    """Same loudness for every engine and chapter, without clipping."""
    a = audio.astype(np.float32)
    speech = a[np.abs(a) > 200]
    if len(speech) == 0:
        return audio
    gain = min(target_rms / float(np.sqrt((speech ** 2).mean())), 0.95 * 32767 / max(float(np.abs(a).max()), 1.0))
    return np.clip(a * gain, -32768, 32767).astype(np.int16)


def write_mp3(path: Path, audio: np.ndarray, rate: int, tags: dict) -> None:
    import lameenc

    enc = lameenc.Encoder()
    enc.set_bit_rate(64)
    enc.set_in_sample_rate(rate)
    enc.set_channels(1)
    enc.set_quality(2)
    path.write_bytes(bytes(enc.encode(audio.tobytes()) + enc.flush()))
    try:  # ID3 tags: title, album, track number
        from mutagen.id3 import ID3, TALB, TIT2, TPE1, TRCK

        t = ID3()
        t.add(TIT2(encoding=3, text=tags["title"]))
        t.add(TALB(encoding=3, text=tags["album"]))
        t.add(TRCK(encoding=3, text=str(tags["track"])))
        if tags.get("artist"):
            t.add(TPE1(encoding=3, text=tags["artist"]))
        t.save(path)
    except ImportError:
        pass


def safe_name(title: str) -> str:
    return re.sub(r"[^\w .,'()-]+", "", title).strip()[:80] or "chapter"
