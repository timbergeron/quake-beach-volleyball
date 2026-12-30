#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 timbergeron
"""Check the exported equipment: scale, holes, lighting and flex poses."""
import math
import re
import unittest
from pathlib import Path

import net_print
from net_assets import (ANTENNA_TOP, BAND, BOTTOM, BOTTOM_STICKERS, CELL, FLEX, FRAME_COUNT, HALF_LENGTH, METRE,
                        PAD_OUTLINE, PAD_RADIUS, PAD_TOP, POST_HEIGHT, POST_RADIUS, POST_Y, PULSE, REGIONS,
                        ROWS, SHADER, TEXTURE_SIZE, TOP, TOP_STICKERS, WRAP, WRAP_CAPSULE, net_mesh, net_model, net_skin, paint_skin)
from iqmharness.format import encode, loads
from iqmharness.quality import check
from iqmharness.skin import CULL_JOINT, deform, matrices


class NetAssetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = loads(encode(net_model()))
        cls.cull = [j.name for j in cls.model.joints].index(CULL_JOINT)
        cls.mesh = cls.model.meshes[0]
        cls.parts = net_mesh().parts
        cls.poses = [deform(cls.mesh, matrices(cls.model, frame))[0] for frame in range(FRAME_COUNT)]

    def test_layout_and_every_pose(self):
        report = check(self.model, contract=dict(frames=FRAME_COUNT, triangle_budget=60000), poses=None)
        self.assertEqual([i for i in report["issues"] if i["code"] != "texture.unchecked"], [])
        self.assertLessEqual(self.model.vertices, 65535)
        self.assertEqual({s for m in self.model.meshes for s in m.skins}, {SHADER})
        self.assertTrue(all(math.isfinite(c) and 0 <= c <= 1 for uv in self.mesh.uv for c in uv))

    def test_regulation_measurements(self):
        checked = set()
        for name, part in self.parts.items():
            points = part.vertices
            span = lambda axis: (min(p[axis] for p in points), max(p[axis] for p in points))
            wanted = []
            if name.startswith("horizontal_bands"):
                wanted = [(1, (-HALF_LENGTH, HALF_LENGTH)), (2, (BOTTOM, TOP))]
            elif name.startswith("posts"):
                wanted = [(2, (0, POST_HEIGHT)), (1, (-POST_Y - 1.6, POST_Y + 1.6))]
            elif name.startswith("wraps"):
                wanted = [(2, WRAP)]
            elif name.startswith("antenna_stripes"):
                wanted = [(2, (BOTTOM, ANTENNA_TOP))]
            for axis, (low, high) in wanted:
                checked.add(name)
                self.assertAlmostEqual(span(axis)[0], low, delta=1/64, msg=name)
                self.assertAlmostEqual(span(axis)[1], high, delta=1/64, msg=name)
        self.assertEqual(len(checked), 4)
        self.assertTrue(0.07 <= BAND / METRE <= 0.10)

    def test_layout_follows_the_match_footage(self):
        part = lambda name: next(p for n, p in self.parts.items() if n.startswith(name))
        # No cross cord runs along a tape, and the mesh stays 10 cm square.
        self.assertLess(ROWS[0], TOP - BAND - .5)
        self.assertGreater(ROWS[-1], BOTTOM + BAND + .5)
        for upper, lower in zip(ROWS, ROWS[1:]):
            self.assertAlmostEqual(upper - lower, CELL, delta=.1)
        # The pads stop below the wrap, and neither reaches the net or the court.
        pads = part("padding").vertices
        self.assertAlmostEqual(max(p[2] for p in pads), PAD_TOP, delta=1.5)
        self.assertLess(max(p[2] for p in pads), WRAP[0])
        self.assertGreater(min(abs(p[1]) for p in pads), HALF_LENGTH + 8)
        # Stripes alternate from a red tip, so the first one above the net is white.
        stripes = part("antenna_stripes")
        red, white = ((REGIONS[c][0] / TEXTURE_SIZE, REGIONS[c][2] / TEXTURE_SIZE) for c in ("red", "white"))
        for low, wanted in ((ANTENNA_TOP - CELL, red), (TOP, white), (TOP - CELL, red)):
            tints = {wanted[0] < uv[0] < wanted[1] for p, uv in zip(stripes.vertices, stripes.coords)
                     if low - .01 <= p[2] <= low + .01}
            self.assertIn(True, tints, low)

    def test_pad_collision_follows_the_visible_pad(self):
        source = (Path(__file__).parent / "src/physics.qc").read_text()
        shape = source[source.index("BV_PadPoint =") : source.index("BV_PadInside =")]
        points = tuple(tuple(map(float, p)) for p in re.findall(r"return '0 (\S+) (\S+)'", shape))
        self.assertEqual(points, PAD_OUTLINE)
        shared = (Path(__file__).parent / "src/shared.qc").read_text()
        self.assertIn(f"BV_PAD_RADIUS = {PAD_RADIUS:g};", shared)
        self.assertIn(f"BV_PAD_TOP = {PAD_TOP:g};", shared)
        edges = list(zip(PAD_OUTLINE, PAD_OUTLINE[1:] + PAD_OUTLINE[:1]))
        turn = lambda a, b, p: (b[0]-a[0])*(p[1]-a[1]) - (b[1]-a[1])*(p[0]-a[0])
        for (a, b), (_, c) in zip(edges, edges[1:] + edges[:1]):
            self.assertGreater(turn(a, b, c), 0)

        def outside(x, y, z):
            """Distance from the collision surface; negative is inside it."""
            flat = 0
            if any(turn(a, b, (y, z)) < 0 for a, b in edges):
                flat = 1e9
                for a, b in edges:
                    d = (b[0]-a[0], b[1]-a[1])
                    t = max(0, min(1, ((y-a[0])*d[0] + (z-a[1])*d[1]) / (d[0]**2 + d[1]**2)))
                    flat = min(flat, math.hypot(y-a[0]-d[0]*t, z-a[1]-d[1]*t))
            return math.hypot(x, flat) - PAD_RADIUS

        gaps = [outside(x, abs(y)-POST_Y, z) for name, part in self.parts.items() if name.startswith("padding")
                for x, y, z in part.vertices if 4 < z < PAD_TOP - 4]
        self.assertGreater(len(gaps), 1000)
        # The cover is within about 4 cm of what the ball meets, except the seam.
        self.assertLess(max(gaps), 1.3)
        self.assertLess(sorted(abs(g) for g in gaps)[int(len(gaps) * 0.9)], 0.8)

    def test_post_and_wrap_collision_follow_what_shows(self):
        shared = (Path(__file__).parent / "src/shared.qc").read_text()
        constant = lambda name: float(re.search(rf"BV_{name} = ([\d.]+);", shared)[1])
        self.assertEqual(constant("POST_RADIUS"), POST_RADIUS)
        self.assertEqual(tuple(constant(f"WRAP_{n}") for n in ("RADIUS", "LOW", "HIGH")), WRAP_CAPSULE)
        for name, radius, low, high in (("posts", POST_RADIUS, POST_RADIUS, POST_HEIGHT-POST_RADIUS),
                                        ("wraps", *WRAP_CAPSULE)):
            part = next(p for n, p in self.parts.items() if n.startswith(name))
            for x, y, z in part.vertices:
                if z > PAD_TOP and math.hypot(x, abs(y)-POST_Y) > .1:
                    gap = math.dist((x, abs(y), z), (0, POST_Y, min(max(z, low), high))) - radius
                    # Within 4 cm, measured to the sharpest corners.
                    self.assertLess(abs(gap), 1.3, name)

    def test_stickers_read_left_to_right_from_both_courts(self):
        for tape in (TOP_STICKERS, BOTTOM_STICKERS):
            self.assertEqual([place for _, place in tape], [-place for _, place in reversed(tape)])
        faces = {-1: 0, 1: 0}
        for name, part in self.parts.items():
            if not name.startswith(("stickers", "signs")):
                continue
            for triangle in part.triangles:
                a, b, c = (part.vertices[i] for i in triangle)
                ua, ub, uc = (part.coords[i][0] for i in triangle)
                face = round(part.normals[triangle[0]][0])
                across = max((abs(ub-ua), b[1]-a[1], ub-ua), (abs(uc-ua), c[1]-a[1], uc-ua))
                if across[0] > 1e-6:
                    # +Y is on the left when looking along +X.
                    self.assertGreater(across[1] * across[2] * face, 0, name)
                    faces[face] += 1
        self.assertTrue(all(faces.values()))
        self.assertEqual({name for name, _ in TOP_STICKERS + BOTTOM_STICKERS} | {"sign"}, set(net_print.STICKERS))

    def test_opaque_skin(self):
        skin = net_skin()
        self.assertEqual(len(skin), TEXTURE_SIZE**2)
        self.assertEqual({p[3] for p in skin}, {255})
        self.assertEqual(len(paint_skin()), TEXTURE_SIZE**2)
        # White gutters keep the red pads out of the tape's small mip levels.
        for x, y in ((500, 60), (500, 300), (700, 1000)):
            self.assertGreater(min(skin[y*TEXTURE_SIZE+x][:3]), 190)

    def test_mesh_has_real_openings(self):
        def covers(triangle, y, z):
            sides = [(b[1]-a[1])*(z-a[2])-(b[2]-a[2])*(y-a[1]) for a, b in zip(triangle, triangle[1:]+triangle[:1])]
            return min(sides) > 1e-9 or max(sides) < -1e-9
        # The cull joint's hidden box is not drawn.
        triangles = [tuple(self.poses[0][i] for i in t) for t in self.mesh.triangles
                     if not any(self.cull in self.mesh.weights[i] for i in t)]
        for column in (15, 40, 65):
            for row in (1, 3, 6):
                y, z = -HALF_LENGTH+(column+.5)*CELL, (ROWS[row]+ROWS[row+1])/2
                self.assertFalse(any(covers(t, y, z) for t in triangles), (column, row))

    def test_only_the_cloth_flexes_and_it_settles(self):
        rest, furthest = self.poses[0], 0
        visible = [i for i, w in enumerate(self.mesh.weights) if self.cull not in w]
        for frame, pose in enumerate(self.poses):
            travel = [max(abs(a-b) for a, b in zip(rest[i], pose[i])) for i in visible]
            furthest = max(furthest, max(travel))
            if frame % len(PULSE) == 0:
                self.assertLess(max(travel), .01, frame)
            for i, distance in zip(visible, travel):
                self.assertLess(max(abs(a-b) for a, b in zip(rest[i][1:], pose[i][1:])), .01)
                if abs(rest[i][1]) > HALF_LENGTH+.5 or not BOTTOM+BAND <= rest[i][2] <= TOP-BAND:
                    self.assertLess(distance, .01, (frame, rest[i]))
        self.assertGreater(furthest, FLEX*.6)
        self.assertLessEqual(furthest, FLEX+.05)


if __name__ == "__main__":
    unittest.main()
