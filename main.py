#!/usr/bin/env python3
"""Deny Everything: The Golden Retriever Sofa Cushion Contest.

Draws one editorial cartoon with nothing but the Python standard library:
a golden retriever sitting proudly in the middle of a sofa cushion that
has exploded, fluff everywhere, wearing the calm of a dog who is certain
nothing happened. A slightly crooked halo sells the denial.

The picture is painted on a small RGB raster canvas (bytearray) at twice
the final size, box-downsampled for smooth edges, and written as a PNG
with a hand-rolled encoder (zlib + struct). No network, no third-party
imports, fully deterministic: the only randomness is a fixed-seed PRNG
that scatters the airborne fluff.
"""

import math
import os
import random
import struct
import sys
import zlib

# --------------------------------------------------------------------------
# Palette: warm cream room, teal sofa, golden dog, white stuffing.
# A short punchy palette keeps the gag readable at thumbnail size.
# --------------------------------------------------------------------------
INK = (66, 40, 30)          # dark brown cartoon outline
WALL = (250, 232, 198)      # warm cream wall
WALL_SHADE = (243, 219, 178)
FLOOR = (199, 142, 88)      # wooden floor
FLOOR_LINE = (172, 118, 68)
RUG = (176, 84, 70)         # muted rust rug
RUG_RING = (146, 64, 54)
SOFA = (32, 124, 112)       # teal sofa body
SOFA_DARK = (23, 96, 86)
SOFA_LIGHT = (52, 154, 136)  # intact cushions
SOFA_TORN = (17, 78, 70)    # inside of the burst cushion
FLUFF = (255, 253, 247)     # cushion stuffing
FLUFF_SHADE = (241, 235, 223)
GOLD = (233, 162, 62)       # retriever coat
GOLD_DARK = (198, 122, 40)  # ears and tail shading
GOLD_LIGHT = (246, 190, 96)
CREAM = (255, 241, 216)     # chest, muzzle, paws
NOSE = (54, 37, 33)
HALO = (250, 199, 64)
FRAME = (120, 78, 48)

SIZE = 1024                 # final image is SIZE x SIZE
SS = 2                      # supersample factor for anti-aliased edges


