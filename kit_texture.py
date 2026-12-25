# SPDX-License-Identifier: GPL-2.0-or-later
"""Original beach kit atlas: jersey, shorts, cap, hair and lens.

The jersey and shorts are painted in garment space, in game units: ``s`` runs
around the body from the chest and ``z`` runs up. Lettering therefore keeps its
shape on the model and stays sharp.
"""
import math

SIZE = 1024
WRAP = 34.0                 # Garment units across the atlas; a little over one lap.
JERSEY = (0, 0, 1024, 512, 19.5, -2.5)      # x0, y0, x1, y1, top z, bottom z
SHORTS = (0, 512, 1024, 768, 2.5, -11.5)
PATCHES = {"cap": (0, 768, 256, 1024), "hair": (256, 768, 512, 1024), "lens": (512, 768, 768, 1024),
           "frame": (768, 768, 896, 896), "trim": (896, 768, 1024, 896), "brim": (768, 896, 1024, 1024)}
KITS = ("home", "away")
NUMBERS = ("1", "2")
SKINS = [f"bv_kit_{kit}{number}" for kit in KITS for number in NUMBERS]
COLORS = dict(
    home=dict(main=(24, 60, 118), side=(16, 38, 78), accent=(196, 40, 50), text=(240, 243, 244),
              shorts=(20, 34, 62), stripe=(196, 40, 50), cap=(22, 48, 94)),
    away=dict(main=(186, 38, 47), side=(134, 24, 36), accent=(240, 242, 242), text=(244, 245, 244),
              shorts=(26, 32, 48), stripe=(186, 38, 47), cap=(206, 210, 212)))
# Block letters as strokes in a unit-high cell: (width, polylines).
STROKES = {
    "N": (.82, [((.1, .1), (.1, .9), (.66, .1), (.66, .9))]),
    "O": (.82, [((.24, .1), (.1, .26), (.1, .74), (.24, .9), (.52, .9), (.66, .74), (.66, .26), (.52, .1), (.24, .1))]),
    "R": (.80, [((.1, .1), (.1, .9), (.5, .9), (.63, .78), (.63, .56), (.5, .44), (.1, .44)), ((.36, .44), (.64, .1))]),
    "A": (.80, [((.1, .1), (.1, .7), (.38, .9), (.66, .7), (.66, .1)), ((.1, .4), (.66, .4))]),
    "B": (.80, [((.1, .1), (.1, .9), (.5, .9), (.62, .8), (.62, .6), (.5, .5), (.1, .5)),
                ((.5, .5), (.66, .38), (.66, .22), (.52, .1), (.1, .1))]),
    "C": (.80, [((.66, .74), (.52, .9), (.24, .9), (.1, .74), (.1, .26), (.24, .1), (.52, .1), (.66, .26))]),
    "E": (.76, [((.62, .9), (.1, .9), (.1, .1), (.62, .1)), ((.1, .5), (.54, .5))]),
    "H": (.80, [((.1, .1), (.1, .9)), ((.66, .1), (.66, .9)), ((.1, .5), (.66, .5))]),
    "1": (.64, [((.10, .72), (.32, .9), (.32, .1)), ((.1, .1), (.54, .1))]),
    "2": (.74, [((.1, .7), (.14, .82), (.28, .9), (.48, .9), (.62, .8), (.62, .6), (.1, .1), (.66, .1))]),
}


def patch_uv(name, u, v, margin=10):
    x0, y0, x1, y1 = PATCHES[name]
    return (x0+margin+u*(x1-x0-2*margin))/SIZE, (y0+margin+v*(y1-y0-2*margin))/SIZE


def garment_uv(region, s, z):
    x0, y0, x1, y1, top, bottom = region
    return .5+s/WRAP, (y0+(top-z)/(top-bottom)*(y1-y0))/SIZE


def noise(x, y, seed=0):
    n = (x*374761393+y*668265263+seed*2147483647) & 0xffffffff
    n = ((n ^ n >> 13)*1274126177) & 0xffffffff
    return ((n ^ n >> 16) & 0xffff)/65535


def smoothstep(a, b, x):
    t = max(0, min(1, (x-a)/(b-a)))
    return t*t*(3-2*t)


def over(color, paint, amount):
    return tuple(a+(b-a)*amount for a, b in zip(color, paint))


