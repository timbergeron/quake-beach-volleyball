#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 timbergeron
"""Build an original, regulation-sized beach net with real cords and fittings."""

import argparse
import math
import shutil
import struct
from dataclasses import dataclass, field
from pathlib import Path

from kit_texture import STROKES, smoothstep, stroke_distance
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
POST_RADIUS = 0.11 * METRE
ANTENNA_X = 0.24
ANTENNA_Y = HALF_COURT + 0.16
ANTENNA_RADIUS = 0.005 * METRE
ANTENNA_TOP = TOP + 0.8 * METRE
BAND = 0.1 * METRE
SIDE_BAND = 0.05 * METRE
CORD_RADIUS = 0.0027 * METRE
CELL = 0.1 * METRE
TEXTURE_SIZE = 1024
SHADER = "progs/bv_net"
# Six decay poses for each of three impact locations, from either side.
PULSE = (0.7, 1.0, 0.25, -0.28, 0.12, 0.0)
FRAME_COUNT = 1 + 3 * 2 * len(PULSE)
FLEX = 2.4  # Peak travel of the cloth at an impact, in units.
CORD_SIDES = 8
REGIONS = {"canvas": (0, 0, 512, 512), "cord": (512, 0, 1024, 256),
           "metal": (512, 256, 1024, 512), "padding": (0, 512, 512, 1024),
           "red": (512, 512, 1024, 768), "white": (512, 768, 1024, 1024)}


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
    if material in ("canvas", "cord", "metal", "red", "white"):
        footprint = {"canvas": (64, 64), "cord": (8, 32)}
        width, height = footprint.get(material, (32, 32))
        return (((x0 + x1) / 2 + (u - 0.5) * width) / TEXTURE_SIZE,
                ((y0 + y1) / 2 + (v - 0.5) * height) / TEXTURE_SIZE)
    # Insets prevent filtering from pulling another material into an edge.
    return ((x0 + 2 + u * (x1 - x0 - 4)) / TEXTURE_SIZE,
            (y0 + 2 + v * (y1 - y0 - 4)) / TEXTURE_SIZE)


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
        vertices, normals, coords, triangles = [], [], [], []
        for i, point in enumerate(points):
            tangent = unit(sub(points[min(i + 1, len(points) - 1)], points[max(0, i - 1)]))
            reference = (0, 0, 1) if abs(tangent[2]) < 0.9 else (1, 0, 0)
            u = unit(cross(tangent, reference))
            v = cross(tangent, u)
            for j in range(sides + 1):
                angle = math.tau * j / sides
                normal = add(mul(u, math.cos(angle)), mul(v, math.sin(angle)))
                vertices.append(add(point, mul(normal, radius)))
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

    def ribbon(self, name, start, end, width, material="canvas", moving=False):
        # Bevelled cloth, including front/back faces and sewn folded edges.
        tangent = unit(sub(end, start))
        across = unit(cross((1, 0, 0), tangent))
        edge = width / 2
        bevel = min(0.06, width / 8)
        section = ((0.12, -edge + bevel), (0.12, edge - bevel),
                   (0.06, edge), (-0.06, edge), (-0.12, edge - bevel),
                   (-0.12, -edge + bevel), (-0.06, -edge), (0.06, -edge))
        vertices, normals, coords, triangles = [], [], [], []
        steps = max(1, math.ceil(math.sqrt(dot(sub(end, start), sub(end, start))) / CELL))
        for i in range(steps + 1):
            centre = add(start, mul(sub(end, start), i / steps))
            for x, height in section:
                vertices.append(add(centre, add((x, 0, 0), mul(across, height))))
                normal = unit(add((x / 0.12, 0, 0), mul(across, height / edge)))
                # Flat faces need flat normals; corner shoulders remain rounded.
                if abs(x) == 0.12:
                    normal = (1 if x > 0 else -1, 0, 0)
                normals.append(normal)
                coords.append(uv(material, i % 2, (height + edge) / width))
        for i in range(steps):
            for j in range(8):
                a, c = i * 8 + j, i * 8 + (j + 1) % 8
                b, d = a + 8, c + 8
                triangles.extend(((a, b, c), (c, b, d)))
        self.append(name, vertices, normals, coords, triangles, moving)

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


