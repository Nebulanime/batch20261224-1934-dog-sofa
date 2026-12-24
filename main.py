#!/usr/bin/env python3
"""Wasn't Me. -- a golden retriever, a ruined teal sofa, total innocence.

Pure standard-library renderer: a small scanline rasterizer (spans,
ellipses, polygons, thick strokes, alpha blending, gradients) drawing
at 2x and box-downsampling to 1024x1024, plus a zlib/struct PNG encoder.
No third-party imports, no embedded image data: every pixel is drawn.
"""

import math
import os
import random
import struct
import sys
import zlib

W = 1024
H = 1024
SS = 2  # supersample factor for smooth storybook edges

# ---------------------------------------------------------------- palette
INK = (74, 44, 28)          # warm brown outline
WALL_TOP = (246, 230, 196)
WALL_BOT = (233, 207, 162)
FLOOR = (201, 160, 119)
FLOOR_LINE = (166, 124, 86)
RUG = (176, 72, 60)
RUG_IN = (198, 94, 74)
TEAL = (19, 124, 135)
TEAL_DARK = (11, 90, 101)
TEAL_DEEP = (8, 68, 78)
TEAL_LITE = (42, 152, 160)
GOLD = (233, 165, 77)
GOLD_LITE = (246, 191, 105)
GOLD_DEEP = (205, 128, 47)
EAR = (198, 117, 45)
EAR_DARK = (168, 92, 34)
CREAM = (253, 239, 206)
FLUFF = (255, 252, 244)
FLUFF_SHADE = (227, 219, 201)
FLUFF_LINE = (196, 184, 162)
NOSE = (62, 38, 34)
PINK = (244, 130, 148)
BLUSH = (242, 150, 128)
HALO = (250, 196, 52)
WOOD = (146, 94, 54)
PAPER = (214, 232, 228)
PANE = (252, 243, 205)
FRAME = (190, 154, 102)


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t + 0.5) for i in range(3))


