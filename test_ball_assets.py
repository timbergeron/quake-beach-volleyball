#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 timbergeron
"""Check the exported ball bytes, winding, lighting normals, and texture wrap."""
import math
from pathlib import Path
import unittest

from ball_assets import RADIUS, SHADER, TEXTURE_SIZE, ball_model, ball_skin
from player_assets import cross, dot, sub
from iqmharness.format import encode, loads
from iqmharness.skin import deform, matrices
from iqmharness.materials import read_rgba


class VolleyballAssetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = loads(encode(ball_model()))
        cls.mesh = cls.model.meshes[0]
        cls.skin = ball_skin(128)
        # Exclude only the invisible culling hull added by iqmharness.
        cull = len(cls.model.joints)-1
        cls.shell = [i for i, w in enumerate(cls.mesh.weights) if cull not in w]
        cls.faces = [face for face in cls.mesh.triangles if cull not in cls.mesh.weights[face[0]]]

    def test_layout_and_skin(self):
        self.assertEqual(self.model.joints[-1].name, "cull_bounds")
        self.assertEqual((len(self.model.meshes), len(self.model.frames)), (1, 7))
        self.assertEqual(self.mesh.skins, [SHADER])
        self.assertGreaterEqual(self.model.triangles, 20000)
        self.assertLessEqual(self.model.vertices, 65535)

    def test_set_pressure_is_local_and_reversible(self):
        rest = deform(self.mesh, matrices(self.model, 0))[0]
        for i in range(6):
            axis, sign = i//2, 1 if i % 2 == 0 else -1
            pressed = deform(self.mesh, matrices(self.model, i+1))[0]
            self.assertAlmostEqual(max(sign*p[axis] for p in pressed), RADIUS-.16, delta=.01)
            for index in self.shell:
                p, q = rest[index], pressed[index]
                if sign*p[axis] <= 0:
                    self.assertLess(math.dist(p, q), .001)
                self.assertLessEqual(math.dist(p, q), .161)
                self.assertGreaterEqual(math.hypot(*q), RADIUS-.18)
        self.assertEqual(rest, deform(self.mesh, matrices(self.model, 0))[0])

    def test_radius_winding_and_normals(self):
        for i in self.shell:
            vertex, normal = self.mesh.positions[i], self.mesh.normals[i]
            self.assertAlmostEqual(math.hypot(*vertex), RADIUS, delta=.014)
            self.assertGreater(dot(vertex, normal)/math.hypot(*vertex), .999)
        for face in self.faces:
            a, b, c = (self.mesh.positions[i] for i in face)
            # Quake's clockwise winding gives a negative outward cross product.
            self.assertLess(dot(cross(sub(b, a), sub(c, a)), a), 0)

    def test_uv_wrap_does_not_cross_a_face(self):
        self.assertTrue(all(0 <= c <= 1 for uv in self.mesh.uv for c in uv))
        for face in self.faces:
            us = [self.mesh.uv[i][0] for i in face]
            self.assertLessEqual(max(us)-min(us), .5)

    def test_shipped_panel_layout_and_print(self):
        width, height, rgba = read_rgba(Path(__file__).parent/"resources/models/bv_ball.tga")
        self.assertEqual((width, height), (TEXTURE_SIZE, TEXTURE_SIZE//2))

        def sample(y, z, reverse=False):
            x = math.sqrt(1-y*y-z*z) * (1 if reverse else -1)
            u = int((math.atan2(y, x) % math.tau)*width/math.tau)
            v = int(math.acos(z)*height/math.pi)
            offset = 4*(u+v*width)
            return tuple(rgba[offset:offset+3])

        # The yellow stripe tapers into the blue side panels.
        for sign in (-1, 1):
            self.assertLess(sample(0, sign*.22)[2], 30)
            self.assertGreater(min(sample(.78, sign*.22)), 210)
            self.assertGreater(sample(sign*.95, .2)[2], 140)
        # The star sits over the I on the viewer's left. A mirrored or
        # upside-down print would still pass colour and seam checks.
        self.assertGreater(sample(.32, .21)[2], 90)
        self.assertLess(sample(-.32, .21)[2], 30)
        self.assertLess(max(sample(0, .64)), 55)   # BEACH PRO
        self.assertLess(max(sample(0, -.52)), 55)  # FIVB
        self.assertLess(max(sample(.19, -.27, reverse=True)), 55)  # valve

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
