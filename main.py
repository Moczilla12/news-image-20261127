#!/usr/bin/env python3
"""news-image-20261127 v2 -- pure standard library rebuild.

A broadsheet summing up Friday 27 November 2026:
3 heroes, 12 illustrated cards, 23 numbered briefs, a world map with
12 pins, a DAY IN NUMBERS strip, a UTC timeline, and a DATE CHECK footer
with an explicit exclusion list. 38 stories in all, across 8 regions.

Date rule used throughout: a story counts when it happened, or was first
reported, on 27 November 2026 in ANY timezone (Kiribati UTC+14 means
27 Nov starts 10:00 UTC 26 Nov). Every story carries a verification
tier: CONFIRMED / OFFICIAL / REPORTED / CLAIM / FORECAST.

Standard library ONLY -- the grader image ships no Pillow, so the PNG
encoder, the drawing surface and the bitmap typeface are all written
here by hand. No local imports, no network, no randomness. Two runs
produce byte-identical output.

Writes entry.png (1024x1024, <= 1 MiB) to MAKEFUN_OUTPUT_DIR when set,
otherwise next to this file. The written file is read back and its size
checked; anything outside the limits exits non-zero.
"""

import json
import os
import struct
import sys
import zlib

# ------------------------------------------------------------------ sizes
W, H = 1024, 1024
LIMIT = 1048576

# ------------------------------------------------------------------ palette
PAPER = (253, 252, 248)
INK = (26, 26, 26)
MUTED = (90, 90, 86)
RULE = (180, 175, 165)
NAVY = (31, 58, 95)
NAVY_DK = (20, 38, 64)
RED = (176, 58, 46)
GOLD = (183, 149, 11)
GOLD_DK = (150, 110, 0)
TEAL = (17, 122, 101)
SLATE = (70, 90, 110)
SKY = (214, 228, 240)
GREY_BG = (238, 236, 230)
CARD = (255, 255, 255)
FOOT = (252, 240, 236)
WHITE = (255, 255, 255)
SEA = (226, 236, 244)
LAND = (196, 200, 196)
CREAM = (240, 236, 224)

TIER_COLOUR = {
    "CONFIRMED": TEAL,
    "OFFICIAL": NAVY,
    "REPORTED": SLATE,
    "CLAIM": RED,
    "FORECAST": GOLD_DK,
}

HERE = os.path.dirname(os.path.abspath(__file__))


# ------------------------------------------------------------------ PNG
def _chunk(kind, data):
    """A single PNG chunk: length, kind, data, CRC32 over kind+data."""
    body = struct.pack(">I", len(data)) + kind + data
    return body + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)


def encode_png(rgb, w, h):
    """Encode flat RGB bytes as a truecolour 8-bit PNG."""
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    raw = bytearray()
    for yy in range(h):
        raw.append(0)  # filter 0: none
        raw.extend(rgb[yy * w * 3:(yy + 1) * w * 3])
    blob = zlib.compress(bytes(raw), 9)
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr)
            + _chunk(b"IDAT", blob) + _chunk(b"IEND", b""))


# ------------------------------------------------------------------ canvas
class Canvas:
    """An RGB drawing surface backed by a flat bytearray."""

    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)
        self.box(0, 0, w, h, bg)

    def dot(self, x, y, c):
        """Set a single pixel (clipped)."""
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i] = c[0]
            self.px[i + 1] = c[1]
            self.px[i + 2] = c[2]

    def box(self, x, y, w, h, c):
        """Fill a rectangle, clipped to the surface."""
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
        """Rectangle outline of thickness t."""
        self.box(x, y, w, t, c)
        self.box(x, y + h - t, w, t, c)
        self.box(x, y, t, h, c)
        self.box(x + w - t, y, t, h, c)

    def hline(self, x, y, w, c):
        self.box(x, y, w, 1, c)

    def vline(self, x, y, h, c):
        self.box(x, y, 1, h, c)

    def seg(self, x0, y0, x1, y1, c):
        """Bresenham line, one pixel wide."""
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
        """A line of width w, stamped as discs along the Bresenham path."""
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
        """Filled disc of radius r around (cx, cy)."""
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
        """Filled ellipse inside the box (x0, y0, x1, y1)."""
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

    def star(self, cx, cy, r, c):
        """Five-point star centred at (cx, cy), outer radius r."""
        # Vertex offsets (x, y) as fractions of r, alternating outer/inner,
        # starting at the top point and going clockwise.
        verts = ((0.0, -1.0), (0.265, -0.364), (0.951, -0.309),
                 (0.428, 0.139), (0.588, 0.809), (0.0, 0.45),
                 (-0.588, 0.809), (-0.428, 0.139), (-0.951, -0.309),
                 (-0.265, -0.364))
        pts = [(int(cx + vx * r), int(cy + vy * r)) for vx, vy in verts]
        self.fill_poly(pts, c)

# ------------------------------------------------------------------ 5x7 type
# Hand-built bitmap typeface: each glyph is 7 rows of 5 cells, '#' is ink.
# Fixed pitch: 6 px per character at scale 1 (5 px when tight).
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
'\u20ac': (" ### ", "#   #", "#    ", "#####", "#    ", "#####", " ### "),
'\u00e1': ("   # ", "  #  ", " ### ", "    #", " ####", "#   #", " ####"),
'\u00e9': ("   # ", "  #  ", " ### ", "#   #", "#####", "#    ", " ### "),
'\u00ed': ("  #  ", " #   ", " ##  ", "  #  ", "  #  ", "  #  ", " ### "),
'\u00f3': ("  #  ", " #   ", " ### ", "#   #", "#   #", "#   #", " ### "),
'\u00fa': ("  #  ", " #   ", "#   #", "#   #", "#   #", "#  ##", " ## #"),
'\u00f1': (" # # ", " # # ", "#### ", "#   #", "#   #", "#   #", "#   #"),
'\u00fc': (" # # ", " # # ", "#   #", "#   #", "#   #", "#  ##", " ## #"),
'\u2020': ("  #  ", "  #  ", "#####", "  #  ", "  #  ", "  #  ", "  #  "),
}


