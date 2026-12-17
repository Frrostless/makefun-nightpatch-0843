"""Night Shift Operator retro-futuristic mission patch.

Pure-stdlib rasterizer (the grader has no third-party packages):
drawn at 2x on a bytearray canvas, box-downscaled to 1024x1024,
PNG-encoded with zlib/struct. Bold silhouettes, few colours,
large sparse lettering so the emblem reads at sleeve size.
Five compositions are successive revisions; VERSION picks one.
"""

import math
import os
import struct
import zlib

VERSION = 5
S = 2048  # supersampled canvas; output is S//2

# 5x7 bitmap glyphs, rows top to bottom, '#' = ink.
FONT = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "C": [".####", "#....", "#....", "#....", "#....", "#....", ".####"],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "F": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "G": [".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "V": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "Y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    "0": [".###.", "#..##", "#.#.#", "##..#", "#...#", "#...#", ".###."],
    "2": [".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"],
    "4": ["...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."],
    "7": ["#####", "....#", "...#.", "..#..", "..#..", "..#..", "..#.."],
    "8": [".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."],
    " ": ["....."] * 7,
    "*": ["..#..", "#.#.#", ".###.", "#####", ".###.", "#.#.#", "..#.."],
}


class Canvas:
    def __init__(self, bg):
        self.buf = bytearray(bytes(bg) * (S * S))

    def span(self, y, x0, x1, c):
        if y < 0 or y >= S:
            return
        x0, x1 = max(0, int(x0)), min(S - 1, int(x1))
        if x1 < x0:
            return
        i = (y * S + x0) * 3
        self.buf[i:i + (x1 - x0 + 1) * 3] = bytes(c) * (x1 - x0 + 1)

    def rect(self, x, y, w, h, c):
        for yy in range(int(y), int(y + h)):
            self.span(yy, x, x + w - 1, c)

    def circle(self, cx, cy, r, c):
        for yy in range(int(cy - r), int(cy + r) + 1):
            dy = yy - cy
            dx = math.sqrt(max(0.0, r * r - dy * dy))
            self.span(yy, cx - dx, cx + dx, c)

    def ring(self, cx, cy, r_out, r_in, c):
        for yy in range(int(cy - r_out), int(cy + r_out) + 1):
            dy = yy - cy
            dxo = math.sqrt(max(0.0, r_out ** 2 - dy * dy))
            if abs(dy) < r_in:
                dxi = math.sqrt(r_in ** 2 - dy * dy)
                self.span(yy, cx - dxo, cx - dxi, c)
                self.span(yy, cx + dxi, cx + dxo, c)
            else:
                self.span(yy, cx - dxo, cx + dxo, c)

    def ellipse(self, cx, cy, rx, ry, c, rot=0.0):
        ca, sa = math.cos(rot), math.sin(rot)
        ext = math.hypot(rx, ry)
        for yy in range(int(cy - ext), int(cy + ext) + 1):
            xs = []
            for xx in range(int(cx - ext), int(cx + ext) + 1, 4):
                dx, dy = xx - cx, yy - cy
                u = (dx * ca + dy * sa) / rx
                v = (-dx * sa + dy * ca) / ry
                if u * u + v * v <= 1.0:
                    xs.append(xx)
            if xs:
                self.span(yy, min(xs), max(xs) + 3, c)

    def poly(self, pts, c):
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
                if (y1 <= yy < y2) or (y2 <= yy < y1):
                    nodes.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(yy, nodes[i], nodes[i + 1], c)

    def line(self, x1, y1, x2, y2, w, c):
        steps = max(2, int(math.hypot(x2 - x1, y2 - y1) / (w / 3)))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, c)

    def sparkle(self, cx, cy, r, c):
        self.poly([(cx, cy - r), (cx + r * 0.22, cy - r * 0.22),
                   (cx + r, cy), (cx + r * 0.22, cy + r * 0.22),
                   (cx, cy + r), (cx - r * 0.22, cy + r * 0.22),
                   (cx - r, cy), (cx - r * 0.22, cy - r * 0.22)], c)

    def glyph(self, ch, x, y, scale, c):
        for row, line in enumerate(FONT[ch]):
            for col, bit in enumerate(line):
                if bit == "#":
                    self.rect(x + col * scale, y + row * scale, scale, scale, c)

    def text(self, s, cx, cy, scale, c, tracking=1.6):
        w = (len(s) * 5 + (len(s) - 1) * tracking) * scale
        x = cx - w / 2
        for ch in s:
            self.glyph(ch, x, cy - 3.5 * scale, scale, c)
            x += (5 + tracking) * scale

    def arc_text(self, s, cx, cy, radius, scale, c, top=True, spread=0.14):
        n = len(s)
        for i, ch in enumerate(s):
            a = (i - (n - 1) / 2) * spread
            if top:
                x = cx + radius * math.sin(a)
                y = cy - radius * math.cos(a)
            else:
                x = cx + radius * math.sin(a)
                y = cy + radius * math.cos(a)
            self.glyph(ch, x - 2.5 * scale, y - 3.5 * scale, scale, c)