def stroke_distance(x, y, lines):
    best = 9
    for line in lines:
        for (ax, ay), (bx, by) in zip(line, line[1:]):
            dx, dy = bx-ax, by-ay
            t = max(0, min(1, ((x-ax)*dx+(y-ay)*dy)/(dx*dx+dy*dy)))
            best = min(best, math.hypot(x-ax-t*dx, y-ay-t*dy))
    return best


class Canvas:
    def __init__(self):
        self.data = bytearray(SIZE*SIZE*4)

    def fill(self, rect, function):
        x0, y0, x1, y1 = rect
        for y in range(y0, y1):
            row = bytearray()
            for x in range(x0, x1):
                r, g, b = function(x, y)
                row += bytes((max(0, min(255, round(r))), max(0, min(255, round(g))), max(0, min(255, round(b))), 255))
            start = (y*SIZE+x0)*4
            self.data[start:start+len(row)] = row

    def stamp(self, region, box, function):
        """Blend ``function(s, z) -> (color, alpha)`` over a garment-space box."""
        x0, y0, x1, y1, top, bottom = region
        s0, s1, z0, z1 = box
        for lap in (-1, 0, 1):
            offset = lap*perimeter()
            left, right = ((.5+(s+offset)/WRAP)*SIZE for s in (s0, s1))
            for x in range(max(x0, math.floor(left)), min(x1, math.ceil(right)+1)):
                s = ((x+.5)/SIZE-.5)*WRAP-offset
                for y in range(max(y0, math.floor(y0+(top-z1)/(top-bottom)*(y1-y0))),
                               min(y1, math.ceil(y0+(top-z0)/(top-bottom)*(y1-y0))+1)):
                    z = top-(y+.5-y0)/(y1-y0)*(top-bottom)
                    color, alpha = function(s, z)
                    if alpha > 0:
                        i = (y*SIZE+x)*4
                        old = self.data[i:i+3]
                        # Keep the cloth shading under the print.
                        self.data[i:i+3] = bytes(round(a+(b-a)*alpha) for a, b in zip(old, color))

    def text(self, region, value, center, bottom, height, color, weight=.105, outline=None):
        width = sum(STROKES[c][0] for c in value)*height
        s = center-width/2
        edge = .5*WRAP/SIZE/height
        for character in value:
            advance, lines = STROKES[character]

            def ink(x, z, left=s, lines=lines):
                d = stroke_distance((x-left)/height, (z-bottom)/height, lines)
                inner = 1-smoothstep(weight-edge*1.5, weight+edge*1.5, d)
                if outline and inner < 1:
                    ring = 1-smoothstep(weight+.05-edge*1.5, weight+.05+edge*1.5, d)
                    return over(outline, color, inner), ring
                return color, inner
            pad = .2*height
            self.stamp(region, (s-pad, s+advance*height+pad, bottom-pad, bottom+height+pad), ink)
            s += advance*height


ELLIPSE = (.9, 4.1, 5.7)    # Center x, half depth, half width of the torso wrap.
_arc = []


def _table():
    if not _arc:
        total, previous = 0, (1, 0)
        _arc.append(0)
        for i in range(1, 721):
            a = math.pi*i/720
            point = math.cos(a), math.sin(a)
            total += math.hypot((point[0]-previous[0])*ELLIPSE[1], (point[1]-previous[1])*ELLIPSE[2])
            _arc.append(total)
            previous = point
    return _arc


def perimeter():
    return 2*_table()[-1]


def wrap(point):
    """Distance around the torso from the middle of the chest; + is his left."""
    angle = math.atan2(point[1]/ELLIPSE[2], (point[0]-ELLIPSE[0])/ELLIPSE[1])
    position = abs(angle)/math.pi*720
    index = min(719, int(position))
    table = _table()
    return math.copysign(table[index]+(table[index+1]-table[index])*(position-index), angle)


def folds(s, z, seed):
    """Soft vertical drape and a few diagonal pulls, as a brightness factor."""
    return (1+.045*math.sin(s*1.9+1.3*math.sin(z*.55+seed))+.035*math.sin(s*.9-z*.7+seed*2)
            + .03*math.sin(s*3.1+z*.35+seed))


