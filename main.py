#!/usr/bin/env python3
"""Golden retriever pretending it never touched the sofa cushion.
Deterministic PIL editorial cartoon, 1024x1024, no text."""
import math
import os
import random
from PIL import Image, ImageDraw, ImageFilter

SS = 2
W = H = 1024
OUT = os.environ.get("OUTPUT_PATH", "/output/entry.png")

INK = (74, 44, 28)
GOLD = (232, 164, 74)
GOLD_L = (246, 196, 110)
GOLD_D = (196, 122, 46)
CREAM = (252, 236, 200)
TEAL = (38, 122, 128)
TEAL_D = (26, 92, 100)
TEAL_L = (66, 152, 154)
FLUFF = (255, 252, 244)
FLUFF_S = (226, 216, 196)


def sc(v):
    return v * SS


def box(b):
    return tuple(v * SS for v in b)


def pts(p):
    return [(x * SS, y * SS) for x, y in p]


class Canvas:
    def __init__(self):
        self.img = Image.new("RGBA", (W * SS, H * SS), (247, 232, 201, 255))
        self.d = ImageDraw.Draw(self.img)

    def ellipse(self, b, fill, outline=None, w=4):
        self.d.ellipse(box(b), fill=fill, outline=outline, width=int(w * SS) if outline else 1)

    def rrect(self, b, r, fill, outline=None, w=4):
        self.d.rounded_rectangle(box(b), radius=r * SS, fill=fill,
                                 outline=outline, width=int(w * SS) if outline else 1)

    def poly(self, p, fill, outline=None, w=4):
        self.d.polygon(pts(p), fill=fill)
        if outline:
            self.d.line(pts(p + [p[0]]), fill=outline, width=int(w * SS), joint="curve")

    def line(self, p, fill, w=4):
        self.d.line(pts(p), fill=fill, width=int(w * SS), joint="curve")

    def arc(self, b, a0, a1, fill, w=4):
        self.d.arc(box(b), a0, a1, fill=fill, width=int(w * SS))

    def pieslice(self, b, a0, a1, fill, outline=None, w=3):
        self.d.pieslice(box(b), a0, a1, fill=fill, outline=outline,
                        width=int(w * SS) if outline else 1)


def vgrad(c, y0, y1, top, bottom):
    for y in range(y0, y1):
        t = (y - y0) / max(y1 - y0 - 1, 1)
        col = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        c.d.line([(0, y * SS), (W * SS, y * SS)], fill=col + (255,))


