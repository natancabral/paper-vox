#!/usr/bin/env python3
"""Builds the promo animation (LinkedIn-friendly 1080x1350, 4:5) from the sample PDFs.

    python assets/make_demo.py

Writes assets/linkedin.mp4 and assets/linkedin.gif (and refreshes docs/demo.gif for the README).
Needs pymupdf, Pillow and ffmpeg.
"""
import io
import math
import shutil
import subprocess
from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
EX = ROOT / "docs" / "examples"
FONT = ROOT / "fonts" / "LiberationSans-Regular.ttf"
FONT_B = ROOT / "fonts" / "LiberationSans-Bold.ttf"

W, H, FPS = 1080, 1350, 30
BG_TOP, BG_BOT = (15, 23, 42), (30, 27, 75)
ACCENT, TEXT, MUTED = (99, 102, 241), (241, 245, 249), (148, 163, 184)
PAGE_H = 930
PAGE_Y = 170


def font(size, bold=False):
    return ImageFont.truetype(str(FONT_B if bold else FONT), size)


def page_image(name):
    pix = pymupdf.open(EX / f"paper-vox-sample-{name}.pdf")[0].get_pixmap(dpi=170)
    img = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
    w = round(img.width * PAGE_H / img.height)
    return img.resize((w, PAGE_H), Image.LANCZOS)


def background():
    bg = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(bg)
    for y in range(H):
        t = y / H
        d.line((0, y, W, y), fill=tuple(round(a + (b - a) * t) for a, b in zip(BG_TOP, BG_BOT)))
    return bg


def centered(d, y, text, f, fill):
    w = d.textlength(text, font=f)
    d.text(((W - w) / 2, y), text, font=f, fill=fill)


def scene_frame(bg, page, label, sub=None):
    """Background + header + page with shadow + caption pill."""
    img = bg.copy()
    d = ImageDraw.Draw(img)
    centered(d, 58, "PaperVox", font(54, True), TEXT)
    centered(d, 122, "scientific papers in any language, and in audio", font(26), MUTED)
    x = (W - page.width) // 2
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rectangle((x + 8, PAGE_Y + 14, x + page.width + 8, PAGE_Y + PAGE_H + 14), fill=(0, 0, 0, 150))
    img.paste(shadow.filter(ImageFilter.GaussianBlur(18)), (0, 0), shadow.filter(ImageFilter.GaussianBlur(18)))
    img.paste(page, (x, PAGE_Y))
    if label:
        d = ImageDraw.Draw(img)
        f = font(34, True)
        w = d.textlength(label, font=f) + 70
        y = PAGE_Y + PAGE_H + 52
        d.rounded_rectangle(((W - w) / 2, y, (W + w) / 2, y + 66), radius=33, fill=ACCENT)
        centered(d, y + 14, label, f, (255, 255, 255))
        if sub:
            centered(d, y + 90, sub, font(26), MUTED)
    return img


def audio_overlay(base, p):
    """Audio player card over the bottom area; p in [0, 1] is the playback progress."""
    img = base.copy()
    d = ImageDraw.Draw(img)
    y0 = PAGE_Y + PAGE_H + 30
    d.rectangle((0, y0 - 10, W, H), fill=BG_BOT)
    d.rounded_rectangle((90, y0, W - 90, y0 + 190), radius=28, fill=(255, 255, 255))
    d.ellipse((120, y0 + 45, 220, y0 + 145), fill=ACCENT)
    d.polygon([(155, y0 + 68), (155, y0 + 122), (198, y0 + 95)], fill=(255, 255, 255))
    d.text((250, y0 + 28), "Chapter 1.mp3", font=font(32, True), fill=(15, 23, 42))
    d.text((250, y0 + 70), "one MP3 per chapter, local voice", font=font(24), fill=(100, 116, 139))
    n, bx0, bx1 = 34, 250, W - 130
    step = (bx1 - bx0) / n
    for i in range(n):
        wave = abs(math.sin(i * 0.55 + p * 22)) * 0.6 + abs(math.sin(i * 1.3 - p * 15)) * 0.4
        h = 8 + 46 * wave
        done = (i + 0.5) / n <= p
        c = ACCENT if done else (203, 213, 225)
        cx = bx0 + i * step
        d.rounded_rectangle((cx, y0 + 122 - h / 2, cx + step * 0.6, y0 + 122 + h / 2), radius=3, fill=c)
    return img