def padded_post(mesh, y):
    # A capsule silhouette: no square timber and no exposed sharp post tops.
    profile = []
    for i in range(1, 13):
        angle = -math.pi / 2 + i * math.pi / 24
        profile.append((POST_RADIUS + POST_RADIUS * math.sin(angle),
                        POST_RADIUS * math.cos(angle), math.sin(angle), math.cos(angle)))
    for i in range(1, 13):
        profile.append((POST_RADIUS + (POST_HEIGHT - 2 * POST_RADIUS) * i / 12, POST_RADIUS, 0, 1))
    for i in range(1, 12):
        angle = i * math.pi / 24
        profile.append((POST_HEIGHT - POST_RADIUS + POST_RADIUS * math.sin(angle),
                        POST_RADIUS * math.cos(angle), math.sin(angle), math.cos(angle)))
    sides = 48
    vertices, normals, coords, triangles = [], [], [], []
    for z, radius, nz, nr in profile:
        for j in range(sides + 1):
            # A quarter turn puts the pad's lettering toward both courts.
            angle = math.tau * (j / sides - 0.25)
            vertices.append((radius * math.cos(angle), y + radius * math.sin(angle), z))
            normals.append((nr * math.cos(angle), nr * math.sin(angle), nz))
            coords.append(uv("padding", j / sides, z / POST_HEIGHT))
    for i in range(len(profile) - 1):
        for j in range(sides):
            a = i * (sides + 1) + j
            b = a + sides + 1
            triangles.extend(((a, b, a + 1), (a + 1, b, b + 1)))
    for end, z, normal in ((0, 0, (0, 0, -1)), (len(profile) - 1, POST_HEIGHT, (0, 0, 1))):
        centre = len(vertices)
        vertices.append((0, y, z))
        normals.append(normal)
        coords.append(uv("padding", 0.5, z / POST_HEIGHT))
        triangles.extend((centre, end * (sides + 1) + j, end * (sides + 1) + j + 1) for j in range(sides))
    mesh.append("padded_posts", vertices, normals, coords, triangles)
    # Canvas retaining collars sit flush against the pad.
    for z in (BAND, BOTTOM + BAND / 2, TOP - BAND / 2):
        mesh.torus("pad_collars", (0, y, z), (0, 0, 1), POST_RADIUS + 0.015, 0.06, "canvas", rings=48)