class Canvas:
    """A tiny RGB raster with cartoon shape helpers.

    All drawing coordinates are given in final-image space (0..SIZE);
    the canvas internally stores SS times as many pixels per axis.
    """

    def __init__(self, size, ss):
        self.size = size
        self.ss = ss
        self.w = size * ss
        self.h = size * ss
        self.px = bytearray(self.w * self.h * 3)

    # -- low level ---------------------------------------------------------
    def _span(self, y, x0, x1, color):
        """Fill one horizontal run of device pixels on row y."""
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        row = y * self.w * 3
        self.px[row + x0 * 3: row + (x1 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def fill_all(self, color):
        self.px[:] = bytes(color) * (self.w * self.h)

    # -- shapes (coordinates in final-image space) -------------------------
    def rect(self, x, y, w, h, color):
        s = self.ss
        x0, x1 = int(x * s), int((x + w) * s) - 1
        for yy in range(int(y * s), int((y + h) * s)):
            self._span(yy, x0, x1, color)

    def ellipse(self, cx, cy, rx, ry, color):
        s = self.ss
        cx, cy, rx, ry = cx * s, cy * s, rx * s, ry * s
        y0, y1 = int(cy - ry), int(cy + ry)
        for yy in range(y0, y1 + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            self._span(yy, int(cx - dx), int(cx + dx), color)

    def outlined_ellipse(self, cx, cy, rx, ry, fill, line=INK, lw=7):
        self.ellipse(cx, cy, rx + lw / 2, ry + lw / 2, line)
        self.ellipse(cx, cy, rx - lw / 2, ry - lw / 2, fill)

    def polygon(self, points, color):
        """Scanline polygon fill; points are (x, y) in image space."""
        s = self.ss
        pts = [(x * s, y * s) for x, y in points]
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys)), int(max(ys))
        n = len(pts)
        for yy in range(y0, y1 + 1):
            nodes = []
            for i in range(n):
                x1, yy1 = pts[i]
                x2, yy2 = pts[(i + 1) % n]
                if yy1 == yy2:
                    continue
                if (yy1 <= yy < yy2) or (yy2 <= yy < yy1):
                    nodes.append(x1 + (yy - yy1) * (x2 - x1) / (yy2 - yy1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(yy, int(nodes[i]), int(nodes[i + 1]), color)

    def thick_line(self, x1, y1, x2, y2, width, color):
        """A capsule: stamp filled circles along the segment."""
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(1, int(dist / max(1.0, width * 0.25)))
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                         width / 2, width / 2, color)

    def polyline(self, points, width, color):
        for a, b in zip(points, points[1:]):
            self.thick_line(a[0], a[1], b[0], b[1], width, color)

    def outlined_polygon(self, points, fill, line=INK, lw=7):
        self.polygon(points, fill)
        ring = list(points) + [points[0]]
        self.polyline(ring, lw, line)

    def rounded_rect(self, x, y, w, h, r, fill, line=INK, lw=7):
        """Rounded rectangle built from rects + corner circles."""
        def shape(inset, color):
            x0, y0 = x + inset, y + inset
            w0, h0 = w - 2 * inset, h - 2 * inset
            r0 = max(1, r - inset)
            self.rect(x0 + r0, y0, w0 - 2 * r0, h0, color)
            self.rect(x0, y0 + r0, w0, h0 - 2 * r0, color)
            for cx, cy in ((x0 + r0, y0 + r0), (x0 + w0 - r0, y0 + r0),
                           (x0 + r0, y0 + h0 - r0), (x0 + w0 - r0, y0 + h0 - r0)):
                self.ellipse(cx, cy, r0, r0, color)
        if line is not None:
            shape(0, line)
            shape(lw / 2, fill)
        else:
            shape(0, fill)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, tilt=0.0):
        """Stroke an elliptical arc (angles in radians, optional tilt)."""
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 3))
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            ex, ey = rx * math.cos(a), ry * math.sin(a)
            px = cx + ex * math.cos(tilt) - ey * math.sin(tilt)
            py = cy + ex * math.sin(tilt) + ey * math.cos(tilt)
            if prev is not None:
                self.thick_line(prev[0], prev[1], px, py, width, color)
            prev = (px, py)

    def cloud(self, cx, cy, rx, ry, fill=FLUFF, line=INK, lw=6, seed=1):
        """A puffy stuffing cloud: union of overlapping ellipses.

        Drawing every outline ellipse first and every fill ellipse second
        leaves a clean outer rim with no interior seams.
        """
        rng = random.Random(seed)
        bumps = [(0.0, 0.05, 0.92, 0.9)]
        for _ in range(8):
            bumps.append((rng.uniform(-0.72, 0.72), rng.uniform(-0.62, 0.3),
                          rng.uniform(0.4, 0.62), rng.uniform(0.48, 0.78)))
        if line is not None:
            for ox, oy, sx, sy in bumps:
                self.ellipse(cx + ox * rx, cy + oy * ry,
                             rx * sx + lw / 2, ry * sy + lw / 2, line)
        for ox, oy, sx, sy in bumps:
            self.ellipse(cx + ox * rx, cy + oy * ry, rx * sx, ry * sy, fill)
        if fill == FLUFF:
            # two small shade puffs tucked low, so it reads as stuffing
            # rather than one big yolk-like ellipse in the middle
            self.ellipse(cx - rx * 0.3, cy + ry * 0.52, rx * 0.24, ry * 0.2,
                         FLUFF_SHADE)
            self.ellipse(cx + rx * 0.34, cy + ry * 0.58, rx * 0.2, ry * 0.17,
                         FLUFF_SHADE)

    def fluff_bit(self, cx, cy, r, seed=1):
        """One small airborne wad of stuffing."""
        self.cloud(cx, cy, r, r * 0.82, seed=seed, lw=4.5)