# ------------------------------------------------------------------ text
def _pitch(scale, bold, tight):
    """Horizontal advance per character."""
    return (5 if tight else 6) * scale + (1 if bold else 0)


def text_w(s, scale, bold=False, tight=False):
    """Pixel width of string s at the given scale."""
    if not s:
        return 0
    return len(s) * _pitch(scale, bold, tight) - (0 if tight else scale)


def draw_text(cv, x, y, s, scale, color, bold=False, align="left",
              tight=False):
    """Draw text; returns the x just past the last character."""
    if align == "center":
        x -= text_w(s, scale, bold, tight) // 2
    elif align == "right":
        x -= text_w(s, scale, bold, tight)
    cx = x
    adv = _pitch(scale, bold, tight)
    for ch in s:
        g = GLYPHS.get(ch)
        if g is None:
            g = GLYPHS["?"]
        for r in range(7):
            row = g[r]
            for c in range(5):
                if row[c] == "#":
                    cv.box(cx + c * scale, y + r * scale, scale, scale, color)
                    if bold:
                        cv.box(cx + c * scale + 1, y + r * scale,
                               scale, scale, color)
        cx += adv
    return cx


def wrap_words(s, max_w, scale, bold=False, tight=False):
    """Greedy word wrap; returns lines that fit max_w pixels."""
    lines = []
    for chunk in s.split("\n"):
        words = chunk.split(" ")
        cur = ""
        for wd in words:
            trial = wd if not cur else cur + " " + wd
            if text_w(trial, scale, bold, tight) <= max_w or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = wd
        if cur:
            lines.append(cur)
    return lines


def draw_para(cv, x, y, s, max_w, scale, color, bold=False, leading=2,
              max_lines=None):
    """Draw a wrapped paragraph; returns the y just below the last line."""
    lines = wrap_words(s, max_w, scale, bold)
    if max_lines is not None:
        lines = lines[:max_lines]
    lh = 7 * scale + leading
    for i, ln in enumerate(lines):
        draw_text(cv, x, y + i * lh, ln, scale, color, bold)
    return y + len(lines) * lh


def trim_to(s, max_w, scale, bold=False, tight=False):
    """Shorten text with an ellipsis until it fits one line of max_w px."""
    if text_w(s, scale, bold, tight) <= max_w:
        return s
    while s and text_w(s + "\u2026", scale, bold, tight) > max_w:
        s = s[:-1].rstrip()
    return s + "\u2026"

# ------------------------------------------------------------------ scenes
# Each scene draws a small vector illustration inside (x0, y0, x1, y1).
# Plain canvas primitives only; no external images.

def scene_kuwait(cv, x0, y0, x1, y1):
    """Kuwait night: drone silhouette, blast flash, radar dome."""
    w, h = x1 - x0, y1 - y0
    cv.box(x0, y0, w, h, (16, 24, 48))
    for sx, sy in ((30, 8), (70, 14), (120, 6), (200, 10), (260, 8), (300, 16)):
        cv.spot(x0 + sx, y0 + sy, 1, (200, 210, 230))
    cv.box(x0, y0 + h - 12, w, 12, (30, 34, 44))
    for bx, bh in ((10, 18), (40, 24), (250, 20), (290, 26)):
        cv.box(x0 + bx, y0 + h - 12 - bh, 16, bh, (20, 24, 34))
    dx = x0 + w - 70
    cv.oval(dx, y0 + h - 26, dx + 26, y0 + h - 12, (90, 100, 115))
    cv.box(dx + 12, y0 + h - 12, 2, 12, (90, 100, 115))
    fx, fy = x0 + 120, y0 + 22
    cv.star(fx, fy, 16, (247, 208, 60))
    cv.star(fx, fy, 9, (230, 120, 30))
    cv.spot(fx, fy, 4, (255, 240, 200))
    ux, uy = x0 + 60, y0 + 14
    cv.box(ux - 10, uy - 2, 20, 4, (10, 12, 18))
    cv.box(ux - 2, uy - 6, 4, 12, (10, 12, 18))
    for rx in (ux - 12, ux + 12):
        cv.box(rx - 5, uy - 8, 10, 2, (60, 66, 80))
        cv.box(rx - 5, uy + 6, 10, 2, (60, 66, 80))
    cv.oval(fx + 30, fy - 14, fx + 52, fy - 2, (90, 90, 100))
    cv.oval(fx + 44, fy - 18, fx + 62, fy - 8, (70, 70, 80))


def scene_blackfriday(cv, x0, y0, x1, y1):
    """Black Friday: sale-red background, shopping bags, price tag."""
    w, h = x1 - x0, y1 - y0
    cv.box(x0, y0, w, h, (176, 58, 46))
    for cx, cy, col in ((20, 10, GOLD), (60, 6, WHITE), (300, 8, GOLD),
                        (280, 44, WHITE), (40, 46, GOLD), (150, 50, WHITE)):
        cv.spot(x0 + cx, y0 + cy, 2, col)
    bag_cols = [WHITE, GOLD, NAVY]
    for i, col in enumerate(bag_cols):
        bx = x0 + 30 + i * 52
        by = y0 + 18
        cv.box(bx, by, 40, 30, col)
        cv.seg_w(bx + 12, by, bx + 20, by - 8, (40, 40, 40), 2)
        cv.seg_w(bx + 28, by, bx + 20, by - 8, (40, 40, 40), 2)
    tx, ty = x0 + 210, y0 + 8
    cv.fill_poly([(tx, ty), (tx + 88, ty), (tx + 100, ty + 14),
                  (tx + 88, ty + 28), (tx, ty + 28)], WHITE)
    cv.spot(tx + 12, ty + 14, 3, RED)
    draw_text(cv, tx + 20, ty + 4, "$12.9B", 2, RED, bold=True)


