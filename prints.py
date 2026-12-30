#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 timbergeron
"""Build the marks that play leaves in the raked court.

One IQM holds every mark, and each frame shows a single one. The sun is part of a
painted mark, so a foot is painted once for each way it can point and its entity
never turns. ``src/sand.qc`` lays the marks and rakes them away again.
"""
import argparse
import math
import random
from pathlib import Path

from sand import GRID, PIGMENT, STEP, Field, daylight
from kit_texture import smoothstep
from player_assets import iqm_harness

iqm_harness()
from iqmharness.format import Frame, Joint, Mesh, Model
from iqmharness.materials import write_tga
from iqmharness.math3 import IDENTITY
from iqmharness.quality import export
from iqmharness.skin import add_cull_bounds

SKIN = "progs/bv_prints"
SIZE, COLUMNS = 1024, 8                 # Atlas pixels, and marks along one row of it.
CELL, SPACING = SIZE//COLUMNS, GRID*STEP/COLUMNS
FOOT, WIDE = 16, 36                     # Units across the picture of a foot, and of anything bigger.
HEADINGS, DIVES = 16, 12
EXPOSURE = .68                          # Level sand's brightness over a model's, in the same sunlight.
FOOT_SIZE = .78                         # The athletes' feet are 8.7 units long.
# In frame order. ``src/sand.qc`` names the first frame of each kind.
KINDS = [("left", HEADINGS, FOOT), ("right", HEADINGS, FOOT), ("scuff", 6, FOOT), ("landing", 3, WIDE),
         ("ball", 3, FOOT), ("dive", DIVES, WIDE)]
MARKS = [(kind, i, count, width) for kind, count, width in KINDS for i in range(count)]
FIRST = {kind: [m[0] for m in MARKS].index(kind) for kind, _, _ in KINDS}

# The relief on a grid of 20 units, two characters a point, for ``src/sand_relief.qc``.
CORNER, ACROSS, DOWN, PITCH = (-400, -240), 41, 25, 20
DIGITS, LOWEST = 57, -1                 # Characters 35 to 91; thousandths of a unit above -1.


def press(field, rng, kind, index, count, x, y):
    """Shape one mark at its place in the field, whose y runs towards the viewer."""
    heading = -math.tau*index/count
    if kind in ("left", "right"):
        field.footprint(x, y, heading, 1 if kind == "left" else -1, 1.05, FOOT_SIZE, .45)
    elif kind == "scuff":               # Sand trodden again and again keeps no outline.
        for _ in range(4):
            size = rng.uniform(1.8, 3.6)
            field.dent(x+rng.gauss(0, 1.5), y+rng.gauss(0, 1.5), rng.uniform(0, math.tau), size,
                       size*rng.uniform(.5, .9), rng.uniform(.3, .7), rng.uniform(.1, .25), .5, rng.uniform(.4, .8))
    elif kind == "landing":             # Both feet drive in and throw sand outwards.
        for side in (-1, 1):
            field.dent(x+rng.uniform(-1.5, 1.5), y+side*4.6, rng.uniform(-.5, .5), 5.4, 3.8, 1.25, .42, .6, .9)
        for _ in range(9):
            turn, far = rng.uniform(0, math.tau), rng.uniform(8, 12.5)
            field.dent(x+far*math.cos(turn), y+far*math.sin(turn), turn, rng.uniform(.6, 1.5), rng.uniform(.5, .9),
                       -rng.uniform(.12, .3), 0, 0, .5)
    elif kind == "ball":
        field.dent(x, y, 0, 3.1, 2.9, 1.15, .42, .8, .7)
        for _ in range(5):
            turn, far = rng.uniform(0, math.tau), rng.uniform(4.4, 6)
            field.dent(x+far*math.cos(turn), y+far*math.sin(turn), turn, .7, .5, -rng.uniform(.1, .22), 0, 0, .4)
    else:                               # A body ploughs a long furrow and piles sand ahead of it.
        c, s = math.cos(heading), math.sin(heading)
        field.dent(x, y, heading, 11.5, 4.2, .85, .28, .7, .85)
        for _ in range(7):
            along, off = rng.uniform(-9, 5), rng.gauss(0, 1.8)
            field.dent(x+along*c-off*s, y+along*s+off*c, heading+rng.gauss(0, .1), rng.uniform(3, 6),
                       rng.uniform(.6, 1.2), rng.uniform(.15, .4), .06, 0, .4)
        field.dent(x+12.5*c, y+12.5*s, heading+math.pi/2, 4, 1.8, -.55, 0, 0, .7)


