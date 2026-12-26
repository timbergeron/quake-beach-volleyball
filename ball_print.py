# SPDX-License-Identifier: GPL-2.0-or-later
"""Ball print masks. The product and federation marks belong to their respective owners.

The front stencil uses the coordinate system of the 524-wide front view,
with its optical centre at (308, 285). Only ink is drawn here. The panel
colours, grain and shading are evaluated separately on the sphere.
"""
import math
from bisect import bisect_right
from functools import lru_cache


# Outlines and counters, in tenths of a cap height.
GLYPHS = {
    "A": ("0,10 3.3,0 6.7,0 10,10 6.8,10 6.3,8.3 3.6,8.3 3.1,10", "4,6 5,2.9 6,6"),
    "B": ("0,0 7,0 8.8,.5 9.6,1.8 9.6,3.4 8.3,4.7 9.7,5.8 10,7.5 9,9.3 7.2,10 0,10",
          "3.2,2.3 6,2.3 6.6,3 6,3.7 3.2,3.7", "3.2,6 6,6 6.7,6.8 6,7.6 3.2,7.6"),
    "C": ("10,3.8 6.6,3.8 6,2.8 4.3,2.7 3.5,3.5 3.3,5 3.6,6.7 4.8,7.4 6.1,7.1 6.7,6 10,6 9.4,8.1 8,9.4 6.2,10 3.8,10 1.7,9.2 .5,7.5 0,5 .5,2.5 2,.8 4,0 6.4,0 8.6,.9 9.6,2.4",),
    "D": ("0,0 6,0 9,1.5 10,4 10,6 9,8.5 6,10 0,10", "3,2.5 5.7,2.5 6.8,4 6.8,6 5.7,7.5 3,7.5"),
    "W": ("0,0 2.6,0 3.2,6 4.2,0 5.8,0 6.8,6 7.4,0 10,0 8.5,10 5.8,10 5,5 4.2,10 1.5,10",),
    "E": ("0,0 10,0 10,2.6 3.3,2.6 3.3,3.8 9,3.8 9,6.1 3.3,6.1 3.3,7.4 10,7.4 10,10 0,10",),
    "F": ("0,0 10,0 10,2.6 3.3,2.6 3.3,4 8.7,4 8.7,6.5 3.3,6.5 3.3,10 0,10",),
    "G": ("10,3.5 6.6,3.5 6,2.6 4.4,2.6 3.3,3.6 3.3,6.5 4.5,7.5 6,7.5 7,6.6 5,6.6 5,4.6 10,4.6 10,10 8,10 8,9 6,10 3.4,10 1.2,8.7 0,6.1 0,3.9 1.2,1.4 3.6,0 6.5,0 9,1.3",),
    "H": ("0,0 3.4,0 3.4,3.5 6.6,3.5 6.6,0 10,0 10,10 6.6,10 6.6,6.3 3.4,6.3 3.4,10 0,10",),
    "I": ("0,0 10,0 10,10 0,10",),
    "L": ("0,0 3.5,0 3.5,7.2 10,7.2 10,10 0,10",),
    "M": ("0,10 0,0 4,0 5,5 6,0 10,0 10,10 7.2,10 7.2,4 6,10 4,10 2.8,4 2.8,10",),
    "O": ("0,5 .4,2.7 1.7,1 3.7,0 6.3,0 8.3,1 9.6,2.7 10,5 9.6,7.3 8.3,9 6.3,10 3.7,10 1.7,9 .4,7.3",
          "3.3,5 3.7,3.3 5,2.6 6.3,3.3 6.7,5 6.3,6.7 5,7.4 3.7,6.7"),
    "P": ("0,0 7,0 9,.8 10,2.6 10,4.5 9,6 7.2,6.8 3.4,6.8 3.4,10 0,10", "3.4,2.5 6,2.5 6.7,3.4 6,4.3 3.4,4.3"),
    "R": ("0,0 7,0 9,.7 10,2.4 9.8,4 8.4,5.1 9.5,6.3 10,10 6.6,10 6.2,7.2 5.3,6.6 3.4,6.6 3.4,10 0,10", "3.4,2.5 6,2.5 6.7,3.4 6,4.2 3.4,4.2"),
    "V": ("0,0 3.1,0 5,6.4 6.9,0 10,0 6.7,10 3.3,10",),
    "Y": ("0,0 3.5,0 5,3.6 6.5,0 10,0 6.6,6.6 6.6,10 3.4,10 3.4,6.6",),
}