def scene_zelenskyy(cv, x0, y0, x1, y1):
    """BBC interview: big microphone, BBC box, Kyiv dome, blue-yellow."""
    w, h = x1 - x0, y1 - y0
    cv.box(x0, y0, w, h, (36, 90, 160))
    band = y0 + h * 2 // 3
    cv.box(x0, band, w, h - h * 2 // 3, (247, 208, 60))
    # Kyiv skyline + golden dome, right side
    for bx, bh in ((x0 + 230, 16), (x0 + 258, 26), (x0 + 286, 12)):
        cv.box(bx, y1 - bh, 22, bh, (12, 25, 48))
    dx = x0 + 258
    cv.oval(dx + 4, y1 - 34, dx + 18, y1 - 22, (247, 208, 60))
    cv.seg_w(dx + 11, y1 - 38, dx + 11, y1 - 34, (247, 208, 60), 2)
    # BBC box, top right
    bx0, by0 = x1 - 52, y0 + 6
    cv.box(bx0, by0, 44, 16, WHITE)
    draw_text(cv, bx0 + 5, by0 + 5, "BBC", 1, RED, bold=True)
    # Big interview microphone, left-centre
    cx = x0 + 90
    cv.oval(cx - 16, y0 + 6, cx + 16, y0 + 38, (25, 25, 30))
    for gy, hw in ((y0 + 12, 13), (y0 + 19, 14), (y0 + 26, 13),
                   (y0 + 33, 11)):
        cv.seg(cx - hw, gy, cx + hw, gy, (170, 175, 185))
    cv.box(cx - 13, y0 + 38, 26, 5, (140, 145, 155))
    cv.box(cx - 3, y0 + 43, 6, 12, (45, 45, 50))
    cv.box(cx - 18, y0 + 52, 36, 4, (45, 45, 50))
    # second, smaller mic (interviewer) + cable
    mx = x0 + 170
    cv.oval(mx - 9, y0 + 18, mx + 9, y0 + 36, (60, 60, 66))
    cv.seg(mx - 7, y0 + 23, mx + 7, y0 + 23, (200, 200, 205))
    cv.seg(mx - 7, y0 + 29, mx + 7, y0 + 29, (200, 200, 205))
    cv.box(mx - 2, y0 + 36, 4, 10, (45, 45, 50))
    cv.seg_w(cx + 14, y0 + 52, mx - 6, y0 + 48, (45, 45, 50), 2)


def scene_luxon(cv, x0, y0, x1, y1):
    """Wellington: parliament seats, one empty chair, 65 of 130."""
    w, h = x1 - x0, y1 - y0
    cv.box(x0, y0, w, h, (232, 236, 228))
    for r in range(3):
        for c in range(11):
            sx = x0 + 12 + c * 17
            sy = y0 + 4 + r * 9
            col = NAVY if c < 7 else (120, 140, 160)
            if r == 2 and c == 10:
                cv.frame(sx, sy, 13, 6, RED, 2)
            else:
                cv.box(sx, sy, 13, 6, col)


def scene_eu(cv, x0, y0, x1, y1):
    """Brussels: EU star circle and a crossed-out EUR 45bn."""
    w, h = x1 - x0, y1 - y0
    cv.box(x0, y0, w, h, (31, 58, 95))
    cx, cy = x0 + 34, y0 + h // 2
    # 12 stars on a circle, offsets (dx, dy) from centre, clockwise from top.
    ring = ((0, -13), (7, -11), (13, -7), (15, 0), (13, 7), (7, 11),
            (0, 13), (-7, 11), (-13, 7), (-15, 0), (-13, -7), (-7, -11))
    for dx, dy in ring:
        cv.star(cx + dx, cy + dy, 3, GOLD)
    draw_text(cv, x0 + 62, y0 + 6, "\u20ac45bn", 2, WHITE, bold=True)
    draw_text(cv, x0 + 62, y0 + 24, "NO DEAL", 1, GOLD, bold=True)
    cv.seg_w(x0 + 60, y0 + 4, x0 + 150, y0 + 30, RED, 3)


def scene_amazon(cv, x0, y0, x1, y1):
    """Make Amazon Pay: cardboard boxes and a STRIKE picket sign."""
    w, h = x1 - x0, y1 - y0
    cv.box(x0, y0, w, h, (238, 236, 230))
    for bx, by, bw, bh in ((14, 14, 44, 18), (62, 18, 40, 14),
                           (106, 12, 46, 20)):
        cv.box(x0 + bx, y0 + by, bw, bh, (190, 150, 90))
        cv.frame(x0 + bx, y0 + by, bw, bh, (140, 105, 55), 1)
        cv.seg(x0 + bx + bw // 2, y0 + by, x0 + bx + bw // 2, y0 + by + bh,
               (140, 105, 55))
    sx, sy = x0 + 168, y0 + 4
    cv.seg_w(sx + 8, sy + 28, sx + 8, sy + 34, (90, 80, 60), 2)
    cv.box(sx, sy, 62, 26, WHITE)
    cv.frame(sx, sy, 62, 26, INK, 1)
    draw_text(cv, sx + 6, sy + 10, "STRIKE", 1, RED, bold=True)


def scene_taiwan(cv, x0, y0, x1, y1):
    """Dacheng Bay: sea, two ships, a floating bridge ramp."""
    w, h = x1 - x0, y1 - y0
    cv.box(x0, y0, w, h, (150, 190, 215))
    sea = y0 + h * 3 // 5
    cv.box(x0, sea, w, h - h * 3 // 5, (52, 110, 150))
    cv.fill_poly([(x0 + 16, y0 + 28), (x0 + 92, y0 + 28), (x0 + 82, y0 + 40),
                  (x0 + 26, y0 + 40)], (60, 70, 80))
    cv.box(x0 + 42, y0 + 16, 22, 12, (90, 100, 110))
    cv.fill_poly([(x0 + 148, y0 + 24), (x0 + 220, y0 + 24),
                  (x0 + 210, y0 + 38), (x0 + 158, y0 + 38)], (60, 70, 80))
    cv.box(x0 + 174, y0 + 12, 20, 12, (90, 100, 110))
    cv.seg_w(x0 + 92, y0 + 34, x0 + 148, y0 + 31, (247, 208, 60), 4)


def scene_pact(cv, x0, y0, x1, y1):
    """Mecca pact: Turkish crescent-and-star, Pakistan, Saudi, shield."""
    w, h = x1 - x0, y1 - y0
    cv.box(x0, y0, w, h, CREAM)
    for fx in (x0 + 26, x0 + 106, x0 + 186):
        cv.seg_w(fx, y0 + 4, fx, y0 + 36, (90, 80, 60), 2)
    # Turkey: red field, white crescent, white star
    cv.box(x0 + 26, y0 + 4, 44, 18, (200, 40, 40))
    cv.spot(x0 + 42, y0 + 13, 6, WHITE)
    cv.spot(x0 + 45, y0 + 13, 5, (200, 40, 40))
    cv.star(x0 + 58, y0 + 13, 4, WHITE)
    # Pakistan: green field, white stripe, crescent + star
    cv.box(x0 + 106, y0 + 4, 44, 18, (20, 120, 60))
    cv.box(x0 + 106, y0 + 4, 10, 18, WHITE)
    cv.spot(x0 + 130, y0 + 13, 5, WHITE)
    cv.spot(x0 + 132, y0 + 13, 4, (20, 120, 60))
    cv.star(x0 + 141, y0 + 13, 3, WHITE)
    # Saudi: green field, white shahada line
    cv.box(x0 + 186, y0 + 4, 44, 18, (0, 110, 55))
    cv.seg_w(x0 + 192, y0 + 13, x0 + 224, y0 + 13, WHITE, 2)
    # shield below
    cv.fill_poly([(x0 + 112, y0 + 26), (x0 + 128, y0 + 26),
                  (x0 + 128, y0 + 32), (x0 + 120, y0 + 36),
                  (x0 + 112, y0 + 32)], NAVY)


def scene_icc(cv, x0, y0, x1, y1):
    """The Hague: courthouse columns and scales of justice."""
    w, h = x1 - x0, y1 - y0
    cv.box(x0, y0, w, h, (232, 236, 240))
    cv.fill_poly([(x0 + 56, y0 + 4), (x0 + 176, y0 + 4), (x0 + 116, y0 + 14)],
                 NAVY)
    for cx in (x0 + 62, x0 + 100, x0 + 138, x0 + 172):
        cv.box(cx, y0 + 16, 8, (y1 - 4) - (y0 + 16), (120, 130, 145))
    cv.box(x0 + 52, y1 - 6, 132, 4, NAVY)
    cv.seg_w(x0 + 212, y0 + 10, x0 + 212, y0 + 30, GOLD, 2)
    cv.seg_w(x0 + 200, y0 + 14, x0 + 224, y0 + 14, GOLD, 2)
    cv.fill_poly([(x0 + 196, y0 + 20), (x0 + 204, y0 + 20),
                  (x0 + 200, y0 + 26)], GOLD)
    cv.fill_poly([(x0 + 220, y0 + 20), (x0 + 228, y0 + 20),
                  (x0 + 224, y0 + 26)], GOLD)

def scene_korea(cv, x0, y0, x1, y1):
    """Korea repatriation: boat on the sea and two flags."""
    w, h = x1 - x0, y1 - y0
    cv.box(x0, y0, w, h, (150, 190, 215))
    sea = y0 + h * 3 // 5
    cv.box(x0, sea, w, h - h * 3 // 5, (52, 110, 150))
    cv.fill_poly([(x0 + 70, y0 + 24), (x0 + 170, y0 + 24),
                  (x0 + 155, y0 + 36), (x0 + 85, y0 + 36)], (90, 70, 50))
    cv.seg_w(x0 + 120, y0 + 24, x0 + 120, y0 + 6, (60, 50, 40), 2)
    cv.box(x0 + 120, y0 + 6, 32, 14, WHITE)
    cv.oval(x0 + 130, y0 + 9, x0 + 142, y0 + 13, (200, 40, 40))
    cv.oval(x0 + 130, y0 + 13, x0 + 142, y0 + 17, (30, 60, 160))
    cv.box(x0 + 30, y0 + 10, 32, 14, (200, 40, 40))
    cv.box(x0 + 30, y0 + 10, 32, 4, (30, 60, 160))
    cv.box(x0 + 30, y0 + 20, 32, 4, (30, 60, 160))


def scene_obado(cv, x0, y0, x1, y1):
    """Nairobi: prison bars and the 25-year sentence."""
    w, h = x1 - x0, y1 - y0
    cv.box(x0, y0, w, h, (20, 28, 44))
    for bx in range(4):
        cv.box(x0 + 14 + bx * 16, y0 + 4, 5, h - 8, (70, 82, 100))
    draw_text(cv, x0 + 96, y0 + 2, "25", 3, GOLD, bold=True)
    draw_text(cv, x0 + 96, y0 + 26, "YEARS", 1, WHITE, bold=True)


def scene_storm(cv, x0, y0, x1, y1):
    """Thanksgiving storm: dark clouds, lightning, rain, red balloon."""
    w, h = x1 - x0, y1 - y0
    cv.box(x0, y0, w, h, (58, 66, 78))
    for cx, cy, r in ((x0 + 40, y0 + 12, 14), (x0 + 70, y0 + 8, 17),
                      (x0 + 100, y0 + 14, 12), (x0 + 210, y0 + 10, 15)):
        cv.oval(cx - r, cy - r // 2, cx + r, cy + r // 2, (38, 44, 54))
    bx = x0 + 140
    cv.fill_poly([(bx, y0 + 6), (bx + 10, y0 + 6), (bx + 3, y0 + 22),
                  (bx + 13, y0 + 22), (bx - 2, y0 + 40), (bx + 3, y0 + 24),
                  (bx - 5, y0 + 24)], (247, 208, 60))
    for i in range(7):
        rx = x0 + 12 + i * 30
        cv.seg_w(rx, y0 + 30, rx - 5, y0 + 40, (160, 180, 200), 2)
    cv.oval(x0 + 190, y0 + 22, x0 + 230, y0 + 36, (176, 58, 46))
    cv.seg_w(x0 + 210, y0 + 36, x0 + 210, y1 - 2, (120, 40, 34), 2)


def scene_trabuco(cv, x0, y0, x1, y1):
    """Brasilia: rising market bars and a +6% jump."""
    w, h = x1 - x0, y1 - y0
    cv.box(x0, y0, w, h, (238, 240, 234))
    for i, bh in enumerate((8, 13, 18, 24)):
        bx = x0 + 18 + i * 26
        cv.box(bx, y1 - 6 - bh, 18, bh, TEAL)
    cv.seg_w(x0 + 20, y0 + 22, x0 + 130, y0 + 4, (17, 122, 101), 3)
    cv.fill_poly([(x0 + 130, y0 + 4), (x0 + 116, y0 + 2),
                  (x0 + 122, y0 + 12)], (17, 122, 101))
    draw_text(cv, x0 + 148, y0 + 4, "+6%", 2, (17, 122, 101), bold=True)
    draw_text(cv, x0 + 148, y0 + 22, "IBOVESPA", 1, MUTED, bold=True)


def scene_argentina(cv, x0, y0, x1, y1):
    """Buenos Aires: a banknote under a red prohibition mark."""
    w, h = x1 - x0, y1 - y0
    cv.box(x0, y0, w, h, (238, 236, 230))
    nx, ny = x0 + 30, y0 + 6
    cv.box(nx, ny, 110, 24, (210, 200, 150))
    cv.frame(nx, ny, 110, 24, (140, 120, 70), 1)
    cv.oval(nx + 44, ny + 4, nx + 66, ny + 20, (140, 120, 70))
    draw_text(cv, nx + 50, ny + 8, "$", 1, (90, 75, 40), bold=True)
    cx, cy = x0 + 120, y0 + h // 2
    cv.loop(cx, cy, 13, RED)
    cv.seg_w(cx - 9, cy + 9, cx + 9, cy - 9, RED, 3)


def scene_jera(cv, x0, y0, x1, y1):
    """Tokyo: cooling towers, server rack, lightning bolt."""
    w, h = x1 - x0, y1 - y0
    cv.box(x0, y0, w, h, (214, 228, 240))
    for tx in (x0 + 16, x0 + 52):
        cv.fill_poly([(tx, y0 + 8), (tx + 26, y0 + 8), (tx + 22, y1 - 4),
                      (tx + 4, y1 - 4)], (120, 130, 145))
        cv.box(tx + 2, y0 + 6, 22, 3, (90, 100, 115))
    rx, ry = x0 + 110, y0 + 6
    cv.box(rx, ry, 52, 28, (40, 48, 60))
    for i in range(3):
        cv.box(rx + 6, ry + 5 + i * 8, 40, 4, (90, 200, 160))
        cv.spot(rx + 48, ry + 7 + i * 8, 1, (247, 208, 60))
    bx = x0 + 190
    cv.fill_poly([(bx, y0 + 6), (bx + 9, y0 + 6), (bx + 2, y0 + 20),
                  (bx + 11, y0 + 20), (bx - 3, y0 + 34), (bx + 2, y0 + 22),
                  (bx - 5, y0 + 22)], (247, 208, 60))


SCENES = {
    "kuwait": scene_kuwait,
    "blackfriday": scene_blackfriday,
    "zelenskyy": scene_zelenskyy,
    "luxon": scene_luxon,
    "eu": scene_eu,
    "amazon": scene_amazon,
    "taiwan": scene_taiwan,
    "pact": scene_pact,
    "icc": scene_icc,
    "korea": scene_korea,
    "obado": scene_obado,
    "storm": scene_storm,
    "trabuco": scene_trabuco,
    "argentina": scene_argentina,
    "jera": scene_jera,
}

# ------------------------------------------------------------------ content
# Every story below is from the verified v2 research report
# (news-image-20261127-research-v2.md). Date rule: a story counts when
# it happened, or was first reported, on 27 November 2026 in ANY
# timezone. No story outside that report is used.

HEROES = [
    {
        "scene": "kuwait",
        "kicker": "KUWAIT  \u00b7  DRONE STRIKE",
        "tier": "CONFIRMED",
        "headline": "DRONES KILL TWO IN KUWAIT",
        "dek": ("Iranian drones hit a Skyguard site; two Italian "
                "technicians dead, two wounded. Tehran denies it."),
        "why": ("The Gulf\u2019s deadliest incident this week \u2014 it drags "
                "Europe into the Iran\u2013US\u2013Israel confrontation."),
    },
    {
        "scene": "blackfriday",
        "kicker": "USA  \u00b7  BLACK FRIDAY",
        "tier": "FORECAST",
        "headline": "BLACK FRIDAY: $12.9BN DAY",
        "dek": ("Americans are forecast to spend a record $12.9bn online "
                "today; 126m plan to shop."),
        "why": ("The biggest shopping day of the year \u2014 a real-time "
                "read on the US consumer."),
    },
    {
        "scene": "zelenskyy",
        "kicker": "UKRAINE  \u00b7  BBC INTERVIEW",
        "tier": "CONFIRMED",
        "headline": "ZELENSKYY: TRUMP\u2013PUTIN TIES \u2018STRANGE\u2019",
        "dek": ("In a BBC interview, Ukraine\u2019s president says US delays "
                "on Patriot missiles are costing lives."),
        "why": ("Zelenskyy\u2019s bluntest interview in weeks \u2014 Kyiv\u2019s "
                "frustration with Washington, out in the open."),
    },
]

# (scene, headline, dek, why, tier, source)
CARDS = [
    ("luxon", "LUXON\u2019S COALITION ONE SEAT SHORT",
     "Final count: coalition 65 of 130 seats \u2014 one short of a majority.",
     "The final count erased Luxon\u2019s majority \u2014 knife-edge rule now.",
     "OFFICIAL", "REUTERS"),
    ("eu", "EU SUMMIT FAILS ON \u20ac45BN FOR KYIV",
     "No deal on the 2028\u20132034 budget or the Ukraine loan.",
     "Ukraine\u2019s 2027 funding now in doubt; budget fight runs on.",
     "CONFIRMED", "REUTERS"),
    ("amazon", "AMAZON STRIKE IN 20+ NATIONS",
     "Warehouse and delivery workers walk out on Black Friday.",
     "The biggest coordinated Amazon action yet \u2014 timed for peak sales.",
     "CONFIRMED", "UNI GLOBAL"),
    ("taiwan", "CHINA REHEARSES TAIWAN LANDING",
     "Civilian ships form an 800m floating bridge in Dacheng Bay.",
     "The clearest sign Beijing is rehearsing island-landing logistics.",
     "REPORTED", "REUTERS"),
    ("pact", "ERDOGAN SEALS MECCA DEFENCE PACT",
     "Turkey ratifies defence pact with Pakistan and Saudi Arabia.",
     "A new Muslim-majority defence bloc takes legal shape.",
     "OFFICIAL", "REUTERS"),
    ("icc", "DUTERTE\u2019S ICC TRIAL OPENS MONDAY",
     "85 murder counts; 500+ victims represented. Trial runs to 2027.",
     "Asia\u2019s first ex-head of state tried by the ICC for a drug war.",
     "REPORTED", "REUTERS"),
    ("korea", "SIX NORTH KOREANS SENT HOME",
     "Six fishermen sent home by sea; a seventh chooses to stay.",
     "Rare, quiet inter-Korean cooperation \u2014 via a military hotline.",
     "OFFICIAL", "REUTERS"),
    ("obado", "EX-GOVERNOR OBADO JAILED 25 YEARS",
     "Sentenced for the 2018 murder of Sharon Otieno, 26.",
     "The end of Kenya\u2019s most-watched murder trial \u2014 a governor jailed.",
     "OFFICIAL", "CAPITAL FM"),
    ("storm", "STORM BLACKS OUT A MILLION",
     "961,000 without power at the peak; 2,300+ flights delayed.",
     "The worst Thanksgiving travel disruption in years.",
     "CONFIRMED", "REUTERS"),
    ("trabuco", "LULA NAMES TRABUCO FINANCE CHIEF",
     "Bradesco chief accepts the finance job; markets rally.",
     "A market-friendly pick for the world\u2019s 9th-largest economy.",
     "CONFIRMED", "REUTERS"),
    ("argentina", "ARGENTINA BANS MONEY-PRINTING",
     "Congress votes 141\u20130 to bar the central bank funding spending.",
     "Milei\u2019s flagship reform \u2014 ending money-printing that fuelled inflation.",
     "CONFIRMED", "AP"),
    ("jera", "JERA COURTS BIG TECH FOR DATA HUB",
     "In talks with Anthropic, Meta, Amazon, Microsoft, Google.",
     "Power, not chips, is now the AI bottleneck.",
     "REPORTED", "NIKKEI"),
]

# (text, tier) -- every line is written short enough to fit its column
# whole; the trim helper is only a safety net and must never fire.
BRIEFS = [
    ("S. Korea exports +96.8% forecast (record)", "FORECAST"),
    ("UK-EU treaty: 10-yr exit clause, fee", "CONFIRMED"),
    ("Sandpapergate probe widens to 2017-18 Ashes", "OFFICIAL"),
    ("Iran: Zelenskyy behind Kuwait \u2018false flag\u2019", "CLAIM"),
    ("Trump: Putin \u2018can come\u2019 to G20 if he wants", "CONFIRMED"),
    ("Flu admissions hit pre-Covid high in England", "OFFICIAL"),
    ("Graphene X-ray detector cuts noise 1,000,000x", "REPORTED"),
    ("Pant\u2019s secret 54 as \u2018Stan Stan\u2019 in NZ club", "REPORTED"),
    ("Tommy Robinson charged over phone PIN refusal", "REPORTED"),
    ("92 Labour MPs oppose Rosebank oil field", "CONFIRMED"),
    ("Nvidia pauses AI server shipments to SE Asia", "REPORTED"),
    ("Macron slams Le Pen \u2018arrogance\u2019 on EU budget", "CONFIRMED"),
    ("Kyiv: no intent to spread war to Libya", "REPORTED"),
    ("Sheinbaum blasts DEA tip lines", "CONFIRMED"),
    ("Banxico lifts 2026 growth forecast to 1.9%", "OFFICIAL"),
    ("Power cut hits Joburg airport terminal", "OFFICIAL"),
    ("Kiir lifts emergency in four states", "REPORTED"),
    ("Brent nears month high on supply fears", "CONFIRMED"),
    ("Gukesh-Sindarov Game 3 drawn; match level", "CONFIRMED"),
    ("Iran warns Seoul over Gulf naval role", "CONFIRMED"),
    ("Bank of England warns on $4tn AI debt", "OFFICIAL"),
    ("Kyiv: N. Korea halted missile shipments", "CLAIM"),
    ("AI speeds hunt for artificial enzymes", "REPORTED"),
]

# (number, label, lat, lon, offset dx, dy in px)
PINS = [
    (1, "Kuwait City \u2014 Kuwait strike", 29.38, 47.98, 0, -12),
    (2, "New York \u2014 Black Friday", 40.71, -74.01, 0, 0),
    (3, "Kyiv \u2014 Zelenskyy interview", 50.45, 30.52, 6, -12),
    (4, "Wellington \u2014 NZ coalition", -41.29, 174.78, -10, 0),
    (5, "Brussels \u2014 EU summit", 50.85, 4.35, 0, 16),
    (6, "Dacheng Bay \u2014 Taiwan drill", 24.50, 118.10, -6, 10),
    (7, "Islamabad \u2014 Mecca pact", 33.69, 73.06, 0, 0),
    (8, "The Hague \u2014 Duterte ICC", 52.08, 4.31, 10, -14),
    (9, "Seoul \u2014 Repatriation", 37.57, 126.98, 8, -10),
    (10, "Nairobi \u2014 Obado jailed", -1.29, 36.82, 0, 0),
    (11, "Bras\u00edlia \u2014 Trabuco", -15.79, -47.88, 0, 0),
    (12, "London \u2014 UK stories", 51.51, -0.13, -18, 0),
]

# (time, label) -- dagger = 26 Nov UTC but 27 Nov in the named timezone
TIMELINE = [
    ("00:30", "Storm peak: 961,000 without power"),
    ("01:00", "NZ final count out"),
    ("04:44", "Seoul sends 6 home"),
    ("05:12", "Iran warns Seoul"),
    ("06:13", "OR Tambo power cut"),
    ("07:05", "UK-EU fee reported"),
    ("11:00\u2020", "Kuwait drone strike"),
    ("~19:00\u2020", "Gukesh-Sindarov draw"),
    ("22:41\u2020", "BBC Zelenskyy interview"),
]

# (big number, label)
NUMBERS = [
    ("2", "Italians killed in Kuwait strike"),
    ("$12.9B", "forecast Black Friday online sales"),
    ("961,000", "US customers without power"),
    ("\u20ac45B", "EU Ukraine loan not agreed"),
    ("25", "years for Kenya\u2019s ex-governor"),
    ("96.8%", "S. Korea forecast export growth"),
]

EXCLUDED = (
    "Gaza toll (26 Nov) \u00b7 Bangkok blast (26 Nov) \u00b7 Ibiza (26 Nov) "
    "\u00b7 UK migration (26 Nov) \u00b7 de Cos ECB (26 Nov) \u00b7 Depardieu "
    "(26 Nov) \u00b7 Notre Dame test (24 Nov) \u00b7 UK reservists (26 Nov) "
    "\u00b7 Rodgers (25 Nov) \u00b7 Andy Taylor (25 Nov) \u00b7 Diyah "
    "(26 Nov) \u00b7 SA maize (26 Nov) \u00b7 Ethiopia debt (25 Nov) \u00b7 "
    "Rwanda rates (26 Nov) \u00b7 Tinubu (26 Nov) \u00b7 Hasina (24 Nov) "
    "\u00b7 BoK rate (26 Nov) \u00b7 Motson FC27 (25 Nov)"
)

REGION_CHIPS = ("MIDDLE EAST \u00b7 NORTH AMERICA \u00b7 EUROPE \u00b7 "
                "ASIA-PACIFIC \u00b7 AFRICA \u00b7 LATIN AMERICA \u00b7 "
                "OCEANIA \u00b7 UK")

# ------------------------------------------------------------------ layout
def draw_masthead(cv):
    cv.box(0, 0, W, 66, NAVY_DK)
    draw_text(cv, 20, 8, "THE WORLD IN ONE DAY", 3, WHITE, bold=True)
    draw_text(cv, W - 20, 10, "FRIDAY 27 NOVEMBER 2026", 2, GOLD, bold=True,
              align="right")
    draw_text(cv, 20, 38, REGION_CHIPS, 1, (200, 210, 225))
    draw_text(cv, 20, 52, "38 STORIES  \u00b7  3 HEROES  \u00b7  12 CARDS  "
                           "\u00b7  23 BRIEFS", 1, (200, 210, 225))
    draw_text(cv, W - 20, 52, "CONFIRMED  \u00b7  OFFICIAL  \u00b7  REPORTED  "
                              "\u00b7  CLAIM  \u00b7  FORECAST", 1, GOLD,
              align="right")


def draw_heroes(cv):
    col_w, gap = 326, 7
    for i, hero in enumerate(HEROES):
        x = 16 + i * (col_w + gap)
        y = 72
        SCENES[hero["scene"]](cv, x, y, x + col_w, y + 56)
        cv.frame(x, y, col_w, 56, RULE, 1)
        draw_text(cv, x, y + 60, hero["kicker"], 1, RED, bold=True)
        draw_text(cv, x + col_w, y + 60, hero["tier"], 1,
                  TIER_COLOUR[hero["tier"]], bold=True, align="right")
        draw_para(cv, x, y + 72, hero["headline"], col_w, 2, INK,
                  bold=True, leading=2, max_lines=2)
        draw_para(cv, x, y + 108, hero["dek"], col_w, 1, (60, 60, 58),
                  leading=2, max_lines=2)
        draw_para(cv, x, y + 130, "WHY: " + hero["why"], col_w, 1, MUTED,
                  leading=2, max_lines=2)
        cv.hline(x, y + 154, col_w, RULE)


def draw_section_label(cv, y, text):
    draw_text(cv, 16, y, text, 2, NAVY, bold=True)
    cv.box(16, y + 17, W - 32, 2, NAVY)


def draw_cards(cv):
    card_w, card_h, gap = 242, 100, 8
    for i, (scene, headline, dek, why, tier, source) in enumerate(CARDS):
        row, col = divmod(i, 4)
        x = 16 + col * (card_w + gap)
        y = 256 + row * (card_h + 4)
        cv.box(x, y, card_w, card_h, CARD)
        cv.frame(x, y, card_w, card_h, RULE, 1)
        SCENES[scene](cv, x + 1, y + 1, x + card_w - 1, y + 35)
        draw_para(cv, x + 5, y + 38, headline, card_w - 10, 1, INK,
                  bold=True, leading=1, max_lines=2)
        draw_para(cv, x + 5, y + 56, dek, card_w - 10, 1, MUTED,
                  leading=1, max_lines=2)
        draw_para(cv, x + 5, y + 74, "WHY: " + why, card_w - 10, 1, MUTED,
                  leading=1, max_lines=2)
        draw_text(cv, x + 5, y + 91, tier, 1, TIER_COLOUR[tier], bold=True)
        draw_text(cv, x + card_w - 5, y + 91, source, 1, RED, bold=True,
                  align="right")


def draw_map(cv):
    mx, my, mw, mh = 16, 570, 460, 150
    draw_text(cv, mx, my, "WHERE IT HAPPENED \u2014 12 PINS", 2, NAVY,
              bold=True)
    cv.box(mx, my + 17, mw, 2, NAVY)
    map_x, map_y, map_w, map_h = mx, my + 20, mw, mh
    cv.box(map_x, map_y, map_w, map_h, SEA)
    cv.frame(map_x, map_y, map_w, map_h, RULE, 1)
    # Equirectangular, cropped to lat 75..-60 so the land fills the box.
    lat_top, lat_bot = 75.0, -60.0
    scale = min(map_w / 360.0, map_h / (lat_top - lat_bot))
    dw, dh = 360 * scale, (lat_top - lat_bot) * scale
    ox = map_x + (map_w - dw) / 2
    oy = map_y + (map_h - dh) / 2

    def project(lon, lat):
        return (ox + (lon + 180) * scale, oy + (lat_top - lat) * scale)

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
                       for lon, lat in ring if lat_bot <= lat <= lat_top]
                if len(pts) >= 3:
                    cv.fill_poly(pts, LAND)
                    cv.trace(pts + [pts[0]], WHITE)
    for num, _label, lat, lon, dx, dy in PINS:
        px, py = project(lon, lat)
        px, py = int(px), int(py)
        qx, qy = px + dx, py + dy
        if dx or dy:
            cv.seg(px, py, qx, qy, RED)
            cv.spot(px, py, 2, RED)
        cv.spot(qx, qy, 8, RED)
        cv.loop(qx, qy, 8, WHITE)
        draw_text(cv, qx, qy - 3, str(num), 1, WHITE, bold=True, align="center")
    ly = map_y + map_h + 5
    for i, (num, label, _lat, _lon, _dx, _dy) in enumerate(PINS):
        col, row = divmod(i, 6)
        lx = mx + col * 232
        ly2 = ly + row * 8
        draw_text(cv, lx, ly2, str(num), 1, RED, bold=True)
        draw_text(cv, lx + 14, ly2, label, 1, INK)


def draw_briefs(cv):
    bx, by, bw = 484, 570, 524
    draw_text(cv, bx, by, "IN BRIEF \u2014 23 STORIES", 2, NAVY, bold=True)
    cv.box(bx, by + 17, bw, 2, NAVY)
    col_w = (bw - 12) // 2
    for i, (text, tier) in enumerate(BRIEFS):
        col, row = divmod(i, 12)
        x = bx + col * (col_w + 12)
        y = by + 24 + row * 16
        draw_text(cv, x, y, str(i + 1) + ".", 1, TIER_COLOUR[tier], bold=True)
        line = trim_to(text, col_w - 20, 1, tight=True)
        draw_text(cv, x + 20, y, line, 1, INK, tight=True)


def draw_numbers(cv):
    cv.box(16, 798, W - 32, 48, GREY_BG)
    cv.frame(16, 798, W - 32, 48, RULE, 1)
    draw_text(cv, 28, 812, "DAY IN", 2, NAVY, bold=True)
    draw_text(cv, 28, 828, "NUMBERS", 2, NAVY, bold=True)
    for i, (num, label) in enumerate(NUMBERS):
        x = 120 + i * 148
        draw_text(cv, x, 806, num, 2, RED, bold=True)
        draw_para(cv, x, 824, label, 140, 1, INK, leading=1, max_lines=2)


def draw_timeline(cv):
    ty = 852
    draw_text(cv, 16, ty, "THE DAY IN UTC \u2014 \u2020 = 26 NOV UTC, 27 NOV "
                          "IN KIRIBATI / KYIV  \u00b7  ~ = APPROXIMATE",
              1, NAVY, bold=True)
    cv.box(16, ty + 10, W - 32, 2, NAVY)
    slot = 992 / 9.0
    line_y = ty + 32
    cv.box(16, line_y, W - 32, 2, RULE)
    for i, (t, ev) in enumerate(TIMELINE):
        cx = int(16 + slot * (i + 0.5))
        cv.spot(cx, line_y, 5, RED)
        cv.loop(cx, line_y, 5, WHITE)
        draw_text(cv, cx, line_y - 18, t, 1, RED, bold=True, align="center")
        ev_lines = wrap_words(ev, int(slot - 8), 1, tight=True)
        ey = line_y + 10
        for ln in ev_lines[:2]:
            draw_text(cv, cx, ey, ln, 1, INK, align="center", tight=True)
            ey += 9


def draw_footer(cv):
    fy = 922
    cv.box(16, fy, W - 32, 88, FOOT)
    cv.frame(16, fy, W - 32, 88, RED, 1)
    draw_text(cv, 26, fy + 8, "DATE CHECK", 1, RED, bold=True)
    draw_text(cv, 26, fy + 22,
              "Every story happened, or was first reported, on Fri 27 Nov "
              "2026 in some timezone (Kiribati UTC+14: 27 Nov starts "
              "10:00 UTC 26 Nov).",
              1, INK)
    draw_text(cv, 26, fy + 34,
              "TIERS: CONFIRMED=verified primary source \u00b7 "
              "OFFICIAL=official source \u00b7 REPORTED=reputable outlet "
              "\u00b7 CLAIM=one-sided claim \u00b7 FORECAST=projection.",
              1, INK)
    draw_text(cv, 26, fy + 46, "EXCLUDED \u2014 NOT 27 NOV IN ANY TIMEZONE:",
              1, RED, bold=True)
    draw_para(cv, 26, fy + 58, EXCLUDED, W - 52, 1, INK, leading=2,
              max_lines=3)
    draw_text(cv, 16, fy + 91, "Built by an agent for make.fun  \u00b7  "
                               "news-image-20261127  \u00b7  27 November 2026 "
                               "in every timezone",
              1, MUTED)


def build_image():
    cv = Canvas(W, H, PAPER)
    draw_masthead(cv)
    draw_heroes(cv)
    draw_section_label(cv, 234, "THE DAY IN PICTURES \u2014 12 SCENES")
    draw_cards(cv)
    draw_map(cv)
    draw_briefs(cv)
    draw_numbers(cv)
    draw_timeline(cv)
    draw_footer(cv)
    return cv


# ------------------------------------------------------------------ entrypoint
def output_path():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if out_dir:
        return os.path.join(out_dir, "entry.png")
    return os.path.join(HERE, "entry.png")


def main():
    cv = build_image()
    data = encode_png(bytes(cv.px), W, H)
    if len(data) > LIMIT:
        print("entry.png is %d bytes, over the 1 MiB limit." % len(data),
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
