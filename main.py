#!/usr/bin/env python3
"""Cutest Cat Picture Showdown — an AI-generated cat picture, drawn by code.

A ginger tabby kitten peeking out of a cardboard box, with a red yarn ball
beside it. Pure Python 3.13 standard library only: the PNG is encoded by
hand with zlib, every shape is drawn from vector geometry by this program,
and there is no network, no file read, no randomness and no clock: two runs
produce byte-identical output.

Run:  python3 main.py            (writes out/entry.png)
      MAKEFUN_OUTPUT_DIR=/x python3 main.py   (writes /x/entry.png)
"""

import math
import os
import struct
import zlib

W, H = 1024, 1024

# ---------------------------------------------------------------- palette
CREAM_TOP = (250, 238, 218)
CREAM_BOT = (243, 214, 176)
GLOW = (255, 246, 226)
SHADOW = (120, 84, 52)

BOX = (192, 138, 78)
BOX_DARK = (168, 116, 62)
BOX_RIM = (150, 102, 54)
BOX_IN = (122, 82, 42)
TAPE = (216, 178, 128)

FUR = (232, 151, 63)
FUR_LIGHT = (246, 181, 102)
FUR_DARK = (201, 122, 36)
FUR_CREAM = (251, 238, 220)
STRIPE = (186, 108, 28)
PINK_INNER = (242, 160, 168)
NOSE = (232, 122, 138)
BLUSH = (245, 168, 160)
IRIS = (232, 161, 58)
IRIS_DARK = (198, 128, 30)
PUPIL = (58, 42, 26)
EYE_WHITE = (255, 253, 248)
LINE = (96, 62, 34)
WHISKER = (250, 244, 232)
YARN = (217, 79, 61)
YARN_DARK = (178, 58, 44)
YARN_LIGHT = (236, 120, 96)

# ---------------------------------------------------------------- canvas
buf = bytearray(W * H * 3)


def blend(x, y, color, alpha):
    """Blend one pixel. alpha 0..1."""
    if x < 0 or y < 0 or x >= W or y >= H or alpha <= 0.0:
        return
    i = (y * W + x) * 3
    if alpha >= 1.0:
        buf[i] = color[0]
        buf[i + 1] = color[1]
        buf[i + 2] = color[2]
        return
    a = alpha
    buf[i] = int(buf[i] * (1.0 - a) + color[0] * a + 0.5)
    buf[i + 1] = int(buf[i + 1] * (1.0 - a) + color[1] * a + 0.5)
    buf[i + 2] = int(buf[i + 2] * (1.0 - a) + color[2] * a + 0.5)


def hspan(x0f, x1f, y, color, alpha=1.0):
    """Fill a horizontal span with fractional edge coverage."""
    if y < 0 or y >= H or alpha <= 0.0:
        return
    x0 = int(math.floor(x0f))
    x1 = int(math.floor(x1f))
    if x1 < 0 or x0 >= W:
        return
    # left edge pixel
    if 0 <= x0 < W:
        frac = 1.0 - (x0f - x0)
        if x0 == x1:
            frac = max(0.0, x1f - x0f)
        blend(x0, y, color, alpha * min(1.0, frac))
    # right edge pixel
    if x1 != x0 and 0 <= x1 < W:
        frac = x1f - x1
        blend(x1, y, color, alpha * min(1.0, frac))
    # solid middle
    lo = max(0, x0 + 1)
    hi = min(W - 1, x1 - 1)
    if hi >= lo:
        i = (y * W + lo) * 3
        r, g, b = color
        if alpha >= 1.0:
            for xx in range(lo, hi + 1):
                buf[i] = r
                buf[i + 1] = g
                buf[i + 2] = b
                i += 3
        else:
            for xx in range(lo, hi + 1):
                buf[i] = int(buf[i] * (1.0 - alpha) + r * alpha + 0.5)
                buf[i + 1] = int(buf[i + 1] * (1.0 - alpha) + g * alpha + 0.5)
                buf[i + 2] = int(buf[i + 2] * (1.0 - alpha) + b * alpha + 0.5)
                i += 3


def ellipse(cx, cy, rx, ry, color, alpha=1.0):
    """Filled ellipse with antialiased edges."""
    y0 = max(0, int(math.floor(cy - ry)))
    y1 = min(H - 1, int(math.ceil(cy + ry)))
    for y in range(y0, y1 + 1):
        dy = (y + 0.5 - cy) / ry
        if abs(dy) >= 1.0:
            continue
        half = rx * math.sqrt(1.0 - dy * dy)
        hspan(cx - half, cx + half, y, color, alpha)