def end_card(bg, k):
    img = bg.copy()
    d = ImageDraw.Draw(img)
    centered(d, 430, "PaperVox", font(110, True), TEXT)
    centered(d, 575, "Translate. Study. Listen.", font(48), (199, 210, 254))
    centered(d, 700, "100% local · offline · open source", font(34), MUTED)
    f = font(36, True)
    t = "github.com/natancabral/paper-vox"
    w = d.textlength(t, font=f) + 80
    d.rounded_rectangle(((W - w) / 2, 820, (W + w) / 2, 900), radius=40, fill=ACCENT)
    centered(d, 837, t, f, (255, 255, 255))
    return img


def main():
    bg = background()
    pages = {n: page_image(n) for n in ("en", "pt-br", "study-pt-br", "study-fr")}
    S = {
        "en": scene_frame(bg, pages["en"], "Original · English", "a scientific paper"),
        "pt": scene_frame(bg, pages["pt-br"], "Translated · Português", "same layout, fonts and pictures"),
        "st": scene_frame(bg, pages["study-pt-br"], "Study edition · pt-BR", "original paragraph + translation below"),
        "fr": scene_frame(bg, pages["study-fr"], "Study edition · Français", "pick the language you want to learn"),
        "au": scene_frame(bg, pages["pt-br"], None),
    }
    end = end_card(bg, 0)

    frames = []

    def hold(img, sec):
        frames.extend([img] * round(sec * FPS))

    def fade(a, b, sec=0.6):
        n = round(sec * FPS)
        for i in range(1, n + 1):
            t = i / n
            t = t * t * (3 - 2 * t)
            frames.append(Image.blend(a, b, t))

    hold(S["en"], 2.2)
    fade(S["en"], S["pt"]); hold(S["pt"], 2.2)
    fade(S["pt"], S["st"]); hold(S["st"], 2.4)
    fade(S["st"], S["fr"]); hold(S["fr"], 2.2)
    first_audio = audio_overlay(S["au"], 0)
    fade(S["fr"], first_audio)
    n = round(3.2 * FPS)
    for i in range(n):
        frames.append(audio_overlay(S["au"], i / n))
    fade(frames[-1], end, 0.7)
    hold(end, 2.2)
    fade(end, S["en"], 0.7)  # seamless loop

    out_mp4, out_gif = ROOT / "assets" / "linkedin.mp4", ROOT / "assets" / "linkedin.gif"
    p = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
         "-i", "-", "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_mp4)],
        stdin=subprocess.PIPE)
    for fr in frames:
        p.stdin.write(fr.tobytes())
    p.stdin.close()
    p.wait()

    pal = ROOT / "assets" / ".palette.png"
    vf = "fps=12,scale=540:-1:flags=lanczos"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(out_mp4), "-vf", f"{vf},palettegen=max_colors=96", str(pal)], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(out_mp4), "-i", str(pal), "-lavfi",
                    f"{vf}[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=4", str(out_gif)], check=True)
    pal.unlink()
    shutil.copyfile(out_gif, ROOT / "docs" / "demo.gif")
    print(f"{out_mp4.name}: {out_mp4.stat().st_size / 1e6:.1f} MB, {out_gif.name}: {out_gif.stat().st_size / 1e6:.1f} MB, {len(frames) / FPS:.1f}s")


if __name__ == "__main__":
    main()
