#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 timbergeron
"""Build a regulation-sized beach net to match professional tour equipment.

Proportions, rigging and wear follow match footage of the 2025 tour: slack
knotted cords between white vinyl tapes, laced end tapes, striped antennas and
slim posts inside red pillow pads.
"""

import argparse
import math
import shutil
import struct
from dataclasses import dataclass, field
from pathlib import Path

import net_print
from ball_print import coverage
from kit_texture import over, smoothstep
from player_assets import iqm_harness

iqm_harness()
from iqmharness.format import Frame, Joint, Mesh, Model
from iqmharness.materials import write_tga
from iqmharness.math3 import IDENTITY, REST
from iqmharness.quality import export
from iqmharness.skin import add_cull_bounds, merge


METRE = 32
TOP = 2.43 * METRE
BOTTOM = TOP - METRE
HALF_LENGTH = 8.5 * METRE / 2
HALF_COURT = 4 * METRE
POST_Y = HALF_COURT + METRE
POST_HEIGHT = 2.55 * METRE
POST_RADIUS = 1.8  # A round stand-in for the 10 cm square post in collisions.
ANTENNA_X = 0.24
ANTENNA_Y = HALF_COURT + 0.16
ANTENNA_RADIUS = 0.005 * METRE
ANTENNA_TOP = TOP + 0.8 * METRE
BAND = 0.075 * METRE
SIDE_BAND = 0.05 * METRE
CORD_RADIUS = 0.0021 * METRE
CELL = 0.1 * METRE
COLUMNS = 86
# Nine cords cross between the tapes; none of them runs along a tape's edge.
ROWS = tuple(TOP - BAND - (0.03 + 0.0975 * i) * METRE for i in range(9))
PAD_TOP = 2.0 * METRE
# Collision shape of a pad: a convex outline of (away from the court, height)
# points, rounded by PAD_RADIUS. physics.qc holds the same numbers.
PAD_RADIUS = 4.1
PAD_OUTLINE = ((-2, 4.1), (1.2, 4.1), (3.1, 14), (4.3, 28), (3.4, 46), (0.8, 59.9), (-1.8, 59.9), (-2.7, 28))
WRAP = (2.11 * METRE, 2.29 * METRE)
# The wrap's collision capsule: radius, then the heights of its two ends.
WRAP_CAPSULE = (3.5, 70, 70.8)
TEXTURE_SIZE = 1024
SHADER = "progs/bv_net"
# Six decay poses for each of three impact locations, from either side.
PULSE = (0.7, 1.0, 0.25, -0.28, 0.12, 0.0)
FRAME_COUNT = 1 + 3 * 2 * len(PULSE)
FLEX = 2.4  # Peak travel of the cloth at an impact, in units.
CORD_SIDES = 5
REGIONS = {"padding": (0, 0, 480, 480), "canvas": (512, 0, 1024, 128),
           "vbtv": (512, 128, 1024, 256), "fivb": (512, 256, 768, 384), "tour": (768, 256, 1024, 384),
           "mikasa": (512, 384, 896, 512), "webbing": (896, 384, 1024, 512),
           "sign": (0, 512, 384, 704), "rope": (384, 512, 512, 704), "yellow": (512, 512, 640, 768),
           "cord": (640, 512, 896, 768), "metal": (896, 512, 1024, 640), "black": (896, 640, 1024, 768),
           "vinyl": (0, 704, 256, 960), "post": (256, 704, 512, 960), "foam": (0, 960, 512, 1024),
           "red": (512, 768, 768, 960), "white": (768, 768, 1024, 960)}
# Texels sampled around the middle of a region by parts a few millimetres wide.
FOOTPRINTS = {"cord": (8, 32), "rope": (16, 48), "metal": (32, 32), "black": (32, 32),
              "red": (32, 32), "white": (32, 32), "foam": (32, 16), "yellow": (64, 128)}
# Texels repeated around parts that use their whole region. Wide margins keep
# the red pad out of the white tapes when a distant net uses small mip levels.
MARGINS = {"canvas": (32, 12), **dict.fromkeys(("padding", "webbing", *net_print.STICKERS), (12, 12))}
# Stickers read left to right on both faces: name and place from the left end.
TOP_STICKERS = (("vbtv", -2.4), ("mikasa", -0.8), ("vbtv", 0.8), ("mikasa", 2.4))
BOTTOM_STICKERS = (("tour", -2.4), ("tour", -0.8), ("fivb", 0), ("tour", 0.8), ("tour", 2.4))


def add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def mul(a, scale):
    return tuple(x * scale for x in a)


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def unit(a):
    return mul(a, 1 / math.sqrt(dot(a, a)))


def uv(material, u, v):
    x0, y0, x1, y1 = REGIONS[material]
    # Thin rods need a small texel footprint. Spreading half the atlas over
    # a millimetre-scale cord chooses distant mip levels that average other
    # materials into it, making the far net flicker pale. Sample an interior
    # patch so filtering stays inside the intended material at playing range.
    if material in FOOTPRINTS:
        width, height = FOOTPRINTS[material]
        return (((x0 + x1) / 2 + (u - 0.5) * width) / TEXTURE_SIZE,
                ((y0 + y1) / 2 + (v - 0.5) * height) / TEXTURE_SIZE)
    # Insets prevent filtering from pulling another material into an edge.
    across, down = MARGINS.get(material, (2, 2))
    return ((x0 + across + u * (x1 - x0 - 2 * across)) / TEXTURE_SIZE,
            (y0 + down + v * (y1 - y0 - 2 * down)) / TEXTURE_SIZE)


