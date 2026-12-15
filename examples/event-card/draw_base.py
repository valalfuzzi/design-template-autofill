"""Draws the example base.png: an event card with shapes and no text.

In real life you'd export base.png from Canva, Figma or Keynote with the text
removed. This one is drawn with code so the repo ships a design anyone can reuse.

    python examples/event-card/draw_base.py
"""

import math
from pathlib import Path

from PIL import Image, ImageDraw

SIZE = 1080
S = 2                      # draw at 2x, then shrink, for smooth edges

CREAM = "#F6F0E4"
INK = "#1D1B33"
CORAL = "#FF6A4D"
SUN = "#FFC23D"
TEAL = "#21B5A5"
BLUSH = "#F9D7C9"
LINE = "#3A3757"


def s(*values):
    return [v * S for v in values]


def draw() -> Image.Image:
    img = Image.new("RGB", (SIZE * S, SIZE * S), CREAM)
    d = ImageDraw.Draw(img)

    # top-right cluster of shapes
    d.ellipse(s(770, -150, 1230, 310), fill=CORAL)
    d.pieslice(s(890, 290, 1230, 630), 90, 270, fill=SUN)
    d.ellipse(s(808, 330, 878, 400), fill=TEAL)
    for row in range(5):
        for col in range(5):
            cx, cy = 650 + col * 26, 74 + row * 26
            d.ellipse(s(cx - 4, cy - 4, cx + 4, cy + 4), fill=INK)
    # a soft wave under the shapes
    points = []
    for i in range(0, 241, 4):
        points.append(((800 + i) * S, (500 + 14 * math.sin(i / 19)) * S))
    d.line(points, fill=INK, width=6 * S, joint="curve")

    # tag pill (holds the category)
    d.rounded_rectangle(s(80, 86, 330, 146), radius=30 * S, fill=INK)
    d.ellipse(s(98, 106, 118, 126), fill=SUN)

    # call-to-action pill
    d.rounded_rectangle(s(80, 680, 470, 744), radius=32 * S, fill=BLUSH)
    d.ellipse(s(98, 700, 122, 724), fill=CORAL)

    # bottom ticket with three slots: date, time, place
    d.rounded_rectangle(s(48, 792, 1032, 1032), radius=40 * S, fill=INK)
    for cx in (48, 1032):                       # ticket notches
        d.ellipse(s(cx - 22, 890, cx + 22, 934), fill=CREAM)
    for x in (360, 650):                        # dashed dividers
        for y in range(830, 1000, 18):
            d.line(s(x, y, x, y + 9), fill=LINE, width=3 * S)

    # little icons above each slot
    # calendar
    d.rounded_rectangle(s(92, 832, 132, 868), radius=6 * S, outline=CORAL, width=4 * S)
    d.line(s(92, 845, 132, 845), fill=CORAL, width=4 * S)
    d.line(s(103, 826, 103, 836), fill=CORAL, width=4 * S)
    d.line(s(121, 826, 121, 836), fill=CORAL, width=4 * S)
    # clock
    d.ellipse(s(402, 830, 440, 868), outline=SUN, width=4 * S)
    d.line(s(421, 849, 421, 837), fill=SUN, width=4 * S)
    d.line(s(421, 849, 431, 853), fill=SUN, width=4 * S)
    # map pin
    d.ellipse(s(694, 828, 726, 860), outline=TEAL, width=4 * S)
    d.polygon(s(698, 852, 722, 852, 710, 872), fill=TEAL)
    d.ellipse(s(704, 838, 716, 850), fill=INK)

    return img.resize((SIZE, SIZE), Image.LANCZOS)


if __name__ == "__main__":
    out = Path(__file__).with_name("base.png")
    draw().save(out, optimize=True)
    print(out)
