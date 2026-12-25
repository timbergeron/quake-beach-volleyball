#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 timbergeron
"""Check the exported equipment: scale, holes, lighting and flex poses."""
import math
import unittest

from net_assets import (ANTENNA_TOP, BAND, BOTTOM, CELL, FLEX, FRAME_COUNT, HALF_LENGTH, POST_HEIGHT,
                        PULSE, SHADER, TEXTURE_SIZE, TOP, cross, dot, net_mesh, net_model, net_skin, sub)
from iqmharness.format import encode, loads
from iqmharness.quality import check
from iqmharness.skin import CULL_JOINT, deform, matrices


class NetAssetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = loads(encode(net_model()))
        cls.cull = [j.name for j in cls.model.joints].index(CULL_JOINT)
        cls.mesh = cls.model.meshes[0]
        cls.poses = [deform(cls.mesh, matrices(cls.model, frame))[0] for frame in range(FRAME_COUNT)]

    def test_layout_and_every_pose(self):
        report = check(self.model, contract=dict(frames=FRAME_COUNT, triangle_budget=60000), poses=None)
        self.assertEqual([i for i in report["issues"] if i["code"] != "texture.unchecked"], [])
        self.assertLessEqual(self.model.vertices, 65535)
        self.assertEqual({s for m in self.model.meshes for s in m.skins}, {SHADER})
        self.assertTrue(all(math.isfinite(c) and 0 <= c <= 1 for uv in self.mesh.uv for c in uv))

    def test_regulation_measurements(self):
        checked = set()
        for name, part in net_mesh().parts.items():
            points = part.vertices
            span = lambda axis: (min(p[axis] for p in points), max(p[axis] for p in points))
            wanted = []
            if name.startswith("horizontal_bands"):
                wanted = [(1, (-HALF_LENGTH, HALF_LENGTH)), (2, (BOTTOM, TOP))]
            elif name.startswith("padded_posts"):
                wanted = [(2, (0, POST_HEIGHT))]
            elif name.startswith("antenna_stripes"):
                wanted = [(2, (TOP, ANTENNA_TOP))]
            for axis, (low, high) in wanted:
                checked.add(name)
                self.assertAlmostEqual(span(axis)[0], low, delta=1/64, msg=name)
                self.assertAlmostEqual(span(axis)[1], high, delta=1/64, msg=name)
        self.assertEqual(len(checked), 3)

    def test_opaque_skin(self):
        skin = net_skin()
        self.assertEqual(len(skin), TEXTURE_SIZE**2)
        self.assertEqual({p[3] for p in skin}, {255})

    def test_mesh_has_real_openings(self):
        def covers(triangle, y, z):
            sides = [(b[1]-a[1])*(z-a[2])-(b[2]-a[2])*(y-a[1]) for a, b in zip(triangle, triangle[1:]+triangle[:1])]
            return min(sides) > 1e-9 or max(sides) < -1e-9
        # The cull joint's hidden box is not drawn.
        triangles = [tuple(self.poses[0][i] for i in t) for t in self.mesh.triangles
                     if not any(self.cull in self.mesh.weights[i] for i in t)]
        for column in (15, 40, 65):
            for row in (1, 3, 6):
                y, z = -HALF_LENGTH+(column+.5)*CELL, BOTTOM+BAND+(row+.5)*CELL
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
                if abs(rest[i][1]) > HALF_LENGTH+.5 or rest[i][2] < BOTTOM-1 or rest[i][2] > TOP+1:
                    self.assertLess(distance, .01, (frame, rest[i]))
        self.assertGreater(furthest, FLEX*.6)
        self.assertLessEqual(furthest, FLEX+.05)


if __name__ == "__main__":
    unittest.main()
