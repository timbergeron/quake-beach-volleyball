#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 timbergeron
"""Build the original beach around the court: palms, shade, tower, surf, boats.

Two skeletal IQMs, plants and props, share one skin. A joint per palm crown,
wave, boat and flag plays a seamless breeze loop, so the beach costs two entities.
"""
import argparse
import math
import random
import shutil
import struct
from pathlib import Path

from kit_texture import STROKES, noise, smoothstep, stroke_distance
from net_assets import POST_Y
from player_assets import iqm_harness

iqm_harness()
from iqmharness.format import Frame, Joint, Mesh, Model
from iqmharness.materials import write_tga
from iqmharness.math3 import IDENTITY, REST, add, cross, dot, mul, sub, unit
from iqmharness.quality import export
from iqmharness.skin import add_cull_bounds, merge

SKIN = "progs/bv_scenery"
SIZE = 1024
FRAMES, RATE = 80, 10       # BV_SceneryThink in world.qc steps the same loop.
REGIONS = dict(banner=(0, 0, 1024, 160), wood=(0, 160, 256, 416), weave=(256, 160, 512, 416),
               leaf=(512, 160, 768, 416), plain=(768, 160, 1024, 416), bark=(0, 416, 256, 672))

# Ground shared by the map and the props standing on it.
HALF_WIDTH, LAND, HORIZON = 1600, -1280, 2560
SHORE, SEA, SLOPE = 340, -6, 1/7        # Dry sand ends, water level, fall of the beach.
WATERLINE = SHORE-SEA/SLOPE

WHITE, NAVY, BLUE, YELLOW, RED = (.95, .95, .92), (.09, .19, .36), (.10, .38, .68), (.98, .78, .16), (.80, .17, .16)
TIMBER, TEAL, GREEN, STRAW = (.74, .56, .37), (.16, .60, .62), (.36, .52, .17), (.72, .66, .36)

PALMS = [(560, -640, 190, 20), (730, -500, 160, -25), (-590, -660, 200, 200), (-760, -470, 165, 150),
         (300, -790, 215, 60), (-190, -820, 185, 120), (980, -210, 180, 10), (70, -700, 150, 250),
         (-1010, -190, 190, 170)]
UMBRELLAS = [(-420, -400, 0), (-190, -430, 1), (180, -425, 2), (425, -395, 0), (650, 150, 1),
             (690, -110, 2), (-650, 170, 2), (-690, -70, 0)]
BANNERS = [(x, y, 0) for x in (-480, 480) for y in (-132, 0, 132)]+[(x, -310, 90) for x in (-264, -132, 132, 264)]
TOWER = (720, 285)
STAND = (0, -POST_Y-52)
BOATS = [(620, 1500, 1.0), (-900, 2050, 1.25), (1250, 2200, .9)]


def dune(x, y):
    """Dune height: flat around the court, rising behind it and along the sides."""
    behind = smoothstep(560, 1150, -y)
    beside = smoothstep(860, 1500, abs(x))*(1-smoothstep(-60, 230, y))
    rise = max(behind, beside)
    crest = 62+22*math.sin(x*.0061+1.3)+15*math.sin(x*.0137+y*.007)+9*math.sin(y*.011-x*.004)
    return rise*crest


def ground(x, y):
    return dune(x, y) if y < SHORE else -(y-SHORE)*SLOPE


# The sand you see is uneven; the sand you stand on is not. Feet, the ball and the
# bots all use a level court at z = 0, and the relief stays this close to it there.
RELIEF_LOW, RELIEF_HIGH = -.65, 1


def swell(x, y, seed, size):
    """Smooth lattice noise from -1 to 1 with features about ``size`` across."""
    x, y = x/size, y/size
    x0, y0 = math.floor(x), math.floor(y)
    u, v = (t*t*(3-2*t) for t in (x-x0, y-y0))
    a, b, c, d = (noise(x0+i, y0+j, seed) for j in (0, 1) for i in (0, 1))
    return 2*(a+(b-a)*u+(c-a)*v+(a-b-c+d)*u*v)-1


def relief(x, y):
    """How far the visible sand lies above or below the level beach."""
    # Turning each layer hides the lattice behind the mounds.
    heaps = swell(x*.8+y*.6, y*.8-x*.6, 21, 74)
    dimples = swell(x*.6-y*.8, y*.6+x*.8, 22, 37)
    # The court itself has been raked, so it only rolls gently.
    rough = .5+.5*smoothstep(0, 60, max(abs(x)-256, abs(y)-128))
    played = max(RELIEF_LOW, min(RELIEF_HIGH, .18+rough*(.75*heaps+.6*dimples)))
    # Nobody rakes the beach past the run-off: drifts build up there.
    wild = smoothstep(0, 190, max(abs(x)-400, abs(y)-250))
    drifts = 2.1+2.2*swell(x*.9+y*.45, y*.9-x*.45, 23, 150)+1.1*heaps+.5*dimples
    height = played+(max(.1, drifts)-played)*wild
    # Waves comb the shore flat, and the map's edge meets the slope exactly.
    return height*(1-smoothstep(SHORE-70, SHORE, y))


def uv(material, u, v):
    x0, y0, x1, y1 = REGIONS[material]
    return (x0+3+u*(x1-x0-6))/SIZE, (y0+3+v*(y1-y0-6))/SIZE