# --------------------------------------------------------------------------
# The scene, back to front.
# --------------------------------------------------------------------------
def draw_room(c):
    c.fill_all(WALL)
    c.rect(0, 790, SIZE, 26, WALL_SHADE)          # skirting shadow
    c.rect(0, 816, SIZE, SIZE - 816, FLOOR)       # floorboards
    for i, y in enumerate(range(856, SIZE, 44)):
        c.rect(0, y, SIZE, 4, FLOOR_LINE)
        # staggered board joints
        for x in range((i * 173) % 340, SIZE, 340):
            c.rect(x, y - 40, 4, 40, FLOOR_LINE)
    # rug the sofa sits on
    c.outlined_ellipse(512, 922, 452, 88, RUG, line=RUG_RING, lw=10)
    c.arc(512, 922, 400, 66, 0, math.tau, 5, RUG_RING)

    # a picture frame knocked askew by the blast (secondary gag)
    cx, cy, tilt = 168, 158, -0.10
    def rot(x, y):
        return (cx + x * math.cos(tilt) - y * math.sin(tilt),
                cy + x * math.sin(tilt) + y * math.cos(tilt))
    frame = [rot(-105, -78), rot(105, -78), rot(105, 78), rot(-105, 78)]
    c.outlined_polygon(frame, (214, 236, 240), line=FRAME, lw=14)
    inner = [rot(-84, -57), rot(84, -57), rot(84, 57), rot(-84, 57)]
    c.polygon(inner, (178, 220, 232))
    sun = rot(48, -28)
    c.ellipse(sun[0], sun[1], 20, 20, HALO)
    hill = [rot(-84, 57), rot(-30, 2), rot(18, 34), rot(52, 8), rot(84, 40),
            rot(84, 57)]
    c.polygon(hill, (110, 168, 104))


def draw_sofa(c):
    # legs first, behind everything
    for x in (150, 838):
        c.rounded_rect(x, 806, 36, 62, 8, FRAME)
    # backrest shell
    c.rounded_rect(104, 352, 816, 356, 64, SOFA_DARK)
    # intact side back-cushions (the middle one is the crime scene)
    c.rounded_rect(146, 388, 222, 252, 40, SOFA_LIGHT)
    c.rounded_rect(656, 388, 222, 252, 40, SOFA_LIGHT)
    # cushion buttons on the survivors
    for bx, by in ((257, 500), (767, 500)):
        c.ellipse(bx, by, 11, 11, SOFA_DARK)
        c.arc(bx, by, 26, 26, 0, math.tau, 4, SOFA_DARK)
    # the burst middle back-cushion: dark torn shell behind the dog
    c.rounded_rect(384, 388, 256, 252, 40, SOFA_TORN)
    # jagged burst seam splitting it, stuffing bulging through
    seam = [(512, 396), (486, 448), (522, 486), (488, 532), (524, 574),
            (500, 636), (512, 640), (540, 580), (512, 538), (548, 492),
            (514, 452), (538, 400)]
    c.polygon(seam, FLUFF)
    # seat base / front face
    c.rounded_rect(104, 648, 816, 176, 36, SOFA)
    c.rect(120, 780, 784, 8, SOFA_DARK)
    # intact side seat-cushions
    c.rounded_rect(196, 618, 216, 84, 34, SOFA_LIGHT)
    c.rounded_rect(612, 618, 216, 84, 34, SOFA_LIGHT)
    # arms, drawn over the seat ends
    c.rounded_rect(58, 512, 158, 312, 58, SOFA)
    c.rounded_rect(808, 512, 158, 312, 58, SOFA)
    c.outlined_ellipse(137, 540, 62, 34, SOFA_LIGHT, lw=6)
    c.outlined_ellipse(887, 540, 62, 34, SOFA_LIGHT, lw=6)


def draw_explosion(c):
    """Torn fabric flaps and the stuffing mound the dog sits in."""
    # stuffing erupting behind the dog's shoulders
    c.cloud(372, 512, 96, 78, seed=11)
    c.cloud(656, 506, 100, 82, seed=12)
    c.cloud(512, 470, 120, 70, seed=13)
    # the great drift across the seat
    c.cloud(322, 668, 112, 58, seed=14)
    c.cloud(702, 668, 112, 58, seed=15)
    c.cloud(512, 706, 196, 62, seed=16)
    # torn fabric flaps of the burst cushion, peeled up and outward so
    # their jagged edges silhouette against the pale stuffing
    left_flap = [(448, 690), (352, 640), (396, 612), (306, 574), (362, 548),
                 (292, 486), (378, 514), (414, 576), (448, 630)]
    c.outlined_polygon(left_flap, SOFA_TORN, lw=7)
    c.polyline([(430, 660), (372, 596), (340, 540)], 5, SOFA_LIGHT)
    # right flap, mirrored by hand so it is not a perfect twin
    right_flap = [(578, 690), (676, 636), (630, 606), (724, 566), (664, 542),
                  (738, 478), (650, 510), (614, 574), (578, 630)]
    c.outlined_polygon(right_flap, SOFA_TORN, lw=7)
    c.polyline([(598, 660), (658, 592), (692, 532)], 5, SOFA_LIGHT)