def paint(kit, number):
    c, canvas, lap = COLORS[kit], Canvas(), perimeter()

    def garment(region):
        x0, y0, x1, y1, top, bottom = region
        return lambda x, y: (((x+.5)/SIZE-.5)*WRAP, top-(y+.5-y0)/(y1-y0)*(top-bottom))

    place = garment(JERSEY)

    def jersey(x, y):
        s, z = place(x, y)
        around = abs((s+lap/2) % lap-lap/2)            # 0 at the chest, lap/2 at the spine
        side = abs(around-lap/4)
        edge = 1.5+.9*math.cos((z-8)*.16)
        color = over(c["main"], c["side"], 1-smoothstep(edge-.05, edge+.05, side))
        color = over(color, c["accent"], (1-smoothstep(.13, .20, abs(side-edge-.22))))
        # A chevron yoke across the shoulders.
        yoke = z-(15.4-.55*min(around, lap/2-around))
        color = over(color, c["accent"], (1-smoothstep(.30, .37, abs(yoke-.35)))*.96)
        mesh = .965 if (x//2+y//2) % 2 else 1.0
        light = folds(s, z, 1)*mesh*(1+.03*(noise(x//2, y//2)-.5))
        return tuple(v*light for v in color)
    canvas.fill(JERSEY[:4], jersey)
    canvas.text(JERSEY, "NOR", 0, 9.9, 2.7, c["text"], .10)
    canvas.text(JERSEY, number, 0, 3.0, 5.6, c["text"], .115, c["side"])
    canvas.text(JERSEY, "NOR", lap/2, 12.2, 1.7, c["text"], .10)
    canvas.text(JERSEY, number, lap/2, 4.0, 7.2, c["text"], .115, c["side"])

    def flag(s, z):
        x, y = (s+.95)/1.9*22, (14.75-z)/1.38*16
        if not (0 <= x < 22 and 0 <= y < 16):
            return (238, 240, 240), 1 if -.9 <= x < 22.9 and -.9 <= y < 16.9 else 0
        if 7 <= x < 9 or 7 <= y < 9:
            return (20, 36, 84), 1
        if 6 <= x < 10 or 6 <= y < 10:
            return (240, 242, 242), 1
        return (196, 38, 48), 1
    canvas.stamp(JERSEY, (-1.1, 1.1, 13.2, 14.9), flag)

    place_shorts = garment(SHORTS)

    def shorts(x, y):
        s, z = place_shorts(x, y)
        side = abs(abs((s+lap/2) % lap-lap/2)-lap/4)
        color = over(c["shorts"], c["stripe"], 1-smoothstep(.62, .69, side))
        color = over(color, c["text"], 1-smoothstep(.07, .14, abs(side-.86)))
        color = over(color, tuple(v*.72 for v in color), 1-smoothstep(.05, .12, abs(z-.55)))
        light = folds(s*1.2, z, 4)*(1 if (x+y) % 3 else .97)
        return tuple(v*light for v in color)
    canvas.fill(SHORTS[:4], shorts)

    def cap(x, y):
        # u runs around the crown and v from the button to the band.
        u, v = x/256, (y-768)/256
        seam = abs((u*6) % 1-.5)
        color = c["cap"]
        color = over(color, tuple(k*.80 for k in color), 1-smoothstep(.01, .03, seam))
        if v > .86:
            color = tuple(k*.86 for k in color)
        return tuple(k*(1+.05*(noise(x, y)-.5)+.02*((x+y) % 2)) for k in color)
    canvas.fill(PATCHES["cap"], cap)

    def hair(x, y):
        strand = .5+.5*math.sin(x*1.7+1.6*math.sin(y*.04)+5*noise(x//2, 0))
        light = .84+.16*strand+.14*(noise(x, y//11)-.5)+.07*math.sin(x*.21+y*.02)
        return tuple(k*light for k in (142, 108, 70))
    canvas.fill(PATCHES["hair"], hair)

    def lens(x, y):
        u, v = (x-512)/256, (y-768)/256
        glint = math.exp(-((u*.8+v*.6-.52)/.055)**2)+.5*math.exp(-((u*.8+v*.6-.68)/.02)**2)
        sky = over((38, 112, 158), (232, 150, 72), smoothstep(.35, 1, v))
        return tuple(k*.80+150*glint for k in sky)
    canvas.fill(PATCHES["lens"], lens)
    canvas.fill(PATCHES["frame"], lambda x, y: tuple(k+3*noise(x, y) for k in (34, 36, 40)))
    canvas.fill(PATCHES["trim"], lambda x, y: tuple(k+3*noise(x, y) for k in c["accent"]))

    def brim(x, y):
        v = (y-896)/128
        ring = 1 if math.sin(v*70) > .72 else 0
        return tuple(k*(1-.13*ring)*(1+.04*(noise(x, y)-.5)) for k in c["cap"])
    canvas.fill(PATCHES["brim"], brim)
    return bytes(canvas.data)
