"""Regenerates assets/logo.svg, assets/icon.svg and assets/logo.png (text is converted to outlines, so no font is needed to view them).
Needs: pip install fonttools resvg-py   -   run:  python assets/make_logo.py"""
from pathlib import Path

import resvg_py
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

HERE = Path(__file__).resolve().parent
FONT_FILE = next(p for p in (Path("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"),
                             Path("/Library/Fonts/DejaVuSerif.ttf"), Path("C:/Windows/Fonts/DejaVuSerif.ttf")) if p.exists())
FONT = TTFont(FONT_FILE)
GS, CMAP, HMTX, UPM = FONT.getGlyphSet(), FONT.getBestCmap(), FONT["hmtx"], FONT["head"].unitsPerEm


def text_path(text, size, x, baseline, spacing=0.0):
    s, pen = size / UPM, SVGPathPen(None, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
    cx = x
    for ch in text:
        g = CMAP[ord(ch)]
        GS[g].draw(TransformPen(pen, (s, 0, 0, -s, cx, baseline)))
        cx += HMTX[g][0] * s + spacing
    return pen.getCommands(), cx - x - spacing


ICON = 256
tx = ICON + 48
paper_d, paper_w = text_path("PAPER", 62, tx + 4, 78, spacing=17)
vox_d, vox_w = text_path("Vox", 190, tx - 4, 238)
W = int(tx + max(paper_w, vox_w) + 78)
nc_d, _ = text_path("NC", 30, W - 62, 132)

K, CX, CY = 1.1, 141, 68
PW, PH, CUT, THICK = 92, 120, 24, 6


def P(u, v, z=0.0):
    return CX + (u - v) * 0.866 * K, CY + (u + v) * 0.5 * K - z * K


def poly(pts, fill, extra=""):
    return f'<polygon points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}" fill="{fill}" {extra}/>'


def box(u0, v0, u1, v1, h):
    top = [P(u0, v0, h), P(u1, v0, h), P(u1, v1, h), P(u0, v1, h)]
    left = [P(u0, v1, h), P(u1, v1, h), P(u1, v1, 0), P(u0, v1, 0)]
    right = [P(u1, v0, h), P(u1, v1, h), P(u1, v1, 0), P(u1, v0, 0)]
    return poly(left, "url(#bl)") + poly(right, "url(#br)") + poly(top, "url(#bt)")


sheet = [P(0, 0), P(PW, 0), P(PW, PH), P(0, PH)]
edge = [(x, y + THICK * K) for x, y in sheet]
shadow = [(x + 14, y + 20) for x, y in sheet]
fold = [P(PW - CUT, 0), P(PW - CUT, CUT), P(PW, CUT)]
lines = "".join(
    f'<path d="M{P(10, v)[0]:.1f} {P(10, v)[1]:.1f}L{P(10 + w, v)[0]:.1f} {P(10 + w, v)[1]:.1f}" stroke="#7d8fb5" stroke-opacity="{o}" stroke-width="3.4" stroke-linecap="round"/>'
    for v, w, o in ((16, 40, .9), (28, 66, .6), (40, 58, .6)))
HEIGHTS = [12, 26, 44, 62, 40, 24, 12]
bars = "".join(box(8 + i * 11.6, 84, 8 + i * 11.6 + 7.4, 91.4, h) for i, h in enumerate(HEIGHTS))
ICON_SVG = f'''
{poly(shadow, "#0a1230", 'opacity=".3" filter="url(#blur)"')}
{poly(edge, "#7f9bd0")}
{poly(sheet, "url(#paper)", 'stroke="#8aa6d8" stroke-width="1.2" stroke-linejoin="round"')}
{lines}
{bars}'''
DEFS = '''<defs>
<radialGradient id="bg" cx=".5" cy=".32" r=".85"><stop offset="0" stop-color="#2f4f99"/><stop offset=".55" stop-color="#16265a"/><stop offset="1" stop-color="#0a1230"/></radialGradient>
<radialGradient id="glow" cx=".5" cy=".55" r=".55"><stop offset="0" stop-color="#4ee3c1" stop-opacity=".12"/><stop offset="1" stop-color="#4ee3c1" stop-opacity="0"/></radialGradient>
<linearGradient id="line" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#7cc4ff"/><stop offset="1" stop-color="#3fe0c0"/></linearGradient>
<filter id="blur" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="9"/></filter>
<linearGradient id="paper" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#bfd3f3"/></linearGradient>
<linearGradient id="bt" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#b9fff0"/><stop offset="1" stop-color="#6df0d2"/></linearGradient>
<linearGradient id="bl" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3fd7b8"/><stop offset="1" stop-color="#1f9fb5"/></linearGradient>
<linearGradient id="br" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1fa58f"/><stop offset="1" stop-color="#17608f"/></linearGradient>
<linearGradient id="wave" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#7cc4ff"/><stop offset="1" stop-color="#4ee3c1"/></linearGradient>
</defs>'''
STYLE = '''<style>.ink1{fill:#2d2a4a}.ink2{fill:#111111}.ink3{fill:#9aa0b4}
@media (prefers-color-scheme: dark){.ink1{fill:#cfd3ee}.ink2{fill:#f4f4fb}.ink3{fill:#8b91ad}}</style>'''

logo = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {ICON}" width="{W}" height="{ICON}" role="img" aria-label="PaperVox">\n'
        f'{DEFS}\n{STYLE}\n{ICON_SVG}\n'
        f'<path class="ink1" fill="#2d2a4a" d="{paper_d}"/>\n<path class="ink2" fill="#111111" d="{vox_d}"/>\n'
        f'<path class="ink3" fill="#9aa0b4" d="{nc_d}"/>\n</svg>')
(HERE / "logo.svg").write_text(logo, encoding="utf-8")
(HERE / "icon.svg").write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256" role="img" aria-label="PaperVox">{DEFS}{ICON_SVG}</svg>', encoding="utf-8")
(HERE / "logo.png").write_bytes(resvg_py.svg_to_bytes(svg_string=logo, zoom=3))
(HERE / "icon.png").write_bytes(resvg_py.svg_to_bytes(svg_string=(HERE / "icon.svg").read_text(encoding="utf-8"), zoom=2))
print("logo", W, "x", ICON)
