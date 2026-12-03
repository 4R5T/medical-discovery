"""CJK-aware text-fit check for a .pptx (LibreOffice here cannot render CJK).

For every text frame: wrap each paragraph with real glyph widths (STHeiti Medium as a PingFang proxy, +8% slack),
compare the wrapped height with the box height, and draw an approximate render per slide for visual inspection.
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.util import Emu

FONT = "/System/Library/Fonts/STHeiti Medium.ttc"
SLACK = 1.08
SCALE = 100  # px per inch for the preview
LINE = 1.25


def font(pt, cache={}):
    key = round(pt * SCALE / 72)
    if key not in cache:
        cache[key] = ImageFont.truetype(FONT, max(6, key))
    return cache[key]


def wrap(text, f, width_px):
    lines = []
    for para in text.split("\n"):
        cur = ""
        for ch in para:
            if f.getlength(cur + ch) * SLACK > width_px and cur:
                lines.append(cur); cur = ch
            else:
                cur += ch
        lines.append(cur)
    return lines


def main(path, outprefix):
    prs = Presentation(path)
    W, H = Emu(prs.slide_width).inches, Emu(prs.slide_height).inches
    issues = 0
    for i, slide in enumerate(prs.slides, 1):
        img = Image.new("RGB", (int(W * SCALE), int(H * SCALE)), "white")
        d = ImageDraw.Draw(img)
        for sh in slide.shapes:
            if not sh.has_text_frame or not sh.text_frame.text.strip():
                if sh.shape_type is not None and sh.width:
                    d.rectangle([sh.left / 914400 * SCALE, sh.top / 914400 * SCALE, (sh.left + sh.width) / 914400 * SCALE, (sh.top + sh.height) / 914400 * SCALE], outline="#cccccc")
                continue
            x, y = sh.left / 914400 * SCALE, sh.top / 914400 * SCALE
            w, h = sh.width / 914400 * SCALE, sh.height / 914400 * SCALE
            sizes = [r.font.size.pt for p in sh.text_frame.paragraphs for r in p.runs if r.font.size]
            pt = max(sizes) if sizes else 18
            f = font(pt)
            lines = wrap(sh.text_frame.text, f, w)
            need = len(lines) * pt * SCALE / 72 * LINE
            over = need > h + 2
            d.rectangle([x, y, x + w, y + h], outline="#d00" if over else "#9ab")
            for k, ln in enumerate(lines):
                d.text((x, y + k * pt * SCALE / 72 * LINE), ln, font=f, fill="#111")
            if over:
                issues += 1
                print(f"slide {i}: OVERFLOW '{sh.text_frame.text[:30]}' need {need:.0f}px > box {h:.0f}px ({pt}pt, {len(lines)} lines)")
        img.save(f"{outprefix}-{i}.png")
    print(f"slides={len(prs.slides)} overflow issues={issues}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
