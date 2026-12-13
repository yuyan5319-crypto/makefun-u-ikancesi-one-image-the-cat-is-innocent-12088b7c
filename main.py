#!/usr/bin/env python3
"""One Image: The Cat Is Innocent.

A single-frame visual joke drawn entirely with PIL shapes: a perfectly
composed orange cat sits beneath a (slightly crooked) halo, gazing off
to the side as if nothing in the world could concern it. One clue
solves the crime at a glance -- a trail of white flour pawprints runs
from the burst flour sack, across the kitchen tiles, and stops exactly
at the cat, whose one front paw is dusted white.

Writes a 1024x1024 PNG to $MAKEFUN_OUTPUT_DIR/entry.png (default
/output/entry.png). No external assets, no fonts, no network.
"""
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter

S = 2                      # supersample factor, downscaled at the end
W = H = 1024 * S
random.seed(12088)


def sc(v):
    return v * S


def box(x0, y0, x1, y1):
    return [sc(x0), sc(y0), sc(x1), sc(y1)]


def pts(seq):
    return [(sc(x), sc(y)) for x, y in seq]


# palette ---------------------------------------------------------------
WALL_TOP = (38, 92, 102)
WALL_BOT = (24, 64, 76)
FLOOR_A = (233, 220, 196)
FLOOR_B = (196, 90, 74)
ORANGE = (238, 140, 52)
ORANGE_D = (203, 105, 34)
CREAM = (252, 240, 220)
PINK = (242, 150, 150)
INK = (43, 36, 38)
FLOUR = (250, 248, 242)
SACK = (214, 182, 128)
SACK_D = (178, 146, 96)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def background(d, img):
    for y in range(0, 700, 4):
        d.rectangle([0, sc(y), W, sc(y + 4)],
                    fill=lerp(WALL_TOP, WALL_BOT, y / 700))
    # soft pool of light behind the cat
    glow = Image.new("L", (W, H), 0)
    gd = ImageDraw.Draw(glow)
    gd.ellipse(box(430, 60, 1010, 760), fill=90)
    glow = glow.filter(ImageFilter.GaussianBlur(sc(90)))
    img.paste(Image.new("RGB", (W, H), (255, 226, 170)), (0, 0), glow)
    d = ImageDraw.Draw(img)
    # window, upper left, with a calm blue sky the cat pretends to watch
    d.rounded_rectangle(box(66, 70, 330, 356), radius=sc(14),
                        fill=(176, 216, 228), outline=(240, 232, 210),
                        width=sc(14))
    d.line(pts([(198, 78), (198, 348)]), fill=(240, 232, 210), width=sc(10))
    d.line(pts([(74, 213), (322, 213)]), fill=(240, 232, 210), width=sc(10))
    d.ellipse(box(104, 104, 168, 168), fill=(255, 214, 110))
    for cx, cy, r in [(238, 138, 30), (272, 128, 22), (140, 286, 24),
                       (176, 278, 17)]:
        d.ellipse(box(cx - r, cy - r * 0.55, cx + r, cy + r * 0.55),
                  fill=(250, 252, 252))
    # skirting board
    d.rectangle(box(0, 672, 1024, 700), fill=(240, 232, 210))
    # checkered kitchen floor in perspective-ish rows
    rows = [(700, 758, 128), (758, 828, 146), (828, 916, 170),
            (916, 1024, 200)]
    for ri, (y0, y1, tw) in enumerate(rows):
        x = -((ri % 2) * tw // 2)
        ci = ri
        while x < 1024:
            d.rectangle(box(x, y0, x + tw, y1),
                        fill=FLOOR_A if ci % 2 == 0 else FLOOR_B)
            x += tw
            ci += 1
        d.line(pts([(0, y0), (1024, y0)]), fill=(120, 96, 84), width=sc(3))
    return d


def flour_sack(d):
    """The burst sack on the left: the scene of the crime."""
    # spilled flour pool
    d.ellipse(box(30, 806, 430, 936), fill=FLOUR)
    d.ellipse(box(90, 782, 380, 900), fill=(255, 253, 248))
    # sack body, tipped over toward the cat
    d.rounded_rectangle(box(96, 606, 344, 848), radius=sc(46), fill=SACK)
    d.polygon(pts([(110, 668), (150, 588), (238, 566), (318, 612),
                   (336, 676), (250, 644), (160, 652)]), fill=SACK_D)
    # torn mouth with flour pouring out
    d.polygon(pts([(286, 660), (348, 700), (330, 838), (268, 820),
                   (292, 740)]), fill=(120, 92, 58))
    d.polygon(pts([(300, 700), (348, 730), (338, 838), (292, 820),
                   (306, 762)]), fill=FLOUR)
    # stitched label patch (blank, no text needed for the gag)
    d.rounded_rectangle(box(150, 700, 262, 786), radius=sc(10),
                        fill=(244, 232, 204), outline=SACK_D, width=sc(4))
    # wheat stalk pictogram on the label: this was the flour
    d.line(pts([(206, 772), (206, 712)]), fill=SACK_D, width=sc(6))
    for i in range(4):
        yy = 722 + i * 13
        d.line(pts([(206, yy + 12), (184, yy)]), fill=SACK_D, width=sc(6))
        d.line(pts([(206, yy + 12), (228, yy)]), fill=SACK_D, width=sc(6))
    # flour dust burst marks
    for ang in range(-70, 81, 25):
        x0, y0 = 330, 690
        x1 = x0 + 78 * math.cos(math.radians(ang))
        y1 = y0 + 78 * math.sin(math.radians(ang))
        d.line(pts([(x0, y0), (x1, y1)]), fill=FLOUR, width=sc(7))
    # scattered flour specks
    for _ in range(90):
        x = random.gauss(240, 150)
        y = random.gauss(850, 60)
        r = random.uniform(2, 6)
        d.ellipse(box(x - r, y - r, x + r, y + r), fill=FLOUR)


def pawprint(d, cx, cy, size, angle_deg, alpha_color=FLOUR):
    """One flour pawprint: main pad plus four toes, rotated."""
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)

    def place(dx, dy, rx, ry):
        x = cx + dx * ca - dy * sa
        y = cy + dx * sa + dy * ca
        d.ellipse(box(x - rx, y - ry, x + rx, y + ry), fill=alpha_color)

    place(0, size * 0.28, size * 0.52, size * 0.42)          # main pad
    for dx, dy in [(-0.62, -0.34), (-0.22, -0.58), (0.22, -0.58),
                   (0.62, -0.34)]:
        place(dx * size, dy * size, size * 0.20, size * 0.27)


