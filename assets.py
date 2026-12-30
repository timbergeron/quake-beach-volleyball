#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 timbergeron
"""Build court textures, original models, and sounds with the stdlib."""

import math
import os
import random
import re
import struct
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from hud_font import pixels as font_pixels
from hud_assets import generate as generate_hud
from kit_texture import noise as lattice, smoothstep
from ball_assets import generate_ball
from effects import generate_effects
from athlete_model import generate_athlete
from hand_assets import generate_hands
from net_assets import (BAND, BOTTOM, HALF_LENGTH, PAD_OUTLINE, PAD_RADIUS, PAD_TOP,
                        POST_HEIGHT, POST_RADIUS, POST_Y, SIDE_BAND, TOP, WRAP, generate_net)
from prints import generate_prints
from sand import COURT, PICTURES, SPAN, paint as paint_sand
from scenery import (HALF_WIDTH, HORIZON, LAND, RELIEF_HIGH, RELIEF_LOW, SEA, SHORE,
                     SLOPE, dune, footprints, generate_scenery, relief, shade_brushes)


def pak_entry(pak, name):
    with Path(pak).open("rb") as stream:
        magic, offset, length = struct.unpack("<4sii", stream.read(12))
        if magic != b"PACK" or length % 64:
            raise ValueError(f"invalid PAK: {pak}")
        stream.seek(offset)
        directory = stream.read(length)
        for cursor in range(0, length, 64):
            raw, start, size = struct.unpack_from("<56sii", directory, cursor)
            if raw.split(b"\0", 1)[0].decode("ascii") == name:
                stream.seek(start)
                return stream.read(size)
    raise ValueError(f"{name} missing from {pak}")


def palette_from(base):
    for name in ("pak0.pak", "pak1.pak"):
        path = Path(base) / "id1" / name
        if path.is_file():
            try:
                data = pak_entry(path, "gfx/palette.lmp")
                if len(data) == 768:
                    return [tuple(data[i:i + 3]) for i in range(0, 768, 3)]
            except ValueError:
                pass
    loose = Path(base) / "id1/gfx/palette.lmp"
    if loose.is_file():
        data = loose.read_bytes()
        if len(data) == 768:
            return [tuple(data[i:i + 3]) for i in range(0, 768, 3)]
    raise ValueError("a Quake id1 palette is required to build the assets")


def nearest(palette, color, fullbright=False):
    indices = range(224, 255) if fullbright else range(224)
    return min(indices, key=lambda i: sum((a - b) ** 2
               for a, b in zip(palette[i], color)))


def texture(name, width, height, pixels):
    offsets = [40]
    levels = []
    for level in range(4):
        step = 1 << level
        levels.append(bytes(pixels[y * width + x]
                            for y in range(0, height, step)
                            for x in range(0, width, step)))
        if level < 3:
            offsets.append(offsets[-1] + len(levels[-1]))
    return struct.pack("<16s6I", name.encode(), width, height, *offsets) + b"".join(levels)


def write_wad(path, textures):
    offset = 12
    body = bytearray()
    directory = bytearray()
    for name, data in textures.items():
        directory.extend(struct.pack("<iiiBB2x16s", offset, len(data), len(data),
                                     68, 0, name.encode()))
        body.extend(data)
        offset += len(data)
    path.write_bytes(struct.pack("<4sii", b"WAD2", len(textures), offset) + body + directory)


def brush(mins, maxs, material, scale=1):
    """Classic MAP planes use cross(p0-p1, p2-p1) as the outward normal."""
    x0, y0, z0 = mins
    x1, y1, z1 = maxs
    planes = (
        ((x0, y0, z0), (x0, y1, z0), (x0, y0, z1)),
        ((x1, y0, z0), (x1, y0, z1), (x1, y1, z0)),
        ((x0, y0, z0), (x0, y0, z1), (x1, y0, z0)),
        ((x0, y1, z0), (x1, y1, z0), (x0, y1, z1)),
        ((x0, y0, z0), (x1, y0, z0), (x0, y1, z0)),
        ((x0, y0, z1), (x0, y1, z1), (x1, y0, z1)),
    )
    lines = ["{"]
    for points in planes:
        line = " ".join("( %g %g %g )" % point for point in points)
        lines.append(f"{line} {material} 0 0 0 {scale} {scale}")
    return "\n".join(lines + ["}"])


def hull(planes, material, scale=1, offset=(0, 0)):
    """A brush from planes given as three points plus a point inside."""
    lines = []
    for (a, b, c), inside in planes:
        u, v = [x - y for x, y in zip(a, b)], [x - y for x, y in zip(c, b)]
        normal = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        if sum(n * (p - q) for n, p, q in zip(normal, inside, b)) > 0:
            a, c = c, a
        points = " ".join("( %g %g %g )" % point for point in (a, b, c))
        lines.append(f"{points} {material} {offset[0]} {offset[1]} 0 {scale} {scale}")
    return "\n".join(["{"] + lines + ["}"])


def ground_prism(corners, floor, material, scale, offset=(0, 0)):
    """Extrude one sloping triangle or planar quad down to a flat floor."""
    count = len(corners)
    inside = tuple(sum(p[a] for p in corners) / count for a in range(2)) + (floor + 1,)
    planes = [(corners[:3], inside)]
    planes.append(([(x, y, floor) for x, y, _ in corners[:3]], inside))
    for i in range(count):
        a, b = corners[i], corners[(i + 1) % count]
        planes.append(((a, b, (a[0], a[1], floor - 64)), inside))
    return hull(planes, material, scale, offset)


