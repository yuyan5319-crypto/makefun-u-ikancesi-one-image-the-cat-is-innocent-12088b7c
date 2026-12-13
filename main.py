#!/usr/bin/env python3
"""One Image: The Cat Is Innocent.

Pure-standard-library raster illustration (no PIL, no third-party code):
a tiny supersampling canvas with scanline fills for rectangles, ellipses
and polygons, stamped thick strokes, alpha blending via byte-translation
tables, and a hand-rolled PNG encoder (zlib + struct).

The gag, readable at a glance: an orange cat sits primly under a slightly
crooked golden halo, half-lidded eyes sliding away from the evidence.
Behind it a flour sack has burst open, and a trail of white flour
pawprints crosses the kitchen tiles and stops right at the cat's one
flour-dusted paw. Whiskers carry a suspicious white blob.

Writes a 1024x1024 PNG to $MAKEFUN_OUTPUT_DIR/entry.png
(default /output/entry.png). No assets, no fonts, no network.
"""
import math
import os
import random
import struct
import zlib

OUT = 1024            # final image edge, px
SS = 2                # supersample factor; drawn at 2048, box-downsampled
W = OUT * SS
random.seed(12088)

# palette ---------------------------------------------------------------
WALL_TOP = (40, 96, 106)
WALL_BOT = (23, 62, 74)
GLOW = (255, 224, 168)
CREAM_FRAME = (240, 232, 210)
SKY = (176, 216, 228)
SUN = (255, 214, 110)
CLOUD = (250, 252, 252)
FLOOR_A = (233, 220, 196)
FLOOR_B = (198, 92, 76)
GROUT = (122, 98, 86)
ORANGE = (238, 140, 52)
ORANGE_D = (201, 103, 32)
CREAM = (252, 240, 220)
PINK = (242, 150, 150)
INK = (43, 36, 38)
FLOUR = (250, 248, 242)
FLOUR_RIM = (198, 172, 142)
SACK = (216, 184, 130)
SACK_D = (178, 146, 96)
SACK_IN = (122, 94, 58)
LABEL = (244, 232, 204)
GOLD_D = (214, 164, 44)
GOLD = (255, 216, 96)
WHITE = (255, 255, 255)
IRIS = (72, 138, 84)
BLUSH = (244, 170, 140)
SHADOW = (86, 58, 48)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    """RGB canvas as three byte planes; spans are slice assignments."""

    def __init__(self, size):
        self.n = size
        self.planes = [bytearray(size * size) for _ in range(3)]
        self._tables = {}

    def _table(self, src, alpha):
        key = (src, alpha)
        tab = self._tables.get(key)
        if tab is None:
            keep = 1.0 - alpha
            tab = bytes(min(255, int(i * keep + src * alpha + 0.5))
                        for i in range(256))
            self._tables[key] = tab
        return tab

    def span(self, y, x0, x1, color, alpha=1.0):
        """Fill device-pixel span [x0, x1) on row y."""
        if y < 0 or y >= self.n:
            return
        x0 = max(0, x0)
        x1 = min(self.n, x1)
        if x1 <= x0:
            return
        base = y * self.n
        a, b = base + x0, base + x1
        if alpha >= 0.999:
            for ch in range(3):
                self.planes[ch][a:b] = bytes([color[ch]]) * (b - a)
        elif alpha > 0.001:
            for ch in range(3):
                plane = self.planes[ch]
                plane[a:b] = plane[a:b].translate(
                    self._table(color[ch], alpha))

    # -- shapes, all in logical 1024-space coordinates ------------------
    def rect(self, x0, y0, x1, y1, color, alpha=1.0):
        dx0, dx1 = int(x0 * SS), int(x1 * SS)
        for y in range(int(y0 * SS), int(y1 * SS)):
            self.span(y, dx0, dx1, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0):
        dcx, dcy = cx * SS, cy * SS
        drx, dry = max(1.0, rx * SS), max(1.0, ry * SS)
        for y in range(int(dcy - dry), int(dcy + dry) + 1):
            t = (y + 0.5 - dcy) / dry
            if -1.0 <= t <= 1.0:
                dx = drx * math.sqrt(1.0 - t * t)
                self.span(y, int(dcx - dx), int(dcx + dx), color, alpha)

    def polygon(self, points, color, alpha=1.0):
        ys = [p[1] for p in points]
        edges = list(zip(points, points[1:] + points[:1]))
        for y in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
            yc = (y + 0.5) / SS
            hits = []
            for (ax, ay), (bx, by) in edges:
                if (ay <= yc < by) or (by <= yc < ay):
                    hits.append(ax + (bx - ax) * (yc - ay) / (by - ay))
            hits.sort()
            for i in range(0, len(hits) - 1, 2):
                self.span(y, int(hits[i] * SS), int(hits[i + 1] * SS),
                          color, alpha)

    def rounded_rect(self, x0, y0, x1, y1, r, color, alpha=1.0):
        self.rect(x0 + r, y0, x1 - r, y1, color, alpha)
        self.rect(x0, y0 + r, x1, y1 - r, color, alpha)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.ellipse(cx, cy, r, r, color, alpha)

    def line(self, p0, p1, width, color, alpha=1.0):
        """Thick stroke: stamp filled circles along the segment."""
        dist = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        steps = max(1, int(dist / max(1.5, width * 0.32)))
        r = width / 2.0
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(p0[0] + (p1[0] - p0[0]) * t,
                          p0[1] + (p1[1] - p0[1]) * t, r, r, color, alpha)

    def polyline(self, points, width, color, alpha=1.0):
        for a, b in zip(points, points[1:]):
            self.line(a, b, width, color, alpha)

    def arc(self, cx, cy, rx, ry, start_deg, end_deg, width, color,
            alpha=1.0):
        sweep = end_deg - start_deg
        steps = max(8, int(abs(sweep) / 3))
        pts = []
        for i in range(steps + 1):
            a = math.radians(start_deg + sweep * i / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.polyline(pts, width, color, alpha)

    def chord_top(self, cx, cy, rx, ry, color):
        """Filled top half of an ellipse (a heavy eyelid)."""
        pts = [(cx + rx * math.cos(math.radians(a)),
                cy + ry * math.sin(math.radians(a)))
               for a in range(180, 361, 6)]
        self.polygon(pts, color)

    def downsample(self):
        """Box-average SSxSS blocks into three OUTxOUT planes."""
        src = self.planes
        dst = [bytearray(OUT * OUT) for _ in range(3)]
        n = self.n
        for ch in range(3):
            s, d = src[ch], dst[ch]
            di = 0
            for y in range(OUT):
                r0 = (2 * y) * n
                r1 = r0 + n
                for x in range(OUT):
                    i = 2 * x
                    d[di] = (s[r0 + i] + s[r0 + i + 1] +
                             s[r1 + i] + s[r1 + i + 1] + 2) >> 2
                    di += 1
        return dst


def write_png(path, planes):
    raw = bytearray()
    for y in range(OUT):
        raw.append(0)                       # filter: none
        row = bytearray(OUT * 3)
        base = y * OUT
        for ch in range(3):
            row[ch::3] = planes[ch][base:base + OUT]
        raw += row

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", OUT, OUT, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


# scene -------------------------------------------------------------------
def background(c):
    for y in range(0, 700, 2):              # wall gradient
        c.rect(0, y, 1024, y + 2, lerp(WALL_TOP, WALL_BOT, y / 700))
    # pool of light on the cat: radial falloff in small segments, each
    # pre-blended over the wall gradient so no ring banding can show
    for gy in range(30, 700, 4):
        base = lerp(WALL_TOP, WALL_BOT, gy / 700)
        for gx in range(380, 1024, 6):
            t = ((gx + 3 - 726) / 345) ** 2 + ((gy + 2 - 420) / 395) ** 2
            if t < 1.0:
                jitter = ((gx * 73856093 ^ gy * 19349663) % 100) / 100 - 0.5
                c.rect(gx, gy, gx + 6, gy + 4,
                       lerp(base, GLOW,
                            0.52 * (1.0 - t) ** 1.3 + 0.035 * jitter))
    # window upper-left: the innocent view the cat pretends to study
    c.rounded_rect(66, 70, 330, 356, 16, CREAM_FRAME)
    c.rounded_rect(80, 84, 316, 342, 10, SKY)
    c.ellipse(136, 136, 32, 32, SUN)
    for cx, cy, r in ((238, 138, 30), (272, 128, 22), (140, 286, 24),
                      (176, 278, 17)):
        c.ellipse(cx, cy, r, r * 0.55, CLOUD)
    c.rect(192, 84, 204, 342, CREAM_FRAME)
    c.rect(80, 207, 316, 219, CREAM_FRAME)
    c.rect(0, 672, 1024, 700, CREAM_FRAME)     # skirting board
    rows = [(700, 758, 128), (758, 828, 146), (828, 916, 170),
            (916, 1024, 200)]
    for ri, (y0, y1, tw) in enumerate(rows):   # checkered floor
        x, ci = -((ri % 2) * tw // 2), ri
        while x < 1024:
            c.rect(x, y0, x + tw, y1, FLOOR_A if ci % 2 == 0 else FLOOR_B)
            x += tw
            ci += 1
        c.rect(0, y0, 1024, y0 + 3, GROUT)


def flour_sack(c):
    """The burst sack on the left: the scene of the crime."""
    c.ellipse(230, 872, 205, 66, FLOUR)        # spilled pool
    c.ellipse(235, 844, 148, 58, (255, 253, 248))
    c.rounded_rect(96, 606, 344, 848, 46, SACK)
    c.polygon([(108, 666), (146, 596), (292, 584), (338, 660),
               (250, 640), (158, 650)], SACK_D)               # folded top
    c.polygon([(286, 660), (348, 700), (330, 838), (268, 820),
               (292, 740)], SACK_IN)                          # torn mouth
    c.polygon([(300, 700), (348, 730), (338, 838), (292, 820),
               (306, 762)], FLOUR)                            # pouring out
    c.rounded_rect(150, 700, 262, 786, 10, LABEL)             # label patch
    c.line((206, 772), (206, 712), 6, SACK_D)                 # wheat mark
    for i in range(4):
        yy = 722 + i * 13
        c.line((206, yy + 12), (184, yy), 6, SACK_D)
        c.line((206, yy + 12), (228, yy), 6, SACK_D)
    for ang in range(-64, 75, 23):                            # dust burst
        a = math.radians(ang)
        c.line((334, 692), (334 + 44 * math.cos(a), 692 + 44 * math.sin(a)),
               4, FLOUR, 0.7)
    for _ in range(90):                                       # specks
        x, y = random.gauss(240, 150), random.gauss(850, 60)
        r = random.uniform(2, 6)
        c.ellipse(x, y, r, r, FLOUR)


def pawprint(c, cx, cy, size, angle_deg, color):
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)

    def place(dx, dy, rx, ry):
        c.ellipse(cx + dx * ca - dy * sa, cy + dx * sa + dy * ca,
                  rx, ry, color)

    place(0, size * 0.28, size * 0.52, size * 0.42)           # main pad
    for dx, dy in ((-0.62, -0.34), (-0.22, -0.58), (0.22, -0.58),
                   (0.62, -0.34)):
        place(dx * size, dy * size, size * 0.20, size * 0.27)


def paw_trail(c):
    """THE clue: prints walk from the sack and stop at the cat."""
    # foreground tiles only, alternating stride, last print lands just
    # short of the flour-dusted left paw at (690, 910)
    for x, y, s, ang in ((392, 898, 30, 68), (450, 954, 32, 78),
                         (524, 920, 34, 68), (586, 970, 35, 80),
                         (634, 946, 34, 70)):
        pawprint(c, x + 3, y + 5, s * 1.12, ang, FLOUR_RIM)
        pawprint(c, x, y, s, ang, FLOUR)


def cat(c):
    """The suspect: prim, upright, far too calm. Centre-right."""
    cx = 748
    c.arc(cx, 812, 232, 132, 148, 206, 54, ORANGE)            # tail, left
    c.arc(cx, 812, 232, 132, -26, 32, 54, ORANGE)             # tail, right
    c.ellipse(cx, 768, 192, 158, ORANGE)                      # haunches
    c.polygon([(cx - 148, 652), (cx + 148, 652), (cx + 192, 878),
               (cx - 192, 878)], ORANGE)
    c.ellipse(cx, 768, 192, 158, ORANGE)
    c.ellipse(cx, 716, 92, 158, CREAM)                        # chest bib
    for side in (-1, 1):                                      # flank stripes
        for i, yy in enumerate((692, 752, 812)):
            c.line((cx + side * (178 - i * 6), yy),
                   (cx + side * (132 - i * 4), yy + 20), 13, ORANGE_D)
    for dx in (-58, 58):                                      # front legs
        c.rounded_rect(cx + dx - 34, 702, cx + dx + 34, 914, 32, ORANGE)
    # guilty paw on the sack side, where the print trail ends; the other
    # paw is spotless, as any innocent cat would point out
    for dx in (-58, 58):                                      # paw outlines
        c.ellipse(cx + dx, 913, 48, 30, ORANGE_D)
    c.ellipse(cx - 58, 910, 46, 29, FLOUR)                    # guilty paw
    c.ellipse(cx + 58, 910, 46, 29, ORANGE)                   # clean paw
    for dx in (-76, -48, 48, 76):
        c.line((cx + dx, 896), (cx + dx, 924), 5, ORANGE_D)
    for _ in range(16):                                       # flour drift
        x = cx - 58 + random.gauss(0, 34)
        y = 912 + random.gauss(0, 14)
        r = random.uniform(2, 5)
        c.ellipse(x, y, r, r, FLOUR)
    # tail tip wrapped round the right side, striped
    c.polyline([(cx + 128, 884), (cx + 190, 910), (cx + 228, 884)],
               44, ORANGE)
    c.line((cx + 196, 886), (cx + 206, 918), 9, ORANGE_D)
    c.line((cx + 224, 868), (cx + 232, 898), 9, ORANGE_D)
    for dx in (-92, -24, 24, 92):                             # leg seams
        c.line((cx + dx, 748), (cx + dx, 880), 6, ORANGE_D)
    for side in (-1, 1):                                      # ears
        ex = cx + side * 118
        c.polygon([(ex - 62, 330), (ex + side * 30, 168),
                   (ex + 74, 316)], ORANGE)
        c.polygon([(ex - 30, 314), (ex + side * 24, 216),
                   (ex + 44, 304)], PINK)
    c.ellipse(cx, 416, 168, 164, ORANGE)                      # head
    for dx in (-64, 0, 64):                                   # brow stripes
        c.line((cx + dx, 270), (cx + dx, 330), 14, ORANGE_D)
    c.ellipse(cx, 501, 104, 71, CREAM)                        # muzzle
    for dx in (-78, 78):
        ex = cx + dx
        c.ellipse(ex, 406, 34, 34, WHITE)                     # eye white
        c.ellipse(ex + 20, 408, 14, 24, IRIS)                 # gaze slides
        c.ellipse(ex + 22, 408, 6, 16, INK)                   #   away, right
        c.ellipse(ex + 25, 400, 3.5, 4, WHITE)
        c.chord_top(ex, 399, 36, 37, ORANGE)                  # heavy lid
        c.arc(ex, 399, 36, 37, 180, 360, 6, ORANGE_D)
        c.arc(ex, 347, 40, 25, 200, 340, 9, ORANGE_D)         # raised brow
    c.polygon([(cx - 20, 462), (cx + 20, 462), (cx, 486)], PINK)   # nose
    c.arc(cx - 22, 492, 22, 22, 20, 130, 6, INK)              # smug mouth
    c.arc(cx + 22, 492, 22, 22, 50, 160, 6, INK)
    for side in (-1, 1):                                      # whiskers
        for dy in (-14, 6, 26):
            c.line((cx + side * 70, 478 + dy),
                   (cx + side * 196, 462 + dy * 2), 5, WHITE)
    c.ellipse(cx - 177, 456, 19, 16, FLOUR)                   # flour blob
    for dx in (-128, 128):                                    # blush
        c.ellipse(cx + dx, 469, 30, 17, BLUSH, 0.75)


def halo(c):
    """A golden halo, tilted just enough to give the game away."""
    cx, cy = 748, 150
    tilt = math.radians(-9)
    for width, colour in ((26, GOLD_D), (16, GOLD)):
        pts = []
        for t in range(0, 361, 4):
            a = math.radians(t)
            x, y = 118 * math.cos(a), 34 * math.sin(a)
            pts.append((cx + x * math.cos(tilt) - y * math.sin(tilt),
                        cy + x * math.sin(tilt) + y * math.cos(tilt)))
        c.polyline(pts, width, colour)
    for sx, sy in ((612, 96), (886, 118), (748, 66)):         # sparkles
        c.polygon([(sx, sy - 20), (sx + 6, sy - 6), (sx + 20, sy),
                   (sx + 6, sy + 6), (sx, sy + 20), (sx - 6, sy + 6),
                   (sx - 20, sy), (sx - 6, sy - 6)], (255, 226, 130))


def main():
    c = Canvas(W)
    background(c)
    flour_sack(c)
    c.ellipse(753, 928, 228, 40, SHADOW, 0.38)                # soft shadow
    c.ellipse(753, 928, 175, 30, SHADOW, 0.22)
    cat(c)
    paw_trail(c)
    halo(c)
    planes = c.downsample()
    assert all(len(p) == OUT * OUT for p in planes)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, planes)
    assert size <= 1_048_576, size
    print(f"wrote {path} {OUT}x{OUT} {size} bytes")


if __name__ == "__main__":
    main()