def centre(index):
    return (index % COLUMNS+.5)*SPACING, (index//COLUMNS+.5)*SPACING


def overlay(field):
    """RGBA that turns level sand into the lit mark, and leaves the rest alone."""
    light, wide = daylight(field), field.wide
    def sample(values, x, y):
        i, j = int(x), int(y)
        u, v = x-i, y-j
        row, below = j % field.tall*wide, (j+1) % field.tall*wide
        i, right = i % wide, (i+1) % wide
        return (values[row+i]*(1-u)+values[row+right]*u)*(1-v)+(values[below+i]*(1-u)+values[below+right]*u)*v

    blank = bytes((*(round(base*EXPOSURE) for base, *_ in PIGMENT), 0))
    pixels = bytearray(blank*(SIZE*SIZE))
    for index, (*_, width) in enumerate(MARKS):
        x0, y0 = centre(index)
        left, top = index % COLUMNS*CELL, index//COLUMNS*CELL
        for py in range(CELL):
            for px in range(CELL):
                u, v = (px+.5)/CELL-.5, (py+.5)/CELL-.5
                x, y = (x0+u*width)/STEP-.5, (y0+v*width)/STEP-.5
                value, damp = sample(light, x, y), sample(field.dug, x, y)
                cool = max(0, 1-value)
                wanted = [value*(1+cool*sky+damp*wet) for _, sky, _, wet in PIGMENT]
                # Darken with a deep tone and lighten with a pale one; sand grain shows through both.
                cover = min(1, max(max((1-t)/.78, (t-1)/.45) for t in wanted))
                cover *= 1-smoothstep(.40, .49, max(abs(u), abs(v)))
                if cover < .012:
                    continue
                at = 4*((top+py)*SIZE+left+px)
                for c, ((base, *_), t) in enumerate(zip(PIGMENT, wanted)):
                    pixels[at+c] = max(0, min(255, round(base*EXPOSURE*(1+(t-1)/cover))))
                pixels[at+3] = round(255*cover)
    return bytes(pixels)


def atlas():
    rng, field = random.Random(47), Field(GRID, GRID)
    # A mark is small and seen close up, so it is bent less than the painted beach.
    field.warp = [[.5*bend for bend in axis] for axis in field.warp]
    for index, (kind, i, count, _) in enumerate(MARKS):
        press(field, rng, kind, i, count, *centre(index))
    return overlay(field)


def model():
    """A flat square for each mark, on a joint that shrinks it away unless its frame is showing."""
    joints, mesh = [], Mesh("prints", [SKIN])
    for index, (kind, i, _, width) in enumerate(MARKS):
        joints.append(Joint(f"{kind}{i}"))
        left, top, first = index % COLUMNS/COLUMNS, index//COLUMNS/COLUMNS, len(mesh.positions)
        for u, v in ((0, 0), (1, 0), (1, 1), (0, 1)):
            mesh.positions.append(((u-.5)*width, (.5-v)*width, 0))
            mesh.normals.append((0, 0, 1))
            mesh.uv.append((left+u/COLUMNS, top+v/COLUMNS))
            mesh.weights.append({index: 1})
        mesh.triangles += [(first, first+1, first+2), (first, first+2, first+3)]
    hidden, shown = (IDENTITY, (0, 0, 0), .001), (IDENTITY, (0, 0, 0), 1)
    frames = [Frame(joint.name, [shown if j == index else hidden for j in range(len(MARKS))])
              for index, joint in enumerate(joints)]
    return add_cull_bounds(Model(joints, [mesh], frames, 10))


def generate_prints(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    write_tga(directory/"bv_prints.tga", SIZE, SIZE, atlas())
    return export(model(), directory/"bv_prints.iqm", directory.parent,
                  dict(frames=len(MARKS), triangle_budget=400), poses=4)


def relief_qc():
    """The height of the visible sand, so marks lie on it."""
    from assets import sand_height
    text = ""
    for j in range(DOWN):
        for i in range(ACROSS):
            level = round((sand_height(CORNER[0]+i*PITCH, CORNER[1]+j*PITCH)-LOWEST)*1000)
            text += chr(35+level//DIGITS)+chr(35+level % DIGITS)
    lines = [text[k:k+2*ACROSS] for k in range(0, len(text), 2*ACROSS)]
    return f"""// SPDX-License-Identifier: GPL-2.0-or-later
// Generated by prints.py --relief from relief() in scenery.py; do not hand-edit.
const float BV_RELIEF_X = {-CORNER[0]};
const float BV_RELIEF_Y = {-CORNER[1]};
const float BV_RELIEF_ACROSS = {ACROSS};
const float BV_RELIEF_DOWN = {DOWN};
const float BV_RELIEF_PITCH = {PITCH};

// Height of the visible sand at one corner of its grid.
float(float across, float down) BV_ReliefCorner =
{{
    local string levels;
    local float i;
    levels =
""" + "\n".join(f'        "{line}"' for line in lines) + f""";
    i = (across + down * BV_RELIEF_ACROSS) * 2;
    return ((str2chr(levels, i) - 35) * {DIGITS} + str2chr(levels, i + 1) - 35) / 1000 {LOWEST:+d};
}};
""".replace(" -1;", " - 1;")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("dist/beachvolley/progs"))
    parser.add_argument("--relief", action="store_true", help="refresh src/sand_relief.qc as well")
    arguments = parser.parse_args()
    if arguments.relief:
        (Path(__file__).resolve().parent/"src/sand_relief.qc").write_text(relief_qc())
    print(generate_prints(arguments.output))
