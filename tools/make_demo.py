"""Builds assets/demo.gif from the example: base.png, then the three rows of rows.csv.

    python tools/make_demo.py
"""

import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import autofill  # noqa: E402

EXAMPLE = ROOT / "examples" / "event-card"
CARD = 560
PAD = 28
BAR = 64
BG = "#E9E1D2"
INK = "#1D1B33"


def frame(card: Image.Image, label: str, step: int, total: int) -> Image.Image:
    canvas = Image.new("RGB", (CARD + PAD * 2, CARD + PAD * 2 + BAR), BG)
    canvas.paste(card.resize((CARD, CARD), Image.LANCZOS), (PAD, PAD))
    d = ImageDraw.Draw(canvas)
    font = ImageFont.truetype(str(ROOT / "fonts" / "BricolageGrotesque-Bold.ttf"), 26)
    y = PAD + CARD + BAR / 2 + 4
    d.text((PAD, y), label, font=font, fill=INK, anchor="lm")
    for i in range(total):                       # progress dots
        x = PAD + CARD - (total - 1 - i) * 26 - 8
        r = 7
        d.ellipse((x - r, y - r, x + r, y + r), fill=INK if i == step else None, outline=INK, width=2)
    return canvas


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        written = autofill.render_rows(EXAMPLE, autofill.read_rows(EXAMPLE / "rows.csv"), tmp)
        cards = [Image.open(EXAMPLE / "base.png").convert("RGB")]
        cards += [Image.open(png).convert("RGB") for png, _, _ in written]
    labels = ["base.png (no text)"] + [f"+ rows.csv, row {i}" for i in range(1, len(cards))]
    stills = [frame(c, l, i, len(cards)) for i, (c, l) in enumerate(zip(cards, labels))]

    frames, durations = [], []
    for i, still in enumerate(stills):
        frames.append(still)
        durations.append(1600 if i else 1400)
        nxt = stills[(i + 1) % len(stills)]
        for t in (0.25, 0.5, 0.75):                # short crossfade
            frames.append(Image.blend(still, nxt, t))
            durations.append(60)
    out = ROOT / "assets" / "demo.gif"
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=durations, loop=0, optimize=True)
    print(out, f"{out.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