# ---------------------------------------------------------------- canvas
class Canvas:
    """RGB pixel buffer with scanline-span drawing primitives.

    All public coordinates are in final-image space; internally they are
    scaled by SS.  Opaque spans are slice assignments (fast); alpha spans
    blend per pixel and are only used for small soft shapes.
    """

    def __init__(self, w, h, scale):
        self.s = scale
        self.w = w * scale
        self.h = h * scale
        self.buf = bytearray(self.w * self.h * 3)

    # -- low level ------------------------------------------------------
    def span(self, y, x0, x1, color, alpha=255):
        """Fill one device row between device x0..x1 inclusive."""
        if y < 0 or y >= self.h:
            return
        if x0 > x1:
            x0, x1 = x1, x0
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x0 > x1:
            return
        row = y * self.w * 3
        a = row + x0 * 3
        b = row + (x1 + 1) * 3
        if alpha >= 255:
            self.buf[a:b] = bytes(color) * (x1 - x0 + 1)
        else:
            inv = 255 - alpha
            buf = self.buf
            r, g, bl = color
            for i in range(a, b, 3):
                buf[i] = (r * alpha + buf[i] * inv) // 255
                buf[i + 1] = (g * alpha + buf[i + 1] * inv) // 255
                buf[i + 2] = (bl * alpha + buf[i + 2] * inv) // 255

    def _rows(self, y0, y1):
        return range(max(0, int(math.floor(y0 * self.s))),
                     min(self.h, int(math.ceil(y1 * self.s)) + 1))

    # -- shapes ---------------------------------------------------------
    def rect(self, x0, y0, x1, y1, color, alpha=255):
        s = self.s
        xa, xb = int(round(x0 * s)), int(round(x1 * s))
        for y in self._rows(y0, y1):
            self.span(y, xa, xb, color, alpha)

    def vgradient(self, x0, y0, x1, y1, top, bottom):
        steps = max(1, int(y1 - y0))
        for i in range(steps + 1):
            y = y0 + i
            self.rect(x0, y, x1, y + 1, mix(top, bottom, i / steps))

    def ellipse(self, cx, cy, rx, ry, color, alpha=255, y_above=None,
                y_below=None):
        s = self.s
        for y in self._rows(cy - ry, cy + ry):
            fy = (y + 0.5) / s
            if y_above is not None and fy > y_above:
                continue
            if y_below is not None and fy < y_below:
                continue
            t = (fy - cy) / ry
            if t <= -1.0 or t >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            self.span(y, int(round((cx - dx) * s)),
                      int(round((cx + dx) * s)), color, alpha)

    def circle(self, cx, cy, r, color, alpha=255):
        self.ellipse(cx, cy, r, r, color, alpha)

    def rrect(self, x0, y0, x1, y1, r, color, alpha=255):
        s = self.s
        r = min(r, (x1 - x0) / 2.0, (y1 - y0) / 2.0)
        for y in self._rows(y0, y1):
            fy = (y + 0.5) / s
            inset = 0.0
            if fy < y0 + r:
                dy = (y0 + r) - fy
                inset = r - math.sqrt(max(0.0, r * r - dy * dy))
            elif fy > y1 - r:
                dy = fy - (y1 - r)
                inset = r - math.sqrt(max(0.0, r * r - dy * dy))
            self.span(y, int(round((x0 + inset) * s)),
                      int(round((x1 - inset) * s)), color, alpha)

    def poly(self, pts, color, alpha=255):
        s = self.s
        ys = [p[1] for p in pts]
        n = len(pts)
        for y in self._rows(min(ys), max(ys)):
            fy = (y + 0.5) / s
            nodes = []
            for i in range(n):
                x_a, y_a = pts[i]
                x_b, y_b = pts[(i + 1) % n]
                if (y_a <= fy < y_b) or (y_b <= fy < y_a):
                    nodes.append(x_a + (fy - y_a) * (x_b - x_a) / (y_b - y_a))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, int(round(nodes[i] * s)),
                          int(round(nodes[i + 1] * s)), color, alpha)

    # -- strokes --------------------------------------------------------
    def line(self, x0, y0, x1, y1, width, color, alpha=255):
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(dist / max(1.0, width * 0.12)))
        r = width / 2.0
        for i in range(steps + 1):
            t = i / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                        r, color, alpha)

    def polyline(self, pts, width, color, alpha=255, closed=False):
        seq = list(pts) + ([pts[0]] if closed else [])
        for i in range(len(seq) - 1):
            self.line(seq[i][0], seq[i][1], seq[i + 1][0], seq[i + 1][1],
                      width, color, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, alpha=255,
            tilt=0.0):
        """Elliptical arc, angles in degrees, y axis pointing down."""
        sweep = abs(a1 - a0)
        steps = max(4, int(sweep / 3.0))
        ct, st = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
        prev = None
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            ex, ey = rx * math.cos(a), ry * math.sin(a)
            p = (cx + ex * ct - ey * st, cy + ex * st + ey * ct)
            if prev is not None:
                self.line(prev[0], prev[1], p[0], p[1], width, color, alpha)
            prev = p

    # -- outlined conveniences ------------------------------------------
    def ellipse_o(self, cx, cy, rx, ry, fill, ow=5, outline=INK,
                  alpha=255):
        self.ellipse(cx, cy, rx, ry, outline, alpha)
        self.ellipse(cx, cy, max(1, rx - ow), max(1, ry - ow), fill, alpha)

    def rrect_o(self, x0, y0, x1, y1, r, fill, ow=5, outline=INK):
        self.rrect(x0, y0, x1, y1, r, outline)
        self.rrect(x0 + ow, y0 + ow, x1 - ow, y1 - ow,
                   max(2, r - ow), fill)

    def poly_o(self, pts, fill, ow=5, outline=INK):
        self.poly(pts, fill)
        self.polyline(pts, ow, outline, closed=True)

    # -- output ---------------------------------------------------------
    def downsample(self):
        """Box-downsample SS x SS blocks to the final RGB bytes."""
        s, w, buf = self.s, self.w, self.buf
        if s == 1:
            return bytes(buf)
        out = bytearray(W * H * 3)
        stride = w * 3
        n = s * s
        half = n // 2
        for y in range(H):
            src_rows = [(y * s + k) * stride for k in range(s)]
            dst = y * W * 3
            for x in range(W):
                base = x * s * 3
                for ch in range(3):
                    total = half
                    for r0 in src_rows:
                        row = r0 + base + ch
                        for k in range(s):
                            total += buf[row + k * 3]
                    out[dst + ch] = total // n
                dst += 3
        return bytes(out)