def draw_dog(c):
    # tail curling out to the right, fluff stuck to the tip
    tail = [(664, 724), (748, 748), (812, 724), (838, 668)]
    c.polyline(tail, 58, INK)
    c.polyline(tail, 42, GOLD_DARK)
    c.polyline(tail, 20, GOLD)

    # haunches spread wide, planted in the wreckage
    c.outlined_ellipse(366, 692, 108, 96, GOLD, lw=8)
    c.outlined_ellipse(658, 692, 108, 96, GOLD, lw=8)
    # torso, chest out
    c.outlined_ellipse(512, 566, 156, 186, GOLD, lw=8)
    # front legs: two straight pillars of innocence, tops tucked
    # under the chest bib drawn next so they grow out of the body
    for x in (424, 548):
        c.rounded_rect(x, 560, 52, 218, 24, GOLD, lw=8)
    # cream chest bib
    c.ellipse(512, 590, 92, 142, CREAM)
    c.arc(512, 590, 92, 142, math.radians(30), math.radians(150), 5, GOLD_DARK)
    # two soft scallops where the bib meets the gold at the throat
    c.arc(478, 470, 34, 20, math.radians(15), math.radians(165), 6, GOLD_DARK)
    c.arc(546, 470, 34, 20, math.radians(15), math.radians(165), 6, GOLD_DARK)
    # front paws resting on the fluff
    c.outlined_ellipse(450, 782, 48, 28, CREAM, lw=7)
    c.outlined_ellipse(574, 782, 48, 28, CREAM, lw=7)
    for px in (450, 574):
        for dx in (-16, 16):
            c.thick_line(px + dx, 764, px + dx, 786, 5, INK)
    # hind paws splayed at the sides
    c.outlined_ellipse(316, 780, 64, 30, CREAM, lw=7)
    c.outlined_ellipse(708, 780, 64, 30, CREAM, lw=7)
    for px in (316, 708):
        for dx in (-22, 0, 22):
            c.thick_line(px + dx, 762, px + dx, 786, 5, INK)

    # ears first so the head overlaps their inner edges
    c.outlined_ellipse(374, 366, 56, 116, GOLD_DARK, lw=8)
    c.outlined_ellipse(650, 366, 56, 116, GOLD_DARK, lw=8)
    c.ellipse(368, 380, 30, 82, GOLD)
    c.ellipse(656, 380, 30, 82, GOLD)

    # head held high
    c.outlined_ellipse(512, 336, 152, 138, GOLD, lw=8)
    # soft cheek warmth, kept small so it does not read as spots
    c.ellipse(420, 412, 38, 32, GOLD_LIGHT)
    c.ellipse(604, 412, 38, 32, GOLD_LIGHT)

    # muzzle
    c.outlined_ellipse(512, 408, 90, 64, CREAM, lw=7)
    # nose, with a guilty shine
    c.outlined_ellipse(512, 376, 36, 26, NOSE, line=INK, lw=5)
    c.ellipse(498, 366, 11, 7, (255, 255, 255))
    # philtrum and the smug closed-mouth smile, a touch asymmetric
    c.thick_line(512, 400, 512, 426, 6, INK)
    c.arc(482, 412, 36, 26, math.radians(10), math.radians(105), 8, INK)
    c.arc(544, 410, 38, 28, math.radians(65), math.radians(172), 8, INK)
    # chin dimple of total innocence
    c.arc(512, 448, 18, 10, math.radians(20), math.radians(160), 5, GOLD_DARK)

    # eyes: whites with pupils slid sideways, looking anywhere but at you
    for ex in (452, 572):
        c.outlined_ellipse(ex, 322, 31, 36, (255, 255, 255), lw=6)
        c.ellipse(ex + 15, 314, 15, 19, NOSE)          # pupil, far right
        c.ellipse(ex + 20, 306, 5, 6, (255, 255, 255))  # glint
    # raised brows, one higher: "who, me?"
    c.arc(448, 276, 40, 20, math.radians(195), math.radians(330), 9, INK)
    c.arc(576, 264, 40, 20, math.radians(210), math.radians(345), 9, INK)

    # halo, knocked slightly crooked, with stuffing stuck to it
    c.arc(512, 150, 104, 30, 0, math.tau, 17, INK, tilt=-0.07)
    c.arc(512, 150, 104, 30, 0, math.tau, 11, HALO, tilt=-0.07)

    # evidence the dog has not noticed: fluff on head, ear, nose, halo
    c.fluff_bit(452, 214, 30, seed=21)
    c.fluff_bit(636, 292, 24, seed=22)
    c.fluff_bit(548, 362, 17, seed=23)     # right on the nose
    c.fluff_bit(596, 128, 20, seed=24)     # on the halo
    c.fluff_bit(830, 656, 26, seed=25)     # on the tail tip


