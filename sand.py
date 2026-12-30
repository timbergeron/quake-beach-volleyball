#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 timbergeron
"""Paint the beach: a freshly raked court, and trampled sand around it.

Each picture starts as a real height field lit by the court's sun. The grain comes
from the supplied artwork; its own ripples are taken out first. The court is one
picture that never repeats. The rest of the beach shuffles tiles with equal edges.
Play marks the raked court as it goes on; ``prints.py`` paints those marks.
"""
import argparse
import math
import random
from array import array
from pathlib import Path

from kit_texture import noise, smoothstep

SPAN = 320                              # Units one beach tile covers: ten metres.
GRID = 1024                             # Height samples along a tile.
STEP = SPAN/GRID
COURT = (2*SPAN, SPAN)                  # The court picture: lines, run-off and a rough rim.
SUN = math.radians(55)                  # Over +X, like the map's sunlight.
SKYLIGHT = .40                          # Share of daylight that reaches full shade.
# Red, green and blue: colour on level sand, change in full shade, in a warm patch, where dug up.
PIGMENT = ((226, -.07, .004, -.13), (203, -.02, -.004, -.16), (167, .10, -.030, -.19))


class Field:
    """A height field that tiles, in units, with where it was trodden and dug up."""

    def __init__(self, wide, tall):
        self.wide, self.tall = wide, tall
        self.height, self.trodden, self.dug = (array("f", bytes(4*wide*tall)) for _ in range(3))
        # Loose sand never holds a clean outline, so every print is bent by this.
        self.warp = [array("f", (1.5*a+.8*b for a, b in zip(self.layer(41, seed), self.layer(97, seed+1))))
                     for seed in (51, 61)]

    def layer(self, cells, seed, every_tile=False):
        """Tiling smooth noise from -1 to 1 with ``cells`` lumps across each tile.

        A wide picture never repeats, unless ``every_tile`` must match its neighbours."""
        def spots(size):
            count = cells*size//GRID
            for i in range(size):
                at = i*cells/GRID
                low, t = int(at), at-int(at)
                yield low, (low+1) % count, t*t*(3-2*t)
        across = list(spots(self.wide))
        points = [[2*noise(i % cells if every_tile else i, j, seed)-1 for i in range(cells*self.wide//GRID)]
                  for j in range(cells*self.tall//GRID)]
        result = array("f")
        for j0, j1, v in spots(self.tall):
            row = [a+(b-a)*v for a, b in zip(points[j0], points[j1])]
            result.extend([row[i0]+(row[i1]-row[i0])*u for i0, i1, u in across])
        return result

    def lumps(self, amounts, offset=0):
        for cells, size in amounts:
            height = self.height
            for k, value in enumerate(self.layer(cells, cells+offset)):
                height[k] += value*size

    def dent(self, x, y, heading, length, width, depth, rim, erase, dug=0):
        """Press one oval into the sand, pushing a crumbling rim up behind it."""
        c, s = math.cos(heading), math.sin(heading)
        reach = int((1.6*length+2)/STEP)+1
        ci, cj = round(x/STEP), round(y/STEP)
        bend_x, bend_y = self.warp
        for j in range(cj-reach, cj+reach+1):
            dy, row = j*STEP-y, (j % self.tall)*self.wide
            for i in range(ci-reach, ci+reach+1):
                k = row+i % self.wide
                dx, sy = i*STEP-x+bend_x[k], dy+bend_y[k]
                a, b = (dx*c+sy*s)/length, (sy*c-dx*s)/width
                r = a*a+b*b
                if r > 2.6:
                    continue
                r = math.sqrt(r)
                # Sand slides back into a print, so its wall is a slope and not a step.
                inside = 1-smoothstep(.12, 1.15, r)
                edge = math.exp(-((r-1.18)/.30)**2)*(1-.75*a)
                cover = erase*(1-smoothstep(.85, 1.6, r))
                self.height[k] += (-.25*depth-self.height[k])*cover*.75-depth*inside+rim*edge
                self.trodden[k] = max(self.trodden[k], cover)
                if dug:
                    self.dug[k] = max(self.dug[k], dug*(1-smoothstep(.5, 1.5, r)))

    def footprint(self, x, y, heading, side, depth, size=1, dug=0):
        """A bare foot that still shows its heel, ball and toes. ``side`` is 1 for a left foot."""
        c, s = size*math.cos(heading), size*math.sin(heading)
        at = lambda a, b: (x+a*c-b*s, y+a*s+b*c)
        self.dent(*at(0, 0), heading, 6.0*size, 2.5*size, depth*.45, depth*.30, .9, dug)
        self.dent(*at(-3.0, 0), heading, 1.9*size, 1.5*size, depth*.55, 0, 0)
        self.dent(*at(1.8, .15*side), heading+.25*side, 2.0*size, 1.9*size, depth*.50, 0, 0)
        for toe in range(5):
            self.dent(*at(4.7-.28*toe-.07*toe*toe, side*(1.15-.62*toe)), heading,
                      (.62-.05*toe)*size, (.46-.04*toe)*size, depth*.42, 0, 0)

    def walk(self, rng, x, y, heading, steps, depth, sharp=False, dug=0):
        """Left foot and right along a wandering line."""
        stride = rng.uniform(17, 27)
        for step in range(steps):
            side = 1 if step % 2 else -1
            px, py = x-math.sin(heading)*3.2*side, y+math.cos(heading)*3.2*side
            turn = heading+side*rng.uniform(.02, .2)
            if sharp:
                self.footprint(px, py, turn, -side, depth*rng.uniform(.9, 1.2))
            else:
                self.dent(px, py, turn, rng.uniform(4.2, 6.4), rng.uniform(2.1, 3.4),
                          depth*rng.uniform(.7, 1.1), depth*.3, .8, dug)
            heading += rng.uniform(-.16, .16)
            x, y = x+math.cos(heading)*stride, y+math.sin(heading)*stride

    def ripples(self, size):
        """Wind combs whatever has been left alone."""
        bend, patch = self.layer(9, 11), self.layer(14, 12)
        for k, trodden in enumerate(self.trodden):
            calm = (1-trodden)*smoothstep(-.4, .5, patch[k])
            if calm > .02:
                i, j = k % self.wide, k//self.wide
                wave = math.sin(math.tau*(58*i+22*j)/GRID+2.6*bend[k])
                self.height[k] += size*calm*(wave+.3*wave*wave)


def trampled(seed):
    """Sand people have crossed all day: busy in places, left alone in others."""
    rng, field = random.Random(seed), Field(GRID, GRID)
    field.lumps(((7, .60), (16, .40), (37, .24), (83, .11), (170, .045), (341, .018)), seed)
    busy = field.layer(6, seed)
    finer = field.layer(13, seed+1)
    for age in range(3600):
        x, y = rng.uniform(0, SPAN), rng.uniform(0, SPAN)
        k = int(y/STEP) % GRID*GRID+int(x/STEP) % GRID
        crowd = smoothstep(-.55, .60, busy[k]+.6*finer[k])
        if rng.random() > .10+.90*crowd:
            continue
        # Mostly old scuffs, with a few big hollows where someone sat or dug in.
        size = min(12, 2.1*math.exp(abs(rng.gauss(0, .62)))+.8)
        field.dent(x, y, rng.uniform(0, math.tau), size, size*rng.uniform(.42, .95),
                   rng.uniform(.25, 1.0)*(.4+.6*age/3600)*(.55+.45*crowd), rng.uniform(.04, .26), .62)
    for _ in range(9):
        field.dent(rng.uniform(0, SPAN), rng.uniform(0, SPAN), rng.uniform(0, math.tau),
                   rng.uniform(10, 18), rng.uniform(2.4, 4.6), rng.uniform(.3, .6), rng.uniform(.12, .3), .7)
    for _ in range(9):
        field.walk(rng, rng.uniform(0, SPAN), rng.uniform(0, SPAN), rng.uniform(0, math.tau),
                   rng.randint(4, 12), rng.uniform(.65, 1.0), rng.random() < .3)
    field.ripples(.085)
    return field


def raked(seed):
    """The court just after it was levelled: drag marks over hollows they only half filled."""
    rng, field = random.Random(seed), Field(2*GRID, GRID)
    wide, height = field.wide, field.height
    field.lumps(((5, .34), (13, .20), (31, .085), (71, .055), (151, .035), (341, .020)), seed)
    # The drag net leaves long faint streaks that wander a little and fade in and out.
    sway, fade, tines = field.layer(3, 71), field.layer(8, 72), field.layer(6, 73)
    comb = [.55*(2*noise(0, i, 81)-1)+.45*(2*noise(0, i//3, 82)-1) for i in range(400)]
    for k in range(len(height)):
        across = 200+(k//wide*STEP-SPAN/2)*1.05+sway[k]*5+tines[k]*1.6
        low = int(across)
        t = across-low
        height[k] += (comb[low]+(comb[low+1]-comb[low])*t*t*(3-2*t))*.085*(.35+.65*smoothstep(-.6, .5, fade[k]))
    for _ in range(420):
        size = rng.uniform(3, 9)
        field.dent(rng.uniform(0, 2*SPAN), rng.uniform(0, SPAN), rng.uniform(0, math.tau), size,
                   size*rng.uniform(.4, .9), rng.uniform(.06, .24), rng.uniform(0, .07), .25)
    return field


def joined(field, tile):
    """Fade into ``tile`` at the rim, so any two pictures meet without a seam."""
    ragged = field.layer(11, 91)
    for k in range(len(field.height)):
        i, j = k % field.wide, k//field.wide
        rim = min(i, field.wide-1-i, j, field.tall-1-j)*STEP
        if rim < 34:
            # Light reaches a few units past the rim, so those must match exactly.
            mix = smoothstep(7, 23, rim+7*ragged[k]*smoothstep(7, 14, rim))
            under = j*GRID+i % GRID
            field.height[k] = tile.height[under]+(field.height[k]-tile.height[under])*mix
            field.dug[k] *= mix
    return field


def box_blur(values, wide, radius):
    """Tiling blur, one axis and then the other."""
    tall = len(values)//wide
    for size, count in ((wide, tall), (tall, wide)):
        turned = array("f", bytes(4*wide*tall))
        for j in range(count):
            row = values[j*size:(j+1)*size]
            total, blurred = sum(row[-radius:])+sum(row[:radius+1]), array("f")
            for i in range(size):
                blurred.append(total/(2*radius+1))
                total += row[(i+radius+1) % size]-row[i-radius]
            turned[j::count] = blurred
        values = turned
    return values


def daylight(field):
    """Light on each sample: 1 on level sand, less on the shaded side of a print."""
    wide, height = field.wide, field.height
    slope, level = math.tan(SUN)*STEP, math.sin(SUN)
    hollow, light = box_blur(height, wide, 14), array("f")
    rows = [height[j*wide:(j+1)*wide] for j in range(field.tall)]
    for j, row in enumerate(rows):
        above, below = rows[j-1], rows[(j+1) % field.tall]
        # Sweep away from the sun, carrying the edge of the shadow down with it.
        horizon, shadow = -1e9, [0]*wide
        for i in (*range(40, -1, -1), *range(wide-1, -1, -1)):
            horizon = max(horizon-slope, row[i])
            shadow[i] = min(1, (horizon-row[i])/.12)
        for i in range(wide):
            gx, gy = (row[(i+1) % wide]-row[i-1])/(2*STEP), (below[i]-above[i])/(2*STEP)
            direct = max(0, level-gx*math.cos(SUN))/math.sqrt(1+gx*gx+gy*gy)/level
            open_sky = max(.55, min(1.12, 1+.17*(row[i]-hollow[j*wide+i])))
            light.append(open_sky*(SKYLIGHT+(1-SKYLIGHT)*direct*(1-shadow[i])))
    return light


def grain_of(art, size):
    """The artwork's fine grain, without its broad ripples."""
    bright = array("f", ((3*r+6*g+b)/10 for r, g, b in zip(art[0::4], art[1::4], art[2::4])))
    smooth = box_blur(bright, size, 9)
    return [array("f", ((a-b)*.0052 for a, b in zip(bright[k:k+size], smooth[k:k+size])))
            for k in range(0, size*size, size)]


def colour(field, art, art_size):
    """RGBA rows from the top: two pixels for each height sample, each way."""
    grain, light, tones = grain_of(art, art_size), daylight(field), field.layer(23, 31, every_tile=True)
    wide, result = field.wide, bytearray()
    row = lambda values, j: values[j % field.tall*wide:(j % field.tall+1)*wide]
    for y in range(2*field.tall):
        j, specks = y//2, grain[y % art_size]
        shade, tone, dug = row(light, j), row(tones, j), row(field.dug, j)
        if y % 2:
            shade = [(a+b)/2 for a, b in zip(shade, row(light, j+1))]
        for x in range(2*wide):
            i = x >> 1
            value = (shade[i]+shade[(i+1) % wide])/2 if x & 1 else shade[i]
            # Blue sky fills the shade; turned-over sand is still a little damp.
            cool, warm, damp = max(0, 1-value), tone[i], dug[i]
            value *= 1+specks[x % art_size]
            for base, sky, drift, wet in PIGMENT:
                level = base*value*(1+cool*sky+warm*drift+damp*wet)
                result.append(255 if level > 255 else int(level))
            result.append(255)
    return bytes(result)


PICTURES = dict(bv_sand=None, bv_sand2=lambda: trampled(131), bv_court=lambda: raked(29))


def paint(name, art, art_size=1024):
    """``(width, RGBA pixels)`` of one sand picture, grained like ``art``."""
    field = tile = trampled(77)
    if PICTURES[name]:
        field = joined(PICTURES[name](), tile)
    return 2*field.wide, colour(field, art, art_size)


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor
    from assets import read_texture, write_rgba
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("build"))
    output, source = parser.parse_args().output, read_texture("bv_sand.tga")
    with ProcessPoolExecutor(len(PICTURES)) as pool:
        for picture, (width, pixels) in zip(PICTURES, pool.map(paint, PICTURES, [source]*len(PICTURES))):
            write_rgba(output/f"{picture}.tga", width, pixels)
            print(output/f"{picture}.tga")