def net_mesh():
    mesh = Assembly()
    low, high = BOTTOM + BAND, TOP - BAND
    for column in range(86):
        y = -HALF_LENGTH + column * CELL
        points = [(0, y, low + i * CELL) for i in range(9)]
        mesh.tube("vertical_cords", points, CORD_RADIUS, "cord", sides=CORD_SIDES, moving=True)
    for row in range(9):
        z = low + row * CELL
        # Offset crossing strands slightly to give the mesh a woven surface.
        points = [(0.035, -HALF_LENGTH + i * CELL, z) for i in range(86)]
        mesh.tube("horizontal_cords", points, CORD_RADIUS, "cord", sides=CORD_SIDES, moving=True)
    for z in (BOTTOM + BAND / 2, TOP - BAND / 2):
        mesh.ribbon("horizontal_bands", (0, -HALF_LENGTH, z), (0, HALF_LENGTH, z), BAND)
    for side in (-1, 1):
        # Side bands lie inside the court edge; antennas sit at their outer edge.
        y = side * (HALF_COURT - SIDE_BAND / 2)
        mesh.ribbon("side_bands", (0, y, BOTTOM), (0, y, TOP), SIDE_BAND, moving=True)
        mesh.ribbon("end_bindings", (0, side * (HALF_LENGTH - 0.24), BOTTOM),
                    (0, side * (HALF_LENGTH - 0.24), TOP), 0.48, moving=True)
        padded_post(mesh, side * POST_Y)
        for z in (BOTTOM + BAND / 2, TOP - BAND / 2):
            net_y = side * (HALF_LENGTH - 0.8)
            post_y = side * (POST_Y - POST_RADIUS)
            mesh.tube("tension_cords", [(0, side * HALF_LENGTH, z), (0, post_y, z)],
                      0.055, "cord", sides=12)
            for x in (-0.15, 0.15):
                mesh.torus("eyelets", (x, net_y, z), (1, 0, 0), 0.24, 0.055)
            for position in (net_y, post_y):
                mesh.torus("anchor_eyes", (0, position, z), (1, 0, 0), 0.26, 0.065)
            centre = side * (HALF_LENGTH + POST_Y - POST_RADIUS) / 2
            mesh.tube("turnbuckles", [(0, centre - 0.65, z), (0, centre + 0.65, z)],
                      0.17, "metal", sides=32, caps=True)
        # Opposite faces of the net carry the two antenna rods.
        x, y = side * ANTENNA_X, side * ANTENNA_Y
        mesh.tube("antenna_base", [(x, y, BOTTOM), (x, y, TOP)],
                  ANTENNA_RADIUS, "white", sides=32, caps=True)
        for stripe in range(8):
            z = TOP + stripe * CELL
            mesh.tube("antenna_stripes", [(x, y, z), (x, y, z + CELL)], ANTENNA_RADIUS,
                      "red" if stripe % 2 == 0 else "white", sides=32, caps=stripe == 7)
        for z in (BOTTOM + 1.2, TOP - 1.2):
            mesh.torus("antenna_clips", (x, y, z), (0, 0, 1), ANTENNA_RADIUS + 0.035,
                       0.045, "metal", rings=24, sides=10)
    return mesh


def sway(vertex, moving):
    """How strongly each impact region moves a vertex, from 0 to 1."""
    if not moving:
        return 0, 0, 0
    y, z = vertex[1], vertex[2]
    vertical = math.sin(math.pi * max(0, min(1, (z - BOTTOM) / (TOP - BOTTOM))))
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


def pad_colour(x, y, pebble):
    """Pebbled marine-grade blue vinyl with yellow bands and crisp BEACH lettering."""
    # Subtle foam-wrap sheen + fine vinyl leatherette pebble texture.
    tone = 1.0 + 0.028 * math.sin(x * 0.045) + pebble * 0.016
    colour = (22 * tone, 72 * tone, 138 * tone)
    # Yellow sponsor-free court bands with crisp white borders & heat-welded seam groove.
    for band_lo, band_hi in ((58, 92), (420, 454)):
        if band_lo <= y < band_hi:
            if y in (band_lo, band_hi - 1):
                return 198 * tone, 158 * tone, 30 * tone
            return 244 * tone, 196 * tone, 38 * tone
        if band_lo - 4 <= y < band_hi + 4:
            if y in (band_lo - 4, band_hi + 3):
                return 16 * tone, 52 * tone, 102 * tone
            return 234 * tone, 237 * tone, 236 * tone
    # The pad is far taller than it is round, so letters stretch across x.
    around = (x / 512 * 2) % 1 * 22
    up = (y - 112) / 512 * 81.6  # Atlas rows climb the post.
    height, along = 6.5, up - 4
    if 0 <= along < 32:
        left = 0
        for character in "BEACH":
            width, lines = STROKES[character]
            if left <= along / height < left + width:
                across = 0.5 - (around - 11) / height
                near = stroke_distance(along / height - left, across, lines)
                ink = 1 - smoothstep(0.088, 0.125, near)
                border = 1 - smoothstep(0.125, 0.155, near)
                if border > ink:
                    colour = tuple(c * (1 - 0.25 * (border - ink)) for c in colour)
                return tuple(a + (b - a) * ink for a, b in zip(colour, (240, 243, 242)))
            left += width
    return colour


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