def draw_fallout(c):
    """Fluff drifts in front of the sofa and wads still in the air."""
    # stuffing spilling over the right end of the seat front
    c.cloud(676, 818, 56, 34, seed=39)
    # front drift spilling over the seat edge, low enough that the
    # paws planted in it stay visible
    c.cloud(392, 830, 104, 44, seed=31)
    c.cloud(512, 842, 100, 42, seed=33)
    # piles on the rug and floor
    c.cloud(196, 906, 104, 58, seed=34)
    c.cloud(828, 910, 108, 60, seed=35)
    c.cloud(512, 950, 132, 54, seed=36)
    c.cloud(120, 848, 64, 42, seed=37)
    c.cloud(912, 844, 66, 44, seed=38)
    # a torn scrap of teal fabric on the floor, and the cushion button
    scrap = [(286, 884), (352, 862), (338, 892), (384, 898), (330, 922),
             (292, 910)]
    c.outlined_polygon(scrap, SOFA, lw=6)
    c.outlined_ellipse(726, 892, 17, 17, SOFA_DARK, lw=5)
    c.ellipse(726, 892, 5, 5, INK)

    # airborne wads, seeded so every run scatters them identically;
    # kept clear of the face so the denial stays readable
    rng = random.Random(20261215)
    placed = 0
    while placed < 44:
        x = rng.uniform(36, 988)
        y = rng.uniform(40, 780)
        if 360 < x < 664 and 180 < y < 500:
            continue  # not over the head
        r = rng.uniform(9, 26) * (1.25 if y > 560 else 1.0)
        c.fluff_bit(x, y, r, seed=100 + placed)
        placed += 1
    # a few hero wads framing the dog
    c.fluff_bit(268, 300, 34, seed=201)
    c.fluff_bit(764, 268, 38, seed=202)
    c.fluff_bit(216, 520, 30, seed=203)
    c.fluff_bit(820, 470, 28, seed=204)


def render():
    c = Canvas(SIZE, SS)
    draw_room(c)
    draw_sofa(c)
    draw_explosion(c)
    draw_dog(c)
    draw_fallout(c)
    return c


# --------------------------------------------------------------------------
# Downsample + PNG encode (stdlib only).
# --------------------------------------------------------------------------
def downsample(c):
    """Box-average the supersampled canvas to SIZE x SIZE RGB rows."""
    rows = []
    w = c.w
    px = c.px
    for y in range(SIZE):
        row = bytearray(SIZE * 3)
        base0 = (2 * y) * w * 3
        base1 = (2 * y + 1) * w * 3
        for x in range(SIZE):
            i0 = base0 + 6 * x
            i1 = base1 + 6 * x
            o = 3 * x
            row[o] = (px[i0] + px[i0 + 3] + px[i1] + px[i1 + 3]) >> 2
            row[o + 1] = (px[i0 + 1] + px[i0 + 4] + px[i1 + 1] + px[i1 + 4]) >> 2
            row[o + 2] = (px[i0 + 2] + px[i0 + 5] + px[i1 + 2] + px[i1 + 5]) >> 2
        rows.append(bytes(row))
    return rows


def write_png(path, rows):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + row for row in rows)  # filter type 0 per row
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    rows = downsample(render())
    n = write_png(out, rows)
    print(f"wrote {out}: {SIZE}x{SIZE}, {n} bytes")


if __name__ == "__main__":
    main()