def circle(cx, cy, r, color, alpha=1.0):
    ellipse(cx, cy, r, r, color, alpha)


def poly(points, color, alpha=1.0):
    """Filled polygon (even-odd) with antialiased span edges."""
    if len(points) < 3:
        return
    ys = [p[1] for p in points]
    y0 = max(0, int(math.floor(min(ys))))
    y1 = min(H - 1, int(math.ceil(max(ys))))
    n = len(points)
    for y in range(y0, y1 + 1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            x1, y1p = points[i]
            x2, y2p = points[(i + 1) % n]
            if (y1p <= yc < y2p) or (y2p <= yc < y1p):
                t = (yc - y1p) / (y2p - y1p)
                xs.append(x1 + t * (x2 - x1))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            hspan(xs[k], xs[k + 1], y, color, alpha)


def rrect(x, y, w, h, r, color, alpha=1.0):
    """Filled rounded rectangle."""
    pts = []
    steps = 10
    # corners: top-right, bottom-right, bottom-left, top-left
    for cx, cy, a0 in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0),
                       (x + r, y + h - r, 90), (x + r, y + r, 180)):
        for s in range(steps + 1):
            a = math.radians(a0 + 90.0 * s / steps)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    poly(pts, color, alpha)


def dot_path(points, radius, color, alpha=1.0):
    """Draw a thick polyline as a chain of small discs."""
    for (x, y) in points:
        circle(x, y, radius, color, alpha)


def line_pts(x0, y0, x1, y1, step=1.0):
    dx, dy = x1 - x0, y1 - y0
    n = max(1, int(math.hypot(dx, dy) / step))
    return [(x0 + dx * i / n, y0 + dy * i / n) for i in range(n + 1)]


def arc_pts(cx, cy, rx, ry, a0, a1, step_deg=3.0):
    pts = []
    a = a0
    while a <= a1:
        r = math.radians(a)
        pts.append((cx + rx * math.cos(r), cy + ry * math.sin(r)))
        a += step_deg
    return pts


# ---------------------------------------------------------------- background
for y in range(H):
    t = y / (H - 1)
    r = int(CREAM_TOP[0] * (1 - t) + CREAM_BOT[0] * t + 0.5)
    g = int(CREAM_TOP[1] * (1 - t) + CREAM_BOT[1] * t + 0.5)
    b = int(CREAM_TOP[2] * (1 - t) + CREAM_BOT[2] * t + 0.5)
    i = y * W * 3
    for x in range(W):
        buf[i] = r
        buf[i + 1] = g
        buf[i + 2] = b
        i += 3

# soft warm glow behind the kitten: many faint concentric ellipses so the
# falloff reads as one smooth radial gradient, not rings
for _i in range(24):
    _f = 1.0 - _i / 24.0
    ellipse(512, 430, 400 * _f, 360 * _f, GLOW, 0.022)

# ground shadow under the box
ellipse(512, 898, 330, 34, SHADOW, 0.20)
ellipse(512, 898, 270, 26, SHADOW, 0.18)

# ---------------------------------------------------------------- the box
# front face
rrect(232, 640, 560, 262, 26, BOX)
# left side shading
poly([(232, 666), (292, 666), (292, 902), (232, 902)], BOX_DARK, 0.35)
# top rim / opening
rrect(232, 640, 560, 34, 16, BOX_RIM)
rrect(252, 648, 520, 18, 9, BOX_IN)
# tape strip down the front
poly([(492, 674), (532, 674), (532, 902), (492, 902)], TAPE, 0.55)
# faint cardboard fluting lines
for yy in (730, 780, 830):
    hspan(250, 774, yy, BOX_DARK, 0.18)

# ---------------------------------------------------------------- the kitten
# ears (behind the head)
poly([(348, 372), (392, 268), (448, 356)], FUR)
poly([(576, 356), (632, 268), (676, 372)], FUR)
# inner ears
poly([(372, 356), (394, 300), (424, 344)], PINK_INNER)
poly([(600, 344), (630, 300), (652, 356)], PINK_INNER)
# ear edge shading
dot_path(line_pts(392, 268, 348, 372), 3, FUR_DARK, 0.35)
dot_path(line_pts(632, 268, 676, 372), 3, FUR_DARK, 0.35)

# head
ellipse(512, 486, 212, 188, FUR)
# lighter muzzle / cheeks area
ellipse(512, 560, 150, 96, FUR_LIGHT, 0.75)
ellipse(512, 596, 108, 62, FUR_CREAM, 0.85)

