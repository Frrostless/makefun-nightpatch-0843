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

VERSION = 2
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


DESIGNS = {1: design1, 2: design2}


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
