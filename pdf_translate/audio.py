"""Audio: reads the document aloud, chapter by chapter, with a LOCAL text-to-speech model and writes one MP3 per chapter.

Engines (chosen in the terminal or with --audio piper|kokoro):
  piper   fast (CPU), ~63 MB per voice, decent quality
  kokoro  more natural, ~120 MB (int8 model + voices), CPU via ONNX
Voices are downloaded on first use to ~/.cache/pdf-translate/audio.
"""
from __future__ import annotations

import re
import urllib.parse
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

# language code -> (Kokoro voice, espeak language used for phonemes)
KOKORO_VOICES = {
    "en": ("af_heart", "en-us"),
    "pt-br": ("pf_dora", "pt-br"),
    "pt-pt": ("pf_dora", "pt-br"),  # Kokoro has no European Portuguese voice: Brazilian voice is used
    "es": ("ef_dora", "es"),
    "fr": ("ff_siwis", "fr-fr"),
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

    def __init__(self):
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

    def __init__(self):
        try:
            from kokoro_onnx import Kokoro
        except ImportError:
            raise SystemExit("Kokoro is not installed: pip install kokoro-onnx")
        model, voices = (_download(KOKORO_BASE + f, CACHE_DIR / "kokoro" / f) for f in KOKORO_FILES)
        self.k = Kokoro(str(model), str(voices))

    def say(self, text: str, lang: str) -> tuple[np.ndarray, int]:
        voice, espeak = KOKORO_VOICES[lang]
        samples, rate = self.k.create(text, voice=voice, speed=1.0, lang=espeak)
        return (np.clip(samples, -1, 1) * 32767).astype(np.int16), rate


ENGINES = {"piper": PiperEngine, "kokoro": KokoroEngine}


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


def sentences(text: str, limit: int = 260) -> list[str]:
    """Short pieces: TTS models handle sentences better than whole paragraphs."""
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
    return [x for x in out if re.search(r"\w", x)]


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
    total = sum(len(sentences(t)) for t, _, _ in segs)
    with tqdm(total=total, desc=desc, unit="sent", leave=False) as bar:
        for text, lang, pause in segs:
            for piece in sentences(text):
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