def _letters(text, width, height, top, slant=0, arch=0):
    advances = [(.49 if c == "I" else .6 if c == " " else 1.12) for c in text]
    unit = width / (sum(advances)-.12)
    left = -width/2
    for letter, advance in zip(text, advances):
        for outline in GLYPHS.get(letter, ()):
            path = []
            for point in outline.split():
                a, b = map(float, point.split(","))
                x = left + unit*(advance-.12)*a/10 + slant*(.5-b/10)
                path.append((308+x, top+height*b/10+arch*(2*x/width)**2))
            yield path
        left += advance*unit


def _mikasa():
    yield [(112,321),(126,240),(146,240),(154,281),(166,240),(184,240),
           (201,321),(180,321),(174,283),(162,321),(147,321),(138,283),(132,321)]
    yield [(206,254),(227,254),(227,321),(206,321)]
    yield [(218+radius*math.sin(i*math.pi/5),227-radius*math.cos(i*math.pi/5))
           for i, radius in enumerate([24,10]*5)]
    yield [(237,254),(258,254),(258,281),(280,254),(308,254),(280,285),
           (304,321),(279,321),(258,291),(258,321),(237,321)]
    for dx in (0,123):
        yield [(x+dx,y) for x,y in [(304,321),(328,254),(348,254),(374,321),
                                    (353,321),(349,309),(327,309),(323,321)]]
        yield [(dx+330,296),(dx+337,276),(dx+345,296)]
    yield [(376,300),(395,300),(398,305),(413,305),(417,302),(417,297),
           (416,295),(390,294),(383,291),(378,285),(377,274),(379,265),
           (384,258),(392,254),(423,254),(433,257),(438,264),(440,275),
           (421,275),(418,270),(399,270),(396,273),(396,277),(399,280),
           (426,281),(433,284),(436,290),(435,297),(431,308),(427,316),
           (421,320),(393,321),(384,318),(378,311)]


def _front():
    yield from _letters("BEACH PRO", 368, 35, 89, slant=12, arch=39)
    # FIVB and its tapered underline.
    yield [(229,403),(263,407),(263,417),(229,413)]
    yield [(229,420),(260,423),(260,433),(240,431),(240,447),(229,445)]
    yield [(268,408),(280,409),(280,450),(268,449)]
    yield [(284,409),(303,410),(313,435),(325,410),(338,410),(331,420),
           (317,451),(307,451),(294,420),(284,420)]
    yield [(324,451),(338,410),(359,409),(367,411),(371,416),(371,423),
           (367,428),(372,432),(373,440),(369,446),(363,449)]
    yield [(345,420),(358,419),(360,421),(358,425),(343,426)]
    yield [(340,434),(359,433),(361,436),(359,439),(338,441)]
    yield [(199,457),(405,462),(365,464),(274,462)]
    yield from _letters("OFFICIAL GAME BALL", 143, 13, 470)


def _rear():
    yield from _letters("VOLLEYBALL WORLD", 345, 19, 275)


def rear_ink(y, z, step):
    return coverage(_rear, 308-262*z, 285-262*(y+.535*(1-.8*z*z)), step)


@lru_cache(maxsize=3)
def _scanlines(paths):
    """Even-odd vector fill at half-unit intervals, including letter counters."""
    rows = {}
    for path in paths():
        for (x0, y0), (x1, y1) in zip(path, path[1:]+path[:1]):
            if y0 > y1:
                x0, y0, x1, y1 = x1, y1, x0, y0
            for i in range(math.ceil(2*y0), math.ceil(2*y1)):
                rows.setdefault(i, []).append(x0+(x1-x0)*(i*.5-y0)/(y1-y0))
    return {i: sorted(xs) for i, xs in rows.items()}


def coverage(paths, u, v, step):
    rows = _scanlines(paths)
    # Four horizontal and four vertical taps to keep small counters open.
    offsets = (-.375*step, -.125*step, .125*step, .375*step)
    ink = 0
    for dy in offsets:
        row = rows.get(round(2*(v+dy)), ())
        if row:
            ink += sum(bisect_right(row, u+dx) % 2 for dx in offsets)
    return ink/16


def front_ink(x, y, z, step):
    scale = 262/(1+.10*x)
    u, v = 308-y*scale, 285-z*scale
    if 202 <= v <= 324 and 108 < u < 504:
        return (19, 43, 118), coverage(_mikasa, u, v, step)
    if (84 < v < 170 or 400 < v < 487) and 116 < u < 507:
        return (22, 20, 24), coverage(_front, u, v, step)
    return None, 0
