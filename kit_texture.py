# SPDX-License-Identifier: GPL-2.0-or-later
"""Original beach kit atlas: jersey, shorts, cap, hair and lens.

The jersey and shorts are painted in garment space, in game units: ``s`` runs
around the body from the chest and ``z`` runs up. Lettering therefore keeps its
shape on the model and stays sharp.
"""
import math
from pathlib import Path
import struct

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


def _read_prepared_rgba(path):
    data = path.read_bytes()
    if len(data) < 18:
        return None
    width, height = struct.unpack_from("<HH", data, 12)
    if data[1] or data[2] != 2 or data[16] != 32 or (width, height) != (SIZE, SIZE):
        return None
    start = 18 + data[0]
    raw = data[start:start + SIZE * SIZE * 4]
    if len(raw) != SIZE * SIZE * 4:
        return None
    rows = [raw[y * SIZE * 4:(y + 1) * SIZE * 4] for y in range(SIZE)]
    if not data[17] & 0x20:
        rows.reverse()
    if data[17] & 0x10:
        rows = [b"".join(row[x:x + 4] for x in range(len(row) - 4, -1, -4)) for row in rows]
    bgra = b"".join(rows)
    rgba = bytearray(bgra)
    rgba[0::4], rgba[2::4] = bgra[2::4], bgra[0::4]
    return bytes(rgba)


