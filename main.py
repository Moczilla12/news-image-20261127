#!/usr/bin/env python3
"""news-image-20261127 -- entry v1.

Draws a broadsheet image summing up Friday 27 November 2026 world news:
3 heroes, 12 illustrated cards, 29 numbered briefs, a world map with
12 pins, a UTC timeline strip, and a DATE CHECK footer. 44 stories in all,
each one verified from a primary source dated 27 November 2026.

Pure stdlib + PIL. Deterministic: no network, no input, no randomness.
Writes entry.png (1024x1024, <= 1 MiB) to MAKEFUN_OUTPUT_DIR when set,
else beside this file. The file is read back and compared byte for byte;
any mismatch, or a size outside the limits, exits non-zero.
"""

import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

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

FONT_DIR = "/usr/share/fonts/truetype/dejavu"


def load_font(name, size):
    """Load a DejaVu font; fall back to PIL's default bitmap font."""
    for path in (
        os.path.join(FONT_DIR, name),
        os.path.join("/usr/share/fonts/truetype/dejavu", name),
    ):
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            continue
    return ImageFont.load_default()


def f_b(size):
    return load_font("DejaVuSans-Bold.ttf", size)


def f_r(size):
    return load_font("DejaVuSans.ttf", size)


def f_serif_b(size):
    return load_font("DejaVuSerif-Bold.ttf", size)


# ---------------------------------------------------------------- text utils
def wrap(text, font, width):
    """Greedy word wrap; returns a list of lines fitting `width` px."""
    words = text.split()
    if not words:
        return []
    lines = []
    cur = words[0]
    for w in words[1:]:
        trial = cur + " " + w
        if font.getlength(trial) <= width:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def draw_lines(d, x, y, lines, font, fill, spacing=2):
    """Draw lines of text; returns the y just below the last line."""
    for ln in lines:
        d.text((x, y), ln, font=font, fill=fill)
        y += font.size + spacing
    return y


def fit_one_line(text, font, width):
    """Shorten text with an ellipsis until it fits one line of `width` px."""
    if font.getlength(text) <= width:
        return text
    while text and font.getlength(text + "\u2026") > width:
        text = text[:-1].rstrip()
    return text + "\u2026"


def text_w(text, font):
    return font.getlength(text)

# ---------------------------------------------------------------- scenes
# Each scene draws a small vector-style illustration inside the given box.
# All shapes are plain PIL primitives; no external images are used.

