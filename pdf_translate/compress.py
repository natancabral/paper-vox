"""Shrinks a PDF: pictures are downsampled and recompressed, fonts subset, unused objects dropped.
Standalone: python -m pdf_translate.compress [files.pdf] [-r 0.5] [-o folder]"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from tqdm import tqdm

from .extract import fitz

ROOT = Path(__file__).resolve().parent.parent
MIN_IMAGE_BYTES = 8 * 1024  # smaller pictures are not worth recompressing


def parse_ratio(v: str) -> float:
    """'0.5', '50' and '50%' all mean: the file should end up at about half of its size."""
    s = v.strip().rstrip("%").replace(",", ".")
    try:
        x = float(s)
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected a number such as 0.5 or 50, got '{v}'")
    if v.strip().endswith("%") or x > 1:
        x /= 100
    if not 0 < x <= 1:
        raise argparse.ArgumentTypeError(f"'{v}' is out of range: use 0.1 to 1 (or 10 to 100)")
    return x


def settings(ratio: float) -> tuple[int, int]:
    """(maximum picture resolution in dpi, JPEG quality): smaller ratio = lower resolution and quality."""
    dpi = int(max(72, min(220, 300 * ratio)))
    quality = int(max(30, min(85, 30 + 70 * ratio)))
    return dpi, quality


def _shrink_image(doc, page, xref: int, max_dpi: int, quality: int) -> bool:
    info = doc.extract_image(xref)
    if not info or info.get("smask") or len(info["image"]) < MIN_IMAGE_BYTES:
        return False  # transparency masks are left alone
    pix = fitz.Pixmap(doc, xref)
    if pix.alpha:
        return False
    if pix.colorspace is None or pix.colorspace.n not in (1, 3):
        pix = fitz.Pixmap(fitz.csRGB, pix)  # CMYK and friends
    rects = page.get_image_rects(xref)
    if rects:
        inches = max(max(r.width, r.height) for r in rects) / 72
        dpi = max(pix.width, pix.height) / inches if inches > 0 else 0
        if dpi > max_dpi:
            scale = max_dpi / dpi
            pix = fitz.Pixmap(pix, max(1, int(pix.width * scale)), max(1, int(pix.height * scale)), None)
    data = pix.tobytes("jpeg", jpg_quality=quality)
    if len(data) >= len(info["image"]) * 0.95:
        return False
    page.replace_image(xref, stream=data)
    return True


def compress_pdf(src: Path, dst: Path, ratio: float) -> tuple[int, int]:
    """Writes the compressed copy of src to dst (they may be the same file). Returns (size before, size after)."""
    before = src.stat().st_size
    max_dpi, quality = settings(ratio)
    doc = fitz.open(src)
    done: set[int] = set()
    for page in tqdm(doc, desc="Compressing", unit="page", total=len(doc)):
        for img in page.get_images(full=True):
            xref = img[0]
            if xref in done:
                continue
            done.add(xref)
            try:
                _shrink_image(doc, page, xref, max_dpi, quality)
            except Exception:  # a picture that cannot be re-encoded stays as it is
                pass
    try:
        doc.subset_fonts()
    except Exception:
        pass
    tmp = dst.with_name(dst.name + ".tmp")
    dst.parent.mkdir(parents=True, exist_ok=True)
    doc.save(tmp, garbage=4, deflate=True, deflate_images=True, deflate_fonts=True, clean=True)
    doc.close()
    after = tmp.stat().st_size
    if after >= before and src != dst:  # nothing gained: keep the original bytes
        tmp.unlink()
        dst.write_bytes(src.read_bytes())
        return before, before
    if after >= before:
        tmp.unlink()
        return before, before
    os.replace(tmp, dst)
    return before, after


def report(name: str, before: int, after: int) -> None:
    mb = lambda n: f"{n / 1048576:.1f} MB"
    pct = f"{after / before:.0%}" if before else "-"
    note = "" if after < before else " (no pictures to shrink; kept as it was)"
    print(f"✔ {name}: {mb(before)} → {mb(after)} ({pct} of the original){note}")


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(prog="pdf_translate.compress", description="Makes PDFs smaller.")
    ap.add_argument("files", nargs="*", type=Path, help="PDFs (default: all files in --pdf-dir)")
    ap.add_argument("--pdf-dir", type=Path, default=ROOT / "pdf")
    ap.add_argument("--out-dir", type=Path, default=ROOT / "output")
    ap.add_argument("-r", "--ratio", "--compress", dest="ratio", type=parse_ratio, default=None, metavar="N",
                    help="final size relative to the original: 0.5 or 50 (or 50%%) = half. Asked when omitted")
    ap.add_argument("--in-place", action="store_true", help="replace the files instead of writing to --out-dir")
    args = ap.parse_args()

    files = args.files or sorted(args.pdf_dir.glob("*.pdf"))
    if not files:
        raise SystemExit(f"No PDF found. Put files in {args.pdf_dir}/")
    ratio = args.ratio
    if ratio is None:
        while True:
            try:
                ans = input("Target size compared to the original, e.g. 0.5 or 50 for half [0.5]: ").strip() or "0.5"
            except EOFError:
                ans = "0.5"
            try:
                ratio = parse_ratio(ans)
                break
            except argparse.ArgumentTypeError as e:
                print(f"  {e}")
    for f in files:
        dst = f if args.in_place else args.out_dir / f"{f.stem} - compressed.pdf"
        before, after = compress_pdf(f, dst, ratio)
        report(dst.name, before, after)


if __name__ == "__main__":
    main()
