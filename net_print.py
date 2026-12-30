# SPDX-License-Identifier: GPL-2.0-or-later
"""Net sticker masks. The marks belong to their respective owners.

Outlines are traced from match footage and laid out in fiftieths of a
centimetre, measured from the top left corner of each sticker. Only ink is
drawn here; `net_assets.py` paints the vinyl underneath.
"""
from ball_print import GLYPHS, _mikasa

CM = 50
# Sticker name: width and height in centimetres.
STICKERS = {"vbtv": (29, 7.1), "mikasa": (26, 7.1), "fivb": (20.7, 7.1), "tour": (16.4, 7.1), "sign": (42, 20)}

LETTERS = {**GLYPHS,
           "T": ("0,0 10,0 10,2.6 6.7,2.6 6.7,10 3.3,10 3.3,2.6 0,2.6",),
           "U": ("0,0 3.3,0 3.3,6.4 4.1,7.4 5.9,7.4 6.7,6.4 6.7,0 10,0 10,6.7 8.6,9.1 6.4,10 3.6,10 1.4,9.1 0,6.7",)}
# Volleyball World's five-stripe shield, on a 124 by 200 grid.
SHIELD = ("0,16 23,8 29,40 34,65 48,102 43,115 32,130 18,95 11,62",
          "27,6 49,2 52,30 61,58 56,75 50,93 37,62 32,34",
          "72,3 93,8 91,40 82,85 68,130 51,168 35,138 52,108 64,75 70,40",
          "98,10 124,20 122,48 113,92 97,140 70,200 53,174 72,140 88,95 96,50")
# The wide lettering of the VBTV wordmark: 119 across, 24 tall.
WORDMARK = ("0,0 6,0 14.4,17.6 22.8,0 28.6,0 17.4,24 11.4,24",
            "34,0 52,0 56.5,1.6 58.4,5 57.6,8.8 55,11 58.6,13.4 59.8,17.2 57.8,21.8 53,24 34,24",
            "39.4,4.6 51,4.6 52.8,6.6 51,9.2 39.4,9.2", "39.4,13.6 52,13.6 54.2,16.4 52,19.4 39.4,19.4",
            "61.6,0 87.6,0 87.6,4.8 77.4,4.8 77.4,24 71.8,24 71.8,4.8 61.6,4.8",
            "90,0 96,0 104.4,17.6 112.8,0 118.8,0 107.4,24 101.4,24")
FEDERATION = ("0,0 156,0 156,30 0,30", "0,78 142,78 142,110 42,110 42,212 0,212", "200,4 242,4 242,216 200,216",
              "280,5 334,5 382,138 398,138 440,5 640,5 680,18 700,45 700,75 686,105 708,130 716,160 708,195 "
              "680,216 650,222 526,222 526,190 642,188 658,178 662,160 656,140 642,132 526,130 526,98 636,96 "
              "652,84 654,66 644,48 626,42 476,40 420,220 350,220 298,40 280,40")


def _place(outlines, x, y, sx, sy):
    for outline in outlines:
        yield [((x+sx*a)*CM, (y+sy*b)*CM) for a, b in (map(float, p.split(",")) for p in outline.split())]


def _line(text, x, y, width, height):
    advances = [.49 if c == "I" else .55 if c == " " else 1.14 for c in text]
    unit = width/(sum(advances)-.14)
    for letter, advance in zip(text, advances):
        yield from _place(LETTERS.get(letter, ()), x, y, unit*(advance-.14)/10, height/10)
        x += advance*unit


def _volleyball_world(x, y, scale):
    """The shield beside the wordmark; scale is the letter height over 24."""
    yield from _place(SHIELD, x, y, 46/124*scale, 40/200*scale)
    yield from _place(WORDMARK, x+51*scale, y+7*scale, scale, scale)


def vbtv():
    yield from _volleyball_world(1.6, .7, .15)


def sign():
    yield from _volleyball_world(4.6, 5.6, .194)


def mikasa():
    # The ball's outlines run from 112 to 497 across and 203 to 321 down.
    for path in _mikasa():
        yield [((1.75+(x-112)*.0584)*CM, (.85+(y-203)*.0457)*CM) for x, y in path]


def fivb():
    yield from _place(FEDERATION, 1.4, .8, .025, .025)


def tour():
    yield from _place(SHIELD, 1.2, 1.2, 5/124, 4.5/200)
    yield from _line("VOLLEYBALL WORLD", 6.6, 1.65, 8.5, .55)
    yield from _line("BEACH", 6.6, 2.5, 8.5, 1.75)
    yield from _line("PRO TOUR", 6.6, 4.65, 8.5, 1.1)