# ---------------------------------------------------------------- scene bits
def fluff(cv, cx, cy, size, rng, puffs=7):
    """One cloud of sofa stuffing: overlapping outlined white lobes."""
    lobes = []
    for i in range(puffs):
        ang = rng.uniform(0, math.tau)
        rad = rng.uniform(0, size * 0.55)
        lobes.append((cx + math.cos(ang) * rad,
                      cy + math.sin(ang) * rad * 0.62,
                      size * rng.uniform(0.34, 0.52)))
    lobes.append((cx, cy, size * 0.55))
    for (x, y, r) in lobes:                      # soft grey rim first
        cv.circle(x, y + 2, r, FLUFF_LINE)
    for (x, y, r) in lobes:                      # then the white body
        cv.circle(x, y, max(2.0, r - 3), FLUFF)
    for (x, y, r) in lobes[::2]:                 # broken shading arcs
        a = rng.uniform(15, 70)
        cv.arc(x, y, r * 0.62, r * 0.5, a, a + rng.uniform(45, 85),
               3, FLUFF_SHADE)


def scrap(cv, cx, cy, size, ang):
    """A torn triangle of teal upholstery fabric."""
    pts = []
    for da, rr in ((0, 1.0), (130, 0.72), (235, 0.9)):
        a = math.radians(ang + da)
        pts.append((cx + math.cos(a) * size * rr,
                    cy + math.sin(a) * size * rr * 0.8))
    cv.poly_o(pts, TEAL, ow=4)


def dashes(cv, rng, count, box, color=(255, 255, 255), alpha=170):
    """Short stitch / motion dashes scattered in a box."""
    x0, y0, x1, y1 = box
    for _ in range(count):
        x = rng.uniform(x0, x1)
        y = rng.uniform(y0, y1)
        a = rng.uniform(0, math.tau)
        ln = rng.uniform(9, 20)
        cv.line(x, y, x + math.cos(a) * ln, y + math.sin(a) * ln,
                3.5, color, alpha=alpha)