@dataclass
class Surface:
    name: str
    vertices: list = field(default_factory=list)
    normals: list = field(default_factory=list)
    coords: list = field(default_factory=list)
    moving: list = field(default_factory=list)
    triangles: list = field(default_factory=list)


class Assembly:
    def __init__(self):
        self.surfaces = []
        self.parts = {}

    def append(self, name, vertices, normals, coords, triangles, moving=False):
        surface = self.parts.get(name)
        if surface is None:
            surface = Surface(f"{name}_{sum(s.name.startswith(name + '_') for s in self.surfaces)}")
            self.surfaces.append(surface)
            self.parts[name] = surface
        offset = len(surface.vertices)
        surface.vertices.extend(vertices)
        surface.normals.extend(normals)
        surface.coords.extend(coords)
        surface.moving.extend([moving] * len(vertices))
        for a, b, c in triangles:
            # Quake alias models use clockwise outward faces.
            face_normal = cross(sub(vertices[b], vertices[a]), sub(vertices[c], vertices[a]))
            average = add(add(normals[a], normals[b]), normals[c])
            if dot(face_normal, average) > 0:
                b, c = c, b
            surface.triangles.append((offset + a, offset + b, offset + c))

    def tube(self, name, points, radius, material, sides=8, moving=False, caps=False):
        # One radius for the whole length, or one per point for knots.
        radii = radius if isinstance(radius, (list, tuple)) else [radius] * len(points)
        vertices, normals, coords, triangles = [], [], [], []
        for i, point in enumerate(points):
            tangent = unit(sub(points[min(i + 1, len(points) - 1)], points[max(0, i - 1)]))
            reference = (0, 0, 1) if abs(tangent[2]) < 0.9 else (1, 0, 0)
            u = unit(cross(tangent, reference))
            v = cross(tangent, u)
            for j in range(sides + 1):
                angle = math.tau * j / sides
                normal = add(mul(u, math.cos(angle)), mul(v, math.sin(angle)))
                vertices.append(add(point, mul(normal, radii[i])))
                normals.append(normal)
                coords.append(uv(material, j / sides, i % 2))
        for i in range(len(points) - 1):
            for j in range(sides):
                a = i * (sides + 1) + j
                b = a + sides + 1
                triangles.extend(((a, b, a + 1), (a + 1, b, b + 1)))
        if caps:
            for end in (0, len(points) - 1):
                normal = unit(sub(points[end], points[1 if end == 0 else -2]))
                centre = len(vertices)
                vertices.append(points[end])
                normals.append(normal)
                coords.append(uv(material, 0.5, 0.5))
                for j in range(sides + 1):
                    vertices.append(vertices[end * (sides + 1) + j])
                    normals.append(normal)
                    coords.append(uv(material, 0.5, 0.5))
                triangles.extend((centre, centre + j + 1, centre + j + 2) for j in range(sides))
        self.append(name, vertices, normals, coords, triangles, moving)

    def surface(self, name, position, us, vs, coord, outward, moving=False):
        """A smooth sheet through position(u, v), lit on the side outward(point) faces."""
        vertices, normals, coords, triangles = [], [], [], []
        step = 1e-3
        for v in vs:
            for u in us:
                point = position(u, v)
                along = sub(position(u + step, v), position(u - step, v))
                up = sub(position(u, v + step), position(u, v - step))
                normal = unit(cross(along, up))
                vertices.append(point)
                normals.append(normal if dot(normal, outward(point)) > 0 else mul(normal, -1))
                coords.append(coord(u, v))
        width = len(us)
        for i in range(len(vs) - 1):
            for j in range(width - 1):
                a = i * width + j
                b = a + width
                triangles.extend(((a, b, a + 1), (a + 1, b, b + 1)))
        self.append(name, vertices, normals, coords, triangles, moving)

    def extrude(self, name, section, stations, coord, moving=False):
        """Run a closed (x, z) section along Y; coord(station, x, z) maps it."""
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(section, section[1:] + section[:1]))
        vertices, normals, coords, triangles = [], [], [], []
        sides = len(section)
        for i, y in enumerate(stations):
            for j, (x, z) in enumerate(section):
                before, after = section[j - 1], section[(j + 1) % sides]
                run = unit((after[0] - before[0], 0, after[1] - before[1]))
                vertices.append((x, y, z))
                normals.append((run[2], 0, -run[0]) if area > 0 else (-run[2], 0, run[0]))
                coords.append(coord(i, x, z))
        for i in range(len(stations) - 1):
            for j in range(sides):
                a, c = i * sides + j, i * sides + (j + 1) % sides
                triangles.extend(((a, a + sides, c), (c, a + sides, c + sides)))
        for end, facing in ((0, stations[0] - stations[-1]), (len(stations) - 1, stations[-1] - stations[0])):
            offset = len(vertices)
            for x, z in section:
                vertices.append((x, stations[end], z))
                normals.append((0, math.copysign(1, facing), 0))
                coords.append(coord(end, x, z))
            # The sections are thin strips folded back on themselves.
            for j in range(sides // 2 - 1):
                a, b, c, d = j, j + 1, sides - 2 - j, sides - 1 - j
                triangles.extend(((offset + a, offset + b, offset + c), (offset + a, offset + c, offset + d)))
        self.append(name, vertices, normals, coords, triangles, moving)

    def webbing(self, y, low, high, width, depth):
        """A flat upright strap sewn over both tapes."""
        bevel = 0.06
        half = width / 2
        section = ((depth, half - bevel), (depth, bevel - half), (depth - bevel, -half), (bevel - depth, -half),
                   (-depth, bevel - half), (-depth, half - bevel), (bevel - depth, half), (depth - bevel, half))
        steps = 14
        vertices, normals, coords, triangles = [], [], [], []
        for i in range(steps + 1):
            z = low + (high - low) * i / steps
            for x, across in section:
                vertices.append((x, y + across, z))
                normals.append((math.copysign(1, x), 0, 0) if abs(x) == depth else
                               unit((x, math.copysign(depth, across), 0)))
                coords.append(uv("webbing", across / width + 0.5, i % 2))
        for i in range(steps):
            for j in range(8):
                a, c = i * 8 + j, i * 8 + (j + 1) % 8
                triangles.extend(((a, a + 8, c), (c, a + 8, c + 8)))
        for end, facing in ((0, -1), (steps, 1)):
            offset = len(vertices)
            for j in range(8):
                vertices.append(vertices[end * 8 + j])
                normals.append((0, 0, facing))
                coords.append(coords[end * 8 + j])
            triangles.extend((offset, offset + j, offset + j + 1) for j in range(1, 7))
        self.append("webbing", vertices, normals, coords, triangles, moving=True)

    def torus(self, name, centre, axis, major, minor, material="metal", rings=32, sides=12):
        axis = unit(axis)
        u = unit(cross(axis, (0, 0, 1) if abs(axis[2]) < 0.9 else (1, 0, 0)))
        v = cross(axis, u)
        vertices, normals, coords, triangles = [], [], [], []
        for i in range(rings + 1):
            radial = add(mul(u, math.cos(math.tau * i / rings)), mul(v, math.sin(math.tau * i / rings)))
            for j in range(sides + 1):
                angle = math.tau * j / sides
                normal = add(mul(radial, math.cos(angle)), mul(axis, math.sin(angle)))
                vertices.append(add(centre, add(mul(radial, major), mul(normal, minor))))
                normals.append(normal)
                coords.append(uv(material, j / sides, i / rings))
        for i in range(rings):
            for j in range(sides):
                a = i * (sides + 1) + j
                b = a + sides + 1
                triangles.extend(((a, b, a + 1), (a + 1, b, b + 1)))
        self.append(name, vertices, normals, coords, triangles)


def scatter(*key):
    """A repeatable value from -1 to 1 for slack and wear."""
    value = 2166136261
    for part in key:
        value = ((value ^ (part + 1009)) * 16777619) & 0xffffffff
        value ^= value >> 15
    return value / 0x7fffffff - 1


def knot(column, row):
    """Where two cords are tied: near the regular grid, never quite on it."""
    return (0, -HALF_LENGTH + column * CELL + 0.13 * scatter(column, row, 1),
            ROWS[row] + 0.07 * scatter(column, row, 2) + 0.05 * math.sin(column * 0.37 + row))


def cords(mesh):
    swell = [CORD_RADIUS, CORD_RADIUS * 1.75, CORD_RADIUS]
    low, high = BOTTOM + BAND, TOP - BAND
    # The outermost cords run inside the end tapes.
    for column in range(1, COLUMNS - 1):
        y = -HALF_LENGTH + column * CELL
        # Loose tails tuck into the tapes at a slant.
        points, radii = [(0, y + 0.2 * scatter(column, 20), high + 0.2)], [CORD_RADIUS]
        for row in range(len(ROWS)):
            x, ky, kz = knot(column, row)
            if row:
                before = points[-1]
                slack = 0.1 * scatter(column, row, 3)
                points.append((0.03 * scatter(column, row, 4), (before[1] + ky) / 2 + slack, (before[2] + kz) / 2))
                radii.append(CORD_RADIUS)
            points += [(x, ky, kz + 0.17), (x, ky, kz), (x, ky, kz - 0.17)]
            radii += swell
        points.append((0, y + 0.24 * scatter(column, 21), low - 0.2))
        radii.append(CORD_RADIUS)
        mesh.tube("vertical_cords", points, radii, "cord", sides=CORD_SIDES, moving=True)
    for row in range(len(ROWS)):
        points = []
        for column in range(COLUMNS):
            here = knot(column, row)
            if column:
                before = points[-1]
                sag = 0.05 + 0.06 * abs(scatter(column, row, 5))
                points.append((0.03 * scatter(column, row, 6), (before[1] + here[1]) / 2, (before[2] + here[2]) / 2 - sag))
            points.append(here)
        points[0] = (0, -HALF_LENGTH + 0.2, points[0][2])
        points[-1] = (0, HALF_LENGTH - 0.2, points[-1][2])
        mesh.tube("horizontal_cords", points, CORD_RADIUS, "cord", sides=4, moving=True)


# Half of the tape's cross-section, from its open edge to the roll over the
# cable: distance from the net's plane, then height above the open edge.
TAPE = ((0.03, 0), (0.1, 0.05), (0.1, 1.72), (0.125, 1.88), (0.165, 2.08), (0.15, 2.26), (0.08, 2.37))


def tapes(mesh):
    # Four cells of cloth per tile, mirrored end to end so it never jumps.
    marks = [*range(0, COLUMNS - 1, 4), COLUMNS - 1]
    stations = [-HALF_LENGTH + i * CELL for i in marks]
    for base, sense, stickers in ((TOP - BAND, 1, TOP_STICKERS), (BOTTOM + BAND, -1, BOTTOM_STICKERS)):
        rolled = base + sense * BAND
        front = [(x, base + sense * z) for x, z in TAPE] + [(0.02, rolled)]
        section = front + [(-x, z) for x, z in reversed(front)]
        mesh.extrude("horizontal_bands", section, stations, lambda i, x, z, b=base: uv(
            "canvas", abs((marks[i] + 4) % 8 - 4) / 4, 1 - abs(z - b) / BAND))
        for face in (-1, 1):
            for index, (name, place) in enumerate(stickers):
                sticker(mesh, name, place * METRE, base, sense, face, curl=name == "tour" and index % 2 == 0)


def sticker(mesh, name, place, base, sense, face, curl):
    """Vinyl that follows the tape and its roll; old ones lift at a corner."""
    width = net_print.STICKERS[name][0] / 100 * METRE
    profile = sorted((base + sense * z, x) for x, z in TAPE)
    low, high = profile[0][0], profile[-1][0]

    def position(u, v):
        z = low + (high - low) * v
        for (z0, x0), (z1, x1) in zip(profile, profile[1:]):
            if z <= z1 or (z1, x1) == profile[-1]:
                x = x0 + (x1 - x0) * (z - z0) / (z1 - z0)
                break
        lift = max(0, 0.35 - u + (v - 1) * 0.6) if curl else 0
        # From -X, +Y is on the viewer's left.
        return face * (x + 0.02 + 2.2 * lift * lift), face * (place + (u - 0.5) * width), z

    us = [i / 8 for i in range(9)] if curl else [0, 1]
    vs = [(z - low) / (high - low) for z, _ in profile]
    mesh.surface("stickers", position, us, vs, lambda u, v: uv(name, u, 1 - v), lambda p: (face, 0, 0))


def rounded(angle, halves, power):
    """Radius of a squared-off ellipse; halves are +side, -side and across."""
    c, s = math.cos(angle), math.sin(angle)
    return (abs(c / halves[0 if c > 0 else 1]) ** power + abs(s / halves[2]) ** power) ** (-1 / power)


def opening(height):
    """Half-width in metres of the eye cut in a pad for the lower ropes."""
    t = (height - 1.29) / 0.2
    return 0.024 * math.sin(math.pi * t) ** 0.8 if 0 < t < 1 else 0


def pad_radius(angle, height):
    """The pad in metres. Angle 0 faces the net, where its two halves meet."""
    t = height / 2.0
    belly = math.sin(math.pi * min(1, max(0, t)) ** 0.9)
    radius = rounded(angle, (0.185 + 0.03 * belly, 0.13 + 0.135 * belly, 0.105 + 0.032 * belly), 2.5)
    seam = math.exp(-(angle / 0.13) ** 2)
    folds = (math.sin(5 * angle + 9 * height) * math.sin(3.1 * height + 2 * angle)
             + 0.5 * math.sin(9 * angle - 17 * height))
    return radius - seam * (0.012 + 0.9 * opening(height)) + 0.005 * folds * (1 - seam)


def pad(mesh, side):
    centre = side * POST_Y

    def around(angle, height, radius):
        # Angle 0 points along the net toward the court.
        return (radius * METRE * math.sin(angle), centre - side * radius * METRE * math.cos(angle), height * METRE)

    def position(s, height):
        angle = math.pi * (0.35 * s + 0.65 * s ** 3)
        # Both halves stand proud of the seam along the open top.
        crest = 1 + 0.02 * smoothstep(1.7, 2, height) * (abs(math.sin(angle)) - 0.6 * math.exp(-(angle / 0.2) ** 2))
        # The hems tuck in at either end.
        tuck = 1 - 0.1 * smoothstep(1.955, 2, height) - 0.08 * smoothstep(0.075, 0.02, height)
        return around(angle, height * crest, pad_radius(angle, height) * tuck)

    us = [i / 18 - 1 for i in range(37)]
    vs = [0.02, 0.045, 0.08] + [0.16 + i * 0.1 for i in range(11)] + [1.22, 1.27, 1.3, 1.34, 1.39, 1.44, 1.48, 1.52,
          1.6, 1.7, 1.8, 1.88, 1.94, 1.97, 1.985, 2.0]
    axis = lambda p: (p[0], p[1] - centre, 0)
    mesh.surface("padding", position, us, vs, lambda s, h: uv(
        "padding", 0.5 + (0.35 * s + 0.65 * s ** 3) / 2, 1 - h / 2), axis)
    # Foam closes the gap between the cover and the post at either end.
    for height, inner in ((2.0, 1.97), (0.02, 0.03)):
        mesh.surface("pad_foam", lambda s, t: tuple(
            a + (b - a) * t for a, b in zip(position(s, height), around(math.pi * (0.35 * s + 0.65 * s ** 3), inner, 0.03))),
            us, [0, 1], lambda s, t: uv("foam", (s + 1) / 2, t), lambda p, z=height: (0, 0, z - 1))


def ring(mesh, name, centre, halves, power, levels, material, sides=32, caps=True):
    """An upright rounded-square sleeve; levels are (height, scale) pairs."""
    def position(turn, level):
        index = min(len(levels) - 2, max(0, int(level)))
        (z0, k0), (z1, k1) = levels[index], levels[index + 1]
        t = level - index
        angle = math.tau * turn
        radius = rounded(angle, halves, power) * (k0 + (k1 - k0) * t)
        return radius * math.sin(angle), centre - radius * math.cos(angle), z0 + (z1 - z0) * t
    low, high = levels[0][0], levels[-1][0]
    turns = [i / sides for i in range(sides + 1)]
    mesh.surface(name, position, turns, range(len(levels)), lambda u, i: uv(
        material, u, 1 - (levels[round(i)][0] - low) / (high - low)), lambda p: (p[0], p[1] - centre, 0))
    if caps:
        for level, z in ((0, low), (len(levels) - 1, high)):
            rim = [position(turn, level) for turn in turns]
            mesh.append(name, [(0, centre, z)] + rim, [(0, 0, math.copysign(1, z - (low + high) / 2))] * (len(rim) + 1),
                        [uv(material, 0.5, 0.5)] * (len(rim) + 1), [(0, i + 1, i + 2) for i in range(sides)])


def box(mesh, name, low, high, material):
    for axis in range(3):
        for value, facing in ((low[axis], -1), (high[axis], 1)):
            a, b = [i for i in range(3) if i != axis]
            corners = []
            for s, t in ((0, 0), (1, 0), (1, 1), (0, 1)):
                point = [0, 0, 0]
                point[axis] = value
                point[a], point[b] = (low[a], high[a])[s], (low[b], high[b])[t]
                corners.append(tuple(point))
            normal = tuple(facing if i == axis else 0 for i in range(3))
            mesh.append(name, corners, [normal] * 4, [uv(material, s, t) for s, t in ((0, 0), (1, 0), (1, 1), (0, 1))],
                        [(0, 1, 2), (0, 2, 3)])


def post(mesh, side):
    centre, half = side * POST_Y, 0.05 * METRE
    net = lambda distance: centre - side * distance
    ring(mesh, "posts", centre, (half, half, half), 7, ((0, 1), (POST_HEIGHT - 0.3, 1), (POST_HEIGHT - 0.08, 0.95),
                                                       (POST_HEIGHT, 0.82)), "post")
    pad(mesh, side)
    low, high = WRAP
    ring(mesh, "wraps", centre, (0.118 * METRE, 0.118 * METRE, 0.1 * METRE), 4.5,
         ((low, 0.88), (low + 0.35, 0.93), (low + 3, 0.97), (high - 0.3, 1.0), (high, 0.96)), "vinyl", sides=40)
    # The height adjuster rides on one face, above the upper wrap.
    rail = -side
    box(mesh, "adjusters", (min(rail * half, rail * 2.7), centre - 0.62, high - 1.6),
        (max(rail * half, rail * 2.7), centre + 0.62, TOP + 1.5), "metal")

    # The upper cord doubles back from the net and is lashed around the post.
    lash = TOP - 1.35
    winding = []
    for i in range(3 * 16 + 1):
        angle = math.tau * i / 16
        radius = rounded(angle, (half, half, half), 5) + 0.16
        winding.append((radius * math.sin(angle), centre - side * radius * math.cos(angle),
                        lash + 0.29 * i / 16 + 0.1 * math.sin(angle * 0.5)))
    mesh.tube("ropes", winding, 0.15, "rope", sides=6, caps=True)
    corner = side * (HALF_LENGTH - 0.35)
    for x, start, end in ((0.16, TOP - 0.5, lash + 0.72), (-0.16, TOP - 1.7, lash)):
        middle = ((side * HALF_LENGTH + net(half)) / 2, (start + end) / 2 - 0.08)
        mesh.tube("ropes", [(x, corner, start), (x, *middle), (x * 0.5, net(half + 0.1), end)], 0.13, "rope", sides=6, caps=True)
    # A bight of the same rope holds the corner of the net.
    mesh.torus("ropes", (0, side * (HALF_LENGTH - 0.1), TOP - 1.1), (1, 0, 0), 0.62, 0.14, "rope", rings=16, sides=6)
    # Cam cleat with a loop of spare rope hung over it.
    for face in (-1, 1):
        if face == rail:
            continue
        x = face * (half + 0.2)
        box(mesh, "cleats", (min(face * half, face * (half + 0.45)), centre - 0.5, lash - 1.95),
            (max(face * half, face * (half + 0.45)), centre + 0.5, lash - 0.75), "black")
        loop = [(x + face * 0.3 * math.sin(math.pi * i / 12), centre + 0.75 * math.cos(math.pi * i / 12),
                 lash - 0.1 - 2.25 * math.sin(math.pi * i / 12)) for i in range(13)]
        mesh.tube("ropes", loop, 0.14, "rope", sides=6, caps=True)

    # Two lower ropes disappear through the eye in the pad.
    for x, start, end in ((0.12, BOTTOM + 1.5, 1.425 * METRE), (-0.12, BOTTOM + 0.5, 1.385 * METRE)):
        mesh.tube("ropes", [(x, corner, start), (x, net(4), end)], 0.13, "rope", sides=6, caps=True)
    flag(mesh, side)
    sign(mesh, side, centre)
    # A loose tie hangs from the wrap.
    mesh.tube("ropes", [(1.2, net(3.7), low + 0.25), (1.5, net(4.0), low - 0.25), (1.4, net(4.1), low - 0.9)],
              0.06, "rope", sides=5, caps=True)


def flag(mesh, side):
    """A folded yellow strap over the lower ropes keeps players off them."""
    y = side * (HALF_LENGTH + 2.4)
    hang = [(0.62, 42.5), (0.5, 44.4), (0.4, 46.2), (0.3, 47.5), (0.12, 47.95), (-0.12, 47.95), (-0.3, 47.5),
            (-0.38, 46.2), (-0.36, 44.6), (-0.3, 43.4)]
    inner = [(0.52, 42.5), (0.4, 44.4), (0.3, 46.2), (0.2, 47.4), (0.07, 47.82), (-0.07, 47.82), (-0.2, 47.4),
             (-0.28, 46.2), (-0.26, 44.6), (-0.2, 43.4)]
    # A slit splits it into two tails of unequal width.
    for low, high in ((-2.1, 0.35), (0.45, 2.1)):
        stations = [y + low, y + high]
        mesh.extrude("flags", hang + inner[::-1], stations, lambda i, x, z: uv("yellow", i, (48 - z) / 5.6))


def sign(mesh, side, centre):
    """The printed board tied between the end of the net and the post."""
    width, height = (METRE * size / 100 for size in net_print.STICKERS["sign"])
    near, top = HALF_LENGTH + 0.35, 2.36 * METRE
    middle = side * (near + width / 2)
    for face in (-1, 1):
        mesh.surface("signs", lambda u, v: (face * 0.05 + 0.22 * math.sin(math.pi * u), middle + face * (u - 0.5) * width,
                                            top - height * (1 - v)),
                     [i / 6 for i in range(7)], [0, 1], lambda u, v: uv("sign", u, 1 - v), lambda p: (face, 0, 0))
    far = side * (near + width - 0.25)
    for start, end in (((0, far, top - 0.2), (0.3, centre - side * 1.6, TOP - 1.2)),
                       ((0, far, top - height + 0.25), (0.9, centre - side * 3.6, WRAP[0] + 0.4)),
                       ((0, side * (near + 0.25), top - 0.2), (0, side * (HALF_LENGTH - 0.3), TOP - 1.9)),
                       ((0, side * (near + 0.25), top - height + 0.25), (0, side * (HALF_LENGTH - 0.8), top - height + 0.1))):
        mesh.tube("ropes", [start, end], 0.055, "rope", sides=5)


def antenna(mesh, side):
    """Striped from end to end: white above the tape, red below it and at the tip."""
    # Opposite faces of the net carry the two antenna rods.
    x, y = side * ANTENNA_X, side * ANTENNA_Y
    stripes = round((ANTENNA_TOP - BOTTOM) / CELL)
    for stripe in range(stripes):
        z = ANTENNA_TOP - stripe * CELL
        mesh.tube("antenna_stripes", [(x, y, z - CELL), (x, y, z)], ANTENNA_RADIUS,
                  "red" if stripe % 2 == 0 else "white", sides=16, caps=stripe in (0, stripes - 1))
    for z, reach, thick, material in ((TOP - 0.12, 0.07, 0.11, "red"), (TOP + 0.75, 0.03, 0.08, "white"),
                                      (TOP - BAND - 0.35, 0.05, 0.05, "rope"), (BOTTOM + 0.35, 0.06, 0.08, "rope"),
                                      (BOTTOM + BAND + 0.3, 0.05, 0.05, "rope")):
        mesh.torus("antenna_ties", (x, y, z), (0, 0, 1), ANTENNA_RADIUS + reach, thick, material, rings=16, sides=6)


def net_mesh():
    mesh = Assembly()
    cords(mesh)
    tapes(mesh)
    for side in (-1, 1):
        # Side bands lie inside the court edge; antennas sit at their outer edge.
        mesh.webbing(side * (HALF_COURT - SIDE_BAND / 2), BOTTOM - 0.22, TOP + 0.02, SIDE_BAND, 0.21)
        inner = HALF_LENGTH - SIDE_BAND
        mesh.webbing(side * (HALF_LENGTH - SIDE_BAND / 2 + 0.02), BOTTOM, TOP + 0.02, SIDE_BAND, 0.21)
        # Each cross cord is laced a third of the way over the end tape.
        for z in (*ROWS, BOTTOM + 1.2, TOP - 1.2):
            for face in (-1, 1):
                mesh.tube("lacing", [(face * 0.1, side * (inner - 0.12), z), (face * 0.235, side * (inner + 0.05), z),
                                     (face * 0.235, side * (inner + 0.42), z), (face * 0.235, side * (inner + 0.5), z),
                                     (face * 0.235, side * (inner + 0.58), z)],
                          [CORD_RADIUS, CORD_RADIUS, CORD_RADIUS, CORD_RADIUS * 1.9, CORD_RADIUS], "cord",
                          sides=CORD_SIDES, moving=True)
        antenna(mesh, side)
        post(mesh, side)
    return mesh


def sway(vertex, moving):
    """How strongly each impact region moves a vertex, from 0 to 1."""
    if not moving:
        return 0, 0, 0
    y, z = vertex[1], vertex[2]
    # The cables hold both tapes still; only the mesh between them gives.
    vertical = math.sin(math.pi * max(0, min(1, (z - BOTTOM - BAND) / (TOP - BOTTOM - 2 * BAND))))
    return tuple(math.exp(-((y - centre) / 62) ** 2) * vertical for centre in (-90, 0, 90))


def net_model():
    """One joint per impact region slides along X; skin weights shape the bulge."""
    joints = [Joint("frame")] + [Joint(f"impact_{name}", 0) for name in ("right", "middle", "left")]
    parts = []
    for part in net_mesh().surfaces:
        weights = []
        for vertex, moving in zip(part.vertices, part.moving):
            # Halved weights and doubled travel keep overlapping regions below 1.
            regions = [w / 2 for w in sway(vertex, moving)]
            entry = {0: 1 - sum(regions), **{i + 1: w for i, w in enumerate(regions)}}
            weights.append({joint: w for joint, w in entry.items() if w > 0.002})
        parts.append(Mesh(part.name, [SHADER], part.vertices, part.normals, part.coords, weights, part.triangles))
    frames = []
    for frame in range(FRAME_COUNT):
        travel = [0, 0, 0]
        if frame:
            group, phase = divmod(frame - 1, len(PULSE))
            region, direction = divmod(group, 2)
            travel[region] = 2 * FLEX * PULSE[phase] * (1 if direction == 0 else -1)
        frames.append(Frame(f"net{frame}", [REST] + [(IDENTITY, (x, 0, 0)) for x in travel]))
    return add_cull_bounds(Model(joints, [merge("net", [SHADER], parts)], frames, 12.5))


def noise(x, y, size, seed=0):
    """Smooth value noise from -1 to 1 over cells of the given size."""
    x, y = x / size, y / size
    i, j = math.floor(x), math.floor(y)
    s, t = smoothstep(0, 1, x - i), smoothstep(0, 1, y - j)
    a, b, c, d = (scatter(i + p, j + q, seed) for q in (0, 1) for p in (0, 1))
    return (a + (b - a) * s) * (1 - t) + (c + (d - c) * s) * t


def shade(colour, tone):
    return tuple(c * tone for c in colour)


RED, FOAM, INK = (152, 14, 32), (228, 206, 208), (24, 22, 24)
VINYL, BLUE, YELLOW = (224, 224, 217), (18, 42, 134), (246, 217, 100)


def pad_colour(x, y):
    """Glossy red vinyl in two halves, meeting over white foam on the net side."""
    angle = (x + 0.5 - 240) / 480 * math.tau
    height = 2 * (1 - (y + 0.5) / 480)
    across = angle * 0.2  # Metres from the seam.
    # Long soft creases pull diagonally toward the ropes.
    pull = abs(across) + 0.35 * abs(height - 1.4)
    crease = noise(x * 1.1 + y * 0.6, y * 0.5, 62, 1) * 0.65 + noise(pull * 700, x * 0.2, 44, 2) * 0.35
    colour = shade(RED, 1 + 0.13 * crease + 0.02 * noise(x, y, 5, 3))
    # The right-hand half folds over in a deep curve that ends at the rope eye.
    if 1.5 < height < 1.98:
        fold = 0.11 * ((height - 1.5) / 0.48) ** 0.6
        colour = shade(colour, 1 - 0.3 * math.exp(-((across - fold) / 0.006) ** 2) + 0.12 * math.exp(-((across - fold + 0.012) / 0.008) ** 2))
    # Stitched hems.
    for hem in (0.045, 1.965):
        colour = shade(colour, 1 - 0.22 * math.exp(-((height - hem) / 0.005) ** 2))
    drift = 0.004 * math.sin(height * 7)
    gap = abs(across - drift)
    colour = shade(colour, 1 - 0.35 * math.exp(-(gap / 0.006) ** 2))
    foam = 0.0065 * smoothstep(1.58, 1.95, height) + 0.008 * smoothstep(0.85, 1.25, height) * (height < 1.5)
    if foam:
        colour = over(colour, FOAM, 1 - smoothstep(foam - 0.002, foam + 0.002, gap))
    eye = opening(height)
    if eye:
        colour = over(colour, FOAM, 1 - smoothstep(eye + 0.004, eye + 0.008, gap))
        dark = 1 - smoothstep(eye - 0.012, eye - 0.008, abs(across - drift + 0.006))
        colour = over(colour, (16, 13, 15), dark)
    # Maker's labels at the top and bottom of the seam.
    if (-0.052 < across < -0.014 and 1.975 < height) or (0.012 < across < 0.05 and height < 0.04):
        colour = over(YELLOW, (206, 60, 40), 0.7 * (noise(x, y, 4, 4) > 0.45))
    return colour


def tape_colour(x, y):
    """Coated white tape: the cords show faintly through it, and one edge is rolled."""
    v = y / 128
    tone = 1 + 0.018 * noise(x, y, 40, 5) + 0.02 * noise(x, y * 0.3, 11, 6) + 0.006 * noise(x, y, 2, 7)
    if v < 0.2:
        # Light catches the roll over the cable; a shadow sits beneath it.
        tone *= 1.045 - 0.05 * smoothstep(0.1, 0.2, v)
    else:
        tone *= 1 - 0.09 * math.exp(-((v - 0.215) / 0.02) ** 2)
        cord = min(x % 128, 128 - x % 128)
        tone *= 1 - 0.075 * math.exp(-(cord / 3.4) ** 2) * (0.75 + 0.25 * noise(x, y, 18, 8))
    tone *= 1 - 0.12 * smoothstep(0.965, 1, v)
    return shade(VINYL, tone)


def sticker_colour(name, x, y):
    """Black ink on slightly brighter vinyl with a scuffed cut edge."""
    x0, y0, x1, y1 = REGIONS[name]
    width, height = (size * net_print.CM for size in net_print.STICKERS[name])
    u, v = (x + 0.5) / (x1 - x0) * width, (y + 0.5) / (y1 - y0) * height
    ink = coverage(getattr(net_print, name), u, v, max(width / (x1 - x0), height / (y1 - y0)))
    base = (232, 232, 229) if name != "sign" else (222, 222, 220)
    colour = shade(base, 1 + 0.015 * noise(x, y, 30, 9))
    edge = min(x + 0.5, x1 - x0 - x - 0.5, y + 0.5, y1 - y0 - y - 0.5)
    colour = shade(colour, 1 - 0.08 * (1 - smoothstep(1, 4, edge)))
    return over(colour, INK, ink * 0.95)


def webbing_colour(x, y):
    # Fine ribs, a stitched line near each edge.
    tone = 1 + 0.02 * math.sin(y * math.pi / 2) + 0.015 * noise(x, y, 14, 10)
    if min(abs(x - 15), abs(x - 112)) < 1.2:
        tone *= 0.93 if y % 8 < 5 else 0.8
    return shade((226, 226, 220), tone)


def plain_colour(name, x, y):
    if name == "cord":
        # Two tarred strands twisted together.
        twist = math.sin((x * 1.6 + y) * math.pi / 4)
        return shade((25, 24, 27), 1 + 0.42 * twist)
    if name == "rope":
        return shade((226, 223, 210), 1 + 0.09 * math.sin((x * 2 + y) * math.pi / 8) + 0.03 * noise(x, y, 5, 11))
    if name == "metal":
        return shade((158, 163, 168), 1 + 0.05 * math.sin(y * 2.1) + 0.04 * noise(x, y, 20, 12))
    if name == "black":
        return shade((30, 31, 33), 1 + 0.15 * noise(x, y, 9, 13))
    if name == "vinyl":
        # A square of padding pulled around the post and tied.
        crease = 0.09 * noise(x, y * 0.35, 30, 14) + 0.05 * noise(x + y, y - x, 22, 15)
        hem = 0.2 * (math.exp(-((y - 12) / 2) ** 2) + math.exp(-((y - 243) / 2) ** 2))
        overlap = 0.35 * math.exp(-((x - 170) / 2) ** 2)
        return shade(RED, 1 + crease - hem - overlap)
    if name == "post":
        # Drilled holes run up both edges of the two faces toward the courts.
        face = (x - 32) % 128
        if min(abs(face - 9), abs(face - 54)) <= 0.5 and y % 4 < 2:
            return 172, 184, 214
        return shade(BLUE, 1 + 0.06 * noise(x, y, 24, 16))
    if name == "foam":
        return shade(FOAM, 0.8 + 0.05 * noise(x, y, 4, 17))
    if name == "yellow":
        return shade(YELLOW, 1 + 0.05 * noise(x, y, 16, 18) + 0.03 * math.sin(y * math.pi / 3))
    # Fibreglass antenna with a fine lengthwise grain.
    grain = 0.015 * math.sin(x * 0.42) + 0.008 * math.sin(y * 1.2)
    return shade((214, 30, 38) if name == "red" else (238, 238, 230), 1 + grain)


PREPARED_SKIN = Path(__file__).resolve().parent / "resources/textures/bv_net.tga"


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


def paint_skin():
    """Paint the whole atlas, one region at a time."""
    pixels = [(*VINYL, 255)] * TEXTURE_SIZE ** 2
    for name, (x0, y0, x1, y1) in REGIONS.items():
        across, down = MARGINS.get(name, (0, 0))
        wide, tall = x1 - x0, y1 - y0
        for row in range(tall):
            for column in range(wide):
                # Painted parts fill the area inside the margin; its edge repeats outward.
                x = min(wide - 1, max(0, (column - across) * wide / (wide - 2 * across)))
                y = min(tall - 1, max(0, (row - down) * tall / (tall - 2 * down)))
                if name == "padding":
                    colour = pad_colour(x, y)
                elif name == "canvas":
                    colour = tape_colour(x, y)
                elif name == "webbing":
                    colour = webbing_colour(x, y)
                elif name in net_print.STICKERS:
                    colour = sticker_colour(name, x, y)
                else:
                    colour = plain_colour(name, x, y)
                pixels[(y0 + row) * TEXTURE_SIZE + x0 + column] = (*[max(0, min(255, round(c))) for c in colour], 255)
    return pixels


def net_skin():
    """The prepared atlas, so hand-painted changes survive a build."""
    if PREPARED_SKIN.is_file():
        rgba = _read_prepared_rgba(PREPARED_SKIN, TEXTURE_SIZE)
        if rgba is not None:
            return [(rgba[i], rgba[i + 1], rgba[i + 2], rgba[i + 3]) for i in range(0, len(rgba), 4)]
    return paint_skin()


def generate_net(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    if PREPARED_SKIN.is_file():
        shutil.copyfile(PREPARED_SKIN, directory / "bv_net.tga")
    else:
        write_tga(directory / "bv_net.tga", TEXTURE_SIZE, TEXTURE_SIZE, bytes(c for p in net_skin() for c in p))
    return export(net_model(), directory / "bv_net.iqm", directory.parent, dict(frames=FRAME_COUNT), poses=None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("dist/beachvolley/progs"))
    parser.add_argument("--paint", action="store_true", help="repaint the prepared atlas, replacing any hand edits")
    args = parser.parse_args()
    if args.paint:
        write_tga(PREPARED_SKIN, TEXTURE_SIZE, TEXTURE_SIZE, bytes(c for p in paint_skin() for c in p))
    report = generate_net(args.output)
    print(f"Net: {report['frames']} poses, {report['vertices']} vertices, {report['bytes']/1e6:.1f} MB")