# Sand darkens where the waves reach, then turns to shoal and deep water.
SHORE_BANDS = ((SHORE, 374, "bv_sand"), (374, 404, "bv_wet"), (404, 460, "bv_shoal"),
               (460, 560, "bv_shelf"), (560, 760, "bv_deep"))
SAND_SCALE, SHOAL_SCALE = SPAN / 512, 2.5
HIDDEN_SCALE = 5                        # Solid sand under the visible surface.
CELL = 160                              # The solid beach, under the finer visible one.
FLOOR = RELIEF_LOW - .85                # Level sand hides below the deepest hollow.
VEIL = "{bv_veil"
VEIL_BOX = (-400, -240, RELIEF_HIGH + .05), (400, 240, RELIEF_HIGH + .3)


def solid_height(x, y):
    return 4 * round(dune(x, y) / 4)


def flat_cell(x, y):
    top = min(y + CELL, SHORE)
    return not any(solid_height(*p) for p in ((x, y), (x + CELL, y), (x + CELL, top), (x, top)))


def solid_surface(x, y):
    """Height of the solid beach, on the same triangles the map gives it."""
    x0 = min(HALF_WIDTH - CELL, math.floor((x + HALF_WIDTH) / CELL) * CELL - HALF_WIDTH)
    y0 = min(LAND + (SHORE - LAND - 1) // CELL * CELL, math.floor((y - LAND) / CELL) * CELL + LAND)
    top = min(y0 + CELL, SHORE)
    u, v = (x - x0) / CELL, (y - y0) / (top - y0)
    a, b, c, d = (solid_height(*p) for p in ((x0, y0), (x0 + CELL, y0), (x0 + CELL, top), (x0, top)))
    return a + (b - a) * u + (c - b) * v if u >= v else a + (c - d) * u + (d - a) * v


def picture_span(name):
    return COURT if name == "bv_court" else (SPAN, SPAN)


def sand_picture(x, y):
    """Material and texture offset at a point: the court, or a shuffled beach tile."""
    if abs(x) < COURT[0] / 2 and abs(y) < COURT[1] / 2:
        name = "bv_court"
    else:
        column, row = math.floor(x / SPAN), math.floor((y + SPAN / 2) / SPAN)
        name = "bv_sand" if lattice(column, row, 5) < .5 else "bv_sand2"
    wide, tall = picture_span(name)
    # Both start at the court's far left corner, which every tile's edge lines up with.
    return name, (round(COURT[0] / 2 / SAND_SCALE) % round(wide / SAND_SCALE),
                  round(COURT[1] / 2 / SAND_SCALE) % round(tall / SAND_SCALE))


def patch_size(x, y):
    """Triangles are finest where people play and look closely."""
    if -480 <= x < 480 and -320 <= y:
        return 20
    return 40 if -960 <= x < 960 and -640 <= y else 80


def sand_point(x, y):
    """One corner of the visible sand, joined to coarser neighbours without cracks."""
    size = max(patch_size(x + dx, y + dy) for dx in (-1, 1) for dy in (-1, 1)
               if abs(x + dx) < HALF_WIDTH and LAND < y + dy < SHORE)
    along = [(x // size * size, y), (x // size * size + size, y)] if x % size else (
        [(x, y // size * size), (x, y // size * size + size)] if y % size else None)
    if along and max(abs(p[1]) for p in along) <= -LAND and along[1][1] <= SHORE:
        (x0, y0), (x1, y1) = along
        t = (x - x0) / size if x1 > x0 else (y - y0) / size
        return x, y, (1 - t) * sand_height(x0, y0) + t * sand_height(x1, y1)
    return x, y, sand_height(x, y)


def sand_height(x, y):
    base, lift = solid_surface(x, y), relief(x, y)
    # Only the level beach is lowered, so on a dune the relief can only build up.
    rise = smoothstep(0, 12, base)
    return round(base + lift + (max(.2, lift) - lift) * rise, 3)


def sand_triangles():
    """Corners of every triangle of the uneven surface, with the middle of its patch."""
    for y0 in range(LAND, SHORE, 20):
        for x0 in range(-HALF_WIDTH, HALF_WIDTH, 20):
            size = patch_size(x0, y0)
            if x0 % size or (y0 - LAND) % size:
                continue
            top = min(y0 + size, SHORE)
            a, b, c, d = (sand_point(*p) for p in ((x0, y0), (x0 + size, y0), (x0 + size, top), (x0, top)))
            for corners in ((a, b, c), (a, c, d)):
                yield corners, (x0 + size / 2, y0 + size / 2)


def visible_sand():
    """The uneven surface: thin walk-through prisms over the solid beach.

    Every side is sand. With ``skip`` on the hidden ones the compiler drops some tops."""
    result = []
    for corners, middle in sand_triangles():
        floor = math.floor(min(solid_surface(x, y) for x, y, _ in corners)) - 4
        name, offset = sand_picture(*middle)
        result.append(ground_prism(corners, floor, name, SAND_SCALE, offset))
    return result


def court_lines():
    """Taut tape, laid over the sand it crosses and half buried in the hollows."""
    result, step = [], 20
    def tape(x0, y0, x1, y1):
        across = x1 - x0 < y1 - y0
        low, high = (y0, y1) if across else (x0, x1)
        cuts = [low] + [c for c in range(-300, 300, step) if low < c < high] + [high]
        for a, b in zip(cuts, cuts[1:]):
            ring = [(x0, a), (x1, a), (x1, b), (x0, b)] if across else [(a, y0), (b, y0), (b, y1), (a, y1)]
            ring = [(x, y, mesh_height(x, y) + .3) for x, y in ring]
            for i, j, k in ((0, 1, 2), (0, 2, 3)):
                result.append(ground_prism([ring[i], ring[j], ring[k]], -4, "bv_line", 1))
    # Beach courts have 5 cm lines, as wide as the net's side bands, laid inside
    # the 16 x 8 m boundary, and no center line.
    x, y = 256 - SIDE_BAND, 128 - SIDE_BAND
    tape(-256, -128, -x, 128)
    tape(x, -128, 256, 128)
    tape(-x, -128, x, -y)
    tape(-x, y, x, 128)
    return result


def mesh_height(x, y, size=20):
    """Height of the visible triangles, anywhere on the finely divided court."""
    x0, y0 = math.floor(x / size) * size, math.floor(y / size) * size
    u, v = (x - x0) / size, (y - y0) / size
    a, b, c, d = (sand_height(*p) for p in ((x0, y0), (x0 + size, y0), (x0 + size, y0 + size), (x0, y0 + size)))
    return a + (b - a) * u + (c - b) * v if u >= v else a + (c - d) * u + (d - a) * v


def detail(name, brushes, *keys):
    return "\n".join(['{', f'"classname" "{name}"', *keys, *brushes, '}'])


def column(low, high, radius, bottom, top, material="clip", sides=24):
    """An upright column, round at both ends of a line along the net."""
    planes = [((0, low, bottom), (radius, low, bottom), (0, low + radius, bottom)),
              ((0, low, top), (0, low + radius, top), (radius, low, top))]
    corners = [(radius * math.cos(a), (high if math.sin(a) > 0 else low) + radius * math.sin(a))
               for a in (math.tau * (i + 0.5) / sides for i in range(sides))]
    for (x0, y0), (x1, y1) in zip(corners, corners[1:] + corners[:1]):
        planes.append(((x0, y0, bottom), (x0, y0, top), (x1, y1, bottom)))
    return "{\n" + "\n".join(" ".join("( %g %g %g )" % point for point in plane)
                             + f" {material} 0 0 0 1 1" for plane in planes) + "\n}"


def court_map(wad):
    lines = ['{', '"classname" "worldspawn"', '"message" "Beach / Practice"',
             f'"wad" "{wad.name}"', '"_sunlight" "255"',
             '"_sunlight_color" "1 0.965 0.88"', '"_sun_mangle" "180 -55 0"',
             '"_minlight" "125"', '"_minlight_color" "0.88 0.94 1"',
             '"_sunlight2" "95"', '"_sunlight2_color" "0.72 0.84 1"', '"_sky" "bv_beach"', '"_wateralpha" "0.72"', '"wateralpha" "0.72"']
    wide = HALF_WIDTH
    cell = CELL
    dunes = []
    # Each cell of the beach is either level or a pair of sloping prisms, never
    # both, so the compiler always finds one clean surface.
    for y in range(LAND, SHORE, cell):
        top, level = min(y + cell, SHORE), None
        for x in range(-wide, wide + cell, cell):
            corners = [(cx, cy, solid_height(cx, cy)) for cx, cy in
                       ((x, y), (x + cell, y), (x + cell, top), (x, top))]
            if x < wide and flat_cell(x, y):
                level = x if level is None else level
                continue
            if level is not None:
                lines.append(brush((level, y, -96), (x, top, FLOOR), "bv_sand", HIDDEN_SCALE))
                # Players stand on a level court whatever the sand looks like.
                lines.append(brush((level, y, -96), (x, top, 0), "clip"))
                level = None
            if x < wide:
                for a, b, c in ((0, 1, 2), (0, 2, 3)):
                    dunes.append(ground_prism([corners[a], corners[b], corners[c]], -96, "bv_sand", HIDDEN_SCALE))
    for low, high, material in SHORE_BANDS:
        z0, z1 = -(low - SHORE) * SLOPE, -(high - SHORE) * SLOPE
        dry = material == "bv_sand"
        width = SPAN if dry else 2 * wide
        for x in range(-wide, wide, width):
            name, offset = sand_picture(x + width / 2, low) if dry else (material, (0, 0))
            scale = SAND_SCALE if dry else 4 if material == "bv_deep" else SHOAL_SCALE
            lines.append(ground_prism([(x, low, z0), (x + width, low, z0), (x + width, high, z1), (x, high, z1)],
                                      -96, name, scale, offset))
    lines.append(brush((-wide, 760, -96), (wide, HORIZON, -(760 - SHORE) * SLOPE), "bv_deep", 4))
    lines.append(brush((-wide, SHORE, -96), (wide, HORIZON, SEA), "*bv_sea", 4))
    for low, high in (
        ((-wide - 32, LAND - 32, -128), (-wide, HORIZON + 32, 1056)),
        ((wide, LAND - 32, -128), (wide + 32, HORIZON + 32, 1056)),
        ((-wide, LAND - 32, -128), (wide, LAND, 1056)),
        ((-wide, HORIZON, -128), (wide, HORIZON + 32, 1056)),
        ((-wide, LAND, 1024), (wide, HORIZON, 1056)),
        ((-wide, LAND, -128), (wide, HORIZON, -96)),
    ):
        lines.append(brush(low, high, "sky_beach", 4))
    # Player-only round collision hulls; the net model supplies the visible padding.
    # Ball sweeps use the matching rounded shapes in physics.qc. Players meet the
    # pad at its widest, so its hull has upright sides.
    reach = [y for y, _ in PAD_OUTLINE]
    for side in (-1, 1):
        lines.append(column(side * POST_Y, side * POST_Y, POST_RADIUS, 0, POST_HEIGHT))
        lines.append(column(*sorted(side * (POST_Y + y) for y in (min(reach), max(reach))),
                            PAD_RADIUS, 0, PAD_TOP))
    for name, low, high, solid in footprints():
        if solid:
            lines.append(brush(low, high, "clip"))
    lines.append("}")
    smooth = ('"_phong" "1"', '"_phong_angle" "70"')
    lines.append(detail("func_detail", dunes, *smooth))
    lines.append(detail("func_detail_illusionary", visible_sand(), *smooth))
    # The court lines keep the QC constants in plan and follow the sand in height.
    lines.append(detail("func_detail_illusionary", court_lines()))
    # The engine lays each model shadow on one level plane, at the height of the first
    # surface below the model. This clear sheet holds that plane just above the relief.
    # It must not touch the sand, or the compiler removes the sand inside it.
    lines.append(detail("func_detail_illusionary", [brush(*VEIL_BOX, VEIL)]))
    # The props are models, so simple stand-ins cast their baked shadows. The
    # game removes these entities as it loads the map.
    lines.append("\n".join(['{', '"classname" "bv_shade"', '"_shadow" "1"', *shades(), '}']))
    lines.extend(['{', '"classname" "info_player_start"',
                  '"origin" "-288 0 32"', '"angle" "0"', '}',
                  '{', '"classname" "info_player_deathmatch"',
                  '"origin" "-288 0 32"', '"angle" "0"', '}'])
    return "\n".join(lines) + "\n"


PAD_SLICES = (0, 14, 46, PAD_TOP)


def pad_reach(height):
    """How far the pad's collision outline runs toward and away from the court."""
    height = min(max(height, min(z for _, z in PAD_OUTLINE)), max(z for _, z in PAD_OUTLINE))
    crossings = [a[0] + (b[0] - a[0]) * (height - a[1]) / (b[1] - a[1])
                 for a, b in zip(PAD_OUTLINE, PAD_OUTLINE[1:] + PAD_OUTLINE[:1])
                 if a[1] != b[1] and min(a[1], b[1]) <= height <= max(a[1], b[1])]
    return min(crossings), max(crossings)


def shades():
    """Shadow stand-ins for the net posts and everything on the beach."""
    result = []
    for side in (-1, 1):
        post = side * POST_Y
        result.append(brush((-1.6, post - 1.6, PAD_TOP), (1.6, post + 1.6, POST_HEIGHT), "bv_wood"))
        result.append(brush((-3.2, post - 3.7, WRAP[0]), (3.2, post + 3.7, WRAP[1]), "bv_wood"))
        # Stacked slices follow the pad's belly.
        for low, high in zip(PAD_SLICES, PAD_SLICES[1:]):
            ends = pad_reach((low + high) / 2)
            result.append(column(*sorted(post + side * y for y in ends), PAD_RADIUS, low, high,
                                 "bv_wood", sides=8))
    for low in (BOTTOM, TOP - BAND):
        result.append(brush((-.5, -HALF_LENGTH, low), (.5, HALF_LENGTH, low + BAND), "bv_wood"))
    result += shade_brushes(brush, ground_prism)
    return result


def write_mdl(path, vertices, texcoords, triangles, skin, skin_size, normals=None,
              frames=None, skins=None):
    """Original Quake alias geometry; animated frames share vertex topology."""
    frames = frames or [vertices]
    skins = skins or [skin]
    if any(len(frame) != len(vertices) for frame in frames):
        raise ValueError("alias frames must share topology")
    mins = [min(v[axis] for frame in frames for v in frame) for axis in range(3)]
    maxs = [max(v[axis] for frame in frames for v in frame) for axis in range(3)]
    scales = [max((high - low) / 255, 0.001) for low, high in zip(mins, maxs)]
    radius = max(math.sqrt(sum(c * c for c in v)) for frame in frames for v in frame)
    header = struct.pack("<ii3f3ff3f8if", 1330660425, 6, *scales, *mins, radius,
                         0, 0, 0, len(skins), *skin_size, len(vertices),
                         len(triangles), len(frames), 0, 0, 1)
    data = bytearray(header)
    for pixels in skins:
        data.extend(struct.pack("<i", 0))
        data.extend(pixels)
    for s, t in texcoords:
        data.extend(struct.pack("<iii", 0, s, t))
    for triangle in triangles:
        # Quake alias-model front faces wind clockwise.
        data.extend(struct.pack("<4i", 1, triangle[0], triangle[2], triangle[1]))
    for number, frame in enumerate(frames):
        frame_normals = normals if len(frames) == 1 else mesh_normals(frame, triangles)
        data.extend(struct.pack("<i4B4B16s", 0, 0, 0, 0, 0, 255, 255, 255, 0,
                                f"pose{number}".encode()))
        for i, vertex in enumerate(frame):
            encoded = tuple(max(0, min(255, round((vertex[axis] - mins[axis]) / scales[axis])))
                            for axis in range(3)) + (frame_normals[i] if frame_normals else 5,)
            data.extend(bytes(encoded))
    path.write_bytes(data)


def mesh_normals(vertices, triangles):
    pattern = r"\{\s*(-?\d+\.\d+),\s*(-?\d+\.\d+),\s*(-?\d+\.\d+)\s*\}"
    directions = [tuple(map(float, values)) for values in re.findall(
        pattern, (Path(__file__).parent / "resources/anorms.h").read_text())]
    accumulated = [[0., 0., 0.] for _ in vertices]
    for a, b, c in triangles:
        u = [vertices[b][i] - vertices[a][i] for i in range(3)]
        v = [vertices[c][i] - vertices[a][i] for i in range(3)]
        normal = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2],
                  u[0] * v[1] - u[1] * v[0])
        for index in (a, b, c):
            accumulated[index] = [x + y for x, y in zip(accumulated[index], normal)]
    return [max(range(len(directions)), key=lambda i: sum(x * y for x, y in
                zip(normal, directions[i]))) for normal in accumulated]


def shadow_model(path, palette):
    vertices = [(0, 0, 0)] + [(math.cos(i * math.tau / 24) * 5,
                math.sin(i * math.tau / 24) * 5, 0) for i in range(24)]
    triangles = [(0, i + 1, (i + 1) % 24 + 1) for i in range(24)]
    pixels = bytearray([nearest(palette, (70, 65, 50))] * 64)
    pixels[0] = 255
    write_mdl(path, vertices, [(4, 4)] * len(vertices), triangles, pixels, (8, 8))


def marker_model(path, palette):
    vertices, triangles = [], []
    for i in range(24):
        angle = math.tau * i / 24
        for radius in (9, 12):
            vertices.append((math.cos(angle) * radius, math.sin(angle) * radius, 0))
    for i in range(24):
        a, b = i * 2, ((i + 1) % 24) * 2
        triangles.extend(((a, a + 1, b), (a + 1, b + 1, b)))
    skin = bytearray([nearest(palette, (245, 190, 60), fullbright=True)] * 64)
    # Quake flood-fills an alias skin's top-left background colour. An entirely
    # solid skin turns black; reserve the corner and sample the gold interior.
    skin[0] = 255
    write_mdl(path, vertices, [(3, 3)] * len(vertices), triangles, skin, (8, 8))


RATE = 22050
# Ball contacts: body pitch and how far it falls, its decay, then the strength
# of the skin slap, the ball's hollow ring and any sand thrown up.
CONTACTS = {
    "pass": (150, 90, 26, .45, .22, 0), "set": (240, 60, 44, .16, .26, 0),
    "spike": (96, 210, 19, .95, .30, 0), "roll": (190, 70, 32, .30, .22, 0),
    "serve": (112, 170, 21, .75, .28, 0), "dig": (120, 80, 24, .35, .12, .55),
}
SOUNDS = {"pass": .20, "set": .15, "spike": .26, "roll": .17, "serve": .24, "dig": .30, "sand": .24,
          "net": .34, "target": .5, "whistle": .55, "gull": 1.5, "ocean": 12}


def noise_band(rng, count, low, high):
    """Noise between two one-pole corner frequencies, at roughly unit level."""
    a, b = (1 - math.exp(-math.tau * f / RATE) for f in (high, low))
    fast = slow = 0
    result = []
    for _ in range(count):
        fast += (rng.uniform(-1, 1) - fast) * a
        slow += (fast - slow) * b
        result.append(fast - slow)
    level = math.sqrt(sum(v * v for v in result) / count) or 1
    return [v / level * .35 for v in result]


def synthesize(kind, duration):
    rng = random.Random(kind)
    count = round(RATE * duration)
    clock = [i / RATE for i in range(count)]
    if kind in CONTACTS:
        pitch, fall, decay, slap, ring, sand = CONTACTS[kind]
        skin, grit = noise_band(rng, count, 700, 5200), noise_band(rng, count, 900, 4200)
        return [(math.sin(math.tau * (pitch * t + fall * (1 - math.exp(-t * 60)) / 60)) * .62 * math.exp(-t * decay)
                 + math.sin(math.tau * pitch * 2.73 * t + .6) * ring * math.exp(-t * decay * 1.7)
                 + a * slap * 1.5 * math.exp(-t * 130)
                 + b * sand * min(1, t * 90) * math.exp(-t * 17)) * min(1, t * 1500)
                for t, a, b in zip(clock, skin, grit)]
    if kind == "sand":
        grit, thud = noise_band(rng, count, 500, 3400), noise_band(rng, count, 40, 190)
        return [a * .55 * min(1, t * 160) * math.exp(-t * 24) + b * .9 * math.exp(-t * 34) for t, a, b in zip(clock, grit, thud)]
    if kind == "net":
        # Cords rattle against the tape as the cloth gives.
        cloth = noise_band(rng, count, 220, 2600)
        return [a * .9 * min(1, t * 220) * math.exp(-t * 15) * (.62 + .38 * math.cos(math.tau * 27 * t)) for t, a in zip(clock, cloth)]
    if kind == "target":
        return [sum(math.sin(math.tau * f * (t - s)) * math.exp(-(t - s) * 9) * .17
                    for f, s in ((784, 0), (1175, .09)) if t >= s) for t in clock]
    if kind == "whistle":
        # A pea whistle: two close tones chopped by the rolling pea.
        air = noise_band(rng, count, 1800, 6000)
        shape = lambda t: min(1, t * 45) * min(1, (duration - t) * 26)
        return [shape(t) * (.68 + .32 * math.sin(math.tau * 34 * t)) *
                (.24 * math.sin(math.tau * 2380 * t + 1.3 * math.sin(math.tau * 34 * t))
                 + .16 * math.sin(math.tau * 2510 * t) + .10 * a) for t, a in zip(clock, air)]
    if kind == "gull":
        # Three falling cries with a nasal overtone.
        result = [0.0] * count
        for start, length, top, level in ((.02, .42, 1500, 1), (.52, .34, 1380, .8), (.94, .44, 1290, .6)):
            phase = 0
            for i in range(round(start * RATE), min(count, round((start + length) * RATE))):
                t = (i / RATE - start) / length
                phase += math.tau * top * (.80 + .32 * math.sin(math.pi * min(1, t * 1.35)) - .22 * t) / RATE
                body = math.sin(phase) + .55 * math.sin(2 * phase + .4) + .28 * math.sin(3 * phase)
                result[i] += body * .17 * level * math.sin(math.pi * t) ** .6 * (.86 + .14 * math.sin(i / RATE * math.tau * 23))
        return result
    # Surf: a low rumble under slow swells, each breaking into a long hiss.
    seam = RATE
    low, wash = noise_band(rng, count + seam, 50, 420), noise_band(rng, count + seam, 700, 5200)
    result = []
    for i in range(count + seam):
        t = i / RATE / duration
        swell = .5 + .5 * math.sin(math.tau * (2 * t - .2)) * (.8 + .2 * math.sin(math.tau * t))
        # A breaker arrives quickly and drains away slowly.
        ebb = (2 * t + .55) % 1
        breaker = min(1, ebb * 7) * math.exp(-ebb * 3.1)
        result.append(low[i] * (.42 + .38 * swell) + wash[i] * (.10 + .62 * breaker))
    # Fade the overrun into the start so the loop has no seam.
    for i in range(seam):
        x = i / seam * math.pi / 2
        result[i] = result[i] * math.sin(x) + result[count + i] * math.cos(x)
    return result[:count]


def write_sound(path, kind, duration, loop=False):
    samples = bytearray()
    wave = synthesize(kind, duration)
    level = min(1, .85 / max(map(abs, wave)))
    for value in (v * level for v in wave):
        samples.extend(struct.pack("<h", max(-32768, min(32767, round(value * 32767)))))
    fmt = struct.pack("<HHIIHH", 1, 1, RATE, RATE * 2, 2, 16)
    chunks = b"fmt " + struct.pack("<I", len(fmt)) + fmt
    if loop:
        cue = struct.pack("<I", 1) + struct.pack("<II4sIII", 0, 0, b"data", 0, 0, 0)
        chunks += b"cue " + struct.pack("<I", len(cue)) + cue
    chunks += b"data" + struct.pack("<I", len(samples)) + samples
    path.write_bytes(b"RIFF" + struct.pack("<I", len(chunks) + 4) + b"WAVE" + chunks)


def write_tga(path, width, height, pixels):
    header = bytearray(18)
    header[2] = 2
    struct.pack_into("<HH", header, 12, width, height)
    header[16] = 32
    header[17] = 0x28
    data = bytearray(header)
    for red, green, blue, alpha in pixels:
        data.extend((blue, green, red, alpha))
    path.write_bytes(data)


def graded(rgba, stops):
    """Recolour artwork by brightness, keeping its grain and ripples."""
    ramp = []
    for value in range(256):
        for (a, low), (b, high) in zip(stops, stops[1:]):
            if value <= b:
                t = max(0, (value - a) / (b - a))
                ramp.append([round(x + (y - x) * t) for x, y in zip(low, high)])
                break
        else:
            ramp.append(list(stops[-1][1]))
    red, green, blue = rgba[0::4], rgba[1::4], rgba[2::4]
    light = bytes((3 * r + 6 * g + b) // 10 for r, g, b in zip(red, green, blue))
    result = bytearray(rgba)
    for channel in range(3):
        result[channel::4] = light.translate(bytes(c[channel] for c in ramp))
    return bytes(result)


SAND = ((40, (150, 124, 92)), (110, (203, 176, 134)), (165, (232, 208, 164)), (230, (250, 236, 204)))
GRADES = {"bv_wet": tuple((v, tuple(round(c * k) for c, k in zip(rgb, (.70, .68, .66)))) for v, rgb in SAND),
          "bv_shoal": tuple((v, tuple(round(c * k) for c, k in zip(rgb, (.62, .82, .86)))) for v, rgb in SAND),
          "bv_shelf": tuple((v, tuple(round(c * k) for c, k in zip(rgb, (.26, .66, .82)))) for v, rgb in SAND),
          "bv_deep": tuple((v, tuple(round(c * k) for c, k in zip(rgb, (.07, .40, .66)))) for v, rgb in SAND),
          "*bv_sea": ((25, (18, 104, 146)), (60, (30, 134, 168)), (120, (104, 192, 204)), (200, (232, 248, 246)))}


def read_texture(filename, size=1024):
    """RGBA pixels of a prepared texture, without an image-library dependency."""
    path = Path(__file__).resolve().parent / "resources/textures" / filename
    data = path.read_bytes()
    if len(data) < 18:
        raise ValueError(f"truncated court texture: {path}")
    width, height = struct.unpack_from("<HH", data, 12)
    if data[1] or data[2] != 2 or data[16] != 32 or (width, height) != (size, size):
        raise ValueError(f"court texture must be a {size}x{size} uncompressed RGBA TGA: {path}")
    start = 18 + data[0]
    pixels = data[start:start + width * height * 4]
    if len(pixels) != width * height * 4:
        raise ValueError(f"truncated court pixels: {path}")
    rows = [pixels[y * width * 4:(y + 1) * width * 4] for y in range(height)]
    if not data[17] & 0x20:
        rows.reverse()
    if data[17] & 0x10:
        rows = [b"".join(row[x:x + 4] for x in range(len(row) - 4, -1, -4)) for row in rows]
    pixels = b"".join(rows)
    rgba = bytearray(pixels)
    rgba[0::4], rgba[2::4] = pixels[2::4], pixels[0::4]
    return bytes(rgba)


def court_textures():
    """``(width, RGBA pixels)`` by material name; the sand is painted over the artwork's grain."""
    sand, sea = read_texture("bv_sand.tga"), read_texture("#bv_sea.tga")
    images = {name: (1024, graded(sea if name == "*bv_sea" else sand, stops)) for name, stops in GRADES.items()}
    with ProcessPoolExecutor(min(len(PICTURES), os.cpu_count() or 1)) as pool:
        images.update(zip(PICTURES, pool.map(paint_sand, PICTURES, [sand] * len(PICTURES))))
    return images


def write_rgba(path, width, rgba):
    header = bytearray(18)
    header[2], header[16], header[17] = 2, 32, 0x28
    struct.pack_into("<HH", header, 12, width, len(rgba) // 4 // width)
    data = bytearray(rgba)
    data[0::4], data[2::4] = rgba[2::4], rgba[0::4]
    path.write_bytes(header + data)


def external_textures(game, court):
    """RGB companions keep daylight colours independent of Quake's palette."""
    destination = game / "textures/beach"
    destination.mkdir(parents=True, exist_ok=True)
    for name, (width, rgba) in court.items():
        write_rgba(destination / f"{name.replace('*', '#')}.tga", width, rgba)
    write_rgba(destination / f"{VEIL}.tga", 8, bytes(256))
    for name, color in (("bv_line", (24, 95, 162)),):
        write_tga(destination / f"{name}.tga", 64, 64, [(*color, 255)] * 4096)
    for name, base in (("bv_wood", (135, 102, 65)),):
        pixels = []
        for y in range(64):
            for x in range(64):
                grain = round(4 * math.sin(x * 0.9 + 0.4 * math.sin(y * 0.1)))
                pixels.append((*[c + grain for c in base], 255))
        write_tga(destination / f"{name}.tga", 64, 64, pixels)
    write_tga(destination / "sky_beach_back.tga", 128, 128,
              [(87, 160, 215, 255)] * 16384)
    clouds = [(22, 38, 11, 5), (85, 24, 18, 6), (72, 85, 13, 4),
              (118, 115, 20, 7), (15, 100, 15, 5)]
    pixels = []
    for y in range(128):
        for x in range(128):
            density = sum(math.exp(-((x - cx) / rx) ** 2 - ((y - cy) / ry) ** 2)
                          for cx, cy, rx, ry in clouds)
            pixels.append((242, 247, 250, min(150, round(density * 150))))
    write_tga(destination / "sky_beach_front.tga", 128, 128, pixels)


def value_noise(x, y, seed):
    x0, y0 = math.floor(x), math.floor(y)
    fx, fy = x - x0, y - y0
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b = lattice(x0, y0, seed), lattice(x0 + 1, y0, seed)
    c, d = lattice(x0, y0 + 1, seed), lattice(x0 + 1, y0 + 1, seed)
    return a + (b - a) * fx + (c + (d - c) * fx - a - (b - a) * fx) * fy


def cloud_noise(x, y, octaves=5):
    total, weight = 0, .5
    for octave in range(octaves):
        total += value_noise(x, y, octave) * weight
        # Turning each octave hides the lattice.
        x, y, weight = x * 1.62 - y * 1.21 + 7.3, x * 1.21 + y * 1.62 - 3.1, weight * .5
    return total


# QSS-M always throws model shadows toward -X, 0.7 units per unit of height.
# The baked sunlight and this painted sun agree with it.
SUN = (math.cos(math.radians(55)), 0, math.sin(math.radians(55)))


def sky_color(dx, dy, dz):
    toward = dx * SUN[0] + dy * SUN[1] + dz * SUN[2]
    if dz < 0:
        # Past the map's edge the sea and sand carry on into the haze.
        reach = 60 / max(1e-4, -dz)
        haze = 1 - math.exp(-max(0, reach - 1500) / 9000)
        water = smoothstep(-.006, .006, dy + dz * 6.5)
        near = [a + (b - a) * water for a, b in zip((212, 187, 144), (34, 127, 155))]
        return [a + (b - a) * haze for a, b in zip(near, (190, 219, 232))]
    haze = math.exp(-dz * 5.2)
    color = [a * (1 - haze) + b * haze for a, b in zip((38, 112, 196), (196, 222, 234))]
    if dz > .015:
        # Fair-weather cumulus on a flat deck, thinning toward the horizon.
        scale = 1.15 / (dz + .10)
        px, py = dx * scale + 3.1, dy * scale - 1.7
        body = cloud_noise(px, py)
        cover = smoothstep(.50, .70, body) * smoothstep(.015, .11, dz) * .94
        if cover > 0:
            # Compare with the density nearer the sun for lit tops and soft shade.
            shade = max(-1, min(1, (body - cloud_noise(px + SUN[0] * .22, py + SUN[1] * .22, 3) - .03) * 5))
            tone = [c + 14 * shade - 10 * smoothstep(.66, .84, body) for c in (240, 244, 249)]
            color = [c + (t - c) * cover for c, t in zip(color, tone)]
        streak = cloud_noise(px * .35 + 40, py * 1.5 + 9, 3)
        wisp = smoothstep(.50, .74, streak) * .30 * smoothstep(.1, .4, dz)
        color = [c + (246 - c) * wisp for c in color]
    glow = math.exp((toward - 1) * 14) * .16 + math.exp((toward - 1) * 120) * .5 + math.exp((toward - 1) * 3800)
    glow = min(1, glow)
    return [c + (t - c) * glow for c, t in zip(color, (255, 249, 228))]


SKY_FACES = dict(rt=(3, -1, 2), lf=(-3, 1, 2), bk=(1, 3, 2), ft=(-1, -3, 2), up=(-2, -1, 3), dn=(2, -1, -3))
SKY_SIZE = 1024


def sky_face(suffix, size=SKY_SIZE):
    transform = SKY_FACES[suffix]
    pixels = bytearray()
    for y in range(size):
        for x in range(size):
            b = (2 * x / (size - 1) - 1, 1 - 2 * y / (size - 1), 1)
            direction = [b[abs(i) - 1] * (1 if i > 0 else -1) for i in transform]
            length = math.sqrt(sum(c * c for c in direction))
            color = sky_color(*(c / length for c in direction))
            # A little ordered noise stops the smooth gradient banding.
            grain = lattice(x, y, 9) - .5
            pixels += bytes(max(0, min(255, round(c + grain))) for c in color) + b"\xff"
    return bytes(pixels)


def daylight_skybox(game):
    """Render a continuous directional sky into Quake's six skybox faces."""
    directory = game / "gfx/env"
    directory.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(min(6, os.cpu_count() or 1)) as pool:
        for suffix, face in zip(SKY_FACES, pool.map(sky_face, SKY_FACES)):
            write_rgba(directory / f"bv_beach{suffix}.tga", SKY_SIZE, face)


def generate_court(palette, build, game):
    """Build the clean court independently of the animated model assets."""
    build.mkdir(parents=True, exist_ok=True)
    (game / "maps").mkdir(parents=True, exist_ok=True)
    textures = {}
    court = court_textures()
    # Palette fallbacks for the RGB pictures, which carry the full artwork. Baked light
    # is sampled every 16 fallback pixels, so sand gets enough of them for whole shadows.
    matched = {}
    for name, (width, rgba) in court.items():
        height = len(rgba) // 4 // width
        step = width // 64 if name not in PICTURES else round(width * SAND_SCALE / picture_span(name)[0])
        pixels = []
        for y in range(step // 2, height, step):
            for x in range(step // 2, width, step):
                offset = (y * width + x) * 4
                color = tuple(c & ~3 for c in rgba[offset:offset + 3])
                if color not in matched:
                    matched[color] = nearest(palette, color)
                pixels.append(matched[color])
        textures[name] = texture(name, width // step, height // step, pixels)
    for name, color in (
        ("bv_line", (32, 88, 160)), ("bv_wood", (110, 85, 58)),
    ):
        index = nearest(palette, color)
        textures[name] = texture(name, 64, 64, [index] * 4096)
    textures[VEIL] = texture(VEIL, 64, 64, [255] * 4096)
    blue = nearest(palette, (74, 126, 161))
    cloud = nearest(palette, (205, 215, 215))
    pixels = [blue if x >= 128 else
              (cloud if math.sin(x / 15) + math.cos(y / 12) > 1 else 0)
              for y in range(128) for x in range(256)]
    textures["sky_beach"] = texture("sky_beach", 256, 128, pixels)
    wad = build / "beach.wad"
    write_wad(wad, textures)
    (build / "beach.map").write_text(court_map(wad))
    external_textures(game, court)
    daylight_skybox(game)


def generate(base, build, game):
    palette = palette_from(base)
    for directory in ("progs", "sound/beach", "gfx"):
        (game / directory).mkdir(parents=True, exist_ok=True)
    progs, reports = game / "progs", build / "model-quality"
    marker_model(progs / "bv_marker.mdl", palette)
    shadow_model(progs / "bv_shadow.mdl", palette)
    write_tga(game / "gfx/bv_hud.tga", 128, 128, font_pixels())
    # Each generator writes its own files, so they can run side by side.
    jobs = [(generate_athlete, game, reports), (generate_hands, game, reports), (generate_net, progs),
            (generate_scenery, progs), (generate_prints, progs), (generate_court, palette, build, game),
            (generate_ball, progs), (generate_sounds, game), (generate_hud, game / "gfx"), (generate_effects, game)]
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        for job in [pool.submit(*job) for job in jobs]:
            job.result()


def generate_sounds(game):
    for kind, duration in SOUNDS.items():
        write_sound(game / f"sound/beach/{kind}.wav", kind, duration, kind == "ocean")
