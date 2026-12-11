"""The fridge at 3 a.m.: poker night on the middle shelf.

Draws one 1024x1024 PNG with nothing but the standard library.
A tiny span rasterizer paints flat shapes into an RGB buffer,
then a hand-rolled encoder wraps the rows as a PNG.
"""

import math
import os
import struct
import zlib

W = H = 1024

# palette: cold fridge blues against warm party light
INK = (26, 30, 48)
WALL_TOP = (38, 54, 92)
WALL_BOT = (22, 34, 66)
SHELF = (150, 178, 205)
SHELF_EDGE = (96, 124, 158)
GLOW = (255, 214, 130)
TABLE = (28, 122, 82)
TABLE_RIM = (92, 58, 34)
CARD = (250, 248, 240)
CHIP_R = (214, 58, 58)
CHIP_B = (58, 96, 214)
CHIP_Y = (240, 190, 52)
MILK = (244, 246, 250)
MILK_CAP = (58, 120, 200)
CHEESE = (246, 190, 64)
CHEESE_HOLE = (214, 150, 40)
EGG = (250, 244, 228)
CARROT = (238, 118, 44)
LEAF = (66, 168, 84)
PICKLE = (96, 176, 92)
JAR = (170, 214, 224)
KETCHUP = (206, 52, 52)
MUSTARD = (238, 186, 52)
BLUSH = (244, 150, 150)
WHITE = (255, 255, 255)


class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)

    def set(self, x, y, color):
        if 0 <= x < W and 0 <= y < H:
            i = (y * W + x) * 3
            self.px[i:i + 3] = bytes(color)

    def blend(self, x, y, color, alpha):
        if 0 <= x < W and 0 <= y < H:
            i = (y * W + x) * 3
            for k in range(3):
                self.px[i + k] = int(self.px[i + k] * (1 - alpha) + color[k] * alpha)

    def rect(self, x0, y0, x1, y1, color):
        x0, x1 = max(0, int(x0)), min(W, int(x1))
        for y in range(max(0, int(y0)), min(H, int(y1))):
            i = (y * W + x0) * 3
            self.px[i:i + (x1 - x0) * 3] = bytes(color) * (x1 - x0)

    def ellipse(self, cx, cy, rx, ry, color):
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            half = rx * math.sqrt(1 - t * t)
            self.rect(cx - half, y, cx + half, y + 1, color)

    def ring(self, cx, cy, rx, ry, thick, color):
        steps = 220
        for s in range(steps):
            a = 2 * math.pi * s / steps
            self.ellipse(cx + rx * math.cos(a), cy + ry * math.sin(a),
                         thick, thick, color)

    def polygon(self, points, color):
        ys = [p[1] for p in points]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]):
                if (y1 <= y < y2) or (y2 <= y < y1):
                    nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for a, b in zip(nodes[::2], nodes[1::2]):
                self.rect(a, y, b, y + 1, color)

    def line(self, x1, y1, x2, y2, thick, color):
        dist = max(1, int(math.hypot(x2 - x1, y2 - y1)))
        for s in range(dist + 1):
            t = s / dist
            self.ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                         thick, thick, color)

    def glow_disc(self, cx, cy, radius, color, strength):
        for y in range(int(cy - radius), int(cy + radius) + 1):
            for x in range(int(cx - radius), int(cx + radius) + 1):
                d = math.hypot(x - cx, y - cy) / radius
                if d < 1:
                    self.blend(x, y, color, strength * (1 - d) ** 2)


def eyes(c, x, y, gap, look_x=0, look_y=0, r=13):
    for dx in (-gap, gap):
        c.ellipse(x + dx, y, r, r + 3, WHITE)
        c.ellipse(x + dx + look_x, y + look_y, r * 0.45, r * 0.5, INK)
        c.ellipse(x + dx + look_x + 3, y + look_y - 4, 3, 3, WHITE)


