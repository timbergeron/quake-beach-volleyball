#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 timbergeron
"""Generate a beach volleyball IQM and RGB skin with the stdlib."""

import argparse
import math
from pathlib import Path

from ball_print import front_ink, rear_ink
from kit_texture import smoothstep
from player_assets import iqm_harness

iqm_harness()
from iqmharness.format import Frame, Joint, Mesh, Model
from iqmharness.materials import write_tga
from iqmharness.math3 import REST
from iqmharness.quality import export
from iqmharness.skin import add_cull_bounds


RADIUS = 3.4  # Matches BV_RADIUS: 21.25 cm at 32 Quake units/metre.
TEXTURE_SIZE = 2048  # Equirectangular: twice as wide as it is high.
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
    # Weight the stitched shell by the squared direction cosines. Each
    # vertex blends at most three caps. Pick the cap facing the fingers at
    # contact without turning the ball or changing its physical radius.
    axes = ("+x", "-x", "+y", "-y", "+z", "-z")
    joints = [Joint("ball")] + [Joint("cap"+axis, 0) for axis in axes]
    weights = [{1 + 2*i + int(x < 0): (x/RADIUS)**2 for i, x in enumerate(p) if abs(x) > 1e-7}
               for p in vertices]
    mesh = Mesh("ball", [SHADER], vertices, vertices.copy(), coords, weights, triangles)
    frames = [Frame("rest", [REST]*len(joints))]
    for i, axis in enumerate(axes):
        # A few millimetres of give under the pads, tapering to zero at
        # the equator. The opposite face retains its round profile.
        offset = [0., 0., 0.]
        offset[i//2] = .16 if i % 2 else -.16
        pose = [REST]*len(joints)
        pose[i+1] = (REST[0], tuple(offset))
        frames.append(Frame("press"+axis, pose))
    return add_cull_bounds(Model(joints, [mesh], frames))


WHITE, GOLD, BLUE = (244, 243, 239), (255, 207, 5), (17, 65, 171)
CORAL = (247, 78, 86)


def _blend(a, b, t):
    return tuple(c + (d-c)*t for c, d in zip(a, b))


def _dots(u, v, strength, pixel):
    """Staggered halftone. Fade to the average ink coverage below print resolution."""
    if strength <= 0:
        return 0
    pitch = .031
    row = round(v/pitch)
    col = u/pitch + .5*(row % 2)
    distance = math.hypot(col-round(col), v/pitch-row)
    radius = .34*strength
    blur = .5*pixel/pitch
    ink = 1-smoothstep(radius-blur, radius+blur, distance)
    return ink + (math.pi*radius*radius-ink)*smoothstep(.28, .85, pixel/pitch)


def panel(x, y, z, pixel):
    """Three front panels, four wraparound side panels and three rear panels."""
    side = .38 + .26*z*z if x < 0 else .415 - .245*z*z
    edge = abs(x)-side
    if x < -side:
        # The edges of the gold stripe draw together near the ends.
        stripe = abs(z)-(.090+.247*x*x)
        colour = GOLD if stripe < 0 else WHITE
        ink, amount = front_ink(x, y, z, 262*pixel)
        if amount:
            colour = _blend(colour, ink, amount)
        return colour, min(edge, abs(stripe))
    if x > side:
        stripe = abs(y)-.72*(1-.82*z*z)
        colour = WHITE
        if stripe > 0:
            tint = smoothstep(.48, .87, abs(z))
            ink = _dots(math.asin(x), math.asin(z), 1-abs(2*tint-1), pixel)
            colour = _blend(GOLD, CORAL, tint*.66+ink*.56)
        elif -.61 < y < -.25 and abs(z) < .69:
            colour = _blend(colour, (22, 24, 34), rear_ink(y, z, 262*pixel))
        # Recessed inflation valve on the reverse.
        valve = math.hypot(y-.19, z+.27)
        if valve < .038:
            colour = (20, 24, 32) if valve < .012 else (66, 72, 81) if valve < .028 else (186, 184, 177)
        return colour, min(edge, abs(stripe))

    # Each pair of blue wings meets across a horizontal seam. The red dots
    # shrink away from that seam. The crown transitions from gold to coral.
    across, rise = math.asin(x), math.atan2(abs(z), abs(y))
    if rise < .44:
        amount = _dots(across, rise, 1-smoothstep(.02, .44, rise), pixel)
        colour = _blend(BLUE, CORAL, amount)
    else:
        crown = smoothstep(.92, .988, abs(z))
        warm = smoothstep(-.26, .14, x)
        base = _blend(BLUE, GOLD, warm*smoothstep(.91, .948, abs(z)))
        amount = _dots(x, y, 1-abs(2*crown-1), pixel)
        colour = _blend(base, CORAL, crown+(1-crown)*amount)
    return colour, min(-edge, abs(z), abs(y))


def _pixels(size):
    """Sample the stitched cover in direction space, including the UV join."""
    pixel = math.tau/size
    angles = [(math.cos(pixel*(i+.5)), math.sin(pixel*(i+.5))) for i in range(size)]
    for row in range(size//2):
        theta = pixel*(row+.5)
        radius, z = math.sin(theta), math.cos(theta)
        grain = smoothstep(.04, .22, radius)
        for dx, dy in angles:
            x, y = dx*radius, dy*radius
            colour, edge = panel(x, y, z, pixel)
            # A small dark valley between two rounded bonded edges.
            shade = (1 - .37*math.exp(-(edge/.0045)**2) - .11*math.exp(-(edge/.013)**2)
                     + .025*math.exp(-((edge-.016)/.008)**2))
            # Fade the polar seam where many UV samples collapse to a point.
            shade = 1 + grain*(shade-1)
            # Embossing in three local planes, blended by the surface normal.
            pit = 0
            for a, b, weight in ((x, y, z*z), (y, z, x*x), (z, x, y*y)):
                d = math.cos(a*180)*math.cos(b*180)
                if d > .46:
                    pit += weight*(d-.46)
            fine = math.sin(x*510+y*173+z*89)*math.sin(y*487-z*211+x*131)
            tactile = grain*(fine*4-pit*25)
            yield tuple(max(0, min(255, round(c*shade+tactile))) for c in colour)+(255,)


def ball_skin(size=TEXTURE_SIZE):
    return list(_pixels(size))


def generate_ball(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    rgba = bytes(c for p in _pixels(TEXTURE_SIZE) for c in p)
    write_tga(directory / "bv_ball.tga", TEXTURE_SIZE, TEXTURE_SIZE // 2, rgba)
    return export(ball_model(), directory / "bv_ball.iqm", directory.parent,
                  dict(frames=7, dimensions=[2 * RADIUS] * 3))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("dist/beachvolley/progs"))
    args = parser.parse_args()
    generate_ball(args.output)
    print(f"Generated {args.output / 'bv_ball.iqm'} and bv_ball.tga")