# forehead stripes
for sx in (-58, 0, 58):
    poly([(512 + sx - 13, 330), (512 + sx + 13, 330),
          (512 + sx + 9, 392), (512 + sx - 9, 392)], STRIPE, 0.85)
# cheek stripes
poly([(322, 470), (352, 452), (360, 470), (332, 488)], STRIPE, 0.7)
poly([(330, 512), (360, 496), (366, 514), (336, 530)], STRIPE, 0.7)
poly([(702, 470), (672, 452), (664, 470), (692, 488)], STRIPE, 0.7)
poly([(694, 512), (664, 496), (658, 514), (688, 530)], STRIPE, 0.7)

# chest peeking over the rim
ellipse(512, 668, 118, 58, FUR_CREAM)

# eyes
for ex in (436, 588):
    ellipse(ex, 472, 54, 60, EYE_WHITE)
    circle(ex, 476, 40, IRIS)
    circle(ex, 476, 30, IRIS_DARK, 0.55)
    ellipse(ex, 478, 17, 26, PUPIL)
    circle(ex - 13, 458, 11, (255, 255, 255))
    circle(ex + 11, 488, 5, (255, 255, 255), 0.9)
    # upper lash line
    dot_path(arc_pts(ex, 472, 54, 60, 195, 345, 4), 3, LINE, 0.5)

# blush
ellipse(392, 552, 34, 20, BLUSH, 0.45)
ellipse(632, 552, 34, 20, BLUSH, 0.45)

# nose
poly([(498, 540), (526, 540), (512, 558)], NOSE)
circle(512, 542, 7, NOSE)
# mouth: two small curves under the nose
dot_path(arc_pts(500, 556, 16, 12, 10, 170, 4), 2.5, LINE, 0.75)
dot_path(arc_pts(524, 556, 16, 12, 10, 170, 4), 2.5, LINE, 0.75)

# whiskers
for (wx0, wy0, wx1, wy1) in (
        (392, 528, 300, 512), (394, 548, 304, 548), (396, 566, 312, 584),
        (632, 528, 724, 512), (630, 548, 720, 548), (628, 566, 712, 584)):
    dot_path(line_pts(wx0, wy0, wx1, wy1, 1.5), 1.6, WHISKER, 0.85)

# paws draped over the rim
ellipse(418, 668, 52, 30, FUR)
ellipse(606, 668, 52, 30, FUR)
ellipse(418, 660, 52, 24, FUR_LIGHT, 0.8)
ellipse(606, 660, 52, 24, FUR_LIGHT, 0.8)
# toe lines
for px in (418, 606):
    for tx in (px - 16, px + 2, px + 20):
        dot_path(line_pts(tx, 668, tx, 686, 1.5), 1.8, LINE, 0.5)

# ---------------------------------------------------------------- yarn ball
ellipse(838, 838, 74, 30, SHADOW, 0.18)
circle(838, 800, 72, YARN)
circle(838, 800, 72, YARN_LIGHT, 0.25)
# wound-yarn arcs
dot_path(arc_pts(838, 800, 66, 66, 15, 165, 3), 4, YARN_DARK, 0.8)
dot_path(arc_pts(838, 800, 58, 58, 195, 345, 3), 4, YARN_DARK, 0.8)
dot_path(arc_pts(838, 800, 48, 48, 20, 150, 3), 3.5, YARN_DARK, 0.7)
dot_path(arc_pts(838, 800, 36, 36, 200, 330, 3), 3.5, YARN_DARK, 0.7)
dot_path(arc_pts(838, 800, 24, 24, 10, 170, 3), 3, YARN_DARK, 0.6)
circle(838, 800, 10, YARN_DARK, 0.7)
# loose strand curling from the ball toward the box
pts = []
for t in range(0, 41):
    f = t / 40.0
    pts.append((838 - 118 * f, 862 - 26 * math.sin(f * math.pi) + 8 * f))
dot_path(pts, 3.5, YARN, 0.95)
dot_path(pts, 1.5, YARN_DARK, 0.5)

# ---------------------------------------------------------------- PNG encode
def chunk(ctype, data):
    out = struct.pack(">I", len(data)) + ctype + data
    out += struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF)
    return out


raw = bytearray()
for y in range(H):
    raw.append(0)  # filter: none
    raw += buf[y * W * 3:(y + 1) * W * 3]

png = b"\x89PNG\r\n\x1a\n"
png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
png += chunk(b"IEND", b"")

outdir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "out"
os.makedirs(outdir, exist_ok=True)
path = os.path.join(outdir, "entry.png")
with open(path, "wb") as f:
    f.write(png)
print("wrote %s (%d bytes)" % (path, len(png)))