def patch_base(cv, field, rim, stitch):
    cv.circle(1024, 1024, 920, rim)
    cv.circle(1024, 1024, 845, field)
    for i in range(48):  # stitched edge dashes
        a = i * math.tau / 48
        x, y = 1024 + 882 * math.cos(a), 1024 + 882 * math.sin(a)
        cv.circle(x, y, 13, stitch)


def stars(cv, pts, c):
    for x, y, r in pts:
        cv.sparkle(x, y, r, c)


def design1():
    navy, cream = (16, 24, 54), (245, 233, 200)
    cv = Canvas((8, 10, 26))
    patch_base(cv, navy, cream, navy)
    cv.circle(940, 1010, 430, cream)
    cv.circle(1130, 930, 380, navy)  # bite -> crescent
    stars(cv, [(1330, 760, 90), (1450, 1010, 55), (1240, 560, 48)], cream)
    cv.arc_text("NIGHT SHIFT", 1024, 1024, 700, 17, cream, top=True)
    cv.text("EST 2084", 1024, 1560, 15, cream)
    return cv


def design2():
    ink, teal, cream, amber = (10, 26, 34), (18, 84, 92), (245, 233, 200), (240, 165, 60)
    cv = Canvas(ink)
    patch_base(cv, teal, cream, teal)
    # sweeping beam first, tower silhouette over it
    cv.poly([(820, 700), (1620, 460), (1620, 880)], amber)
    cv.poly([(700, 1600), (760, 780), (900, 780), (960, 1600)], cream)
    cv.rect(720, 640, 220, 150, cream)          # lamp room
    cv.circle(830, 715, 52, amber)              # lamp
    cv.poly([(680, 640), (830, 500), (980, 640)], cream)  # roof
    cv.line(830, 500, 830, 455, 22, cream)      # antenna
    cv.circle(830, 440, 30, amber)
    for i, y in enumerate((950, 1130, 1310)):   # lit windows
        cv.rect(795, y, 70, 90, amber if i != 1 else teal)
    stars(cv, [(520, 620, 60), (1420, 1180, 70), (1180, 1420, 48)], cream)
    cv.arc_text("ON WATCH", 1024, 1024, 745, 16, cream, top=True)
    cv.text("NIGHT SHIFT", 1024, 1750, 11, cream)
    return cv


def robot_head(cv, cx, cy, w, shell, dark, glow):
    h = w * 0.82
    x, y = cx - w / 2, cy - h / 2
    cv.line(cx, y, cx, y - w * 0.22, w * 0.045, shell)       # antenna
    cv.circle(cx, y - w * 0.27, w * 0.075, glow)
    cv.rect(x - w * 0.09, cy - h * 0.18, w * 0.09, h * 0.36, shell)  # ears
    cv.rect(x + w, cy - h * 0.18, w * 0.09, h * 0.36, shell)
    r = w * 0.16
    cv.rect(x + r, y, w - 2 * r, h, shell)
    cv.rect(x, y + r, w, h - 2 * r, shell)
    for px, py in [(x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)]:
        cv.circle(px, py, r, shell)
    cv.rect(x + w * 0.13, y + h * 0.20, w * 0.74, h * 0.42, dark)  # visor
    cv.circle(cx - w * 0.19, cy - h * 0.02, w * 0.085, glow)       # eyes
    cv.circle(cx + w * 0.19, cy - h * 0.02, w * 0.085, glow)
    for i in range(4):  # mouth grille
        cv.rect(cx - w * 0.15 + i * w * 0.085, y + h * 0.74, w * 0.045, h * 0.13, dark)