def draw():
    rng = random.Random(20261224)
    cv = Canvas(W, H, SS)

    # ---- room ---------------------------------------------------------
    cv.vgradient(0, 0, W, 706, WALL_TOP, WALL_BOT)
    cv.rect(0, 706, W, H, FLOOR)
    cv.rect(0, 700, W, 708, FLOOR_LINE)
    for y in (770, 845, 925):
        cv.rect(0, y, W, y + 4, FLOOR_LINE, alpha=140)
    for x in (120, 330, 700, 905):
        cv.line(x, 712, x - 26, H, 4, FLOOR_LINE, alpha=110)

    # crooked paw picture, top left
    frame = [(96, 104), (272, 76), (294, 248), (118, 276)]
    cv.poly_o(frame, WOOD, ow=6)
    inner = [(118, 122), (254, 100), (272, 232), (138, 254)]
    cv.poly(inner, PAPER)
    cv.ellipse(196, 188, 34, 28, (96, 128, 128))          # paw pad
    for (px, py) in ((158, 152), (186, 140), (216, 142), (240, 158)):
        cv.ellipse(px, py, 13, 17, (96, 128, 128))        # toes

    # window, top right
    cv.rrect_o(814, 52, 988, 342, 10, PANE, ow=9, outline=FRAME)
    cv.rect(895, 56, 905, 338, FRAME)
    cv.rect(818, 192, 984, 202, FRAME)
    cv.poly([(830, 320), (900, 70), (940, 70), (870, 320)],
            (255, 255, 255), alpha=70)                    # glass sheen

    # rug
    cv.ellipse(512, 946, 452, 96, INK)
    cv.ellipse(512, 942, 446, 90, RUG)
    cv.ellipse(512, 940, 392, 72, RUG_IN)
    cv.ellipse(512, 880, 330, 46, (90, 40, 30), alpha=70)  # sofa shadow

    # ---- sofa ---------------------------------------------------------
    cv.rrect_o(88, 318, 936, 712, 58, TEAL, ow=6)         # back
    cv.rrect(104, 336, 920, 430, 44, TEAL_LITE, alpha=90)  # top light
    for x in (372, 652):                                   # cushion seams
        cv.line(x, 348, x, 640, 5, TEAL_DEEP, alpha=150)
    cv.rrect_o(148, 624, 876, 868, 40, TEAL_DARK, ow=6)    # seat base
    cv.rrect(168, 640, 856, 724, 30, TEAL, alpha=255)      # seat cushion
    cv.line(512, 648, 512, 716, 5, TEAL_DEEP, alpha=150)
    cv.rrect_o(50, 498, 212, 820, 52, TEAL, ow=6)          # left arm
    cv.rrect_o(812, 498, 974, 820, 52, TEAL, ow=6)         # right arm
    cv.ellipse(131, 540, 66, 40, TEAL_LITE, alpha=110)
    cv.ellipse(893, 540, 66, 40, TEAL_LITE, alpha=110)
    for (bx, by) in ((262, 560), (762, 560), (131, 640), (893, 640)):
        cv.circle(bx, by, 9, TEAL_DEEP)                    # buttons

    # torn holes in the upholstery (dark gashes, fluff added later)
    cv.poly_o([(120, 420), (205, 392), (238, 452), (160, 492), (112, 462)],
              TEAL_DEEP, ow=4)
    cv.poly_o([(790, 400), (892, 386), (916, 462), (822, 496), (778, 448)],
              TEAL_DEEP, ow=4)
    cv.poly_o([(118, 626), (196, 606), (214, 676), (138, 700)],
              TEAL_DEEP, ow=4)
    cv.poly_o([(826, 618), (908, 604), (924, 680), (846, 702)],
              TEAL_DEEP, ow=4)

    # stuffing bursting out behind the dog
    fluff(cv, 212, 468, 96, rng, puffs=9)
    fluff(cv, 822, 458, 98, rng, puffs=9)
    fluff(cv, 150, 392, 62, rng)
    fluff(cv, 882, 388, 64, rng)
    fluff(cv, 108, 590, 56, rng)
    fluff(cv, 918, 588, 58, rng)
    fluff(cv, 268, 668, 84, rng, puffs=8)
    fluff(cv, 764, 662, 84, rng, puffs=8)

    # ---- dog body -----------------------------------------------------
    # tail, low on the right with a cream tip
    cv.poly_o([(648, 742), (806, 668), (848, 700), (712, 812), (640, 800)],
              GOLD_DEEP, ow=6)
    cv.ellipse_o(806, 694, 34, 27, CREAM, ow=5)

    # haunches + torso
    cv.ellipse_o(512, 706, 238, 218, GOLD, ow=6)
    cv.ellipse(392, 790, 96, 92, GOLD_DEEP, alpha=70)      # side shade
    cv.ellipse(640, 790, 96, 92, GOLD_DEEP, alpha=70)
    # cream chest bib
    cv.poly([(512, 500), (616, 636), (560, 780), (512, 826),
             (464, 780), (408, 636)], CREAM)
    cv.ellipse(512, 560, 86, 74, CREAM)

    # hind paws peeking out at the base
    cv.ellipse_o(352, 868, 72, 34, GOLD_LITE, ow=6)
    cv.ellipse_o(648, 878, 66, 32, GOLD_LITE, ow=6)
    for px in (332, 362):
        cv.line(px, 852, px, 878, 5, INK)

    # ripped cushion chunk the right paw is planted on
    cv.poly_o([(612, 826), (724, 782), (806, 830), (782, 906),
               (648, 912), (600, 872)], TEAL, ow=6)
    cv.poly([(648, 838), (724, 806), (772, 842), (700, 884), (640, 872)],
            TEAL_DEEP)
    fluff(cv, 706, 856, 52, rng)

    # front legs: left straight, right reaching onto the chunk
    cv.rrect_o(406, 636, 494, 862, 42, GOLD, ow=6)
    cv.line(600, 656, 678, 792, 92, INK)                   # right leg outline
    cv.line(600, 656, 678, 792, 80, GOLD)
    cv.ellipse_o(450, 876, 64, 32, GOLD_LITE, ow=6)        # left paw
    for px in (430, 460):
        cv.line(px, 860, px, 888, 5, INK)                  # toe lines
    cv.ellipse_o(692, 818, 68, 34, GOLD_LITE, ow=6)        # guilty paw
    for px in (670, 700):
        cv.line(px, 802, px, 830, 5, INK)

    # ---- head ---------------------------------------------------------
    # long ears first so the head overlaps their inner edges
    cv.ellipse_o(332, 458, 74, 168, EAR, ow=6)
    cv.ellipse_o(692, 458, 74, 168, EAR, ow=6)
    for ex in (332, 692):
        for ey in (430, 500, 566):
            cv.arc(ex, ey, 46, 30, 25, 155, 4, EAR_DARK, alpha=180)

    cv.ellipse_o(512, 362, 182, 178, GOLD, ow=6)           # skull
    cv.ellipse(512, 252, 110, 54, GOLD_LITE, alpha=55)     # forehead light
    cv.ellipse(390, 462, 44, 52, GOLD_LITE, alpha=70)      # cheeks
    cv.ellipse(634, 462, 44, 52, GOLD_LITE, alpha=70)
    cv.ellipse(404, 430, 40, 20, BLUSH, alpha=150)         # blush
    cv.ellipse(620, 430, 40, 20, BLUSH, alpha=150)

    # muzzle, nose, smirk, tongue tip
    cv.ellipse_o(512, 458, 96, 76, CREAM, ow=5)
    cv.ellipse_o(512, 424, 50, 36, NOSE, ow=4)
    cv.ellipse(494, 412, 16, 9, (255, 255, 255), alpha=150)
    cv.line(512, 458, 512, 486, 5, INK)
    cv.arc(512, 462, 46, 34, 18, 96, 6, INK)               # smirk, right
    cv.arc(512, 462, 40, 30, 96, 148, 5, INK)              # small left lip
    cv.ellipse_o(562, 508, 25, 30, PINK, ow=5)             # tongue tip
    cv.line(562, 490, 562, 520, 4, (196, 84, 104))

    # half-lidded side-eye: whites, pupils slid left, heavy gold lids
    for ex in (442, 582):
        cv.ellipse_o(ex, 348, 44, 36, (255, 255, 255), ow=5)
        cv.circle(ex - 21, 357, 16, (38, 26, 22))          # pupil, side-eye
        cv.circle(ex - 27, 350, 5, (255, 255, 255))        # glint
        cv.ellipse(ex, 348, 46, 38, GOLD, y_above=344)     # drooping lid
        cv.arc(ex, 348, 45, 37, 8, 172, 6, INK)            # lid line
    # raised innocent brows
    cv.arc(442, 300, 52, 30, 195, 338, 8, INK)
    cv.arc(582, 300, 52, 30, 202, 345, 8, INK)

    # tilted halo, floating just above the fluff on his head
    cv.arc(512, 112, 108, 27, 0, 360, 11, HALO, tilt=-8)
    cv.arc(512, 112, 108, 27, 200, 320, 4, (255, 236, 160), tilt=-8)

    # ---- fluff on the dog + airborne ----------------------------------
    fluff(cv, 512, 158, 66, rng, puffs=8)                  # on his head
    fluff(cv, 330, 332, 50, rng)                           # left ear
    fluff(cv, 682, 428, 46, rng)                           # right cheek
    fluff(cv, 554, 404, 20, rng, puffs=5)                  # on his nose
    fluff(cv, 452, 700, 44, rng)                           # chest / leg
    fluff(cv, 196, 252, 44, rng)                           # airborne
    fluff(cv, 330, 168, 42, rng)
    fluff(cv, 700, 148, 48, rng)
    fluff(cv, 776, 104, 40, rng)
    fluff(cv, 838, 248, 46, rng)
    fluff(cv, 88, 468, 48, rng)
    fluff(cv, 944, 462, 50, rng)
    fluff(cv, 262, 118, 40, rng)

    # ---- foreground wreckage on the rug -------------------------------
    fluff(cv, 150, 806, 92, rng, puffs=9)
    fluff(cv, 252, 880, 96, rng, puffs=9)
    fluff(cv, 118, 934, 78, rng, puffs=8)
    fluff(cv, 360, 946, 70, rng, puffs=8)
    fluff(cv, 540, 934, 86, rng, puffs=9)
    fluff(cv, 706, 950, 74, rng, puffs=8)
    fluff(cv, 838, 928, 82, rng, puffs=8)
    fluff(cv, 928, 852, 76, rng, puffs=8)
    fluff(cv, 214, 712, 66, rng)

    scrap(cv, 206, 806, 52, 18)
    scrap(cv, 436, 934, 44, 150)
    scrap(cv, 640, 922, 42, 300)
    scrap(cv, 856, 796, 50, 80)

    dashes(cv, rng, 46, (60, 90, 964, 940))
    return cv.downsample()


# ---------------------------------------------------------------- PNG out
def encode_png(rgb):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)  # 8-bit RGB
    stride = W * 3
    raw = b"".join(b"\x00" + rgb[y * stride:(y + 1) * stride]
                   for y in range(H))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 6))
            + chunk(b"IEND", b""))


def output_path(argv):
    if len(argv) > 1 and argv[1]:
        return argv[1]
    env = os.environ.get("OUTPUT_PATH")
    if env:
        return env
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if out_dir:
        return os.path.join(out_dir, "entry.png")
    return "/output/entry.png"


def main(argv):
    path = output_path(argv)
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(encode_png(draw()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
