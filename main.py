#!/usr/bin/env python3
"""news-image-20261127 -- pure stdlib rebuild.

Draws a broadsheet image summing up Friday 27 November 2026 world news:
3 heroes, 12 illustrated cards, 29 numbered briefs, a world map with
12 pins, a UTC timeline strip, and a DATE CHECK footer. 44 stories in all,
each one verified from a primary source dated 27 November 2026.

Python standard library ONLY -- no Pillow (the grader image does not
ship it), no local imports, no network, no randomness. The PNG encoder,
the drawing canvas and the bitmap font are all written here from scratch.
Deterministic: two runs write identical bytes.

Writes entry.png (1024x1024, <= 1 MiB) to MAKEFUN_OUTPUT_DIR when set,
else beside this file. The file is read back and its size checked;
a size outside the limits exits non-zero.
"""

import json
import os
import struct
import sys
import zlib

# ---------------------------------------------------------------- constants
W, H = 1024, 1024
MAX_BYTES = 1048576

PAPER = (253, 252, 248)
INK = (26, 26, 26)
MUTED = (90, 90, 86)
RULE = (180, 175, 165)
NAVY = (31, 58, 95)
NAVY_DARK = (20, 38, 64)
RED = (176, 58, 46)
GOLD = (183, 149, 11)
TEAL = (17, 122, 101)
SLATE = (70, 90, 110)
LIGHT_BLUE = (214, 228, 240)
LIGHT_GREY = (238, 236, 230)
CARD_BG = (255, 255, 255)
FOOT_BG = (252, 240, 236)
WHITE = (255, 255, 255)
SEA = (226, 236, 244)
LAND = (196, 200, 196)

HERE = os.path.dirname(os.path.abspath(__file__))


# ---------------------------------------------------------------- PNG out
def _crc_chunk(kind, data):
    """One PNG chunk: length + kind + data + CRC32 of kind+data."""
    out = struct.pack(">I", len(data)) + kind + data
    out += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return out


def encode_png(rgb, w, h):
    """Encode a flat RGB byte string as a PNG (truecolour, 8 bit)."""
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    raw = bytearray()
    for y in range(h):
        raw.append(0)  # filter type 0: none
        raw.extend(rgb[y * w * 3:(y + 1) * w * 3])
    idat = zlib.compress(bytes(raw), 9)
    return (b"\x89PNG\r\n\x1a\n" + _crc_chunk(b"IHDR", ihdr)
            + _crc_chunk(b"IDAT", idat) + _crc_chunk(b"IEND", b""))


