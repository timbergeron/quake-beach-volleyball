#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 timbergeron
"""Generate an original beach volleyball IQM and RGB skin with the stdlib."""

import argparse
import math
from pathlib import Path

from kit_texture import STROKES, smoothstep, stroke_distance
from player_assets import iqm_harness

iqm_harness()
from iqmharness.format import Frame, Joint, Mesh, Model
from iqmharness.materials import write_tga
from iqmharness.math3 import REST
from iqmharness.quality import export


RADIUS = 3.4  # Matches BV_RADIUS: 21.25 cm at 32 Quake units/metre.
TEXTURE_SIZE = 1024  # Equirectangular: twice as wide as it is high.
SHADER = "progs/bv_ball"
SPHERE_SUBDIVISIONS = 5


def sphere_mesh():
    """Uniform high-detail sphere, with stable meridian and polar UV corners.

    Icosahedral refinement keeps faces the same size everywhere, where a
    latitude/longitude mesh would crowd the poles.
    """
    golden = (1+math.sqrt(5))/2
    points = [(-1,golden,0),(1,golden,0),(-1,-golden,0),(1,-golden,0),
              (0,-1,golden),(0,1,golden),(0,-1,-golden),(0,1,-golden),
              (golden,0,-1),(golden,0,1),(-golden,0,-1),(-golden,0,1)]
    def project(p):
        length = math.sqrt(sum(c*c for c in p))
        return tuple(c*RADIUS/length for c in p)
    points = list(map(project, points))
    faces = [(0,11,5),(0,5,1),(0,1,7),(0,7,10),(0,10,11),
             (1,5,9),(5,11,4),(11,10,2),(10,7,6),(7,1,8),
             (3,9,4),(3,4,2),(3,2,6),(3,6,8),(3,8,9),
             (4,9,5),(2,4,11),(6,2,10),(8,6,7),(9,8,1)]
    for _ in range(SPHERE_SUBDIVISIONS):
        edges, refined = {}, []
        def midpoint(a,b):
            edge = tuple(sorted((a,b)))
            if edge not in edges:
                edges[edge] = len(points)
                points.append(project(tuple((x+y)*.5 for x,y in zip(points[a],points[b]))))
            return edges[edge]
        for a,b,c in faces:
            ab,bc,ca = midpoint(a,b),midpoint(b,c),midpoint(c,a)
            refined.extend(((a,ab,ca),(b,bc,ab),(c,ca,bc),(ab,bc,ca)))
        faces = refined
    base_uv = [((math.atan2(y,x)%math.tau)/math.tau, math.acos(max(-1,min(1,z/RADIUS)))/math.pi)
               for x,y,z in points]
    vertices, coords, triangles, lookup = [], [], [], {}
    for face in faces:
        corners = [list(base_uv[i]) for i in face]
        non_poles = [i for i,source in enumerate(face) if abs(points[source][2]) < RADIUS-1e-8]
        if max(corners[i][0] for i in non_poles)-min(corners[i][0] for i in non_poles) > .5:
            for uv in corners:
                if uv[0] < .5:
                    uv[0] += 1
        for index, source in enumerate(face):
            if abs(points[source][2]) > RADIUS-1e-8:
                corners[index][0] = sum(corners[j][0] for j in range(3) if j != index)*.5
        polygon = [(points[source],uv) for source,uv in zip(face,corners)]
        pieces = [(polygon,False)]
        if any(uv[0] > 1 for p,uv in polygon):
            pieces = []
            for upper in (False,True):
                clipped,previous = [],polygon[-1]
                for current in polygon:
                    inside = current[1][0] >= 1 if upper else current[1][0] <= 1
                    before = previous[1][0] >= 1 if upper else previous[1][0] <= 1
                    if inside != before:
                        fraction = (1-previous[1][0])/(current[1][0]-previous[1][0])
                        point = tuple(a+(b-a)*fraction for a,b in zip(previous[0],current[0]))
                        clipped.append((point,[1,previous[1][1]+(current[1][1]-previous[1][1])*fraction]))
                    if inside:
                        clipped.append(current)
                    previous = current
                if len(clipped) >= 3:
                    pieces.append((clipped,upper))
        for polygon,upper in pieces:
            ids = []
            for point,uv in polygon:
                uv = (uv[0]-(1 if upper else 0),uv[1])
                key = tuple(round(x,12) for x in (*point,*uv))
                if key not in lookup:
                    lookup[key] = len(vertices)
                    vertices.append(point)
                    coords.append(uv)
                if not ids or lookup[key] != ids[-1]:
                    ids.append(lookup[key])
            if len(ids)>1 and ids[0]==ids[-1]:
                ids.pop()
            for i in range(1,len(ids)-1):
                # Source icosahedron is CCW; QSS-M alias faces are clockwise.
                triangles.append((ids[0],ids[i+1],ids[i]))
    return vertices, coords, triangles


def ball_model():
    vertices, coords, triangles = sphere_mesh()
    mesh = Mesh("ball", [SHADER], vertices, vertices, coords, [{0: 1}]*len(vertices), triangles)
    return Model([Joint("ball")], [mesh], [Frame("rest", [REST])])


def panel_centres():
    """Ten spherical cells: two caps and two staggered rings of four panels."""
    centres = [(0, 0, 1), (0, 0, -1)]
    for latitude, offset in ((0.38, 0), (-0.38, math.pi / 4)):
        for i in range(4):
            angle = offset + i * math.pi / 2
            centres.append((math.cos(latitude) * math.cos(angle),
                            math.cos(latitude) * math.sin(angle), math.sin(latitude)))
    return centres