def soft_shadow(c, b, alpha=90, blur=18):
    layer = Image.new("RGBA", c.img.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.ellipse(box(b), fill=(60, 35, 20, alpha))
    layer = layer.filter(ImageFilter.GaussianBlur(blur * SS // 2))
    c.img.alpha_composite(layer)
    c.d = ImageDraw.Draw(c.img)


def fluff(c, cx, cy, r, seed, outline=True):
    """One cloud of sofa stuffing: clustered puffs with a soft shaded base."""
    rnd = random.Random(seed)
    # shaded underside
    c.ellipse((cx - r * 0.95, cy - r * 0.25, cx + r * 0.95, cy + r * 0.72), FLUFF_S)
    bumps = [(-0.62, 0.12, 0.52), (-0.3, -0.28, 0.62), (0.08, -0.42, 0.7),
             (0.48, -0.22, 0.58), (0.72, 0.14, 0.46), (0.0, 0.05, 0.78)]
    for dx, dy, rr in bumps:
        jx = rnd.uniform(-0.05, 0.05) * r
        jy = rnd.uniform(-0.05, 0.05) * r
        c.ellipse((cx + (dx - rr) * r + jx, cy + (dy - rr) * r + jy,
                   cx + (dx + rr) * r + jx, cy + (dy + rr) * r + jy), FLUFF)
    if outline:
        # short broken shading strokes, off-centre so puffs never read as faces
        c.arc((cx - r * 0.8, cy - r * 0.55, cx - r * 0.15, cy + r * 0.25),
              160, 285, FLUFF_S, 3)
        c.arc((cx + r * 0.18, cy - r * 0.7, cx + r * 0.85, cy + r * 0.05),
              225, 340, FLUFF_S, 3)
        c.line([(cx - r * 0.42, cy + r * 0.34), (cx - r * 0.08, cy + r * 0.46)],
               FLUFF_S, 3)
        c.line([(cx + r * 0.3, cy + r * 0.42), (cx + r * 0.58, cy + r * 0.3)],
               FLUFF_S, 3)


def scrap(c, cx, cy, s, ang, fill=TEAL):
    p = []
    for i, (dx, dy) in enumerate([(-1, 0.3), (-0.3, -0.7), (0.5, -0.4), (1, 0.45), (0.1, 0.75)]):
        ca, sa = math.cos(ang), math.sin(ang)
        p.append((cx + (dx * ca - dy * sa) * s, cy + (dx * sa + dy * ca) * s))
    c.poly(p, fill, INK, 3)


def torn_hole(c, cx, cy, rx, ry, seed):
    """Jagged rip in a cushion with stuffing bursting out."""
    rnd = random.Random(seed)
    p = []
    n = 14
    for i in range(n):
        a = 2 * math.pi * i / n
        rr = rnd.uniform(0.62, 1.0)
        p.append((cx + math.cos(a) * rx * rr, cy + math.sin(a) * ry * rr))
    c.poly(p, (18, 58, 64), INK, 4)
    fluff(c, cx, cy - ry * 0.25, rx * 0.78, seed + 1)
    fluff(c, cx - rx * 0.45, cy + ry * 0.3, rx * 0.42, seed + 2)
    fluff(c, cx + rx * 0.5, cy + ry * 0.25, rx * 0.4, seed + 3)
    # peeled fabric flaps
    c.poly([(cx - rx, cy - ry * 0.4), (cx - rx * 1.35, cy - ry * 1.05),
            (cx - rx * 0.35, cy - ry * 0.75)], TEAL_L, INK, 3)
    c.poly([(cx + rx * 0.8, cy + ry * 0.5), (cx + rx * 1.4, cy + ry * 0.95),
            (cx + rx * 0.25, cy + ry * 0.85)], TEAL_L, INK, 3)


def draw():
    c = Canvas()
    # ---- room: gradient wall + wood floor ----
    vgrad(c, 0, 700, (250, 236, 205), (238, 205, 158))
    vgrad(c, 700, H, (176, 118, 72), (138, 86, 50))
    c.line([(0, 700), (W, 700)], (120, 80, 48), 5)
    for i, x in enumerate(range(-200, 1250, 180)):  # floor plank seams, perspective
        c.line([(x, 700), (x - 90, 1024)], (122, 78, 44), 3)
    for y in (760, 840, 940):
        c.line([(0, y), (W, y)], (150, 98, 58), 3)
    # crooked picture frame (the blast shook it) + paw-print art
    c.poly([(96, 92), (268, 66), (292, 238), (120, 264)], (150, 96, 52), INK, 4)
    c.poly([(118, 112), (252, 90), (270, 220), (136, 242)], (214, 232, 226))
    c.ellipse((168, 150, 224, 198), (120, 150, 146))
    for dx, dy in [(-38, -26), (-13, -38), (14, -38), (38, -24)]:
        c.ellipse((196 + dx - 13, 172 + dy - 16, 196 + dx + 13, 172 + dy + 16),
                  (120, 150, 146))
    # window light patch right
    c.poly([(820, 60), (980, 60), (980, 330), (820, 330)], (252, 244, 214))
    c.line([(900, 60), (900, 330)], (196, 158, 104), 8)
    c.line([(820, 195), (980, 195)], (196, 158, 104), 8)
    c.rrect((812, 52, 988, 338), 10, None, (196, 158, 104), 9)

    # rug
    soft_shadow(c, (120, 856, 904, 1006), 70, 16)
    c.ellipse((110, 838, 914, 1012), (178, 74, 62), INK, 4)
    c.ellipse((168, 862, 856, 990), (196, 96, 76))
    c.ellipse((238, 882, 786, 972), (178, 74, 62))

    # ---- sofa (behind dog) ----
    soft_shadow(c, (70, 800, 954, 916), 100, 18)
    # backrest
    c.rrect((92, 318, 932, 700), 70, TEAL, INK, 5)
    c.rrect((92, 318, 932, 430), 70, TEAL_L)
    c.line([(92, 430), (932, 430)], TEAL_D, 4)
    # back cushions seams + buttons
    for x in (372, 652):
        c.line([(x, 345), (x, 680)], TEAL_D, 5)
    for x in (232, 512, 792):
        for y in (480, 580):
            c.ellipse((x - 9, y - 9, x + 9, y + 9), TEAL_D)
    # arms
    c.rrect((52, 500, 196, 836), 62, TEAL, INK, 5)
    c.rrect((828, 500, 972, 836), 62, TEAL, INK, 5)
    c.ellipse((66, 500, 182, 592), TEAL_L, INK, 4)
    c.ellipse((842, 500, 958, 592), TEAL_L, INK, 4)
    # seat base + cushions
    c.rrect((150, 660, 874, 856), 36, TEAL_D, INK, 5)
    c.rrect((168, 640, 500, 770), 34, TEAL, INK, 4)
    c.rrect((524, 640, 856, 770), 34, TEAL, INK, 4)
    c.line([(168, 700), (500, 700)], TEAL_L, 4)
    c.line([(524, 700), (856, 700)], TEAL_L, 4)
    # legs
    for x in (150, 830):
        c.poly([(x, 850), (x + 44, 850), (x + 36, 912), (x + 8, 912)], (96, 60, 34), INK, 3)
    # exploded cushions either side of where the dog will sit
    torn_hole(c, 300, 700, 118, 62, 11)
    torn_hole(c, 724, 700, 118, 62, 23)
    torn_hole(c, 238, 478, 92, 78, 37)   # back cushion ripped too
    torn_hole(c, 796, 462, 84, 70, 41)

    # airborne fluff behind dog
    for cx, cy, r, s in [(150, 380, 42, 51), (880, 380, 46, 52), (196, 250, 34, 53),
                         (838, 250, 36, 54), (110, 590, 38, 55), (920, 600, 40, 56),
                         (330, 170, 30, 57), (700, 150, 32, 58)]:
        fluff(c, cx, cy, r, s)

    # ================= DOG (big, centre, sitting proud) =================
    soft_shadow(c, (300, 800, 724, 900), 110, 16)
    # tail curving out low to the right, feathery cream tip
    c.poly([(620, 800), (720, 806), (812, 752), (852, 676), (812, 656),
            (748, 716), (660, 742), (606, 752)], GOLD, INK, 5)
    c.poly([(812, 752), (852, 676), (812, 656), (772, 724)], CREAM)
    for r in (40, 68):
        c.arc((866 - r, 640 - r, 866 + r, 640 + r), -55, 25, (150, 110, 70), 5)
    # haunches (sitting, wide)
    c.ellipse((268, 620, 492, 866), GOLD, INK, 5)
    c.ellipse((532, 620, 756, 866), GOLD, INK, 5)
    c.ellipse((300, 690, 440, 830), GOLD_L)
    c.ellipse((584, 690, 724, 830), GOLD_L)
    # hind paws splayed at base
    c.ellipse((252, 812, 430, 884), GOLD_L, INK, 5)
    c.ellipse((594, 812, 772, 884), GOLD_L, INK, 5)
    for x in (316, 362, 656, 702):
        c.line([(x, 828), (x, 862)], INK, 4)
    # body / proud chest (rounded barrel, chest pushed out)
    c.ellipse((336, 420, 688, 868), GOLD, INK, 5)
    # cream chest fluff (zigzag bib)
    bib = [(512, 452), (586, 520), (548, 548), (600, 616), (552, 644),
           (588, 720), (512, 800), (436, 720), (472, 644), (424, 616),
           (476, 548), (438, 520)]
    c.poly(bib, CREAM)
    # front legs: left straight & prim, right resting on torn cushion chunk
    c.rrect((408, 640, 492, 856), 38, GOLD, INK, 5)
    c.ellipse((396, 820, 504, 884), GOLD_L, INK, 5)
    for x in (436, 468):
        c.line([(x, 838), (x, 866)], INK, 4)
    # torn cushion chunk under right paw, clearly a ripped teal cushion
    c.poly([(656, 806), (800, 768), (862, 846), (800, 916), (664, 900)],
           TEAL, INK, 5)
    c.poly([(700, 820), (770, 800), (806, 852), (744, 880), (692, 862)],
           (18, 58, 64), INK, 3)
    fluff(c, 748, 838, 52, 61)
    # right leg reaching down onto the chunk, paw planted on it
    c.poly([(552, 642), (618, 638), (658, 714), (708, 788), (642, 826),
            (578, 748), (538, 688)], GOLD, INK, 5)
    c.ellipse((536, 616, 640, 716), GOLD)  # round the shoulder joint
    c.arc((536, 616, 640, 716), 160, 320, INK, 5)
    c.ellipse((628, 772, 742, 848), GOLD_L, INK, 5)
    for x in (672, 704):
        c.line([(x, 798), (x - 4, 828)], INK, 4)

    # ---- head ----
    # ears first (long, floppy, darker, rounded)
    c.ellipse((262, 252, 428, 606), GOLD_D, INK, 5)
    c.ellipse((596, 252, 762, 606), GOLD_D, INK, 5)
    for i in range(4):  # ear feathering
        y = 360 + i * 52
        c.arc((292, y, 392, y + 70), 20, 150, (160, 94, 34), 4)
        c.arc((632, y, 732, y + 70), 30, 160, (160, 94, 34), 4)
    # skull
    c.ellipse((348, 168, 676, 512), GOLD, INK, 5)
    c.ellipse((396, 196, 628, 330), GOLD_L)  # forehead light
    # soft cheek shading
    c.ellipse((356, 386, 462, 520), GOLD_L)
    c.ellipse((562, 386, 668, 520), GOLD_L)
    # muzzle
    c.ellipse((420, 372, 604, 532), CREAM, INK, 4)
    # nose
    c.ellipse((462, 382, 562, 452), (58, 36, 30), INK, 4)
    c.ellipse((482, 392, 522, 416), (140, 104, 92))
    # smug sideways mouth: one lopsided smirk + tiny tongue tip
    c.line([(512, 452), (512, 476)], INK, 5)
    c.arc((452, 442, 536, 506), 25, 95, INK, 6)
    c.line([(512, 488), (552, 482)], INK, 6)
    c.ellipse((538, 486, 580, 530), (238, 130, 140), INK, 3)
    c.line([(559, 494), (559, 520)], (200, 92, 104), 3)
    # eyes: half-lidded side-eye glancing viewer-left, brows raised innocently
    for cx in (442, 582):
        c.ellipse((cx - 42, 300, cx + 42, 366), (255, 255, 255), INK, 4)
        c.ellipse((cx - 38, 306, cx - 2, 360), (52, 34, 26))       # pupil shoved left
        c.ellipse((cx - 30, 312, cx - 16, 328), (255, 255, 255))   # glint
        c.pieslice((cx - 46, 288, cx + 46, 366), 180, 360, GOLD)   # heavy lid
        c.arc((cx - 46, 288, cx + 46, 366), 185, 355, INK, 6)      # lid line
        c.arc((cx - 48, 252, cx + 48, 316), 200, 335, INK, 7)      # raised brow
    # blush of fake embarrassment
    soft_shadow(c, (356, 392, 446, 448), 0, 10)  # no-op keeps layer order sane
    c.ellipse((368, 404, 438, 440), (244, 170, 130))
    c.ellipse((586, 404, 656, 440), (244, 170, 130))

    # tilted halo of innocence
    halo = Image.new("RGBA", c.img.size, (0, 0, 0, 0))
    hd = ImageDraw.Draw(halo)
    hd.ellipse(box((408, 96, 616, 158)), outline=(250, 200, 60, 255), width=int(17 * SS))
    hd.ellipse(box((408, 96, 616, 158)), outline=(255, 232, 140, 255), width=int(7 * SS))
    halo = halo.rotate(9, resample=Image.BICUBIC, center=(512 * SS, 127 * SS))
    c.img.alpha_composite(halo)
    c.d = ImageDraw.Draw(c.img)

    # ---- fluff everywhere: on the dog, in the air, piled on the floor ----
    fluff(c, 512, 176, 52, 71)          # wig tuft on head
    fluff(c, 330, 330, 40, 72)          # stuck on left ear
    fluff(c, 700, 420, 36, 73)          # stuck on right ear
    fluff(c, 548, 398, 20, 74)          # on the nose
    fluff(c, 452, 700, 34, 75)          # on chest/leg
    for cx, cy, r, s in [(128, 820, 66, 81), (240, 884, 78, 82), (120, 930, 58, 83),
                         (918, 884, 56, 84), (806, 944, 58, 85), (916, 950, 52, 86),
                         (512, 946, 70, 87), (352, 952, 54, 88), (668, 958, 56, 89),
                         (196, 700, 44, 90), (836, 706, 44, 91), (86, 470, 36, 92),
                         (942, 470, 36, 93), (268, 120, 30, 94), (764, 104, 28, 95)]:
        fluff(c, cx, cy, r, s)
    # fabric scraps
    scrap(c, 210, 800, 44, 0.4)
    scrap(c, 850, 790, 40, -0.7)
    scrap(c, 430, 930, 36, 1.1, TEAL_L)
    scrap(c, 620, 916, 32, -0.3)
    scrap(c, 150, 640, 30, 0.9, TEAL_L)
    scrap(c, 884, 640, 30, 2.2)
    # drifting single fibres
    rnd = random.Random(99)
    for _ in range(46):
        x, y = rnd.uniform(60, 964), rnd.uniform(90, 900)
        a = rnd.uniform(0, math.pi)
        ln = rnd.uniform(12, 30)
        c.line([(x, y), (x + math.cos(a) * ln, y + math.sin(a) * ln)],
               (255, 255, 255), 3)

    img = c.img.convert("RGB").resize((W, H), Image.LANCZOS)
    # seeded grain
    rnd = random.Random(7)
    px = img.load()
    for yy in range(0, H, 2):
        for xx in range(0, W, 2):
            n = rnd.randint(-5, 5)
            r, g, b = px[xx, yy]
            px[xx, yy] = (max(0, min(255, r + n)), max(0, min(255, g + n)),
                          max(0, min(255, b + n)))
    return img


def main():
    img = draw()
    os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
    img.save(OUT, "PNG", optimize=True)


if __name__ == "__main__":
    main()