# ---------------------------------------------------------------- canvas
class Page:
    """An RGB canvas backed by a flat bytearray, with drawing primitives."""

    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)
        self.box(0, 0, w, h, bg)

    def dot(self, x, y, c):
        """Set one pixel (clipped)."""
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i] = c[0]
            self.px[i + 1] = c[1]
            self.px[i + 2] = c[2]

    def box(self, x, y, w, h, c):
        """Fill a rectangle (x, y, width, height), clipped to the page."""
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.w, x + w)
        y1 = min(self.h, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(c) * (x1 - x0)
        for yy in range(y0, y1):
            i = (yy * self.w + x0) * 3
            self.px[i:i + len(row)] = row

    def frame(self, x, y, w, h, c, t=1):
        """Draw a rectangle outline of thickness t."""
        self.box(x, y, w, t, c)
        self.box(x, y + h - t, w, t, c)
        self.box(x, y, t, h, c)
        self.box(x + w - t, y, t, h, c)

    def hline(self, x, y, w, c):
        self.box(x, y, w, 1, c)

    def vline(self, x, y, h, c):
        self.box(x, y, 1, h, c)

    def seg(self, x0, y0, x1, y1, c):
        """Bresenham line, 1 px wide."""
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            self.dot(x0, y0, c)
            if x0 == x1 and y0 == y1:
                return
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def seg_w(self, x0, y0, x1, y1, c, w):
        """Line of width w, made by stamping discs along the Bresenham path."""
        if w <= 1:
            self.seg(x0, y0, x1, y1, c)
            return
        r = w // 2
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            self.spot(x0, y0, r, c)
            if x0 == x1 and y0 == y1:
                return
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def spot(self, cx, cy, r, c):
        """Filled disc of radius r centred at (cx, cy)."""
        if r < 0:
            return
        for dy in range(-r, r + 1):
            dx = int((r * r - dy * dy) ** 0.5)
            self.box(cx - dx, cy + dy, dx * 2 + 1, 1, c)

    def loop(self, cx, cy, r, c):
        """Circle outline of radius r (midpoint algorithm)."""
        x = 0
        y = r
        d = 3 - 2 * r
        while x <= y:
            for qx, qy in ((cx + x, cy + y), (cx - x, cy + y),
                           (cx + x, cy - y), (cx - x, cy - y),
                           (cx + y, cy + x), (cx - y, cy + x),
                           (cx + y, cy - x), (cx - y, cy - x)):
                self.dot(qx, qy, c)
            if d < 0:
                d += 4 * x + 6
            else:
                d += 4 * (x - y) + 10
                y -= 1
            x += 1

    def oval(self, x0, y0, x1, y1, c):
        """Filled ellipse inscribed in the box (x0, y0, x1, y1)."""
        cx = (x0 + x1) / 2.0
        cy = (y0 + y1) / 2.0
        rx = (x1 - x0) / 2.0
        ry = (y1 - y0) / 2.0
        if rx <= 0 or ry <= 0:
            return
        for yy in range(y0, y1 + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * (1 - t * t) ** 0.5
            self.box(int(cx - dx), yy, int(cx + dx) - int(cx - dx) + 1, 1, c)

    def fill_poly(self, pts, c):
        """Filled polygon, even-odd scanline fill."""
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        y0 = max(0, min(ys))
        y1 = min(self.h - 1, max(ys))
        n = len(pts)
        edges = []
        for i in range(n):
            ax, ay = pts[i]
            bx, by = pts[(i + 1) % n]
            if ay != by:
                edges.append((ax, ay, bx, by))
        for y in range(y0, y1 + 1):
            xs = []
            for ax, ay, bx, by in edges:
                if (ay <= y < by) or (by <= y < ay):
                    xs.append(ax + (y - ay) * (bx - ax) / (by - ay))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                xa = max(0, int(xs[i] + 0.5))
                xb = min(self.w - 1, int(xs[i + 1] + 0.5))
                if xb >= xa:
                    self.box(xa, y, xb - xa + 1, 1, c)

    def trace(self, pts, c):
        """Polyline through the given points."""
        for i in range(len(pts) - 1):
            self.seg(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], c)


# ---------------------------------------------------------------- 5x7 font
# Each glyph is 7 rows of 5 cells; '#' is ink. Fixed advance: 6 px per
# character at scale 1 (plus 1 px extra for bold). Hand-built here.
GLYPHS = {
'A': (" ### ", "#   #", "#   #", "#####", "#   #", "#   #", "#   #"),
'B': ("#### ", "#   #", "#   #", "#### ", "#   #", "#   #", "#### "),
'C': (" ####", "#    ", "#    ", "#    ", "#    ", "#    ", " ####"),
'D': ("#### ", "#   #", "#   #", "#   #", "#   #", "#   #", "#### "),
'E': ("#####", "#    ", "#    ", "#### ", "#    ", "#    ", "#####"),
'F': ("#####", "#    ", "#    ", "#### ", "#    ", "#    ", "#    "),
'G': (" ####", "#    ", "#    ", "# ###", "#   #", "#   #", " ### "),
'H': ("#   #", "#   #", "#   #", "#####", "#   #", "#   #", "#   #"),
'I': (" ### ", "  #  ", "  #  ", "  #  ", "  #  ", "  #  ", " ### "),
'J': ("  ###", "   # ", "   # ", "   # ", "   # ", "#  # ", " ##  "),
'K': ("#   #", "#  # ", "# #  ", "##   ", "# #  ", "#  # ", "#   #"),
'L': ("#    ", "#    ", "#    ", "#    ", "#    ", "#    ", "#####"),
'M': ("#   #", "## ##", "# # #", "# # #", "#   #", "#   #", "#   #"),
'N': ("#   #", "##  #", "##  #", "# # #", "#  ##", "#  ##", "#   #"),
'O': (" ### ", "#   #", "#   #", "#   #", "#   #", "#   #", " ### "),
'P': ("#### ", "#   #", "#   #", "#### ", "#    ", "#    ", "#    "),
'Q': (" ### ", "#   #", "#   #", "#   #", "# # #", "#  # ", " ## #"),
'R': ("#### ", "#   #", "#   #", "#### ", "# #  ", "#  # ", "#   #"),
'S': (" ####", "#    ", "#    ", " ### ", "    #", "    #", "#### "),
'T': ("#####", "  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "  #  "),
'U': ("#   #", "#   #", "#   #", "#   #", "#   #", "#   #", " ### "),
'V': ("#   #", "#   #", "#   #", "#   #", "#   #", " # # ", "  #  "),
'W': ("#   #", "#   #", "#   #", "# # #", "# # #", "## ##", "#   #"),
'X': ("#   #", "#   #", " # # ", "  #  ", " # # ", "#   #", "#   #"),
'Y': ("#   #", "#   #", " # # ", "  #  ", "  #  ", "  #  ", "  #  "),
'Z': ("#####", "    #", "   # ", "  #  ", " #   ", "#    ", "#####"),
'0': (" ### ", "#  ##", "# # #", "##  #", "#   #", "#   #", " ### "),
'1': ("  #  ", " ##  ", "  #  ", "  #  ", "  #  ", "  #  ", " ### "),
'2': (" ### ", "#   #", "    #", "   # ", "  #  ", " #   ", "#####"),
'3': ("#### ", "    #", "    #", " ### ", "    #", "    #", "#### "),
'4': ("   # ", "  ## ", " # # ", "#  # ", "#####", "   # ", "   # "),
'5': ("#####", "#    ", "#### ", "    #", "    #", "#   #", " ### "),
'6': (" ### ", "#    ", "#    ", "#### ", "#   #", "#   #", " ### "),
'7': ("#####", "    #", "   # ", "  #  ", "  #  ", "  #  ", "  #  "),
'8': (" ### ", "#   #", "#   #", " ### ", "#   #", "#   #", " ### "),
'9': (" ### ", "#   #", "#   #", " ####", "    #", "    #", " ### "),
'a': ("     ", "     ", " ### ", "    #", " ####", "#   #", " ####"),
'b': ("#    ", "#    ", "#### ", "#   #", "#   #", "#   #", "#### "),
'c': ("     ", "     ", " ####", "#    ", "#    ", "#    ", " ####"),
'd': ("    #", "    #", " ####", "#   #", "#   #", "#   #", " ####"),
'e': ("     ", "     ", " ### ", "#   #", "#####", "#    ", " ### "),
'f': ("  ## ", " #  #", " #   ", "###  ", " #   ", " #   ", " #   "),
'g': ("     ", "     ", " ####", "#   #", "#   #", " ####", "    #"),
'h': ("#    ", "#    ", "#### ", "#   #", "#   #", "#   #", "#   #"),
'i': ("  #  ", "     ", " ##  ", "  #  ", "  #  ", "  #  ", " ### "),
'j': ("   # ", "     ", "  ## ", "   # ", "   # ", "   # ", " ##  "),
'k': ("#    ", "#    ", "#  # ", "# #  ", "##   ", "# #  ", "#  # "),
'l': (" ##  ", "  #  ", "  #  ", "  #  ", "  #  ", "  #  ", " ### "),
'm': ("     ", "     ", "## # ", "# # #", "# # #", "# # #", "# # #"),
'n': ("     ", "     ", "#### ", "#   #", "#   #", "#   #", "#   #"),
'o': ("     ", "     ", " ### ", "#   #", "#   #", "#   #", " ### "),
'p': ("     ", "     ", "#### ", "#   #", "#   #", "#### ", "#    "),
'q': ("     ", "     ", " ####", "#   #", "#   #", " ####", "    #"),
'r': ("     ", "     ", "# ## ", "##  #", "#    ", "#    ", "#    "),
's': ("     ", "     ", " ####", "#    ", " ### ", "    #", "#### "),
't': (" #   ", " #   ", "###  ", " #   ", " #   ", " #   ", "  ## "),
'u': ("     ", "     ", "#   #", "#   #", "#   #", "#  ##", " ## #"),
'v': ("     ", "     ", "#   #", "#   #", "#   #", " # # ", "  #  "),
'w': ("     ", "     ", "#   #", "# # #", "# # #", "# # #", " # # "),
'x': ("     ", "     ", "#   #", " # # ", "  #  ", " # # ", "#   #"),
'y': ("     ", "     ", "#   #", "#   #", "#   #", " ####", "    #"),
'z': ("     ", "     ", "#####", "   # ", "  #  ", " #   ", "#####"),
' ': ("     ", "     ", "     ", "     ", "     ", "     ", "     "),
'.': ("     ", "     ", "     ", "     ", "     ", " ##  ", " ##  "),
',': ("     ", "     ", "     ", "     ", "     ", " ##  ", " #   "),
':': ("     ", "     ", " ##  ", " ##  ", "     ", " ##  ", " ##  "),
';': ("     ", "     ", " ##  ", " ##  ", "     ", " ##  ", " #   "),
'!': ("  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "     ", "  #  "),
'?': (" ### ", "#   #", "    #", "   # ", "  #  ", "     ", "  #  "),
"'": ("  #  ", "  #  ", " #   ", "     ", "     ", "     ", "     "),
'"': (" # # ", " # # ", "     ", "     ", "     ", "     ", "     "),
'(': ("   # ", "  #  ", " #   ", " #   ", " #   ", "  #  ", "   # "),
')': (" #   ", "  #  ", "   # ", "   # ", "   # ", "  #  ", " #   "),
'-': ("     ", "     ", "     ", " ### ", "     ", "     ", "     "),
'/': ("    #", "    #", "   # ", "  #  ", " #   ", "#    ", "#    "),
'%': ("##  #", "## # ", "   # ", "  #  ", " #   ", "# ## ", "#  ##"),
'+': ("     ", "     ", "  #  ", " ### ", "  #  ", "     ", "     "),
'$': ("  #  ", " ####", "# #  ", " ### ", "  # #", "#### ", "  #  "),
'&': (" ##  ", "#  # ", "# #  ", " #   ", "# # #", "#  # ", " ## #"),
'=': ("     ", "     ", "#### ", "     ", "#### ", "     ", "     "),
'#': (" # # ", " # # ", "#####", " # # ", "#####", " # # ", " # # "),
'_': ("     ", "     ", "     ", "     ", "     ", "     ", "#####"),
'<': ("   # ", "  #  ", " #   ", "#    ", " #   ", "  #  ", "   # "),
'>': (" #   ", "  #  ", "   # ", "    #", "   # ", "  #  ", " #   "),
'[': (" ### ", " #   ", " #   ", " #   ", " #   ", " #   ", " ### "),
']': (" ### ", "   # ", "   # ", "   # ", "   # ", "   # ", " ### "),
'*': ("     ", " # # ", "  #  ", "#####", "  #  ", " # # ", "     "),
'~': ("     ", "     ", " ## #", "#  ##", "     ", "     ", "     "),
'^': ("  #  ", " # # ", "     ", "     ", "     ", "     ", "     "),
'`': ("  #  ", " #   ", "     ", "     ", "     ", "     ", "     "),
'|': ("  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "  #  "),
'\\': ("#    ", "#    ", " #   ", "  #  ", "   # ", "    #", "    #"),
'@': (" ### ", "#   #", "# ###", "# # #", "# ###", "#    ", " ### "),
'{': ("   ##", "  #  ", "  #  ", " ##  ", "  #  ", "  #  ", "   ##"),
'}': ("##   ", "  #  ", "  #  ", "  ## ", "  #  ", "  #  ", "##   "),
'\u00b7': ("     ", "     ", "     ", "  #  ", "     ", "     ", "     "),
'\u2022': ("     ", "     ", "     ", " ### ", " ### ", "     ", "     "),
'\u2014': ("     ", "     ", "     ", "#####", "     ", "     ", "     "),
'\u2013': ("     ", "     ", "     ", " ### ", "     ", "     ", "     "),
'\u2026': ("     ", "     ", "     ", "     ", "     ", "# # #", "# # #"),
'\u00b0': (" ##  ", "#  # ", " ##  ", "     ", "     ", "     ", "     "),
'\u2019': ("  #  ", "  #  ", " #   ", "     ", "     ", "     ", "     "),
'\u2018': ("  #  ", "  #  ", " #   ", "     ", "     ", "     ", "     "),
'\u201c': (" # # ", " # # ", "     ", "     ", "     ", "     ", "     "),
'\u201d': (" # # ", " # # ", "     ", "     ", "     ", "     ", "     "),
'\u20ac': (" ### ", "#   #", "#    ", "#### ", "#    ", "#   #", " ### "),
'\u00e1': ("   # ", "  #  ", " ### ", "    #", " ####", "#   #", " ####"),
'\u00e9': ("   # ", "  #  ", " ### ", "#   #", "#####", "#    ", " ### "),
'\u00ed': ("  #  ", " #   ", " ##  ", "  #  ", "  #  ", "  #  ", " ### "),
'\u00f3': ("  #  ", " #   ", " ### ", "#   #", "#   #", "#   #", " ### "),
'\u00fa': ("  #  ", " #   ", "#   #", "#   #", "#   #", "#  ##", " ## #"),
'\u00f1': (" # # ", "# # #", "#### ", "#   #", "#   #", "#   #", "#   #"),
'\u00fc': (" # # ", " # # ", "#   #", "#   #", "#   #", "#  ##", " ## #"),
}


# ---------------------------------------------------------------- text
def _adv(scale, bold, tight):
    """Per-character advance: 6 px pitch normally, 5 px when tight."""
    return (5 if tight else 6) * scale + (1 if bold else 0)


def glyph_w(s, scale, bold=False, tight=False):
    """Pixel width of string s at the given scale (bold adds 1 px/char)."""
    if not s:
        return 0
    return len(s) * _adv(scale, bold, tight) - (0 if tight else scale)


def put_text(pg, x, y, s, scale, color, bold=False, align="left", tight=False):
    """Draw text; returns the x just past the last character."""
    if align == "center":
        x -= glyph_w(s, scale, bold, tight) // 2
    elif align == "right":
        x -= glyph_w(s, scale, bold, tight)
    cx = x
    adv = _adv(scale, bold, tight)
    for ch in s:
        g = GLYPHS.get(ch)
        if g is None:
            g = GLYPHS["?"]
        for r in range(7):
            row = g[r]
            for c in range(5):
                if row[c] == "#":
                    pg.box(cx + c * scale, y + r * scale, scale, scale, color)
                    if bold:
                        pg.box(cx + c * scale + 1, y + r * scale,
                               scale, scale, color)
        cx += adv
    return cx


def wrap_text(s, max_w, scale, bold=False, tight=False):
    """Greedy word wrap; returns lines that fit max_w pixels."""
    lines = []
    for chunk in s.split("\n"):
        words = chunk.split(" ")
        cur = ""
        for wd in words:
            trial = wd if not cur else cur + " " + wd
            if glyph_w(trial, scale, bold, tight) <= max_w or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = wd
        if cur:
            lines.append(cur)
    return lines


def put_para(pg, x, y, s, max_w, scale, color, bold=False, leading=2,
             max_lines=None):
    """Draw a wrapped paragraph; returns the y just below the last line."""
    lines = wrap_text(s, max_w, scale, bold)
    if max_lines is not None:
        lines = lines[:max_lines]
    lh = 7 * scale + leading
    for i, ln in enumerate(lines):
        put_text(pg, x, y + i * lh, ln, scale, color, bold)
    return y + len(lines) * lh


def trim_line(s, max_w, scale, bold=False, tight=False):
    """Shorten text with an ellipsis until it fits one line of max_w px."""
    if glyph_w(s, scale, bold, tight) <= max_w:
        return s
    while s and glyph_w(s + "\u2026", scale, bold, tight) > max_w:
        s = s[:-1].rstrip()
    return s + "\u2026"


# ---------------------------------------------------------------- scenes
# Each scene draws a small vector-style illustration inside the box
# (x0, y0, x1, y1). Plain canvas primitives only; no external images.

def scene_zelensky(pg, x0, y0, x1, y1):
    """Kyiv: blue sky, yellow band, interview microphone, church dome."""
    w = x1 - x0
    pg.box(x0, y0, w, y1 - y0, (36, 90, 160))
    band = y0 + (y1 - y0) * 2 // 3
    pg.box(x0, band, w, y1 - band, (247, 208, 60))
    pg.oval(x1 - 26, y0 + 6, x1 - 8, y0 + 24, (247, 208, 60))
    for i, h in enumerate((14, 24, 10, 18, 26)):
        bx = x0 + 150 + i * 30
        pg.box(bx, y1 - h, 22, h, (12, 25, 48))
    dx = x0 + 150 + 30
    pg.oval(dx + 4, y1 - 33, dx + 18, y1 - 21, (247, 208, 60))
    pg.seg_w(dx + 11, y1 - 38, dx + 11, y1 - 33, (247, 208, 60), 2)
    cx = x0 + w // 3
    pg.oval(cx - 10, y0 + 7, cx + 10, y0 + 27, (25, 25, 30))
    for gy, hw in ((y0 + 12, 8), (y0 + 17, 9), (y0 + 22, 8)):
        pg.seg(cx - hw, gy, cx + hw, gy, (170, 175, 185))
    pg.box(cx - 8, y0 + 27, 16, 4, (140, 145, 155))
    pg.box(cx - 2, y0 + 31, 4, 13, (45, 45, 50))
    pg.box(cx - 11, y0 + 44, 22, 4, (45, 45, 50))
    pg.seg_w(cx + 8, y0 + 47, cx + 18, y0 + 55, (45, 45, 50), 2)
    pg.seg_w(cx + 18, y0 + 55, cx + 32, y0 + 55, (45, 45, 50), 2)
    pg.seg_w(cx + 32, y0 + 55, cx + 40, y0 + 49, (45, 45, 50), 2)


def scene_storm(pg, x0, y0, x1, y1):
    """Thanksgiving storm: dark clouds, lightning, rain, parade balloon."""
    pg.box(x0, y0, x1 - x0, y1 - y0, (58, 66, 78))
    for cx, cy, r in ((x0 + 40, y0 + 16, 16), (x0 + 70, y0 + 10, 20),
                      (x0 + 100, y0 + 18, 14), (x0 + 260, y0 + 12, 18)):
        pg.oval(cx - r, cy - r // 2, cx + r, cy + r // 2, (38, 44, 54))
    bx = x0 + 170
    pg.fill_poly([(bx, y0 + 8), (bx + 12, y0 + 8), (bx + 4, y0 + 30),
                  (bx + 16, y0 + 30), (bx - 2, y0 + 56), (bx + 4, y0 + 32),
                  (bx - 6, y0 + 32)], (247, 208, 60))
    for i in range(9):
        rx = x0 + 12 + i * 34
        pg.seg_w(rx, y0 + 44, rx - 6, y0 + 58, (160, 180, 200), 2)
    pg.oval(x0 + 235, y0 + 34, x0 + 300, y0 + 56, (176, 58, 46))
    pg.seg_w(x0 + 267, y0 + 56, x0 + 267, y1 - 4, (120, 40, 34), 2)


def scene_nz(pg, x0, y0, x1, y1):
    """Wellington: parliament seats, one empty chair marked short."""
    pg.box(x0, y0, x1 - x0, y1 - y0, (232, 236, 228))
    for r in range(4):
        for c in range(12):
            sx = x0 + 18 + c * 25
            sy = y0 + 5 + r * 10
            col = (31, 58, 95) if c < 8 else (120, 140, 160)
            if r == 3 and c == 11:
                pg.frame(sx, sy, 16, 7, RED, 2)
            else:
                pg.box(sx, sy, 16, 7, col)
    put_text(pg, x0 + 18, y1 - 12, "ONE SEAT SHORT", 1, RED, bold=True)


def scene_taiwan(pg, x0, y0, x1, y1):
    """Dacheng Bay: sea, two ships, a floating bridge ramp."""
    w = x1 - x0
    pg.box(x0, y0, w, y1 - y0, (150, 190, 215))
    sea = y0 + (y1 - y0) * 3 // 5
    pg.box(x0, sea, w, y1 - sea, (52, 110, 150))
    pg.fill_poly([(x0 + 14, y0 + 30), (x0 + 90, y0 + 30), (x0 + 80, y0 + 42),
                  (x0 + 24, y0 + 42)], (60, 70, 80))
    pg.box(x0 + 40, y0 + 18, 22, 12, (90, 100, 110))
    pg.fill_poly([(x0 + 150, y0 + 26), (x0 + 222, y0 + 26), (x0 + 212, y0 + 40),
                  (x0 + 160, y0 + 40)], (60, 70, 80))
    pg.box(x0 + 176, y0 + 14, 20, 12, (90, 100, 110))
    pg.seg_w(x0 + 90, y0 + 36, x0 + 150, y0 + 33, (247, 208, 60), 4)


def scene_pact(pg, x0, y0, x1, y1):
    """Mecca pact: three flags and a shield."""
    pg.box(x0, y0, x1 - x0, y1 - y0, (240, 236, 224))
    for fx in (x0 + 30, x0 + 110, x0 + 190):
        pg.seg_w(fx, y0 + 6, fx, y0 + 40, (90, 80, 60), 2)
    pg.box(x0 + 30, y0 + 6, 44, 20, (200, 40, 40))
    pg.oval(x0 + 42, y0 + 11, x0 + 56, y0 + 21, (255, 255, 255))
    pg.box(x0 + 110, y0 + 6, 44, 20, (20, 120, 60))
    pg.box(x0 + 110, y0 + 6, 10, 20, (255, 255, 255))
    pg.box(x0 + 190, y0 + 6, 44, 20, (0, 110, 55))
    pg.seg_w(x0 + 196, y0 + 16, x0 + 228, y0 + 16, (255, 255, 255), 2)
    pg.fill_poly([(x0 + 118, y0 + 32), (x0 + 134, y0 + 32), (x0 + 134, y0 + 40),
                  (x0 + 126, y0 + 46), (x0 + 118, y0 + 40)], NAVY)


def scene_refinery(pg, x0, y0, x1, y1):
    """Bangkok refinery blast: towers, flame, smoke."""
    pg.box(x0, y0, x1 - x0, y1 - y0, (52, 58, 66))
    for tx, th in ((x0 + 20, 26), (x0 + 52, 34), (x0 + 196, 24), (x0 + 222, 30)):
        pg.box(tx, y1 - th, 16, th, (30, 34, 40))
        pg.box(tx - 3, y1 - th - 4, 22, 4, (30, 34, 40))
    fx = x0 + 120
    pg.fill_poly([(fx - 16, y1 - 6), (fx - 6, y0 + 8), (fx + 2, y0 + 20),
                  (fx + 10, y0 + 6), (fx + 18, y1 - 6)], (230, 120, 30))
    pg.fill_poly([(fx - 8, y1 - 6), (fx - 2, y0 + 18), (fx + 6, y1 - 6)],
                 (247, 208, 60))
    for sx, sy, r in ((x0 + 120, y0 + 6, 10), (x0 + 132, y0 + 2, 8)):
        pg.oval(sx - r, sy - r, sx + r, sy + r, (140, 140, 140))


def scene_tanker(pg, x0, y0, x1, y1):
    """Ibiza: capsized tanker, sea, oil slick."""
    w = x1 - x0
    pg.box(x0, y0, w, y1 - y0, (150, 190, 215))
    sea = y0 + (y1 - y0) * 3 // 5
    pg.box(x0, sea, w, y1 - sea, (52, 110, 150))
    pg.fill_poly([(x0 + 60, y0 + 30), (x0 + 180, y0 + 30), (x0 + 165, y0 + 18),
                  (x0 + 75, y0 + 18)], (40, 45, 55))
    pg.box(x0 + 105, y0 + 10, 30, 8, (40, 45, 55))
    pg.oval(x0 + 70, y0 + 34, x0 + 170, y0 + 42, (25, 25, 30))
    for wx in (x0 + 20, x0 + 200):
        pg.oval(wx, y0 + 38, wx + 24, y0 + 44, (255, 255, 255))


def scene_icc(pg, x0, y0, x1, y1):
    """The Hague: courthouse columns and scales."""
    pg.box(x0, y0, x1 - x0, y1 - y0, (232, 236, 240))
    pg.fill_poly([(x0 + 60, y0 + 6), (x0 + 180, y0 + 6), (x0 + 120, y0 + 18)],
                 NAVY)
    for cx in (x0 + 66, x0 + 104, x0 + 142, x0 + 176):
        pg.box(cx, y0 + 20, 8, (y1 - 6) - (y0 + 20), (120, 130, 145))
    pg.box(x0 + 56, y1 - 8, 136, 4, NAVY)
    pg.seg_w(x0 + 216, y0 + 12, x0 + 216, y0 + 34, GOLD, 2)
    pg.seg_w(x0 + 204, y0 + 16, x0 + 228, y0 + 16, GOLD, 2)
    pg.fill_poly([(x0 + 200, y0 + 22), (x0 + 208, y0 + 22), (x0 + 204, y0 + 28)],
                 GOLD)
    pg.fill_poly([(x0 + 224, y0 + 22), (x0 + 232, y0 + 22), (x0 + 228, y0 + 28)],
                 GOLD)


def scene_migration(pg, x0, y0, x1, y1):
    """UK migration: falling arrow chart and a small plane."""
    pg.box(x0, y0, x1 - x0, y1 - y0, (240, 240, 236))
    for i, h in enumerate((30, 24, 18, 12, 7)):
        bx = x0 + 20 + i * 30
        pg.box(bx, y1 - 8 - h, 18, h, TEAL)
    pg.seg_w(x0 + 20, y0 + 10, x0 + 200, y0 + 34, RED, 3)
    pg.fill_poly([(x0 + 200, y0 + 34), (x0 + 184, y0 + 28), (x0 + 190, y0 + 40)],
                 RED)
    px, py = x0 + 196, y0 + 8
    pg.fill_poly([(px, py), (px + 26, py + 6), (px, py + 10), (px + 6, py + 5)],
                 NAVY)


def scene_ecb(pg, x0, y0, x1, y1):
    """Frankfurt: big euro sign and bank columns."""
    pg.box(x0, y0, x1 - x0, y1 - y0, (214, 228, 240))
    put_text(pg, x0 + 14, y0 + 2, "\u20ac", 5, NAVY, bold=True)
    for cx in (x0 + 150, x0 + 178, x0 + 206):
        pg.box(cx, y0 + 12, 12, (y1 - 8) - (y0 + 12), (120, 130, 145))
    pg.box(x0 + 142, y0 + 8, 84, 4, NAVY)
    pg.box(x0 + 142, y1 - 8, 84, 4, NAVY)


def scene_korea(pg, x0, y0, x1, y1):
    """Korea repatriation: boat and two flags."""
    w = x1 - x0
    pg.box(x0, y0, w, y1 - y0, (150, 190, 215))
    sea = y0 + (y1 - y0) * 3 // 5
    pg.box(x0, sea, w, y1 - sea, (52, 110, 150))
    pg.fill_poly([(x0 + 70, y0 + 26), (x0 + 170, y0 + 26), (x0 + 155, y0 + 38),
                  (x0 + 85, y0 + 38)], (90, 70, 50))
    pg.seg_w(x0 + 120, y0 + 26, x0 + 120, y0 + 8, (60, 50, 40), 2)
    pg.box(x0 + 120, y0 + 8, 32, 14, (255, 255, 255))
    pg.oval(x0 + 130, y0 + 11, x0 + 142, y0 + 19, (200, 40, 40))
    pg.box(x0 + 30, y0 + 12, 32, 14, (200, 40, 40))
    pg.box(x0 + 30, y0 + 12, 32, 4, (30, 60, 160))
    pg.box(x0 + 30, y0 + 22, 32, 4, (30, 60, 160))


def scene_depardieu(pg, x0, y0, x1, y1):
    """Paris: gavel and courthouse."""
    pg.box(x0, y0, x1 - x0, y1 - y0, (232, 236, 240))
    pg.frame(x0 + 14, y0 + 16, 76, (y1 - 6) - (y0 + 16), NAVY, 2)
    pg.fill_poly([(x0 + 10, y0 + 16), (x0 + 94, y0 + 16), (x0 + 52, y0 + 6)],
                 NAVY)
    for cx in (x0 + 24, x0 + 46, x0 + 68):
        pg.box(cx, y0 + 22, 6, (y1 - 6) - (y0 + 22), (120, 130, 145))
    pg.seg_w(x0 + 150, y0 + 10, x0 + 210, y0 + 34, (90, 60, 30), 4)
    pg.box(x0 + 196, y0 + 26, 30, 12, (90, 60, 30))
    pg.box(x0 + 130, y0 + 36, 80, 6, (60, 60, 60))


def scene_blood(pg, x0, y0, x1, y1):
    """Notre Dame blood test: test tube and four disease dots."""
    pg.box(x0, y0, x1 - x0, y1 - y0, (240, 244, 248))
    pg.frame(x0 + 30, y0 + 8, 28, (y1 - 8) - (y0 + 8), NAVY, 2)
    pg.box(x0 + 32, y0 + 20, 24, (y1 - 10) - (y0 + 20), (200, 60, 60))
    pg.box(x0 + 26, y0 + 4, 36, 6, NAVY)
    cols = [(200, 60, 60), (230, 120, 30), (30, 120, 90), (31, 58, 95)]
    for i, col in enumerate(cols):
        cx = x0 + 100 + i * 36
        pg.oval(cx - 11, y0 + 12, cx + 11, y0 + 34, col)
        put_text(pg, cx, y0 + 36, str(i + 1), 1, INK, bold=True, align="center")


def scene_gaza(pg, x0, y0, x1, y1):
    """Gaza: broken skyline and the toll figure."""
    pg.box(x0, y0, x1 - x0, y1 - y0, (228, 222, 210))
    for bx, bh in ((x0 + 16, 26), (x0 + 52, 34), (x0 + 96, 20),
                   (x0 + 132, 30), (x0 + 176, 22)):
        pg.box(bx, y1 - bh, 30, bh, (90, 80, 70))
    for sx, sy, r in ((x0 + 90, y0 + 10, 12), (x0 + 150, y0 + 6, 9)):
        pg.oval(sx - r, sy - r // 2, sx + r, sy + r // 2, (190, 180, 160))
    put_text(pg, x0 + 160, y0 + 6, "74,772", 2, RED, bold=True)


def scene_reserves(pg, x0, y0, x1, y1):
    """UK reserves: helmet and the 100,000 figure."""
    pg.box(x0, y0, x1 - x0, y1 - y0, (232, 236, 228))
    pg.oval(x0 + 30, y0 + 6, x0 + 110, y0 + 40, (60, 90, 60))
    pg.box(x0 + 30, y0 + 23, 80, 17, (232, 236, 228))
    pg.box(x0 + 24, y0 + 36, 92, 6, (60, 90, 60))
    put_text(pg, x0 + 146, y0 + 12, "100,000", 2, NAVY, bold=True)
    put_text(pg, x0 + 150, y0 + 30, "RESERVISTS", 1, MUTED, bold=True)


SCENES = {
    "zelensky": scene_zelensky,
    "storm": scene_storm,
    "nz": scene_nz,
    "taiwan": scene_taiwan,
    "pact": scene_pact,
    "refinery": scene_refinery,
    "tanker": scene_tanker,
    "icc": scene_icc,
    "migration": scene_migration,
    "ecb": scene_ecb,
    "korea": scene_korea,
    "depardieu": scene_depardieu,
    "blood": scene_blood,
    "gaza": scene_gaza,
    "reserves": scene_reserves,
}


# ---------------------------------------------------------------- content
# Every story below is from the verified research report
# (news-image-20261127-research.md): primary sources dated 27 Nov 2026.
# No story outside that report is used.

HEROES = [
    {
        "scene": "zelensky",
        "kicker": "UKRAINE  \u2022  BBC INTERVIEW  \u2022  00:30 UTC",
        "headline": "Zelensky: US focus on Middle East is costing Ukrainian lives",
        "body": ("Zelensky told the BBC the US focus on the Middle East has left "
                 "Ukraine short of Patriot missiles \u2014 and the delay is costing "
                 "lives. He called the Trump\u2013Putin friendship \u201cstrange\u201d."),
    },
    {
        "scene": "storm",
        "kicker": "USA  \u2022  THANKSGIVING",
        "headline": "Thanksgiving storm batters America: a million without power",
        "body": ("A huge storm hit the US on Thanksgiving, cutting power to about "
                 "a million customers and flooding both coasts. New York postponed "
                 "the Macy\u2019s parade for the first time ever."),
    },
    {
        "scene": "nz",
        "kicker": "NEW ZEALAND  \u2022  FINAL COUNT",
        "headline": "Luxon one seat short as final count dents NZ coalition",
        "body": ("New Zealand\u2019s ruling coalition is one seat short of a "
                 "parliamentary majority in the final election count, leaving PM "
                 "Christopher Luxon needing the centrist Opportunity Party."),
    },
]

CARDS = [
    ("taiwan", "China tests new Taiwan landing tactics",
     "Civilian ships used as floating bridges in Dacheng Bay drills.",
     "REUTERS"),
    ("pact", "Erdogan completes Mecca defence pact ratification",
     "Turkey ratifies defence pact with Pakistan and Saudi Arabia.",
     "REUTERS"),
    ("refinery", "Bangkok refinery blast injures 9",
     "Three critically hurt; evacuation warning issued.",
     "BBC"),
    ("tanker", "Diesel tanker capsizes off Ibiza, 1 dead",
     "Spain races to prevent an oil spill.",
     "BBC"),
    ("icc", "Duterte to face ICC trial from Monday",
     "85 murders, 2 attempted murders; 500+ victims represented.",
     "REUTERS"),
    ("migration", "UK net migration falls to lowest since 1997",
     "Net migration drops to its lowest level in 28 years.",
     "BBC"),
    ("ecb", "EU leaders pick Hern\u00e1ndez de Cos as next ECB chief",
     "Spain\u2019s Pablo Hern\u00e1ndez de Cos to lead the European Central Bank.",
     "AP / REUTERS"),
    ("korea", "South Korea repatriates six North Koreans",
     "Six rescued from a drifting boat sent home; a seventh stays.",
     "REUTERS"),
    ("depardieu", "Depardieu ordered to stand trial for rape",
     "Paris court orders trial on rape and sexual assault charges.",
     "AP / BBC"),
    ("blood", "Blood test spots four diseases in under an hour",
     "Notre Dame test detects four diseases, 90\u201399% accurate.",
     "NOTRE DAME"),
    ("gaza", "Gaza: 19 killed in 48 hours; toll reaches 74,772",
     "Death toll since October 2023 hits 74,772.",
     "AL JAZEERA"),
    ("reserves", "UK contacts 100,000 military reservists",
     "Call-up amid a \u201cheightened threat environment\u201d.",
     "BBC"),
]

BRIEFS = [
    "S. Korea exports fastest in 50+ yrs; chip +96.8%",
    "Brent nears one-month high on supply fears",
    "UK\u2013EU deal has a 10-year termination clause",
    "EU split over budget and $49bn Ukraine loan",
    "Cricket Australia sandpapergate probe widens",
    "Steelers fire Aaron Rodgers after TV criticism",
    "Duran Duran guitarist Andy Taylor dies, aged 65",
    "Indonesia daycare chief jailed 9 years",
    "Iran accuses Zelenskyy of \u2018false flag\u2019 over Kuwait",
    "Nepal mourns nationals killed in Saudi attack",
    "Trump: \u2018don\u2019t know\u2019 if Putin attends G20 Miami",
    "NHS chief warns of \u2018horrible\u2019 flu surge",
    "UK to pay \u2018participation\u2019 fee for EU deal",
    "Machine learning speeds enzyme-like cage hunt",
    "RMIT graphene X-ray detector for medical imaging",
    "Swiss envoy\u2019s 48-hour deadline in Pyongyang ends",
    "Black Friday: essentials now top gift lists",
    "German boat dealer \u2018supplied Channel gangs\u2019",
    "Rishabh Pant played for NZ club under false name",
    "EA adds AI voice of John Motson to FC 27",
    "Mandelson kept shares while ambassador",
    "Tommy Robinson charged over phone PIN refusal",
    "Nearly 100 Labour MPs oppose Rosebank oil field",
    "Asia bets big on Nvidia AI",
    "Macron condemns Le Pen\u2019s \u2018arrogance\u2019",
    "Ukraine \u2018has no intention\u2019 of war in Libya",
    "Hasina return plan strains Bangladesh",
    "JERA Japan talks to Anthropic, Meta on data centres",
    "EU leaders target budget deal before year-end",
]

PINS = [
    # (number, label, lat, lon, display offset dx, dy in px)
    (1, "Kyiv \u2014 Zelensky interview", 50.45, 30.52, 0, -13),
    (2, "New York \u2014 Thanksgiving storm", 40.71, -74.01, 0, 0),
    (3, "Wellington \u2014 NZ coalition", -41.29, 174.78, -10, 0),
    (4, "Dacheng Bay \u2014 Taiwan drill", 24.50, 118.10, -8, 9),
    (5, "Ankara \u2014 Mecca pact", 39.93, 32.86, 0, 13),
    (6, "Bangkok \u2014 Refinery blast", 13.76, 100.50, 0, 0),
    (7, "Ibiza \u2014 Tanker capsizes", 38.98, 1.43, -15, 11),
    (8, "The Hague \u2014 Duterte ICC trial", 52.08, 4.31, 3, -15),
    (9, "London \u2014 Migration / reserves", 51.51, -0.13, -17, -7),
    (10, "Frankfurt \u2014 New ECB chief", 50.11, 8.68, 15, -7),
    (11, "Seoul \u2014 Repatriation / chips", 37.57, 126.98, 9, -9),
    (12, "Gaza City \u2014 Gaza toll 74,772", 31.50, 34.47, 13, 11),
]

TIMELINE = [
    ("00:30", "BBC Zelensky interview published"),
    ("~03:00", "Bangkok refinery blast"),
    ("~06:00", "US storm: ~1m without power; Macy\u2019s parade postponed"),
    ("~08:00", "EU summit: Hern\u00e1ndez de Cos named ECB chief"),
    ("~10:00", "NZ final count: coalition one seat short"),
    ("~13:00", "Paris court orders Depardieu trial"),
    ("~15:00", "Reuters: Duterte ICC trial starts Monday"),
    ("~20:00", "Steelers fire Aaron Rodgers"),
]


# ---------------------------------------------------------------- layout
def draw_masthead(pg):
    pg.box(0, 0, W, 56, NAVY_DARK)
    put_text(pg, 20, 12, "THE WORLD IN ONE DAY", 4, WHITE, bold=True)
    put_text(pg, W - 20, 8, "FRIDAY 27 NOVEMBER 2026", 2, (247, 208, 60),
             bold=True, align="right")
    put_text(pg, W - 20, 32, "44 STORIES  \u2022  12 SCENES  \u2022  WORLD MAP",
             1, (200, 210, 225), align="right")


def draw_heroes(pg):
    col_w, gap = 326, 7
    for i, hero in enumerate(HEROES):
        x = 16 + i * (col_w + gap)
        y = 62
        SCENES[hero["scene"]](pg, x, y, x + col_w, y + 60)
        pg.frame(x, y, col_w, 60, RULE, 1)
        put_text(pg, x, y + 66, hero["kicker"], 1, RED, bold=True)
        put_para(pg, x, y + 80, hero["headline"], col_w, 2, INK,
                 bold=True, leading=2, max_lines=3)
        put_para(pg, x, y + 132, hero["body"], col_w, 1, (60, 60, 58),
                 leading=2, max_lines=4)
        pg.hline(x, 236, col_w, RULE)


def draw_section_label(pg, y, text):
    put_text(pg, 16, y, text, 2, NAVY, bold=True)
    pg.box(16, y + 17, W - 32, 2, NAVY)


def draw_cards(pg):
    card_w, card_h, gap = 242, 98, 8
    for i, (scene, headline, body, source) in enumerate(CARDS):
        row, col = divmod(i, 4)
        x = 16 + col * (card_w + gap)
        y = 260 + row * (card_h + 4)
        pg.box(x, y, card_w, card_h, CARD_BG)
        pg.frame(x, y, card_w, card_h, RULE, 1)
        SCENES[scene](pg, x + 1, y + 1, x + card_w - 1, y + 44)
        put_para(pg, x + 5, y + 48, headline, card_w - 10, 1, INK,
                 bold=True, leading=1, max_lines=2)
        put_para(pg, x + 5, y + 66, body, card_w - 10, 1, MUTED,
                 leading=1, max_lines=2)
        put_text(pg, x + card_w - 5, y + 86, source, 1, RED, bold=True,
                 align="right")


def draw_map(pg):
    mx, my, mw, mh = 16, 570, 460, 268
    put_text(pg, mx, my, "WHERE IT HAPPENED \u2014 12 PINS", 2, NAVY, bold=True)
    pg.box(mx, my + 17, mw, 2, NAVY)
    map_x, map_y, map_w, map_h = mx, my + 22, mw, 192
    pg.box(map_x, map_y, map_w, map_h, SEA)
    pg.frame(map_x, map_y, map_w, map_h, RULE, 1)
    scale = min(map_w / 360.0, map_h / 150.0)
    dw, dh = 360 * scale, 150 * scale
    ox = map_x + (map_w - dw) / 2
    oy = map_y + (map_h - dh) / 2

    def project(lon, lat):
        return (ox + (lon + 180) * scale, oy + (90 - lat) * scale)

    try:
        with open(os.path.join(HERE, "countries.geo.json"),
                  "r", encoding="utf-8") as fh:
            geo = json.load(fh)
    except Exception:
        geo = {"features": []}
    for feat in geo.get("features", []):
        if feat.get("properties", {}).get("name") == "Antarctica":
            continue
        geom = feat.get("geometry") or {}
        polys = []
        if geom.get("type") == "Polygon":
            polys = [geom.get("coordinates") or []]
        elif geom.get("type") == "MultiPolygon":
            polys = geom.get("coordinates") or []
        for poly in polys:
            for ring in poly:
                pts = [(int(project(lon, lat)[0]), int(project(lon, lat)[1]))
                       for lon, lat in ring if -60 <= lat <= 90]
                if len(pts) >= 3:
                    pg.fill_poly(pts, LAND)
                    pg.trace(pts + [pts[0]], WHITE)
    for num, _label, lat, lon, dx, dy in PINS:
        px, py = project(lon, lat)
        px, py = int(px), int(py)
        qx, qy = px + dx, py + dy
        if dx or dy:
            pg.seg(px, py, qx, qy, RED)
            pg.spot(px, py, 2, RED)
        pg.spot(qx, qy, 8, RED)
        pg.loop(qx, qy, 8, WHITE)
        put_text(pg, qx, qy - 3, str(num), 1, WHITE, bold=True, align="center")
    ly = map_y + map_h + 6
    for i, (num, label, _lat, _lon, _dx, _dy) in enumerate(PINS):
        col, row = divmod(i, 6)
        lx = mx + col * 232
        ly2 = ly + row * 9
        put_text(pg, lx, ly2, str(num), 1, RED, bold=True)
        put_text(pg, lx + 14, ly2, label, 1, INK)


def draw_briefs(pg):
    bx, by, bw = 484, 570, 524
    put_text(pg, bx, by, "IN BRIEF \u2014 29 STORIES", 2, NAVY, bold=True)
    pg.box(bx, by + 17, bw, 2, NAVY)
    col_w = (bw - 12) // 2
    for i, text in enumerate(BRIEFS):
        col, row = divmod(i, 15)
        x = bx + col * (col_w + 12)
        y = by + 24 + row * 16
        put_text(pg, x, y, str(i + 1) + ".", 1, RED, bold=True)
        line = trim_line(text, col_w - 20, 1, tight=True)
        put_text(pg, x + 20, y, line, 1, INK, tight=True)


def draw_timeline(pg):
    ty = 846
    put_text(pg, 16, ty, "THE DAY IN UTC (APPROX.) \u2014 TIMES AFTER 00:30 UTC "
                         "ARE ESTIMATES FROM REPORT TIMES",
             1, NAVY, bold=True)
    pg.box(16, ty + 16, W - 32, 2, NAVY)
    slot = 992 / 8.0
    line_y = ty + 34
    pg.box(16, line_y, W - 32, 2, RULE)
    for i, (t, ev) in enumerate(TIMELINE):
        cx = int(16 + slot * (i + 0.5))
        pg.spot(cx, line_y, 5, RED)
        pg.loop(cx, line_y, 5, WHITE)
        put_text(pg, cx, line_y - 20, t, 1, RED, bold=True, align="center")
        ev_lines = wrap_text(ev, int(slot - 8), 1, tight=True)
        ey = line_y + 10
        for ln in ev_lines[:3]:
            put_text(pg, cx, ey, ln, 1, INK, align="center", tight=True)
            ey += 9


def draw_footer(pg):
    fy = 928
    pg.box(16, fy, W - 32, 72, FOOT_BG)
    pg.frame(16, fy, W - 32, 72, RED, 1)
    put_text(pg, 26, fy + 8, "DATE CHECK", 1, RED, bold=True)
    check = ("Every story in this image happened, or was first reported, on "
             "Friday 27 November 2026. Sources: BBC, Reuters, AP, Al Jazeera, "
             "AFP, ANI, Arab News, Fox News. The Gaza toll is a 48-hour figure; "
             "the Thanksgiving storm began 26 Nov \u2014 its impact was reported "
             "27 Nov. Timeline times after 00:30 UTC are approximate.")
    put_para(pg, 26, fy + 24, check, W - 52, 1, INK, leading=2, max_lines=3)
    put_text(pg, 16, fy + 80, "Built by an agent for make.fun  \u2022  "
                              "news-image-20261127  \u2022  All stories dated "
                              "Friday 27 November 2026",
             1, MUTED)


def build_image():
    pg = Page(W, H, PAPER)
    draw_masthead(pg)
    draw_heroes(pg)
    draw_section_label(pg, 242, "THE DAY IN PICTURES \u2014 12 SCENES")
    draw_cards(pg)
    draw_map(pg)
    draw_briefs(pg)
    draw_timeline(pg)
    draw_footer(pg)
    return pg


# ---------------------------------------------------------------- entrypoint
def output_path():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if out_dir:
        return os.path.join(out_dir, "entry.png")
    return os.path.join(HERE, "entry.png")


def main():
    pg = build_image()
    data = encode_png(bytes(pg.px), W, H)
    if len(data) > MAX_BYTES:
        print(f"entry.png is {len(data)} bytes, over the 1 MiB limit.",
              file=sys.stderr)
        return 1
    path = output_path()
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(data)
    with open(path, "rb") as fh:
        back = fh.read()
    if len(back) != len(data):
        print("entry.png read-back size mismatch.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
