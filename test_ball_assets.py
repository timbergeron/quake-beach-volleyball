#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 timbergeron
"""Check the exported ball bytes, winding, lighting normals, and texture wrap."""
import math
import unittest

from ball_assets import RADIUS, SHADER, ball_model, ball_skin
from player_assets import cross, dot, sub
from iqmharness.format import encode, loads


class VolleyballAssetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = loads(encode(ball_model()))
        cls.mesh = cls.model.meshes[0]
        cls.skin = ball_skin(128)

    def test_layout_and_skin(self):
        self.assertEqual((len(self.model.meshes), len(self.model.frames)), (1, 1))
        self.assertEqual(self.mesh.skins, [SHADER])
        self.assertGreaterEqual(self.model.triangles, 20000)
        self.assertLessEqual(self.model.vertices, 65535)

    def test_radius_winding_and_normals(self):
        for vertex, normal in zip(self.mesh.positions, self.mesh.normals):
            self.assertAlmostEqual(math.hypot(*vertex), RADIUS, delta=.014)
            self.assertGreater(dot(vertex, normal)/math.hypot(*vertex), .999)
        for face in self.mesh.triangles:
            a, b, c = (self.mesh.positions[i] for i in face)
            # Quake's clockwise winding gives a negative outward cross product.
            self.assertLess(dot(cross(sub(b, a), sub(c, a)), a), 0)

    def test_uv_wrap_does_not_cross_a_face(self):
        self.assertTrue(all(0 <= c <= 1 for uv in self.mesh.uv for c in uv))
        for face in self.mesh.triangles:
            us = [self.mesh.uv[i][0] for i in face]
            self.assertLessEqual(max(us)-min(us), .5)

    def test_skin_colours_poles_and_meridian(self):
        width, height = 128, 64
        self.assertEqual(len(self.skin), width*height)
        self.assertTrue(all(p[3] == 255 for p in self.skin))
        white = sum(min(p[:3]) > 190 for p in self.skin)
        yellow = sum(p[0] > 190 and p[1] > 140 and p[2] < 80 for p in self.skin)
        blue = sum(p[2] > 110 and p[0] < 60 for p in self.skin)
        self.assertTrue(all(count > 700 for count in (white, yellow, blue)), (white, yellow, blue))
        # The cap remains one colour even where UV longitudes meet at the pole.
        for row in (0, height-1):
            samples = self.skin[row*width:(row+1)*width]
            self.assertLess(max(p[0] for p in samples)-min(p[0] for p in samples), 14)
        differences = [abs(self.skin[y*width][c]-self.skin[y*width+width-1][c]) for y in range(height) for c in range(3)]
        self.assertLess(sum(differences)/len(differences), 12)


if __name__ == "__main__":
    unittest.main()
