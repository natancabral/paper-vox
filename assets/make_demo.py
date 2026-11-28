#!/usr/bin/env python3
"""Builds the promo animations from the sample PDFs.

    python assets/make_demo.py

- docs/demo.gif          vertical 4:5 (README)
- assets/linkedin.gif    horizontal 1200x628, top half of the page (LinkedIn)
- assets/linkedin.mp4    same animation as video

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


LW, LH = 1200, 628
HP_H = 540  # height of the cropped (top half) page in the horizontal layout


def wrap(d, text, f, width):
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if d.textlength(trial, font=f) <= width:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    return lines + [cur]


def background_h():
    bg = Image.new("RGB", (LW, LH))
    d = ImageDraw.Draw(bg)
    for x in range(LW):
        t = x / LW
        d.line((x, 0, x, LH), fill=tuple(round(a + (b - a) * t) for a, b in zip(BG_TOP, BG_BOT)))
    return bg


def half_page(name):
    pix = pymupdf.open(EX / f"paper-vox-sample-{name}.pdf")[0].get_pixmap(dpi=170)
    img = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
    img = img.crop((0, 0, img.width, img.height // 2))
    return img.resize((round(img.width * HP_H / img.height), HP_H), Image.LANCZOS)


def scene_h(bg, page, label, sub):
    img = bg.copy()
    px, py = LW - page.width - 36, (LH - HP_H) // 2
    shadow = Image.new("RGBA", (LW, LH), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rectangle((px + 6, py + 10, px + page.width + 6, py + HP_H + 10), fill=(0, 0, 0, 150))
    blur = shadow.filter(ImageFilter.GaussianBlur(14))
    img.paste(blur, (0, 0), blur)
    p = page.copy()
    fade = Image.new("L", p.size, 0)  # bottom edge melts into the background: the page continues
    fd = ImageDraw.Draw(fade)
    for y in range(80):
        fd.line((0, p.height - 80 + y, p.width, p.height - 80 + y), fill=int(235 * (y / 80) ** 1.5))
    p.paste(Image.new("RGB", p.size, BG_BOT), (0, 0), fade)
    img.paste(p, (px, py))
    d = ImageDraw.Draw(img)
    d.text((44, 70), "PaperVox", font=font(58, True), fill=TEXT)
    y = 150
    for ln in wrap(d, "scientific papers in any language, and in audio", font(25), 330):
        d.text((44, y), ln, font=font(25), fill=MUTED)
        y += 34
    if label:
        f = font(26, True)
        w = d.textlength(label, font=f) + 44
        d.rounded_rectangle((44, 330, 44 + w, 330 + 52), radius=26, fill=ACCENT)
        d.text((66, 341), label, font=f, fill=(255, 255, 255))
        yy = 404
        for ln in wrap(d, sub, font(23), 330):
            d.text((44, yy), ln, font=font(23), fill=MUTED)
            yy += 31
    return img


def audio_h(base, p):
    img = base.copy()
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((44, 320, 372, 500), radius=24, fill=(255, 255, 255))
    d.ellipse((62, 340, 128, 406), fill=ACCENT)
    d.polygon([(85, 356), (85, 390), (112, 373)], fill=(255, 255, 255))
    d.text((142, 340), "Chapter 1.mp3", font=font(24, True), fill=(15, 23, 42))
    d.text((142, 374), "local voice", font=font(20), fill=(100, 116, 139))
    n, bx0, bx1 = 22, 62, 354
    step = (bx1 - bx0) / n
    for i in range(n):
        wave = abs(math.sin(i * 0.55 + p * 22)) * 0.6 + abs(math.sin(i * 1.3 - p * 15)) * 0.4
        h = 6 + 44 * wave
        c = ACCENT if (i + 0.5) / n <= p else (203, 213, 225)
        cx = bx0 + i * step
        d.rounded_rectangle((cx, 455 - h / 2, cx + step * 0.6, 455 + h / 2), radius=3, fill=c)
    d.text((44, 525), "one MP3 per chapter", font=font(23), fill=MUTED)
    return img


def end_h(bg):
    img = bg.copy()
    d = ImageDraw.Draw(img)
    def c(y, text, f, fill):
        d.text(((LW - d.textlength(text, font=f)) / 2, y), text, font=f, fill=fill)
    c(150, "PaperVox", font(96, True), TEXT)
    c(275, "Translate. Study. Listen.", font(44), (199, 210, 254))
    c(355, "100% local · offline · open source", font(30), MUTED)
    f = font(32, True)
    t = "github.com/natancabral/paper-vox"
    w = d.textlength(t, font=f) + 70
    d.rounded_rectangle(((LW - w) / 2, 450, (LW + w) / 2, 520), radius=35, fill=ACCENT)
    c(467, t, f, (255, 255, 255))
    return img


def sequence(S, audio, end, fade_to_first=True):
    """S: dict of scenes en/pt/st/fr/au; returns the frame list."""
    frames = []

    def hold(img, sec):
        frames.extend([img] * round(sec * FPS))

    def fade(a, b, sec=0.6):
        n = round(sec * FPS)
        for i in range(1, n + 1):
            t = i / n
            frames.append(Image.blend(a, b, t * t * (3 - 2 * t)))

    hold(S["en"], 2.2)
    fade(S["en"], S["pt"]); hold(S["pt"], 2.2)
    fade(S["pt"], S["st"]); hold(S["st"], 2.4)
    fade(S["st"], S["fr"]); hold(S["fr"], 2.2)
    fade(S["fr"], audio(S["au"], 0))
    n = round(3.2 * FPS)
    for i in range(n):
        frames.append(audio(S["au"], i / n))
    fade(frames[-1], end, 0.7)
    hold(end, 2.2)
    fade(end, S["en"], 0.7)  # seamless loop
    return frames


def encode(frames, size, mp4, gif, gif_w):
    w, h = size
    if mp4:
        p = subprocess.Popen(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(FPS),
             "-i", "-", "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(mp4)],
            stdin=subprocess.PIPE)
        for fr in frames:
            p.stdin.write(fr.tobytes())
        p.stdin.close()
        p.wait()
        src = ["-i", str(mp4)]
    else:
        raise ValueError("mp4 required as the gif source")
    pal = gif.with_suffix(".palette.png")
    vf = f"fps=12,scale={gif_w}:-1:flags=lanczos"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *src, "-vf", f"{vf},palettegen=max_colors=96", str(pal)], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *src, "-i", str(pal), "-lavfi",
                    f"{vf}[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=4", str(gif)], check=True)
    pal.unlink()


def main():
    tmp = ROOT / "assets" / ".tmp"
    tmp.mkdir(exist_ok=True)
    names = {"en": "en", "pt": "pt-br", "st": "study-pt-br", "fr": "study-fr"}

    # vertical (README)
    bg = background()
    pages = {k: page_image(n) for k, n in names.items()}
    labels = {"en": ("Original · English", "a scientific paper"),
              "pt": ("Translated · Português", "same layout, fonts and pictures"),
              "st": ("Study edition · pt-BR", "original paragraph + translation below"),
              "fr": ("Study edition · Français", "pick the language you want to learn")}
    S = {k: scene_frame(bg, pages[k], *labels[k]) for k in names}
    S["au"] = scene_frame(bg, pages["pt"], None)
    frames = sequence(S, audio_overlay, end_card(bg, 0))
    encode(frames, (W, H), tmp / "v.mp4", ROOT / "docs" / "demo.gif", 540)

    # horizontal, top half of the page (LinkedIn)
    bg = background_h()
    pages = {k: half_page(n) for k, n in names.items()}
    S = {k: scene_h(bg, pages[k], *labels[k]) for k in names}
    S["au"] = scene_h(bg, pages["pt"], "", "")
    frames = sequence(S, audio_h, end_h(bg))
    encode(frames, (LW, LH), ROOT / "assets" / "linkedin.mp4", ROOT / "assets" / "linkedin.gif", LW)
    shutil.rmtree(tmp)
    for f in (ROOT / "docs" / "demo.gif", ROOT / "assets" / "linkedin.gif", ROOT / "assets" / "linkedin.mp4"):
        print(f"{f.relative_to(ROOT)}: {f.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