def turned(p, degrees, origin=(0, 0, 0)):
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return origin[0]+p[0]*c-p[1]*s, origin[1]+p[0]*s+p[1]*c, origin[2]+p[2]


class Scene:
    def __init__(self):
        self.joints, self.motion, self.parts = [Joint("ground")], [lambda t: REST], []

    def joint(self, name, motion):
        self.joints.append(Joint(name, 0))
        self.motion.append(motion)
        return len(self.joints)-1

    def add(self, name, points, normals, coords, faces, color, weight=0):
        """``weight`` is one joint, or a function from a point to its weights."""
        weights = [weight(p) for p in points] if callable(weight) else [{weight: 1}]*len(points)
        colors = [(*(color(p) if callable(color) else color), 1) for p in points]
        clockwise = []
        for a, b, c in faces:
            facing = cross(sub(points[b], points[a]), sub(points[c], points[a]))
            if dot(facing, facing) < 1e-10:
                continue
            if dot(facing, add(add(normals[a], normals[b]), normals[c])) > 0:
                b, c = c, b
            clockwise.append((a, b, c))
        self.parts.append(Mesh(name, [SKIN], list(points), list(normals), list(coords), weights, clockwise, colors))

    def quad(self, name, corners, color, material="plain", weight=0, both=False, box=(0, 0, 1, 1)):
        normal = unit(cross(sub(corners[1], corners[0]), sub(corners[3], corners[0])))
        coords = [uv(material, u, v) for u, v in ((box[0], box[3]), (box[2], box[3]), (box[2], box[1]), (box[0], box[1]))]
        for sign in (1, -1) if both else (1,):
            lifted = [add(p, mul(normal, .03*sign)) for p in corners] if both else corners
            self.add(name, lifted, [mul(normal, sign)]*4, coords, [(0, 1, 2), (0, 2, 3)], color, weight)

    def beam(self, name, start, end, width, depth, color, material="wood", weight=0, up=(0, 0, 1)):
        """A squared timber between two points."""
        axis = unit(sub(end, start))
        side = unit(cross(axis, up), (1, 0, 0))
        top = cross(side, axis)
        ring = [add(mul(side, x*width/2), mul(top, z*depth/2)) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for i in range(4):
            j = (i+1) % 4
            corners = [add(start, ring[i]), add(start, ring[j]), add(end, ring[j]), add(end, ring[i])]
            normal = unit(add(ring[i], ring[j]))
            coords = [uv(material, u, v) for u, v in ((0, 0), (.25, 0), (.25, 1), (0, 1))]
            self.add(name, corners, [normal]*4, coords, [(0, 1, 2), (0, 2, 3)], color, weight)
        for end_point, normal in ((start, mul(axis, -1)), (end, axis)):
            self.add(name, [add(end_point, r) for r in ring], [normal]*4, [uv(material, .5, .5)]*4,
                     [(0, 1, 2), (0, 2, 3)], color, weight)

    def lathe(self, name, path, radii, color, material="plain", sides=10, weight=0):
        """A round tube along a path with a radius per point."""
        points, normals, coords, faces = [], [], [], []
        for i, (centre, radius) in enumerate(zip(path, radii)):
            before, after = path[max(0, i-1)], path[min(len(path)-1, i+1)]
            axis = unit(sub(after, before))
            u = unit(cross(axis, (0, 1, 0) if abs(axis[1]) < .8 else (1, 0, 0)))
            v = cross(axis, u)
            run = math.dist(before, after) or 1
            lean = -(radii[min(len(path)-1, i+1)]-radii[max(0, i-1)])/run
            for j in range(sides+1):
                angle = math.tau*j/sides
                out = add(mul(u, math.cos(angle)), mul(v, math.sin(angle)))
                points.append(add(centre, mul(out, radius)))
                normals.append(unit(add(out, mul(axis, lean))))
                coords.append(uv(material, j/sides, i/(len(path)-1)))
        for i in range(len(path)-1):
            for j in range(sides):
                a = i*(sides+1)+j
                faces += [(a, a+1, a+sides+1), (a+1, a+sides+2, a+sides+1)]
        self.add(name, points, normals, coords, faces, color, weight)

    def pose(self, frame):
        t = math.tau*frame/FRAMES
        return [motion(t) for motion in self.motion]


def tilt(pivot, x, y):
    """Lean a prop about its base; angles are small, in degrees."""
    a, b = math.radians(x), math.radians(y)
    ca, sa, cb, sb = math.cos(a), math.sin(a), math.cos(b), math.sin(b)
    rows = ((cb, sb*sa, sb*ca), (0, ca, -sa), (-sb, cb*sa, cb*ca))
    moved = tuple(dot(row, pivot) for row in rows)
    return rows, sub(pivot, moved)


def palm(scene, number, x, y, height, lean, rng):
    base = (x, y, ground(x, y)-3)
    phase = rng.uniform(0, math.tau)
    crown = scene.joint(f"palm{number}", lambda t: tilt(base, 1.1*math.sin(t+phase), .8*math.sin(2*t+phase*2)+.5))
    weight = lambda p: {crown: b, 0: 1-b} if 0 < (b := min(1, (max(0, p[2]-base[2])/height)**1.5)) < 1 else {(crown if b else 0): 1}
    reach, points, radii = height*.24, [], []
    for i in range(25):
        t = i/24
        points.append(turned((reach*t*t, 0, height*t-reach*.12*t*t), lean, base))
        # Old leaf scars ring the trunk; the foot flares into the sand.
        radii.append((5.6-2.6*t+2.6*math.exp(-t*14))*(1+(.07 if i % 2 else 0)))
    scene.lathe(f"palm{number}", points, radii, lambda p: (.62, .52, .40), "bark", 9, weight)
    top = points[-1]
    for i in range(5):
        spot = add(top, (3.6*math.cos(i*1.257), 3.6*math.sin(i*1.257), -3.5))
        scene.lathe(f"palm{number}", [add(spot, (0, 0, z)) for z in (2.6, 1.8, 0, -1.8, -2.6)],
                    [.1, 1.9, 2.6, 1.9, .1], (.42, .30, .16), "plain", 7, weight)
    # A lower skirt of old fronds and a younger crown standing above it.
    count = 14
    for i in range(count):
        young = i % 3 == 0
        turn = lean+i*360/count+rng.uniform(-9, 9)
        length, rise = height*rng.uniform(.36, .43)+8, (34 if young else 14)+rng.uniform(-5, 5)
        fall = (.7 if young else 1.25)*length
        tint = rng.uniform(.86, 1.12)
        spine = []
        for k in range(13):
            t = k/12
            spine.append(turned((length*(t-.16*t**3), 0, rise*2.1*t-fall*t*t), turn, top))
        shade = lambda p, tint=tint: tuple(min(1, c*tint*(.72+.28*min(1, math.dist(p, top)/30))) for c in GREEN)
        scene.lathe(f"palm{number}", spine, [.75*(1-.85*k/12) for k in range(13)], (.56, .58, .28), "plain", 4, weight)
        for k in range(1, 20):
            t = .06+.94*k/20
            at = t*12
            low = min(11, int(at))
            root = add(mul(spine[low], 1-(at-low)), mul(spine[low+1], at-low))
            along = unit(sub(spine[low+1], spine[low]))
            across = unit(cross(along, (0, 0, 1)))
            size = length*.36*math.sin(math.pi*min(1, .16+t*.86))**.7
            for side in (-1, 1):
                out = unit(add(add(mul(across, side), mul(along, .62)), (0, 0, -.30-.25*t)))
                tip = add(root, mul(out, size))
                tip = add(tip, (0, 0, -size*.16))
                middle = add(root, mul(out, size*.45))
                half = mul(along, 1.2+length*.010)
                leaf = [root, add(middle, half), tip, sub(middle, half)]
                scene.quad(f"palm{number}", leaf, shade, "leaf", weight, both=True)


def umbrella(scene, number, x, y, style, rng):
    main, second, towel = ((BLUE, WHITE, YELLOW), (YELLOW, WHITE, BLUE), (RED, WHITE, TEAL))[style]
    z, height, radius = ground(x, y), 74, 42
    phase = rng.uniform(0, math.tau)
    sway = scene.joint(f"umbrella{number}", lambda t: tilt((x, y, z), .7*math.sin(2*t+phase), .6*math.sin(t+phase)))
    name = f"umbrella{number}"
    scene.lathe(name, [(x, y, z-2), (x, y, z+height+3)], [.9, .9], WHITE, "plain", 8, sway)
    segments, rows = 8, ((0, 4), (.35, 1.5), (.7, -5), (1, -13))
    for i in range(segments):
        color = main if i % 2 else second
        a0, a1 = math.tau*i/segments, math.tau*(i+1)/segments
        for (r0, z0), (r1, z1) in zip(rows, rows[1:]):
            corner = lambda angle, r, lift: (x+math.cos(angle)*radius*r, y+math.sin(angle)*radius*r, z+height+lift)
            strip = [corner(a0, r1, z1), corner(a1, r1, z1), corner(a1, max(r0, .01), z0), corner(a0, max(r0, .01), z0)]
            scene.quad(name, strip, color, "weave", sway, both=True)
        edge = [corner(a0, 1, -13), corner(a1, 1, -13), corner(a1, 1, -17.5), corner(a0, 1, -17.5)]
        scene.quad(name, edge, color, "weave", sway, both=True)
    # Two loungers and a towel sit in the shade.
    facing = 90 if abs(x) < 500 else (180 if x > 0 else 0)
    for side in (-1, 1):
        place = lambda p: turned((p[0], p[1]+side*21, p[2]), facing, (x, y, z))
        for rail in (-9, 9):
            scene.beam(name, place((-24, rail, 11)), place((26, rail, 11)), 1.6, 2, WHITE)
            scene.beam(name, place((-24, rail, 11)), place((-39, rail, 27)), 1.6, 2, WHITE)
            for foot in (-21, 22):
                scene.beam(name, place((foot, rail, -1)), place((foot, rail, 11)), 1.6, 1.6, WHITE, up=(1, 0, 0))
        for slat in range(9):
            s = -21+slat*5.6
            scene.beam(name, place((s, -10, 12.4)), place((s, 10, 12.4)), 4.6, .8, WHITE)
        for slat in range(4):
            t = (slat+.6)/4
            scene.beam(name, place((-24-15*t, -10, 12.6+16*t)), place((-24-15*t, 10, 12.6+16*t)), 3.8, .8, WHITE)
        if side == (1 if number % 2 else -1):
            folds = ((25.5, 13.2), (-22, 13.2), (-39.4, 30.4))
            for (a, za), (b, zb) in zip(folds, folds[1:]):
                scene.quad(name, [place((a, -7.5, za)), place((a, 7.5, za)), place((b, 7.5, zb)), place((b, -7.5, zb))],
                           towel, "weave", both=True)
    cooler = turned((8, 0, 0), facing, (x, y, z))
    crate(scene, name, cooler, (9, 13, 10), facing, towel if style else TEAL, WHITE)


def crate(scene, name, base, size, turn, color, lid):
    for z0, z1, grow, tint in ((0, size[2]*.76, 0, color), (size[2]*.76, size[2], .6, lid)):
        dx, dy = size[0]/2+grow, size[1]/2+grow
        ring = [(-dx, -dy), (dx, -dy), (dx, dy), (-dx, dy)]
        at = lambda i, z: turned((*ring[i % 4], z), turn, base)
        for i in range(4):
            scene.quad(name, [at(i, z0), at(i+1, z0), at(i+1, z1), at(i, z1)], tint)
        scene.quad(name, [at(0, z1), at(1, z1), at(2, z1), at(3, z1)], tint)


def banner(scene, number, x, y, turn):
    """A folding court-side board, printed on both faces."""
    name = f"banner{number}"
    half, height = 60, 27
    for side in (-1, 1):
        # Read left to right from whichever side it is seen.
        corners = [(side*7, -side*half, 0), (side*7, side*half, 0), (side*1, side*half, height), (side*1, -side*half, height)]
        corners = [turned(p, turn, (x, y, ground(x, y))) for p in corners]
        scene.quad(name, corners, WHITE, "banner")
        scene.beam(name, turned((side*7, -half, .6), turn, (x, y, 0)), turned((side*7, half, .6), turn, (x, y, 0)), 1.6, 1.6, NAVY, "plain")
    scene.beam(name, turned((0, -half, height), turn, (x, y, 0)), turned((0, half, height), turn, (x, y, 0)), 2.6, 1.8, NAVY, "plain")
    for end in (-half, half):
        corners = [turned((s*w, end, h), turn, (x, y, 0)) for s, w, h in ((-1, 7, 0), (1, 7, 0), (1, 1, height), (-1, 1, height))]
        scene.quad(name, corners, NAVY, "plain", both=True)


def referee_stand(scene):
    x, y = STAND
    seat, name = 58, "referee_stand"
    for sx in (-1, 1):
        scene.beam(name, (x+sx*15, y+13, -2), (x+sx*9, y+7, seat), 3, 3, WHITE, up=(1, 0, 0))
        scene.beam(name, (x+sx*15, y-20, -2), (x+sx*9, y-9, seat+30), 3, 3, WHITE, up=(1, 0, 0))
        scene.beam(name, (x+sx*10, y-9, seat+15), (x+sx*10, y+11, seat+15), 2, 2, BLUE)
        scene.beam(name, (x+sx*10, y+9, seat), (x+sx*10, y+9, seat+15), 2, 2, WHITE, up=(1, 0, 0))
    for step in range(5):
        t = (step+.6)/5.4
        half = 15-6*t
        scene.beam(name, (x-half, y+13-6*t, seat*t), (x+half, y+13-6*t, seat*t), 3.4, 1.6, TIMBER)
        if step in (1, 3):
            scene.beam(name, (x-half, y-20+8*t, seat*t), (x+half, y-20+8*t, seat*t), 2, 2, WHITE)
    for slat in range(4):
        scene.beam(name, (x-10, y-7+slat*5, seat+1), (x+10, y-7+slat*5, seat+1), 4.4, 1.6, BLUE)
        if slat < 3:
            scene.beam(name, (x-10, y-9, seat+12+slat*7), (x+10, y-9, seat+12+slat*7), 1.4, 5.4, BLUE)


def lifeguard_tower(scene):
    x, y = TOWER
    z, name, floor, wall = ground(x, y), "lifeguard_tower", 62, 122
    at = lambda px, py, pz: turned((px, py, pz), 90, (x, y, z))        # Local +x looks out to sea.
    for sx in (-34, 34):
        for sy in (-34, 34):
            scene.beam(name, at(sx*1.12, sy*1.12, -4), at(sx, sy, floor), 4.5, 4.5, TIMBER, up=(1, 0, 0))
        scene.beam(name, at(sx*1.08, -37, 16), at(sx*1.02, 35, floor-8), 2, 4, TIMBER)
    for plank in range(12):
        s = -46+plank*8.4
        scene.beam(name, at(s, -46, floor+1), at(s, 46, floor+1), 7.8, 2.4, TIMBER)
    # Weatherboarded cabin with a sea-facing lookout opening.
    def wall_boards(a, b, low, high):
        rows = max(1, round((high-low)/7.5))
        for row in range(rows):
            h = low+(row+.5)*(high-low)/rows
            tint = BLUE if row % 2 else (.14, .43, .72)
            scene.beam(name, at(*a, h), at(*b, h), 2.4, (high-low)/rows, tint)
    for side in (-32, 32):
        wall_boards((-36, side), (20, side), floor+2, floor+28)
        wall_boards((-36, side), (-12, side), floor+28, wall)
    wall_boards((-36, -32), (-36, 32), floor+2, wall)
    wall_boards((20, -32), (20, 32), floor+2, floor+26)
    for side in (-32, 32):
        scene.beam(name, at(20, side, floor+2), at(20, side, wall), 3.4, 3.4, WHITE, up=(1, 0, 0))
        scene.beam(name, at(-36, side, floor+2), at(-36, side, wall), 3.4, 3.4, WHITE, up=(1, 0, 0))
        scene.beam(name, at(-12, side, floor+2), at(-12, side, wall), 2.8, 2.8, WHITE, up=(1, 0, 0))
        scene.beam(name, at(-14, side, floor+29), at(21, side, floor+29), 3.2, 1.8, WHITE)
    scene.beam(name, at(20, -33, floor+27), at(20, 33, floor+27), 3.2, 1.8, WHITE)
    for side in (-1, 1):
        eave = [at(-46, side*42, wall-3), at(36, side*42, wall-3), at(36, 0, wall+20), at(-46, 0, wall+20)]
        scene.quad(name, eave, RED, "weave", both=True)
        scene.beam(name, eave[0], eave[1], 2, 2.6, WHITE)
        for end in (-46, 36):
            scene.beam(name, at(end, side*42, wall-3), at(end, 0, wall+20), 2, 2.6, WHITE)
        scene.beam(name, at(45, side*45, floor+2), at(45, side*45, floor+24), 2.6, 2.6, WHITE, up=(1, 0, 0))
        scene.beam(name, at(20, side*45, floor+2), at(20, side*45, floor+24), 2.6, 2.6, WHITE, up=(1, 0, 0))
        for h in (13, 24):
            scene.beam(name, at(20, side*45, floor+h), at(45, side*45, floor+h), 2, 2.4, WHITE)
    for h in (13, 24):
        scene.beam(name, at(45, -45, floor+h), at(45, 45, floor+h), 2, 2.4, WHITE)
    # Gable, access ramp, rescue ring and flag.
    for end in (-36, 20):
        points = [at(end, -34, wall-1), at(end, 34, wall-1), at(end, 0, wall+18)]
        normal = unit(cross(sub(points[1], points[0]), sub(points[2], points[0])))
        for sign in (1, -1):
            scene.add(name, [add(p, mul(normal, .4*sign)) for p in points], [mul(normal, sign)]*3,
                      [uv("wood", .1, .1), uv("wood", .9, .1), uv("wood", .5, .9)], [(0, 1, 2)], WHITE)
    for row in range(14):
        t = row/14
        scene.beam(name, at(-50-88*t, 6, floor*(1-t)), at(-50-88*t, 34, floor*(1-t)), 5.6, 2, TIMBER)
    for side in (6, 34):
        scene.beam(name, at(-46, side, floor-2), at(-140, side, -4), 2.6, 4, WHITE)
    ring = [at(23.5, 9*math.cos(a), floor+13+9*math.sin(a)) for a in (math.tau*i/16 for i in range(17))]
    scene.lathe(name, ring, [2.3]*17, lambda p: WHITE if int((math.atan2(p[2]-z-floor-13, p[0]-x)/math.tau+1)*8) % 2 else RED, "plain", 7)
    mast = at(-36, -32, 0)
    scene.lathe(name, [(mast[0], mast[1], z+wall), (mast[0], mast[1], z+wall+52)], [1.1, .8], WHITE, "plain", 7)
    joints = [scene.joint(f"flag{i}", lambda t, i=i: (IDENTITY, (0, (1.2+i*1.5)*math.sin(4*t-i*1.35), .5*math.sin(2*t-i))))
              for i in range(4)]
    for i in range(4):
        a, b = (0 if i == 0 else joints[i-1]), joints[i]
        x0, x1 = mast[0]+.8+i*9, mast[0]+.8+(i+1)*9
        for low, high, tint in ((36, 43.5, YELLOW), (43.5, 51, RED)):
            corners = [(x0, mast[1], z+wall+low), (x1, mast[1], z+wall+low), (x1, mast[1], z+wall+high), (x0, mast[1], z+wall+high)]
            scene.quad(name, corners, tint, "weave", lambda p, a=a, b=b, m=(x0+x1)/2: {a if p[0] < m else b: 1}, both=True)


def surf(scene):
    """Lacy foam washing up the slope, and low crests rolling in behind it."""
    def ribbon(name, middle, width, z, phase, joint, step=10, gap=.25):
        previous = None
        for i in range(-HALF_WIDTH//step, HALF_WIDTH//step+1):
            x = i*step
            wander = 9*math.sin(x*.011+phase)+5*math.sin(x*.029+phase*2.3)+2.5*math.sin(x*.071+phase)
            body = .5+.5*math.sin(x*.017+phase*3)*math.sin(x*.043+phase)
            size = width*max(0, body-gap)/(1-gap)
            # Ragged edges: each side of the foam frays on its own.
            near, far = (.3+.5*noise(i, round(phase*10), k) for k in (1, 2))
            row = [(x, y, z(y)) for y in (middle+wander-size*near, middle+wander, middle+wander+size*far)]
            if previous:
                points = previous+row
                scene.add(name, points, [(0, 0, 1)]*6, [uv("plain", .5, .5)]*6,
                          [(0, 1, 3), (1, 4, 3), (1, 2, 4), (2, 5, 4)], (.84, .94, .95), joint)
            previous = row
    on_sand = lambda y: ground(0, y)+.7
    for i, (reach, phase, width) in enumerate(((20, 0, 9), (14, 2.4, 6))):
        # Quick run up the sand, slow slide back.
        wash = lambda t, r=reach, p=phase: (IDENTITY, (0, -r*(q := .5+.5*math.sin(t+p+.45*math.sin(t+p))), r*SLOPE*q))
        ribbon(f"wash{i}", WATERLINE+3+i*3, width, on_sand, phase, scene.joint(f"wash{i}", wash), gap=.08 if i == 0 else .3)
    for i in range(7):
        phase = i*2.1
        drift = lambda t, p=phase, r=10+i*3: (IDENTITY, (0, -r*math.sin(t+p), .8*math.sin(t+p+1)-.4))
        ribbon(f"crest{i}", WATERLINE+40+i*46+i*i*9, 7+i*1.4, lambda y: SEA+.9, phase, scene.joint(f"crest{i}", drift), 12, .46)


def sailboat(scene, number, x, y, scale):
    base = (x, y, SEA)
    bob = scene.joint(f"boat{number}", lambda t: tilt(base, 2*math.sin(t+number*2), 1.4*math.sin(2*t+number)))
    name, at = f"boat{number}", lambda p: (x+p[0]*scale, y+p[1]*scale, SEA+p[2]*scale)
    deck = [(-46, 9), (0, 13), (34, 9), (58, 0), (34, -9), (0, -13), (-46, -9)]
    keel = [(px*.82, py*.45) for px, py in deck]
    for i in range(7):
        j = (i+1) % 7
        scene.quad(name, [at((*keel[i], -3)), at((*keel[j], -3)), at((*deck[j], 12)), at((*deck[i], 12))], WHITE, "plain", bob, both=True)
    scene.add(name, [at((*p, 11)) for p in deck], [(0, 0, 1)]*7, [uv("wood", .5, .5)]*7, [(0, i, i+1) for i in range(1, 6)], TIMBER, bob)
    scene.lathe(name, [at((6, 0, 8)), at((6, 0, 150))], [1.3*scale, .7*scale], WHITE, "plain", 6, bob)
    main = (YELLOW, BLUE, RED)[number % 3]
    for points, tint in (([(3, 0, 24), (-48, 5, 24), (2, 0, 144)], WHITE), ([(9, 0, 132), (55, -5, 18), (10, -3, 22)], main)):
        points = [at(p) for p in points]
        normal = unit(cross(sub(points[1], points[0]), sub(points[2], points[0])))
        for sign in (1, -1):
            scene.add(name, [add(p, mul(normal, .3*sign)) for p in points], [mul(normal, sign)]*3,
                      [uv("weave", .1, .9), uv("weave", .9, .9), uv("weave", .1, .1)], [(0, 1, 2)], tint, bob)


def grass(scene, rng):
    """Marram tufts hold the dune faces."""
    placed = 0
    while placed < 105:
        x, y = rng.uniform(-1450, 1450), rng.uniform(-1100, 260)
        height = dune(x, y)
        if height < 7 or rng.random() > .75:
            continue
        placed += 1
        for blade in range(11):
            turn, size = rng.uniform(0, math.tau), rng.uniform(15, 30)
            lean = rng.uniform(.25, .75)*size
            foot = (x+rng.uniform(-4, 4), y+rng.uniform(-4, 4), height-2)
            along, side = (math.cos(turn), math.sin(turn), 0), (-math.sin(turn)*.55, math.cos(turn)*.55, 0)
            middle = add(foot, add(mul(along, lean*.35), (0, 0, size*.62)))
            tip = add(foot, add(mul(along, lean), (0, 0, size)))
            shade = rng.uniform(.8, 1.1)
            tint = tuple(min(1, (a+(b-a)*rng.random()*.7)*shade) for a, b in zip((.50, .56, .26), STRAW))
            # Lit like the sand around it, whichever way a blade faces.
            points = [sub(foot, side), add(foot, side), add(middle, side), sub(middle, side), tip]
            coords = [uv("plain", .5, .5)]*5
            facing = unit(cross(sub(points[1], points[0]), sub(points[3], points[0])))
            for sign in (1, -1):
                scene.add("grass", points, [unit(add(mul(facing, sign), (0, 0, .4)))]*5, coords,
                          [(0, 1, 2), (0, 2, 3), (3, 2, 4)], tint)


def buoys(scene):
    for i in range(-5, 6):
        x, y = i*230+40, 760+30*math.sin(i*1.7)
        bob = scene.joint(f"buoy{i+5}", lambda t, i=i: (IDENTITY, (0, 0, 1.6*math.sin(2*t+i*1.3))))
        scene.lathe("buoys", [(x, y, SEA+z) for z in (-6, -4, 0, 4, 7, 8.5)], [.1, 5, 7, 6, 3, .1], RED if i % 2 else YELLOW, "plain", 9, bob)


def plants():
    rng, result = random.Random(1964), Scene()
    for i, spec in enumerate(PALMS):
        palm(result, i, *spec, rng)
    grass(result, rng)
    return result


def props():
    rng, result = random.Random(1930), Scene()
    for i, spec in enumerate(UMBRELLAS):
        umbrella(result, i, *spec, rng)
    for i, spec in enumerate(BANNERS):
        banner(result, i, *spec)
    referee_stand(result)
    lifeguard_tower(result)
    surf(result)
    for i, spec in enumerate(BOATS):
        sailboat(result, i, *spec)
    buoys(result)
    return result


MODELS = dict(bv_plants=plants, bv_props=props)


def model(name):
    beach = MODELS[name]()
    frames = [Frame(f"breeze{i}", beach.pose(i)) for i in range(FRAMES)]
    return add_cull_bounds(Model(beach.joints, [merge(name, [SKIN], beach.parts)], frames, RATE))


PREPARED_SKIN = Path(__file__).resolve().parent / "resources/textures/bv_scenery.tga"


def _read_prepared_rgba(path, size):
    data = path.read_bytes()
    if len(data) < 18:
        return None
    width, height = struct.unpack_from("<HH", data, 12)
    if data[1] or data[2] != 2 or data[16] != 32 or (width, height) != (size, size):
        return None
    start = 18 + data[0]
    raw = data[start:start + size * size * 4]
    if len(raw) != size * size * 4:
        return None
    rows = [raw[y * size * 4:(y + 1) * size * 4] for y in range(size)]
    if not data[17] & 0x20:
        rows.reverse()
    if data[17] & 0x10:
        rows = [b"".join(row[x:x + 4] for x in range(len(row) - 4, -1, -4)) for row in rows]
    bgra = b"".join(rows)
    rgba = bytearray(bgra)
    rgba[0::4], rgba[2::4] = bgra[2::4], bgra[0::4]
    return bytes(rgba)


def skin():
    """Neutral surface detail; vertex colours tint it. Boards carry full colour."""
    if PREPARED_SKIN.is_file():
        rgba = _read_prepared_rgba(PREPARED_SKIN, SIZE)
        if rgba is not None:
            return rgba
    pixels = bytearray()
    word = "BEACH VOLLEY"
    strokes = {**STROKES, "V": (.80, [((.1, .9), (.38, .1), (.66, .9))]), "L": (.72, [((.1, .9), (.1, .1), (.6, .1))]),
               "Y": (.80, [((.1, .9), (.38, .5), (.66, .9)), ((.38, .5), (.38, .1))]), " ": (.45, [])}
    total = sum(strokes[c][0] for c in word)
    letters, left = [], -total/2
    for c in word:
        letters.append((left, *strokes[c]))
        left += strokes[c][0]
    for y in range(SIZE):
        for x in range(SIZE):
            grain = noise(x, y)
            if y < 160:
                # Court-side vinyl mesh board (120 x 27 units) with crisp framing & vinyl grain.
                along, up = (x-512)/1024*120/11, .5+(80-y)/160*27/11
                band = (x*120/1024+(y-80)*27/160*.5)
                color = (24, 86, 162) if band < 5 or band > 115 else (239, 241, 238)
                if 5 <= band < 8 or 112 < band <= 115:
                    color = (245, 194, 40)
                if letters[0][0]-.2 < along < left+.2 and -.2 < up < 1.2:
                    near = min((stroke_distance(along-start, up, lines) for start, width, lines in letters
                                if lines and start-.2 < along < start+width+.2), default=1)
                    ink = 1-smoothstep(.074, .112, near)
                    color = tuple(a+(b-a)*ink for a, b in zip(color, (16, 54, 112)))
                if y < 6 or y > 153:
                    color = (16, 54, 112)
                elif y in (6, 7, 152, 153):
                    color = tuple(c*.86 for c in color)
                vinyl = .982 + .018*(grain-.5) + .010*math.sin(x*1.1)*math.sin(y*1.1)
                color = tuple(c*vinyl for c in color)
            elif y < 416 and x < 256:
                # Sun-bleached coastal timber planks with organic wood grain, knots & plank seams.
                ly = y - 160
                plank_seam = 1.0 - .18*math.exp(-((x % 64) / 1.8)**2)
                knot = math.exp(-((x - 148)**2 / 140.0 + (ly - 110)**2 / 650.0))
                ring = math.sin(x*.22 + 2.4*math.sin(ly*.024) + 5.5*knot)
                fiber = math.sin(x*.75 + 1.2*math.sin(ly*.06)) + .7*(noise(x, ly//12)-.5)
                v = (224 + 14*ring + 8*fiber + 6*(grain-.5) - 18*knot) * plank_seam
                color = (v, v*.975, v*.945)
            elif y < 416 and x < 512:
                # Woven Sunbrella outdoor umbrella canvas with fine twill threads.
                lx, ly = x - 256, y - 160
                twill = 5.5*math.sin((lx + ly)*1.5708) + 3.0*math.sin((lx - ly)*0.785)
                v = 236 + twill + 6*(grain-.5)
                color = (v, v, v*.99)
            elif y < 416 and x < 768:
                # Palm frond leaflet with central woody midrib, parallel veins & natural taper.
                u, t = (x-512)/256, (y-160)/256
                dist = abs(u - .5)
                rib = math.exp(-((u-.5)*22)**2)
                vein = math.sin(dist*95 + t*16) * (1.0 - rib)
                blade_var = 14*math.sin(t*22 + dist*8)
                v = 198 + 40*rib + 12*vein + blade_var + 24*(1-t) + 9*(grain-.5)
                color = (v*.97, v, v*.88)
            elif y < 672 and x < 256 and y >= 416:
                # Organic coconut-palm trunk bark: irregular leaf-scar growth rings & fibrous fissures.
                ly = y - 416
                wobble = 2.4*math.sin(x*.055) + 1.4*math.sin(x*.13 + 1.7)
                ring_phase = ((ly + wobble) / 14.5) % 1.0
                ridge = (1.0 - smoothstep(0.0, 0.25, ring_phase)) * 0.5 + smoothstep(0.25, 0.85, ring_phase)
                fissure = math.sin(x*.42 + 2.8*noise(x//4, ly//10, 5))
                cracks = math.sin(x*1.15 + 3.5*noise(x//2, ly//6, 9))
                v = 158 + 56*ridge + 18*fissure + 10*cracks + 18*(grain-.5)
                color = (v, v*.955, v*.90)
            else:
                v = 246 + 5*(grain-.5)
                color = (v, v, v)
            pixels += bytes(max(0, min(255, round(c))) for c in color)+b"\xff"
    return bytes(pixels)


def footprints():
    """Boxes the props stand in: (name, low, high, blocks players)."""
    boxes = []
    for i, (x, y, height, lean) in enumerate(PALMS):
        boxes.append((f"palm{i}", (x-7, y-7, -8), (x+7, y+7, ground(x, y)+height*.7), True))
    for i, (x, y, style) in enumerate(UMBRELLAS):
        long, wide = (32, 40)
        dx, dy = (wide-7, long+4) if abs(x) < 500 else (long+4, wide-7)
        boxes.append((f"umbrella{i}", (x-dx, y-dy, -8), (x+dx, y+dy, 30), True))
    for i, (x, y, turn) in enumerate(BANNERS):
        dx, dy = (7, 60) if not turn else (60, 7)
        boxes.append((f"banner{i}", (x-dx, y-dy, -8), (x+dx, y+dy, 27), True))
    x, y = STAND
    boxes.append(("referee_stand", (x-15, y-20, -8), (x+15, y+13, 60), True))
    x, y = TOWER
    boxes.append(("lifeguard_tower", (x-48, y-48, -8), (x+48, y+48, 130), True))
    return boxes


def shade_brushes(brush, prism):
    """Simple solids matching each prop's outline, for baked shadows only."""
    result, wood = [], "bv_wood"
    for x, y, height, lean in PALMS:
        z, reach = ground(x, y), height*.24
        for i in range(6):
            t = (i+.5)/6
            cx, cy, cz = turned((reach*t*t, 0, height*t), lean, (x, y, z))
            result.append(brush((cx-3, cy-3, cz-height/12-1), (cx+3, cy+3, cz+height/12), wood))
        top = turned((reach, 0, height*.88), lean, (x, y, z))
        for i in range(14):
            # Each frond is a narrow kite.
            angle, length = lean+i*360/14, height*.38
            flat = lambda p: turned(p, angle, top)[:2]
            corners = [(*flat(p), 0) for p in ((2, -1, 0), (length*.45, -8, 0), (length, 0, 0), (length*.45, 8, 0))]
            result.append(prism([(a, b, top[2]+.5) for a, b, _ in corners], top[2]-1, wood, 1))
    for x, y, _ in UMBRELLAS:
        ring = [(x+42*math.cos(math.tau*i/8), y+42*math.sin(math.tau*i/8), ground(x, y)+66) for i in range(8)]
        result.append(prism(ring, ring[0][2]-2, wood, 1))
        result.append(brush((x-1, y-1, 0), (x+1, y+1, 64), wood))
    for name, low, high, _ in footprints():
        if name.startswith("banner"):
            wide = low[0]+20 < high[0]
            grow = (0, 5) if wide else (5, 0)
            result.append(brush((low[0]+grow[0], low[1]+grow[1], 0), (high[0]-grow[0], high[1]-grow[1], 27), wood))
    x, y = STAND
    result.append(brush((x-10, y-9, 55), (x+10, y+9, 60), wood))
    result.append(brush((x-10, y-11, 60), (x+10, y-9, 86), wood))
    for sx in (-12, 12):
        for sy in (-14, 10):
            result.append(brush((x+sx-1.5, y+sy-1.5, 0), (x+sx+1.5, y+sy+1.5, 58), wood))
    x, y = TOWER
    z = ground(x, y)
    result.append(brush((x-46, y-46, z+60), (x+46, y+46, z+64), wood))
    result.append(brush((x-32, y-36, z+64), (x+32, y+20, z+122), wood))
    result.append(brush((x-42, y-46, z+122), (x+42, y+36, z+128), wood))
    for sx in (-34, 34):
        for sy in (-34, 34):
            result.append(brush((x+sx-2, y+sy-2, z), (x+sx+2, y+sy+2, z+60), wood))
    return result


def generate_scenery(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    if PREPARED_SKIN.is_file():
        shutil.copyfile(PREPARED_SKIN, directory/"bv_scenery.tga")
    else:
        write_tga(directory/"bv_scenery.tga", SIZE, SIZE, skin())
    return {name: export(model(name), directory/f"{name}.iqm", directory.parent,
                         dict(frames=FRAMES, triangle_budget=60000), poses=6) for name in MODELS}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("dist/beachvolley/progs"))
    for name, report in generate_scenery(parser.parse_args().output).items():
        print(f"{name}: {report['joints']} joints, {report['triangles']} triangles, "
              f"{report['vertices']} vertices, {report['bytes']/1e6:.1f} MB")