def paw_trail(d):
    """THE clue: prints walk from the sack and stop at the cat."""
    trail = [(404, 884, 32, 72), (462, 936, 35, 80), (540, 896, 37, 70),
             (606, 952, 40, 82), (676, 916, 40, 72)]
    for x, y, s, ang in trail:
        # warm rim under each print so white flour reads on cream tiles too
        pawprint(d, x + 3, y + 5, s * 1.12, ang, (196, 170, 140))
        pawprint(d, x, y, s, ang)


def cat(d):
    """The suspect: prim, upright, far too calm. Centre-right."""
    cx = 748
    # tail sweeping round the side (front curl is drawn after the body)
    d.arc(box(cx - 252, 690, cx + 214, 968), start=6, end=198,
          fill=ORANGE, width=sc(56))
    # haunches + body: a neat pear
    d.ellipse(box(cx - 196, 612, cx + 196, 952), fill=ORANGE)
    d.polygon(pts([(cx - 150, 660), (cx + 150, 660), (cx + 196, 900),
                   (cx - 196, 900)]), fill=ORANGE)
    d.ellipse(box(cx - 196, 612, cx + 196, 952), fill=ORANGE)
    # cream chest bib
    d.ellipse(box(cx - 92, 560, cx + 92, 900), fill=CREAM)
    # body stripes on the flanks
    for side in (-1, 1):
        for i, yy in enumerate([700, 762, 824]):
            x0 = cx + side * (150 - i * 8)
            d.arc(box(x0 - 44, yy - 26, x0 + 44, yy + 40),
                  start=300 if side < 0 else 160,
                  end=60 if side < 0 else 20, fill=ORANGE_D, width=sc(13))
    # front legs, placed together like a statue
    for dx in (-58, 58):
        d.rounded_rectangle(box(cx + dx - 34, 716, cx + dx + 34, 936),
                            radius=sc(32), fill=ORANGE)
    # paws: left one orange and clean, right one dusted white with flour
    d.ellipse(box(cx - 104, 902, cx - 12, 962), fill=ORANGE)
    d.ellipse(box(cx + 12, 902, cx + 104, 962), fill=FLOUR)
    for dx in (-76, -48, 48, 76):
        d.line(pts([(cx + dx, 918), (cx + dx, 946)]),
               fill=ORANGE_D, width=sc(5))
    # a few flour specks drifting off the guilty paw
    for _ in range(26):
        x = cx + 58 + random.gauss(0, 42)
        y = 930 + random.gauss(0, 20)
        r = random.uniform(2, 5)
        d.ellipse(box(x - r, y - r, x + r, y + r), fill=FLOUR)

    # tail tip curled in front of the haunches, striped, flour-dusted
    d.arc(box(cx - 230, 806, cx + 196, 992), start=24, end=168,
          fill=ORANGE, width=sc(46))
    # leg separation lines so the statue pose reads at thumbnail size
    for dx in (-92, -24, 24, 92):
        d.line(pts([(cx + dx, 760), (cx + dx, 900)]),
               fill=ORANGE_D, width=sc(6))
    # ears
    for side in (-1, 1):
        ex = cx + side * 118
        d.polygon(pts([(ex - 62, 330), (ex + side * 30, 168),
                       (ex + 74, 316)]), fill=ORANGE)
        d.polygon(pts([(ex - 30, 314), (ex + side * 24, 216),
                       (ex + 44, 304)]), fill=PINK)
    # head
    d.ellipse(box(cx - 168, 252, cx + 168, 580), fill=ORANGE)
    # forehead stripes
    for dx in (-64, 0, 64):
        d.line(pts([(cx + dx, 268), (cx + dx, 330)]),
               fill=ORANGE_D, width=sc(14))
    # cream muzzle
    d.ellipse(box(cx - 104, 430, cx + 104, 572), fill=CREAM)
    # eyes: half-lidded, looking pointedly AWAY from the evidence (right)
    for dx in (-78, 78):
        d.ellipse(box(cx + dx - 34, 372, cx + dx + 34, 440), fill=(255, 255, 255))
        d.ellipse(box(cx + dx + 6, 384, cx + dx + 34, 432), fill=(74, 140, 84))
        d.ellipse(box(cx + dx + 16, 392, cx + dx + 28, 424), fill=INK)
        d.ellipse(box(cx + dx + 20, 396, cx + dx + 27, 404),
                  fill=(255, 255, 255))
        # heavy innocent eyelid
        d.chord(box(cx + dx - 36, 362, cx + dx + 36, 436), start=180,
                end=360, fill=ORANGE)
        d.arc(box(cx + dx - 36, 362, cx + dx + 36, 436), start=180,
              end=360, fill=ORANGE_D, width=sc(6))
    # raised brows: who, me?
    for dx in (-78, 78):
        d.arc(box(cx + dx - 40, 322, cx + dx + 40, 372), start=200,
              end=340, fill=ORANGE_D, width=sc(9))
    # nose + tiny smug mouth
    d.polygon(pts([(cx - 20, 462), (cx + 20, 462), (cx, 486)]), fill=PINK)
    d.arc(box(cx - 44, 470, cx, 514), start=20, end=130, fill=INK,
          width=sc(6))
    d.arc(box(cx, 470, cx + 44, 514), start=50, end=160, fill=INK,
          width=sc(6))
    # whiskers, one carrying a suspicious flour blob
    for side in (-1, 1):
        for i, dy in enumerate([-14, 6, 26]):
            d.line(pts([(cx + side * 70, 478 + dy),
                        (cx + side * 196, 462 + dy * 2)]),
                   fill=(255, 255, 255), width=sc(5))
    d.ellipse(box(cx - 196, 440, cx - 158, 472), fill=FLOUR)
    # blush of pure innocence
    for dx in (-128, 128):
        d.ellipse(box(cx + dx - 30, 452, cx + dx + 30, 486),
                   fill=(244, 170, 140))