def paint(kit, number):
    prepared = Path(__file__).resolve().parent / f"resources/textures/bv_kit_{kit}{number}.tga"
    if prepared.is_file():
        rgba = _read_prepared_rgba(prepared)
        if rgba is not None:
            return rgba
    c, canvas, lap = COLORS[kit], Canvas(), perimeter()

    def garment(region):
        x0, y0, x1, y1, top, bottom = region
        return lambda x, y: (((x+.5)/SIZE-.5)*WRAP, top-(y+.5-y0)/(y1-y0)*(top-bottom))

    place = garment(JERSEY)

    def stitch_dash(t, period=.42):
        phase = (t % period)/period
        return 1.0 if phase < .58 else 0.0

    def jersey(x, y):
        s, z = place(x, y)
        around = abs((s+lap/2) % lap-lap/2)            # 0 at the chest, lap/2 at the spine
        side = abs(around-lap/4)
        edge = 1.5+.9*math.cos((z-8)*.16)
        side_mask = 1-smoothstep(edge-.04, edge+.04, side)
        color = over(c["main"], c["side"], side_mask)
        # Subtle contrast piping along side panels + double-needle seam stitching.
        piping = 1-smoothstep(.12, .19, abs(side-edge-.22))
        color = over(color, c["accent"], piping)
        # Subtle dark seam groove right next to side panel border.
        seam_groove = 1-smoothstep(.02, .08, abs(side-edge))
        color = tuple(v*(1-.14*seam_groove) for v in color)
        if abs(side-edge-.09) < .035 and stitch_dash(z, .36):
            color = over(color, c["text"], .32)
        # Athletic V-chevron yoke across chest and upper back with topstitching.
        yoke = z-(15.4-.55*min(around, lap/2-around))
        color = over(color, c["accent"], (1-smoothstep(.28, .35, abs(yoke-.35)))*.96)
        if abs(yoke-.78) < .035 and stitch_dash(s, .38):
            color = over(color, c["text"], .28)
        # Lower hem double-needle coverstitch detail.
        if -1.45 < z < -.85 and (abs(z+1.05) < .032 or abs(z+1.25) < .032) and stitch_dash(s, .34):
            color = over(color, tuple(min(255, v*1.28+14) for v in color), .38)
        # Fine birdseye athletic micro-mesh knit weave + soft cloth drape folds.
        mx = (x % 4) - 1.5
        my = ((y + (2 if (x // 4) % 2 else 0)) % 4) - 1.5
        pore = math.exp(-(mx*mx + my*my*1.3)/1.4)
        rib = .012*math.sin(y*1.57)
        mesh = 1.0 - .052*pore + rib
        drape = folds(s, z, 1) * (1 + .022*math.sin(s*4.8+z*.6))
        micro = 1 + .024*(noise(x, y)-.5) + .018*(noise(x//3, y//3, 2)-.5)
        light = drape * mesh * micro
        return tuple(v*light for v in color)
    canvas.fill(JERSEY[:4], jersey)
    canvas.text(JERSEY, "NOR", 0, 9.9, 2.7, c["text"], .102, c["side"])
    canvas.text(JERSEY, number, 0, 3.0, 5.6, c["text"], .118, c["side"])
    canvas.text(JERSEY, "NOR", lap/2, 12.2, 1.7, c["text"], .102, c["side"])
    canvas.text(JERSEY, number, lap/2, 4.0, 7.2, c["text"], .118, c["side"])

    def flag(s, z):
        x, y = (s+.95)/1.9*22, (14.75-z)/1.38*16
        if not (0 <= x < 22 and 0 <= y < 16):
            if -.9 <= x < 22.9 and -.9 <= y < 16.9:
                # Subtle satin-stitched woven patch border.
                weave = .94 + .06*math.sin((x+y)*3.2)
                return tuple(v*weave for v in (236, 239, 241)), 1
            return (0, 0, 0), 0
        weave = .96 + .04*math.sin(x*4.0)*math.cos(y*4.0)
        if 7 <= x < 9 or 7 <= y < 9:
            return tuple(v*weave for v in (18, 36, 86)), 1
        if 6 <= x < 10 or 6 <= y < 10:
            return tuple(v*weave for v in (240, 242, 244)), 1
        return tuple(v*weave for v in (198, 36, 46)), 1
    canvas.stamp(JERSEY, (-1.1, 1.1, 13.2, 14.9), flag)

    place_shorts = garment(SHORTS)

    def shorts(x, y):
        s, z = place_shorts(x, y)
        side = abs(abs((s+lap/2) % lap-lap/2)-lap/4)
        color = over(c["shorts"], c["stripe"], 1-smoothstep(.60, .67, side))
        color = over(color, c["text"], 1-smoothstep(.06, .13, abs(side-.84)))
        # Elasticated waistband channels + subtle vertical gathering pleats.
        in_waist = z > .05
        if in_waist:
            gather = 1 + .055*math.sin(s*5.5) + .025*math.sin(s*11.0+1.1)
            color = tuple(v*gather for v in color)
            for channel in (.20, .75, 1.30):
                seam = 1-smoothstep(.03, .08, abs(z-channel))
                color = tuple(v*(1-.24*seam) for v in color)
        # Subtle center-front drawstring tie detail at waistband.
        if -1.4 < s < 1.4 and -.95 < z < .95:
            cord_l = abs(s + .32 + .18*math.sin(z*2.2))
            cord_r = abs(s - .32 - .18*math.sin(z*2.2))
            if z < .55 and min(cord_l, cord_r) < .09:
                braid = .92 + .08*math.sin(z*28)
                color = over(color, tuple(v*braid for v in c["text"]), .88)
            knot = math.hypot(s, z-.55)
            if knot < .19:
                color = over(color, c["text"], 1-smoothstep(.11, .19, knot))
        # Lower leg hem double topstitch.
        if -9.8 < z < -9.0 and (abs(z+9.35) < .035 or abs(z+9.55) < .035) and stitch_dash(s, .35):
            color = over(color, c["text"], .24)
        # Fine performance ripstop crosshatch microfiber weave.
        rip = .965 if (x % 6 == 0 or y % 6 == 0) else (1.015 if (x+y) % 2 == 0 else .99)
        light = folds(s*1.2, z, 4)*rip*(1+.024*(noise(x, y)-.5))
        return tuple(v*light for v in color)
    canvas.fill(SHORTS[:4], shorts)

    def cap(x, y):
        # Structured 6-panel athletic twill cap with stitched seams & eyelets.
        u, v = x/256, (y-768)/256
        panel_pos = (u*6) % 1
        seam = abs(panel_pos-.5)
        color = c["cap"]
        # Recessed panel seam + twin topstitch tracks.
        color = over(color, tuple(k*.74 for k in color), 1-smoothstep(.008, .022, seam))
        if .024 < seam < .038 and (y % 6) < 3:
            color = over(color, tuple(min(255, k*1.22+18) for k in color), .45)
        # Embroidered ventilation eyelets near the upper crown of each panel.
        eye_d = math.hypot((panel_pos-.5)*1.0, (v-.24)*1.6)
        if .032 < eye_d < .060:
            color = over(color, tuple(min(255, k*1.15+12) for k in color), .55)
        elif eye_d <= .032:
            color = tuple(k*.45 for k in color)
        if v > .84:
            color = tuple(k*.86 for k in color)
            if abs(v-.855) < .008 and (x % 6) < 3:
                color = over(color, tuple(min(255, k*1.2+16) for k in color), .4)
        # Fine diagonal cotton/poly twill weave.
        twill = 1.0 + .032*math.sin((x+y)*1.57) + .042*(noise(x, y)-.5)
        return tuple(k*twill for k in color)
    canvas.fill(PATCHES["cap"], cap)

    def snoise(fx, fy, seed=0):
        ix, iy = math.floor(fx), math.floor(fy)
        tx, ty = fx-ix, fy-iy
        ux, uy = tx*tx*(3-2*tx), ty*ty*(3-2*ty)
        a = noise(ix, iy, seed)+(noise(ix+1, iy, seed)-noise(ix, iy, seed))*ux
        b = noise(ix, iy+1, seed)+(noise(ix+1, iy+1, seed)-noise(ix, iy+1, seed))*ux
        return a+(b-a)*uy

    def hair(x, y):
        # Smooth organic multi-scale golden-blond athletic hair strands.
        u, v = (x-256)/256, (y-768)/256
        wave = .45*math.sin(v*9.0 + u*4.0) + .22*math.sin(v*19.0 - u*6.0)
        clump = .5 + .5*math.sin((u*16.0 + wave)*2.1 + 1.8*snoise(u*14.0, v*4.5, 3))
        fine = .5 + .5*math.sin((u*62.0 + wave*1.6)*2.4 + 2.4*snoise(u*44.0, v*8.0, 7))
        micro = .5 + .5*math.sin((u*128.0 - wave*1.1)*2.2 + 2.0*snoise(u*85.0, v*14.0, 11))
        root_depth = .84 + .22*smoothstep(0.0, .65, v)
        base = over((108, 84, 52), (170, 136, 84), .32 + .68*clump)
        base = over(base, (216, 186, 124), .46*fine*(.45+.55*clump))
        glint = max(0.0, fine*micro - .46)*1.25
        base = over(base, (238, 214, 160), min(.52, glint))
        tone = root_depth*(.96 + .08*(snoise(u*96.0, v*20.0, 13)-.5))
        return tuple(k*tone for k in base)
    canvas.fill(PATCHES["hair"], hair)

    def lens(x, y):
        # Iridescent sport beach-horizon mirrored shield (sapphire/cyan to sunlit gold).
        u, v = (x-512)/256, (y-768)/256
        # Curved wrap horizon line with subtle coastal sky/ocean/sand reflection.
        horizon = .56 + .06*math.sin((u-.5)*math.pi)
        sky_top = (16, 62, 134)
        sky_mid = (30, 146, 188)
        sea_band = (20, 118, 146)
        sand_warm = (224, 162, 78)
        if v < horizon - .08:
            t = smoothstep(0.0, horizon-.08, v)
            col = over(sky_top, sky_mid, t)
            cloud = math.exp(-((v-.24-.04*math.sin(u*6.5))/.065)**2)*(.45+.55*math.sin(u*9.2+1.0))
            col = over(col, (186, 224, 240), .28*max(0, cloud))
        elif v < horizon + .04:
            col = over(sky_mid, sea_band, smoothstep(horizon-.08, horizon+.04, v))
        else:
            col = over(sea_band, sand_warm, smoothstep(horizon+.04, 1.0, v))
        # Iridescent sapphire/emerald edge coat shift + crisp double specular sweep.
        edge = abs(2*u-1)
        col = over(col, (48, 188, 176), .24*edge*edge)
        diag = u*.78 + v*.62
        glint = (math.exp(-((diag-.50)/.048)**2) + .55*math.exp(-((diag-.64)/.018)**2)
                 + .22*math.exp(-((diag-.32)/.09)**2))
        return tuple(k*.82 + 155*glint for k in col)
    canvas.fill(PATCHES["lens"], lens)

    def frame(x, y):
        # Matte woven carbon-polymer sport frame micro-texture.
        weave = 3.5 if ((x//2 + y//2) % 2) else -3.5
        return tuple(k + weave + 3*(noise(x, y)-.5) for k in (30, 33, 38))
    canvas.fill(PATCHES["frame"], frame)
    canvas.fill(PATCHES["trim"], lambda x, y: tuple(k+4*(noise(x, y)-.5) for k in c["accent"]))

    def brim(x, y):
        # Structured twill visor with 5 crisp concentric topstitch rows.
        v = (y-896)/128
        stitch = any(abs(v-row) < .014 for row in (.18, .34, .50, .66, .82)) and (x % 6) < 4
        groove = any(abs(v-row) < .024 for row in (.18, .34, .50, .66, .82))
        twill = 1.0 + .035*math.sin((x+y)*1.57) + .04*(noise(x, y)-.5)
        base = tuple(k*(.90 if groove else 1.0)*twill for k in c["cap"])
        if stitch:
            base = over(base, tuple(min(255, k*1.26+16) for k in c["cap"]), .52)
        return base
    canvas.fill(PATCHES["brim"], brim)
    return bytes(canvas.data)