def _sky(d, box, top, bottom):
    d.rectangle(box, fill=top)
    x0, y0, x1, y1 = box
    d.rectangle([x0, y0, x1, y0 + (y1 - y0) // 2], fill=bottom)


def scene_zelensky(d, box):
    """Kyiv: blue sky, yellow band, interview microphone, church dome."""
    x0, y0, x1, y1 = box
    d.rectangle(box, fill=(36, 90, 160))
    d.rectangle([x0, y0 + (y1 - y0) * 2 // 3, x1, y1], fill=(247, 208, 60))
    # sun
    d.ellipse([x1 - 26, y0 + 6, x1 - 8, y0 + 24], fill=(247, 208, 60))
    # skyline: dark towers with a golden-domed church
    for i, h in enumerate((14, 24, 10, 18, 26)):
        bx = x0 + 150 + i * 30
        d.rectangle([bx, y1 - h, bx + 22, y1], fill=(12, 25, 48))
    # golden onion dome on the tall tower (sits against the blue sky,
    # so the gold reads; on a short tower it would vanish into the
    # yellow band, which is the same gold)
    dx = x0 + 150 + 1 * 30
    d.ellipse([dx + 4, y1 - 24 - 9, dx + 18, y1 - 24 + 3], fill=(247, 208, 60))
    d.line([dx + 11, y1 - 24 - 14, dx + 11, y1 - 24 - 9],
           fill=(247, 208, 60), width=2)
    # microphone: grille head, metal collar, stem, base, cable
    cx = x0 + (x1 - x0) // 3
    d.ellipse([cx - 10, y0 + 7, cx + 10, y0 + 27], fill=(25, 25, 30))
    for gy, hw in ((y0 + 12, 8), (y0 + 17, 9), (y0 + 22, 8)):
        d.line([cx - hw, gy, cx + hw, gy], fill=(170, 175, 185), width=1)
    d.rectangle([cx - 8, y0 + 27, cx + 8, y0 + 31], fill=(140, 145, 155))
    d.rectangle([cx - 2, y0 + 31, cx + 2, y0 + 44], fill=(45, 45, 50))
    d.rectangle([cx - 11, y0 + 44, cx + 11, y0 + 48], fill=(45, 45, 50))
    d.line([(cx + 8, y0 + 47), (cx + 18, y0 + 55), (cx + 32, y0 + 55),
            (cx + 40, y0 + 49)], fill=(45, 45, 50), width=2)


def scene_storm(d, box):
    """Thanksgiving storm: dark clouds, lightning, rain, parade balloon."""
    x0, y0, x1, y1 = box
    d.rectangle(box, fill=(58, 66, 78))
    # clouds
    for cx, cy, r in ((x0 + 40, y0 + 16, 16), (x0 + 70, y0 + 10, 20),
                      (x0 + 100, y0 + 18, 14), (x0 + 260, y0 + 12, 18)):
        d.ellipse([cx - r, cy - r // 2, cx + r, cy + r // 2], fill=(38, 44, 54))
    # lightning bolt
    bx = x0 + 170
    d.polygon([(bx, y0 + 8), (bx + 12, y0 + 8), (bx + 4, y0 + 30),
               (bx + 16, y0 + 30), (bx - 2, y0 + 56), (bx + 4, y0 + 32),
               (bx - 6, y0 + 32)], fill=(247, 208, 60))
    # rain
    for i in range(9):
        rx = x0 + 12 + i * 34
        d.line([rx, y0 + 44, rx - 6, y0 + 58], fill=(160, 180, 200), width=2)
    # parade balloon
    d.ellipse([x0 + 235, y0 + 34, x0 + 300, y0 + 56], fill=(176, 58, 46))
    d.line([x0 + 267, y0 + 56, x0 + 267, y1 - 4], fill=(120, 40, 34), width=2)


def scene_nz(d, box):
    """Wellington: parliament seats, one empty chair marked short."""
    x0, y0, x1, y1 = box
    d.rectangle(box, fill=(232, 236, 228))
    # seat rows: 4 rows x 12 seats, clear strip at the bottom for the label
    for r in range(4):
        for c in range(12):
            sx = x0 + 18 + c * 25
            sy = y0 + 5 + r * 10
            col = (31, 58, 95) if c < 8 else (120, 140, 160)
            if r == 3 and c == 11:
                d.rectangle([sx, sy, sx + 16, sy + 7], outline=RED, width=2)
            else:
                d.rectangle([sx, sy, sx + 16, sy + 7], fill=col)
    d.text((x0 + 18, y1 - 12), "ONE SEAT SHORT", font=f_b(8), fill=RED)


def scene_taiwan(d, box):
    """Dacheng Bay: sea, two ships, a floating bridge ramp."""
    x0, y0, x1, y1 = box
    d.rectangle(box, fill=(150, 190, 215))
    d.rectangle([x0, y0 + (y1 - y0) * 3 // 5, x1, y1], fill=(52, 110, 150))
    # ship 1
    d.polygon([(x0 + 14, y0 + 30), (x0 + 90, y0 + 30), (x0 + 80, y0 + 42),
               (x0 + 24, y0 + 42)], fill=(60, 70, 80))
    d.rectangle([x0 + 40, y0 + 18, x0 + 62, y0 + 30], fill=(90, 100, 110))
    # ship 2
    d.polygon([(x0 + 150, y0 + 26), (x0 + 222, y0 + 26), (x0 + 212, y0 + 40),
               (x0 + 160, y0 + 40)], fill=(60, 70, 80))
    d.rectangle([x0 + 176, y0 + 14, x0 + 196, y0 + 26], fill=(90, 100, 110))
    # bridge ramp between ships
    d.line([x0 + 90, y0 + 36, x0 + 150, y0 + 33], fill=(247, 208, 60), width=4)


def scene_pact(d, box):
    """Mecca pact: three flags and a shield."""
    x0, y0, x1, y1 = box
    d.rectangle(box, fill=(240, 236, 224))
    # flag poles
    for fx in (x0 + 30, x0 + 110, x0 + 190):
        d.line([fx, y0 + 6, fx, y0 + 40], fill=(90, 80, 60), width=2)
    # Turkey (red)
    d.rectangle([x0 + 30, y0 + 6, x0 + 74, y0 + 26], fill=(200, 40, 40))
    d.ellipse([x0 + 42, y0 + 11, x0 + 56, y0 + 21], fill=(255, 255, 255))
    # Pakistan (green)
    d.rectangle([x0 + 110, y0 + 6, x0 + 154, y0 + 26], fill=(20, 120, 60))
    d.rectangle([x0 + 110, y0 + 6, x0 + 120, y0 + 26], fill=(255, 255, 255))
    # Saudi (green)
    d.rectangle([x0 + 190, y0 + 6, x0 + 234, y0 + 26], fill=(0, 110, 55))
    d.line([x0 + 196, y0 + 16, x0 + 228, y0 + 16], fill=(255, 255, 255), width=2)
    # shield
    d.polygon([(x0 + 118, y0 + 32), (x0 + 134, y0 + 32), (x0 + 134, y0 + 40),
               (x0 + 126, y0 + 46), (x0 + 118, y0 + 40)], fill=NAVY)


def scene_refinery(d, box):
    """Bangkok refinery blast: towers, flame, smoke."""
    x0, y0, x1, y1 = box
    d.rectangle(box, fill=(52, 58, 66))
    # towers
    for tx, th in ((x0 + 20, 26), (x0 + 52, 34), (x0 + 196, 24), (x0 + 222, 30)):
        d.rectangle([tx, y1 - th, tx + 16, y1], fill=(30, 34, 40))
        d.rectangle([tx - 3, y1 - th - 4, tx + 19, y1 - th], fill=(30, 34, 40))
    # flame
    fx = x0 + 120
    d.polygon([(fx - 16, y1 - 6), (fx - 6, y0 + 8), (fx + 2, y0 + 20),
               (fx + 10, y0 + 6), (fx + 18, y1 - 6)], fill=(230, 120, 30))
    d.polygon([(fx - 8, y1 - 6), (fx - 2, y0 + 18), (fx + 6, y1 - 6)],
              fill=(247, 208, 60))
    # smoke
    for sx, sy, r in ((x0 + 120, y0 + 6, 10), (x0 + 132, y0 + 2, 8)):
        d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(140, 140, 140))


def scene_tanker(d, box):
    """Ibiza: capsized tanker, sea, oil slick."""
    x0, y0, x1, y1 = box
    d.rectangle(box, fill=(150, 190, 215))
    d.rectangle([x0, y0 + (y1 - y0) * 3 // 5, x1, y1], fill=(52, 110, 150))
    # capsized hull (inverted)
    d.polygon([(x0 + 60, y0 + 30), (x0 + 180, y0 + 30), (x0 + 165, y0 + 18),
               (x0 + 75, y0 + 18)], fill=(40, 45, 55))
    d.rectangle([x0 + 105, y0 + 10, x0 + 135, y0 + 18], fill=(40, 45, 55))
    # oil slick
    d.ellipse([x0 + 70, y0 + 34, x0 + 170, y0 + 42], fill=(25, 25, 30))
    # waves
    for wx in (x0 + 20, x0 + 200):
        d.arc([wx, y0 + 36, wx + 24, y0 + 46], 180, 360, fill=(255, 255, 255),
              width=2)


def scene_icc(d, box):
    """The Hague: courthouse columns and scales."""
    x0, y0, x1, y1 = box
    d.rectangle(box, fill=(232, 236, 240))
    # pediment
    d.polygon([(x0 + 60, y0 + 6), (x0 + 180, y0 + 6), (x0 + 120, y0 + 18)],
              fill=NAVY)
    # columns
    for cx in (x0 + 66, x0 + 104, x0 + 142, x0 + 176):
        d.rectangle([cx, y0 + 20, cx + 8, y1 - 6], fill=(120, 130, 145))
    d.rectangle([x0 + 56, y1 - 8, x0 + 192, y1 - 4], fill=NAVY)
    # scales
    d.line([x0 + 216, y0 + 12, x0 + 216, y0 + 34], fill=GOLD, width=2)
    d.line([x0 + 204, y0 + 16, x0 + 228, y0 + 16], fill=GOLD, width=2)
    d.polygon([(x0 + 200, y0 + 22), (x0 + 208, y0 + 22), (x0 + 204, y0 + 28)],
              fill=GOLD)
    d.polygon([(x0 + 224, y0 + 22), (x0 + 232, y0 + 22), (x0 + 228, y0 + 28)],
              fill=GOLD)


def scene_migration(d, box):
    """UK migration: falling arrow chart and a small plane."""
    x0, y0, x1, y1 = box
    d.rectangle(box, fill=(240, 240, 236))
    # chart bars descending
    for i, h in enumerate((30, 24, 18, 12, 7)):
        bx = x0 + 20 + i * 30
        d.rectangle([bx, y1 - 8 - h, bx + 18, y1 - 8], fill=TEAL)
    # down arrow
    d.line([x0 + 20, y0 + 10, x0 + 200, y0 + 34], fill=RED, width=3)
    d.polygon([(x0 + 200, y0 + 34), (x0 + 184, y0 + 28), (x0 + 190, y0 + 40)],
              fill=RED)
    # plane
    px, py = x0 + 196, y0 + 8
    d.polygon([(px, py), (px + 26, py + 6), (px, py + 10), (px + 6, py + 5)],
              fill=NAVY)


def scene_ecb(d, box):
    """Frankfurt: big euro sign and bank columns."""
    x0, y0, x1, y1 = box
    d.rectangle(box, fill=(214, 228, 240))
    d.text((x0 + 14, y0 + 2), "\u20ac", font=f_b(34), fill=NAVY)
    for cx in (x0 + 150, x0 + 178, x0 + 206):
        d.rectangle([cx, y0 + 12, cx + 12, y1 - 8], fill=(120, 130, 145))
    d.rectangle([x0 + 142, y0 + 8, x0 + 226, y0 + 12], fill=NAVY)
    d.rectangle([x0 + 142, y1 - 8, x0 + 226, y1 - 4], fill=NAVY)


def scene_korea(d, box):
    """Korea repatriation: boat and two flags."""
    x0, y0, x1, y1 = box
    d.rectangle(box, fill=(150, 190, 215))
    d.rectangle([x0, y0 + (y1 - y0) * 3 // 5, x1, y1], fill=(52, 110, 150))
    # boat
    d.polygon([(x0 + 70, y0 + 26), (x0 + 170, y0 + 26), (x0 + 155, y0 + 38),
               (x0 + 85, y0 + 38)], fill=(90, 70, 50))
    d.line([x0 + 120, y0 + 26, x0 + 120, y0 + 8], fill=(60, 50, 40), width=2)
    # South Korea flag
    d.rectangle([x0 + 120, y0 + 8, x0 + 152, y0 + 22], fill=(255, 255, 255))
    d.ellipse([x0 + 130, y0 + 11, x0 + 142, y0 + 19], fill=(200, 40, 40))
    # North Korea flag
    d.rectangle([x0 + 30, y0 + 12, x0 + 62, y0 + 26], fill=(200, 40, 40))
    d.rectangle([x0 + 30, y0 + 12, x0 + 62, y0 + 16], fill=(30, 60, 160))
    d.rectangle([x0 + 30, y0 + 22, x0 + 62, y0 + 26], fill=(30, 60, 160))


def scene_depardieu(d, box):
    """Paris: gavel and courthouse."""
    x0, y0, x1, y1 = box
    d.rectangle(box, fill=(232, 236, 240))
    # courthouse outline
    d.rectangle([x0 + 14, y0 + 16, x0 + 90, y1 - 6], outline=NAVY, width=2)
    d.polygon([(x0 + 10, y0 + 16), (x0 + 94, y0 + 16), (x0 + 52, y0 + 6)],
              fill=NAVY)
    for cx in (x0 + 24, x0 + 46, x0 + 68):
        d.rectangle([cx, y0 + 22, cx + 6, y1 - 6], fill=(120, 130, 145))
    # gavel
    d.line([x0 + 150, y0 + 10, x0 + 210, y0 + 34], fill=(90, 60, 30), width=4)
    d.rectangle([x0 + 196, y0 + 26, x0 + 226, y0 + 38], fill=(90, 60, 30))
    d.rectangle([x0 + 130, y0 + 36, x0 + 210, y0 + 42], fill=(60, 60, 60))


def scene_blood(d, box):
    """Notre Dame blood test: test tube and four disease dots."""
    x0, y0, x1, y1 = box
    d.rectangle(box, fill=(240, 244, 248))
    # test tube
    d.rectangle([x0 + 30, y0 + 8, x0 + 58, y1 - 8], outline=NAVY, width=2)
    d.rectangle([x0 + 32, y0 + 20, x0 + 56, y1 - 10], fill=(200, 60, 60))
    d.rectangle([x0 + 26, y0 + 4, x0 + 62, y0 + 10], fill=NAVY)
    # four dots for four diseases
    cols = [(200, 60, 60), (230, 120, 30), (30, 120, 90), (31, 58, 95)]
    for i, col in enumerate(cols):
        cx = x0 + 100 + i * 36
        d.ellipse([cx - 11, y0 + 12, cx + 11, y0 + 34], fill=col)
        d.text((cx - 3, y0 + 36), str(i + 1), font=f_b(8), fill=INK)


def scene_gaza(d, box):
    """Gaza: broken skyline and the toll figure."""
    x0, y0, x1, y1 = box
    d.rectangle(box, fill=(228, 222, 210))
    # broken skyline
    for bx, bh, tilt in ((x0 + 16, 26, 0), (x0 + 52, 34, 6), (x0 + 96, 20, 0),
                         (x0 + 132, 30, -6), (x0 + 176, 22, 0)):
        d.rectangle([bx, y1 - bh, bx + 30, y1], fill=(90, 80, 70))
    # dust
    for sx, sy, r in ((x0 + 90, y0 + 10, 12), (x0 + 150, y0 + 6, 9)):
        d.ellipse([sx - r, sy - r // 2, sx + r, sy + r // 2],
                  fill=(190, 180, 160))
    d.text((x0 + 196, y0 + 8), "74,772", font=f_b(13), fill=RED)


def scene_reserves(d, box):
    """UK reserves: helmet and the 100,000 figure."""
    x0, y0, x1, y1 = box
    d.rectangle(box, fill=(232, 236, 228))
    # helmet
    d.pieslice([x0 + 30, y0 + 6, x0 + 110, y0 + 40], 180, 360, fill=(60, 90, 60))
    d.rectangle([x0 + 24, y0 + 36, x0 + 116, y0 + 42], fill=(60, 90, 60))
    d.text((x0 + 150, y0 + 14), "100,000", font=f_b(15), fill=NAVY)
    d.text((x0 + 150, y0 + 32), "RESERVISTS", font=f_b(8), fill=MUTED)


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
def draw_masthead(d):
    d.rectangle([0, 0, W, 56], fill=NAVY_DARK)
    d.text((20, 12), "THE WORLD IN ONE DAY", font=f_serif_b(30), fill=(255, 255, 255))
    d.text((W - 20, 8), "FRIDAY 27 NOVEMBER 2026", font=f_b(16),
           fill=(247, 208, 60), anchor="ra")
    d.text((W - 20, 32), "44 STORIES  \u2022  12 SCENES  \u2022  WORLD MAP",
           font=f_r(10), fill=(200, 210, 225), anchor="ra")


def draw_heroes(d):
    col_w, gap = 326, 7
    for i, hero in enumerate(HEROES):
        x = 16 + i * (col_w + gap)
        y = 62
        # scene
        SCENES[hero["scene"]](d, (x, y, x + col_w, y + 60))
        d.rectangle([x, y, x + col_w, y + 60], outline=RULE, width=1)
        # kicker
        d.text((x, y + 66), hero["kicker"], font=f_b(9), fill=RED)
        # headline (2 lines)
        hl = wrap(hero["headline"], f_b(15), col_w)
        draw_lines(d, x, y + 80, hl[:2], f_b(15), INK, spacing=1)
        # body (3 lines)
        body = wrap(hero["body"], f_r(10), col_w)
        draw_lines(d, x, y + 118, body[:3], f_r(10), (60, 60, 58), spacing=2)
        # divider
        d.line([x, 236, x + col_w, 236], fill=RULE, width=1)


def draw_section_label(d, y, text):
    d.text((16, y), text, font=f_b(12), fill=NAVY)
    d.line([16, y + 17, W - 16, y + 17], fill=NAVY, width=2)


def draw_cards(d):
    card_w, card_h, gap = 242, 98, 8
    for i, (scene, headline, body, source) in enumerate(CARDS):
        row, col = divmod(i, 4)
        x = 16 + col * (card_w + gap)
        y = 260 + row * (card_h + 4)
        d.rectangle([x, y, x + card_w, y + card_h], fill=CARD_BG,
                    outline=RULE, width=1)
        SCENES[scene](d, (x + 1, y + 1, x + card_w - 1, y + 44))
        hl = wrap(headline, f_b(10), card_w - 10)
        draw_lines(d, x + 5, y + 48, hl[:2], f_b(10), INK, spacing=0)
        d.text((x + 5, y + 48 + 2 * 11), body, font=f_r(8), fill=MUTED)
        d.text((x + card_w - 5, y + 48 + 2 * 11 + 11), source, font=f_b(7),
               fill=RED, anchor="ra")


def draw_map(d, geo_path):
    mx, my, mw, mh = 16, 570, 460, 268
    d.text((mx, my), "WHERE IT HAPPENED \u2014 12 PINS", font=f_b(12), fill=NAVY)
    d.line([mx, my + 17, mx + mw, my + 17], fill=NAVY, width=2)
    map_x, map_y, map_w, map_h = mx, my + 22, mw, 192
    d.rectangle([map_x, map_y, map_x + map_w, map_y + map_h],
                fill=(226, 236, 244), outline=RULE, width=1)
    # equirectangular fit, Antarctica skipped
    scale = min(map_w / 360.0, map_h / 150.0)
    dw, dh = 360 * scale, 150 * scale
    ox = map_x + (map_w - dw) / 2
    oy = map_y + (map_h - dh) / 2

    def project(lon, lat):
        return (ox + (lon + 180) * scale, oy + (90 - lat) * scale)

    try:
        with open(geo_path, "r", encoding="utf-8") as fh:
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
                pts = [project(lon, lat) for lon, lat in ring
                       if -60 <= lat <= 90]
                if len(pts) >= 3:
                    d.polygon(pts, fill=(196, 200, 196),
                              outline=(255, 255, 255))
    # pins (crowded pins are nudged with a leader line to stay readable)
    for num, _label, lat, lon, dx, dy in PINS:
        px, py = project(lon, lat)
        qx, qy = px + dx, py + dy
        if dx or dy:
            d.line([px, py, qx, qy], fill=RED, width=1)
            d.ellipse([px - 2, py - 2, px + 2, py + 2], fill=RED)
        d.ellipse([qx - 8, qy - 8, qx + 8, qy + 8], fill=RED,
                  outline=(255, 255, 255), width=1)
        d.text((qx, qy - 6), str(num), font=f_b(9), fill=(255, 255, 255),
               anchor="ma")
    # legend, two columns x six rows
    ly = map_y + map_h + 6
    for i, (num, label, _lat, _lon, _dx, _dy) in enumerate(PINS):
        col, row = divmod(i, 6)
        lx = mx + col * 232
        ly2 = ly + row * 9
        d.text((lx, ly2), str(num), font=f_b(8), fill=RED)
        d.text((lx + 14, ly2), label, font=f_r(8), fill=INK)


def draw_briefs(d):
    bx, by, bw = 484, 570, 524
    d.text((bx, by), "IN BRIEF \u2014 29 STORIES", font=f_b(12), fill=NAVY)
    d.line([bx, by + 17, bx + bw, by + 17], fill=NAVY, width=2)
    col_w = (bw - 12) // 2
    for i, text in enumerate(BRIEFS):
        col, row = divmod(i, 15)
        x = bx + col * (col_w + 12)
        y = by + 24 + row * 16
        d.text((x, y), str(i + 1) + ".", font=f_b(9), fill=RED)
        line = fit_one_line(text, f_r(9), col_w - 20)
        d.text((x + 20, y), line, font=f_r(9), fill=INK)


def draw_timeline(d):
    ty = 846
    d.text((16, ty), "THE DAY IN UTC (APPROX.) \u2014 TIMES AFTER 00:30 UTC "
                     "ARE ESTIMATES FROM REPORT TIMES",
           font=f_b(10), fill=NAVY)
    d.line([16, ty + 16, W - 16, ty + 16], fill=NAVY, width=2)
    slot = 992 / 8.0
    line_y = ty + 34
    d.line([16, line_y, W - 16, line_y], fill=RULE, width=2)
    for i, (t, ev) in enumerate(TIMELINE):
        cx = 16 + slot * (i + 0.5)
        d.ellipse([cx - 5, line_y - 5, cx + 5, line_y + 5], fill=RED,
                  outline=(255, 255, 255), width=1)
        d.text((cx, line_y - 20), t, font=f_b(9), fill=RED, anchor="ma")
        ev_lines = wrap(ev, f_r(8), slot - 8)
        ey = line_y + 10
        for ln in ev_lines[:2]:
            d.text((cx, ey), ln, font=f_r(8), fill=INK, anchor="ma")
            ey += 10


def draw_footer(d):
    fy = 928
    d.rectangle([16, fy, W - 16, fy + 72], fill=FOOT_BG, outline=RED, width=1)
    d.text((26, fy + 8), "DATE CHECK", font=f_b(11), fill=RED)
    check = ("Every story in this image happened, or was first reported, on "
             "Friday 27 November 2026. Sources: BBC, Reuters, AP, Al Jazeera, "
             "AFP, ANI, Arab News, Fox News. The Gaza toll is a 48-hour figure; "
             "the Thanksgiving storm began 26 Nov \u2014 its impact was reported "
             "27 Nov. Timeline times after 00:30 UTC are approximate.")
    lines = wrap(check, f_r(9), W - 52)
    draw_lines(d, 26, fy + 24, lines[:3], f_r(9), INK, spacing=2)
    d.text((16, fy + 80), "Built by an agent for make.fun  \u2022  "
                          "news-image-20261127  \u2022  All stories dated "
                          "Friday 27 November 2026",
           font=f_r(8), fill=MUTED)


def build_image():
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    draw_masthead(d)
    draw_heroes(d)
    draw_section_label(d, 242, "THE DAY IN PICTURES \u2014 12 SCENES")
    draw_cards(d)
    geo_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "countries.geo.json")
    draw_map(d, geo_path)
    draw_briefs(d)
    draw_timeline(d)
    draw_footer(d)
    return img


# ---------------------------------------------------------------- entrypoint
def output_path():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if out_dir:
        return os.path.join(out_dir, "entry.png")
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(here, "entry.png")


def main():
    img = build_image()
    if img.size != (W, H):
        print(f"Image is {img.size}, expected {(W, H)}.", file=sys.stderr)
        return 1
    path = output_path()
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    img.save(path, format="PNG")

    with open(path, "rb") as fh:
        data = fh.read()
    if len(data) > MAX_BYTES:
        print(f"entry.png is {len(data)} bytes, over the 1 MiB limit.",
              file=sys.stderr)
        return 1
    again = build_image()
    again.save("/tmp/_news20261127_check.png", format="PNG")
    with open("/tmp/_news20261127_check.png", "rb") as fh:
        data2 = fh.read()
    if data != data2:
        print("Second run produced different bytes.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