def halo(d):
    """A golden halo, tilted just enough to give the game away."""
    cx, cy = 748, 150
    tilt = math.radians(-9)
    for width, colour in [(26, (214, 164, 44)), (16, (255, 214, 92))]:
        pts_ring = []
        for t in range(0, 361, 4):
            a = math.radians(t)
            x, y = 118 * math.cos(a), 34 * math.sin(a)
            pts_ring.append((cx + x * math.cos(tilt) - y * math.sin(tilt),
                             cy + x * math.sin(tilt) + y * math.cos(tilt)))
        d.line(pts(pts_ring), fill=colour, width=sc(width), joint="curve")
    for sx, sy in [(612, 96), (886, 118), (748, 66)]:
        d.polygon(pts([(sx, sy - 20), (sx + 6, sy - 6), (sx + 20, sy),
                       (sx + 6, sy + 6), (sx, sy + 20), (sx - 6, sy + 6),
                       (sx - 20, sy), (sx - 6, sy - 6)]),
                  fill=(255, 226, 130))


def main():
    img = Image.new("RGB", (W, H), WALL_BOT)
    d = background(ImageDraw.Draw(img), img)
    flour_sack(d)
    # soft shadow under the cat
    shadow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(shadow).ellipse(box(520, 896, 986, 986), fill=110)
    shadow = shadow.filter(ImageFilter.GaussianBlur(sc(16)))
    img.paste(Image.new("RGB", (W, H), (90, 60, 50)), (0, 0), shadow)
    d = ImageDraw.Draw(img)
    cat(d)
    paw_trail(d)
    halo(d)
    # gentle vignette
    vig = Image.new("L", (W, H), 0)
    ImageDraw.Draw(vig).ellipse(box(-260, -260, 1284, 1284), fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(sc(180)))
    img = Image.composite(img, Image.new("RGB", (W, H), (16, 40, 48)), vig)
    img = img.resize((1024, 1024), Image.LANCZOS)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    img.save(path, "PNG", optimize=True)
    size = os.path.getsize(path)
    assert img.size == (1024, 1024), img.size
    assert size <= 1_048_576, size
    print(f"wrote {path} {img.size[0]}x{img.size[1]} {size} bytes")


if __name__ == "__main__":
    main()