def net_skin():
    """Heavy woven canvas, helical braided cord, vinyl pad seams, brushed steel & fiberglass."""
    if PREPARED_SKIN.is_file():
        rgba = _read_prepared_rgba(PREPARED_SKIN, TEXTURE_SIZE)
        if rgba is not None:
            return [(rgba[i], rgba[i + 1], rgba[i + 2], rgba[i + 3]) for i in range(0, len(rgba), 4)]
    pixels = []
    for y in range(TEXTURE_SIZE):
        for x in range(TEXTURE_SIZE):
            h = ((x * 374761393 + y * 668265263) & 0xffffffff)
            h = (((h ^ (h >> 13)) * 1274126177) & 0xffffffff)
            grain = (((h ^ (h >> 16)) & 0xffff) / 65535 - 0.5) * 4.0
            if x < 512 and y < 512:
                # Heavy outdoor polyester basket weave + double-row industrial lockstitching.
                warp = math.sin(x * 1.5708) * (1 if (y // 2) % 2 == 0 else -0.5)
                weft = math.sin(y * 1.5708) * (1 if (x // 2) % 2 == 0 else -0.5)
                weave = 4.2 * (warp + weft) * 0.5 + 1.5 * math.sin(x * 0.18 + y * 0.05)
                colour = (24 + weave, 84 + weave, 152 + weave)
                if y in (226, 227, 284, 285):
                    if x % 12 < 7:
                        thread = 1.0 - 0.12 * abs((x % 12) - 3) / 3
                        colour = (228 * thread, 234 * thread, 236 * thread)
                    elif x % 12 in (7, 11):
                        colour = (12, 42, 82)  # Needle puncture shadow.
                elif y in (225, 228, 283, 286):
                    colour = (15, 56, 106)
            elif x >= 512 and y < 256:
                # Tightly braided dark polyethylene cord: twin opposing helical strands.
                s1 = math.sin((x + y * 1.5) * 0.34)
                s2 = math.sin((x - y * 1.5) * 0.34)
                braid = 4.5 * (s1 * s1 - 0.5) + 3.0 * (s2 * s2 - 0.5)
                colour = (22 + braid, 29 + braid, 34 + braid)
            elif x >= 512 and y < 512:
                # Brushed satin stainless steel with fine lathe-turning striations.
                lx, ly = x - 512, y - 256
                satin = (11.0 * math.sin(lx * 0.042) + 4.0 * math.cos(lx * 0.11)
                         + 3.2 * math.sin(ly * 2.1 + 0.5 * math.sin(lx * 0.07))
                         + 1.6 * math.sin(ly * 5.3))
                colour = (142 + satin, 153 + satin, 162 + satin)
            elif x < 512:
                # Pebbled marine vinyl post padding with Velcro seam & reinforced stitching.
                px, py = x, y - 512
                pebble = (math.sin(px * 0.85 + math.sin(py * 0.4)) *
                          math.sin(py * 0.85 - math.sin(px * 0.4)))
                colour = pad_colour(px, py, pebble)
                if px in (14, 15, 496, 497) and py % 10 < 6:
                    colour = (168, 192, 210)
                elif 474 <= px <= 479:
                    colour = (11, 36, 70)
                elif px in (480, 482) and py % 5 < 3:
                    colour = (168, 192, 210)
            elif y < 768:
                # Red fiberglass antenna with subtle longitudinal fiber grain & satin sheen.
                fiber = 3.5 * math.sin(x * 0.42) + 1.8 * math.sin(y * 1.2)
                colour = (218 + fiber, 39 + fiber * 0.4, 42 + fiber * 0.4)
            else:
                # Warm white fiberglass antenna with subtle longitudinal fiber grain.
                fiber = 3.0 * math.sin(x * 0.42) + 1.5 * math.sin(y * 1.2)
                colour = (238 + fiber, 237 + fiber, 224 + fiber)
            pixels.append((*[max(0, min(255, round(c + grain))) for c in colour], 255))
    return pixels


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
    args = parser.parse_args()
    report = generate_net(args.output)
    print(f"Net: {report['frames']} poses, {report['vertices']} vertices, {report['bytes']/1e6:.1f} MB")