def smile(c, x, y, w, worried=False):
    steps = 40
    for s in range(steps + 1):
        t = s / steps
        a = math.pi * (0.15 + 0.7 * t)
        yy = y - math.sin(a) * w * 0.45 if worried else y + math.sin(a) * w * 0.45
        c.ellipse(x - w / 2 + w * t, yy, 4, 4, INK)


def card(c, x, y, tilt):
    # a held playing card: white slab, red pip, ink outline
    dx, dy = math.sin(tilt) * 34, -math.cos(tilt) * 34
    px, py = math.cos(tilt) * 24, math.sin(tilt) * 24
    pts = [(x - px, y - py), (x + px, y + py),
           (x + px + dx, y + py + dy), (x - px + dx, y - py + dy)]
    c.polygon(pts, CARD)
    for a, b in zip(pts, pts[1:] + pts[:1]):
        c.line(a[0], a[1], b[0], b[1], 3, INK)
    c.ellipse(x + dx / 2, y + dy / 2, 8, 10, CHIP_R)


def chips(c, x, y):
    for i, col in enumerate((CHIP_R, CHIP_B, CHIP_Y, CHIP_R)):
        c.ellipse(x, y - i * 9, 26, 10, col)
        c.ring(x, y - i * 9, 26, 10, 2, WHITE)


def bottle(c, x, y, body, cap, h=150):
    c.rect(x - 26, y - h + 40, x + 26, y, body)
    c.polygon([(x - 26, y - h + 40), (x + 26, y - h + 40),
               (x + 12, y - h + 8), (x - 12, y - h + 8)], body)
    c.rect(x - 13, y - h - 12, x + 13, y - h + 10, cap)
    c.rect(x - 26, y - 74, x + 26, y - 34, CARD)


def jar(c, x, y, fill, lid):
    c.rect(x - 40, y - 110, x + 40, y, JAR)
    c.rect(x - 34, y - 92, x + 34, y - 6, fill)
    c.rect(x - 44, y - 126, x + 44, y - 106, lid)
    c.rect(x - 30, y - 100, x - 18, y - 16, WHITE)


def shelf(c, y):
    c.rect(36, y, 988, y + 16, SHELF)
    c.rect(36, y + 16, 988, y + 26, SHELF_EDGE)