def ball_skin(size=TEXTURE_SIZE):
    """Twisted spherical panels with recessed bonded seams, dimples and leather grain.

    All artwork is procedural: no product photography, logos or external maps.
    Direction-space sampling keeps both the UV meridian and pole caps seamless.
    """
    centres = panel_centres()
    # Warm athletic off-white, vivid sun yellow, deep pro cobalt blue.
    white, yellow, blue = (238, 236, 224), (246, 200, 30), (22, 84, 168)
    colours = (white, white, yellow, blue, white, yellow, blue, yellow, white, blue)
    pixels = []
    letters, left = [], -0.5 * sum(STROKES[c][0] for c in "BEACH")
    for character in "BEACH":
        letters.append((left, *STROKES[character]))
        left += STROKES[character][0]
    for y in range(size // 2):
        latitude = math.pi * (0.5 - (y + 0.5) / (size // 2))
        cos_lat, sin_lat = math.cos(latitude), math.sin(latitude)
        # Keep polar rows ultra-clean so pole caps stay uniform and crisp.
        pole_damp = smoothstep(0.08, 0.28, cos_lat)
        for x in range(size):
            longitude = math.tau * (x + 0.5) / size
            # A smooth twist turns cell boundaries into flowing panel curves.
            angle = longitude - 0.55 * math.sin(2 * latitude)
            direction = (cos_lat * math.cos(angle), cos_lat * math.sin(angle), sin_lat)
            scores = [sum(a * b for a, b in zip(direction, centre)) for centre in centres]
            first, second = sorted(range(10), key=lambda i: scores[i], reverse=True)[:2]
            separation = math.sqrt(sum((a - b) ** 2 for a, b in
                                       zip(centres[first], centres[second])))
            edge = (scores[first] - scores[second]) / separation
            # Bonded panel seam: narrow recessed groove, puffed edge cushion lip, soft rolloff.
            groove = math.exp(-(edge / 0.0055) ** 2)
            shoulder = math.exp(-(edge / 0.022) ** 2)
            lip = math.exp(-((edge - 0.017) / 0.009) ** 2) * 0.032
            shade = 1.0 - 0.14 * shoulder - 0.50 * groove + lip
            dx, dy, dz = direction
            # Fine embossed synthetic-leather pebble micro-grain in 3D direction space.
            pebble = (math.sin(dx * 510 + dy * 173 + dz * 89) *
                      math.sin(dy * 487 - dz * 211 + dx * 131) * 3.0 +
                      math.sin(dz * 790 - dx * 313) * 1.4) * pole_damp
            # Mikasa-style embossed spherical dimples with recessed pit & subtle rim highlight.
            dimple_pit = 0.0
            dimple_rim = 0.0
            for a, b, w in ((dx, dy, dz * dz), (dy, dz, dx * dx), (dz, dx, dy * dy)):
                cell = math.cos(a * 175) * math.cos(b * 175)
                if cell > 0.52:
                    dimple_pit += (cell - 0.52) * w
                elif cell > 0.34:
                    dimple_rim += (cell - 0.34) * (0.52 - cell) * w
            tactile = (pebble - dimple_pit * 22.0 * pole_damp + dimple_rim * 38.0 * pole_damp)
            # Subtle warm patina inside seam crevices, clean vivid panel centers.
            base_c = colours[first]
            seam_tint = 0.06 * shoulder * (1.0 - groove)
            color = [max(0, min(255, round((c * (1.0 - seam_tint) + 210 * seam_tint) * shade + tactile)))
                     for c in base_c]

            # Original BEACH wordmark centred on the northern white side panel.
            label_x = (angle % math.tau - math.pi) * cos_lat
            label_y = latitude - 0.38
            if first == 4 and abs(label_y) < 0.11 and abs(label_x) < 0.36:
                along, up = label_x / 0.15, label_y / 0.15 + 0.5
                near = min(stroke_distance(along - start, up, lines) for start, width, lines in letters
                           if start - 0.2 < along < start + width + 0.2) if abs(along) < 2.1 else 1
                ink = 1 - smoothstep(0.072, 0.112, near)
                # Subtle accent underline bar beneath BEACH wordmark.
                bar = (1 - smoothstep(0.015, 0.032, abs(up + 0.12))) * (1 - smoothstep(1.65, 1.85, abs(along)))
                if bar > 0:
                    color = [round(a + (b - a) * bar * 0.85) for a, b in zip(color, (242, 188, 28))]
                color = [round(a + (b - a) * ink) for a, b in zip(color, (20, 56, 102))]
            # Detailed recessed rubber inflation valve with bevel ring on opposite white panel.
            valve_angle = (angle - 5 * math.pi / 4 + math.pi) % math.tau - math.pi
            valve_distance = math.hypot(valve_angle * cos_lat, latitude + 0.38)
            if first == 8 and valve_distance < 0.032:
                if valve_distance > 0.022:
                    color = [round(c * 0.84) for c in color]
                elif valve_distance > 0.012:
                    color = [56, 63, 70]
                else:
                    color = [22, 26, 32]
            pixels.append((*color, 255))
    return pixels


def generate_ball(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    write_tga(directory / "bv_ball.tga", TEXTURE_SIZE, TEXTURE_SIZE // 2, bytes(c for p in ball_skin() for c in p))
    return export(ball_model(), directory / "bv_ball.iqm", directory.parent,
                  dict(frames=1, dimensions=[2 * RADIUS] * 3))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("dist/beachvolley/progs"))
    args = parser.parse_args()
    generate_ball(args.output)
    print(f"Generated {args.output / 'bv_ball.iqm'} and bv_ball.tga")