def design3():
    plum, cream, orange = (42, 20, 58), (245, 233, 200), (238, 118, 44)
    cv = Canvas((20, 10, 32))
    patch_base(cv, plum, orange, plum)
    cv.ellipse(1024, 1060, 720, 250, orange, rot=-0.42)   # orbit band
    cv.ellipse(1024, 1060, 660, 195, plum, rot=-0.42)
    robot_head(cv, 1024, 1030, 620, cream, plum, orange)
    cv.circle(1580, 720, 62, cream)                        # satellite
    cv.circle(1580, 720, 30, orange)
    stars(cv, [(480, 560, 62), (1500, 1330, 56), (560, 1420, 46)], cream)
    cv.arc_text("AI OPERATOR", 1024, 1024, 730, 16, cream, top=True, spread=0.125)
    cv.text("UNIT 07", 1024, 1720, 14, cream)
    return cv


def design4():
    ink, teal, cream, amber = (8, 30, 38), (16, 96, 104), (245, 233, 200), (240, 165, 60)
    cv = Canvas(ink)
    patch_base(cv, ink, teal, ink)
    # ear tufts + body: one big owl silhouette
    cv.poly([(620, 640), (700, 380), (880, 560)], cream)
    cv.poly([(1428, 640), (1348, 380), (1168, 560)], cream)
    cv.ellipse(1024, 1050, 430, 520, cream)
    cv.ellipse(1024, 1220, 300, 330, teal)          # belly panel
    for ex in (850, 1198):                          # huge watchful eyes
        cv.circle(ex, 880, 165, ink)
        cv.circle(ex, 880, 105, amber)
        cv.circle(ex, 880, 48, ink)
        cv.circle(ex - 34, 842, 20, cream)
    cv.poly([(1024, 1010), (1095, 1095), (1024, 1180), (953, 1095)], amber)  # beak
    for i, y in enumerate((1300, 1400, 1500)):      # circuit belly lights
        for dx in (-120, 0, 120):
            cv.circle(1024 + dx, y, 26, amber if (i + dx) % 2 else cream)
    cv.line(560, 1620, 1490, 1620, 42, teal)        # branch
    stars(cv, [(470, 600, 58), (1580, 620, 58), (1600, 1180, 46)], cream)
    cv.arc_text("NIGHT SHIFT", 1024, 1024, 745, 15, cream, top=True, spread=0.125)
    cv.text("AI OPERATOR", 1024, 1780, 11, cream)
    return cv


def design5():
    """Champion: a great crescent cradles the operator's head."""
    navy, cream, orange = (14, 22, 52), (246, 234, 201), (238, 118, 44)
    cv = Canvas((7, 10, 28))
    patch_base(cv, navy, cream, navy)
    cv.circle(890, 1090, 530, cream)               # the moon
    cv.circle(1090, 965, 465, navy)                # bite -> crescent
    cv.ellipse(1100, 1120, 640, 215, orange, rot=-0.38)   # orbit band
    cv.ellipse(1100, 1120, 585, 165, navy, rot=-0.38)
    robot_head(cv, 1110, 1085, 580, cream, navy, orange)
    cv.circle(1625, 835, 56, cream)                # satellite on orbit
    cv.circle(1625, 835, 27, orange)
    stars(cv, [(1520, 560, 66), (530, 660, 52), (1580, 1280, 50)], cream)
    cv.arc_text("NIGHT SHIFT", 1024, 1024, 748, 16, cream, top=True, spread=0.125)
    cv.text("AI OPERATOR", 1024, 1745, 10, cream)
    return cv


DESIGNS = {1: design1, 2: design2, 3: design3, 4: design4, 5: design5}


def render():
    cv = DESIGNS[VERSION]()
    w = S // 2
    out = bytearray(w * w * 3)
    src = cv.buf
    for y in range(w):
        for x in range(w):
            i = ((2 * y) * S + 2 * x) * 3
            j = (y * w + x) * 3
            for k in range(3):
                out[j + k] = (src[i + k] + src[i + 3 + k]
                              + src[i + S * 3 + k] + src[i + S * 3 + 3 + k] + 2) >> 2
    raw = b"".join(b"\x00" + bytes(out[y * w * 3:(y + 1) * w * 3])
                   for y in range(w))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", w, w, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    dest = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(dest, exist_ok=True)
    path = os.path.join(dest, "entry.png")
    with open(path, "wb") as f:
        f.write(png)
    print(f"wrote {path}: {w}x{w}, {len(png)} bytes, revision {VERSION}")


if __name__ == "__main__":
    render()