def scene(c):
    # fridge walls, cold gradient
    for y in range(H):
        t = y / H
        col = tuple(int(WALL_TOP[k] + (WALL_BOT[k] - WALL_TOP[k]) * t)
                    for k in range(3))
        c.rect(0, y, W, y + 1, col)
    c.rect(0, 0, 36, H, INK)
    c.rect(988, 0, W, H, INK)

    # clock on the back wall, hands at three
    c.ellipse(512, 128, 62, 62, CARD)
    c.ring(512, 128, 62, 62, 6, INK)
    c.line(512, 128, 512, 82, 6, INK)
    c.line(512, 128, 552, 128, 6, INK)
    c.ellipse(512, 128, 8, 8, CHIP_R)

    # top shelf: sleepy condiments, one peeking
    shelf(c, 330)
    bottle(c, 150, 330, KETCHUP, INK)
    bottle(c, 250, 330, MUSTARD, INK, h=128)
    jar(c, 830, 330, PICKLE, CHIP_R)
    jar(c, 940, 330, (200, 90, 120), INK)
    eyes(c, 150, 268, 13, look_x=4, look_y=4, r=10)
    eyes(c, 830, 262, 14, look_x=-4, look_y=5, r=10)

    # warm party glow over the game
    c.glow_disc(512, 640, 470, GLOW, 0.34)

    # the poker table: a green felt disc on the middle shelf
    shelf(c, 880)
    c.ellipse(512, 716, 330, 118, TABLE_RIM)
    c.ellipse(512, 700, 322, 112, TABLE)
    c.ring(512, 700, 262, 84, 3, (52, 160, 110))
    chips(c, 430, 700)
    chips(c, 596, 724)
    chips(c, 512, 668)
    card(c, 486, 716, 0.5)
    card(c, 540, 722, -0.4)

    # milk carton, left, sweating over a bad hand
    c.rect(96, 600, 236, 880, MILK)
    c.polygon([(96, 600), (236, 600), (166, 522)], MILK)
    c.polygon([(166, 522), (236, 600), (268, 636), (198, 558)], (214, 222, 236))
    c.rect(140, 540, 192, 562, MILK_CAP)
    c.rect(96, 676, 236, 736, MILK_CAP)
    c.ellipse(166, 706, 30, 20, WHITE)
    eyes(c, 166, 632, 26, look_x=6, look_y=3)
    smile(c, 166, 668, 44, worried=True)
    c.ellipse(112, 660, 14, 9, BLUSH)
    c.ellipse(220, 660, 14, 9, BLUSH)
    for sx, sy in ((104, 576), (238, 556)):
        c.polygon([(sx, sy - 18), (sx + 10, sy + 12), (sx - 10, sy + 12)],
                  (140, 200, 240))
    card(c, 252, 700, 0.35)
    card(c, 282, 712, 0.7)

    # cheese wedge, right, grinning with a winning hand
    c.polygon([(788, 880), (940, 880), (940, 640)], CHEESE)
    c.polygon([(788, 880), (940, 880), (940, 640)], CHEESE)
    for hx, hy, hr in ((884, 800, 30), (912, 716, 20), (838, 852, 16)):
        c.ellipse(hx, hy, hr, hr, CHEESE_HOLE)
    eyes(c, 886, 748, 22, look_x=-6, look_y=2)
    smile(c, 886, 790, 48)
    c.ellipse(842, 782, 13, 9, BLUSH)
    card(c, 764, 700, -0.35)
    card(c, 734, 712, -0.7)

    # egg, back centre, cool behind tiny shades
    c.ellipse(512, 548, 86, 104, EGG)
    c.rect(438, 516, 586, 552, INK)
    c.ellipse(474, 534, 30, 16, (52, 60, 84))
    c.ellipse(550, 534, 30, 16, (52, 60, 84))
    smile(c, 512, 592, 40)
    card(c, 440, 640, 0.3)
    card(c, 584, 640, -0.3)

    # carrot, front left of the table, all in
    c.polygon([(282, 880), (390, 880), (336, 668)], CARROT)
    for ang in (-0.6, -0.2, 0.25, 0.65):
        c.line(336, 676, 336 + math.sin(ang) * 82, 676 - math.cos(ang) * 92,
               10, LEAF)
    eyes(c, 336, 776, 20, look_x=5, look_y=-2, r=12)
    smile(c, 336, 814, 40)
    chips(c, 336, 868)

    # pickle, front right, watching the pot
    c.ellipse(688, 788, 44, 96, PICKLE)
    for bx, by in ((664, 724), (706, 760), (670, 824), (712, 852)):
        c.ellipse(bx, by, 7, 7, (70, 140, 70))
    eyes(c, 688, 756, 17, look_x=-5, look_y=2, r=11)
    smile(c, 688, 792, 34)
    card(c, 640, 846, 0.45)

    # scattered peas as loose change on the shelf
    for px, py in ((262, 902), (420, 912), (620, 904), (770, 914), (512, 922)):
        c.ellipse(px, py, 13, 13, LEAF)
        c.ellipse(px - 4, py - 5, 4, 4, WHITE)

    # crisper drawer below, greens asleep inside
    c.rect(120, 946, 904, 1006, (52, 76, 112))
    c.rect(120, 946, 904, 958, SHELF_EDGE)
    c.rect(452, 966, 572, 980, SHELF)
    for gx in (220, 330, 700, 800):
        c.ellipse(gx, 990, 34, 16, (44, 110, 66))


def encode_png(c):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw += c.px[y * W * 3:(y + 1) * W * 3]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    canvas = Canvas()
    scene(canvas)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "entry.png"), "wb") as handle:
        handle.write(encode_png(canvas))


if __name__ == "__main__":
    main()
