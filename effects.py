#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 timbergeron
"""Paint the particle sprites and install the script that uses them.

``resources/particles/bv.cfg`` describes the sand in FTE's particle script, which QSS-M
runs on the client. ``src/effects.qc`` starts it by name. Two sheets of loose sand and
two clods share one picture, in white and grey; the script colours them.
"""
import argparse
import math
import random
import shutil
from pathlib import Path

from kit_texture import noise, smoothstep
from player_assets import iqm_harness

iqm_harness()
from iqmharness.materials import write_tga

SCRIPT = Path(__file__).resolve().parent/"resources/particles/bv.cfg"
PICTURE = "bv_fx"
CELL, COLUMNS = 128, 2
SIZE = CELL*COLUMNS


def sheet(seed):
    """Sand still moving together: soft at the rim, and grainy right through."""
    rng = random.Random(seed)
    lobes = [(rng.uniform(-.46, .46), rng.uniform(-.42, .42), rng.uniform(.36, .60), rng.uniform(.4, .9)) for _ in range(9)]

    def paint(x, y):
        body = sum(w*math.exp(-3.2*((x-a)**2+(y-b)**2)/(r*r)) for a, b, r, w in lobes)
        lumps = .6*noise_at(x*4, y*4, seed)+.4*noise_at(x*10, y*10, seed+1)
        grain = noise_at(x*24, y*24, seed+2)
        edge = 1-smoothstep(.46, .98, math.hypot(x, y))
        return .80+.20*grain, min(1, body*.50)*(.55+.6*lumps)*(.55+.55*grain)*edge
    return paint


def noise_at(x, y, seed):
    """Smooth noise from 0 to 1."""
    x, y = x+64, y+64
    i, j = int(x), int(y)
    u, v = x-i, y-j
    u, v = u*u*(3-2*u), v*v*(3-2*v)
    low = noise(i, j, seed)*(1-u)+noise(i+1, j, seed)*u
    high = noise(i, j+1, seed)*(1-u)+noise(i+1, j+1, seed)*u
    return low*(1-v)+high*v


def clod(seed):
    """A damp lump the size of a fingertip, darker underneath."""
    def paint(x, y):
        lump = noise_at(x*2.4, y*2.4, seed)*.6+noise_at(x*6, y*6, seed+1)*.4
        reach = math.hypot(x*1.1, y*1.3)+(.5-lump)*.9
        return .86-.14*y+.20*(noise_at(x*9, y*9, seed+2)-.5), 1-smoothstep(.50, .72, reach)
    return paint


def picture():
    pixels = bytearray(4*SIZE*SIZE)
    for index, paint in enumerate((sheet(11), sheet(25), clod(101), clod(119))):
        left, top = index % COLUMNS*CELL, index//COLUMNS*CELL
        for j in range(CELL):
            for i in range(CELL):
                shade, alpha = paint((i+.5)/CELL*2-1, (j+.5)/CELL*2-1)
                # A clear rim keeps neighbouring cells out of the filtered edge.
                if min(i, j, CELL-1-i, CELL-1-j) < 2:
                    alpha = 0
                at = 4*((top+j)*SIZE+left+i)
                tone = max(0, min(255, round(255*shade)))
                pixels[at:at+4] = bytes((tone, tone, tone, max(0, min(255, round(255*alpha)))))
    return pixels


def generate_effects(game):
    destination = Path(game)/"particles"
    destination.mkdir(parents=True, exist_ok=True)
    write_tga(destination/f"{PICTURE}.tga", SIZE, SIZE, picture())
    shutil.copyfile(SCRIPT, destination/SCRIPT.name)
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("dist/beachvolley"))
    print(generate_effects(parser.parse_args().output))
