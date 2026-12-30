# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 timbergeron
"""The scenery must fit engine limits, loop smoothly and leave the court clear."""
import re
import unittest
from pathlib import Path

import assets
import sand
import scenery
from iqmharness.format import encode, loads
from iqmharness.quality import check
from iqmharness.skin import CULL_JOINT, deform, matrices


class Scenery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {name: loads(encode(scenery.model(name))) for name in scenery.MODELS}

    def test_limits_and_poses(self):
        for name, model in self.models.items():
            self.assertLessEqual(model.vertices, 65535, name)
            self.assertLessEqual(len(model.joints), 64, name)
            report = check(model, contract=dict(frames=scenery.FRAMES, triangle_budget=60000), poses=4)
            self.assertEqual([i for i in report["issues"] if i["code"] != "texture.unchecked"], [], name)

    def test_nothing_enters_the_playing_area(self):
        for name, model in self.models.items():
            cull = [j.name for j in model.joints].index(CULL_JOINT)
            for frame in range(0, scenery.FRAMES, 16):
                transforms = matrices(model, frame)
                for mesh in model.meshes:
                    for p, w in zip(deform(mesh, transforms)[0], mesh.weights):
                        if cull not in w and abs(p[0]) < 256+90 and abs(p[1]) < 128+30:
                            self.fail(f"{name} {mesh.name} enters the court at {p}")

    def test_breeze_loop_has_no_jump(self):
        for name, model in self.models.items():
            step = lambda a, b: max(abs(x-y) for j, k in zip(model.frames[a].pose, model.frames[b].pose)
                                    for x, y in zip(j[1], k[1]))
            usual = max(step(i, i+1) for i in range(scenery.FRAMES-1))
            self.assertLessEqual(step(scenery.FRAMES-1, 0), usual*1.05+1e-4, name)


class Sand(unittest.TestCase):
    def test_court_relief_stays_close_to_level_ground(self):
        heights = [assets.mesh_height(x, y) for x in range(-300, 300, 7) for y in range(-160, 160, 7)]
        self.assertGreaterEqual(min(heights), scenery.RELIEF_LOW)
        self.assertLessEqual(max(heights), scenery.RELIEF_HIGH)
        self.assertGreater(max(heights)-min(heights), .8)
        # The clear sheet that carries model shadows must clear the sand below it.
        (x0, y0, low), (x1, y1, _) = assets.VEIL_BOX
        self.assertLess(max(assets.mesh_height(x, y) for x in range(x0, x1, 20) for y in range(y0, y1+1, 20)), low)
        # Shadows, the landing marker and sand puffs are drawn from this height.
        source = (Path(__file__).parent/"src/shared.qc").read_text()
        top = float(re.search(r"BV_SAND_TOP = ([\d.]+)", source)[1])
        self.assertGreater(top, scenery.RELIEF_HIGH)

    def test_visible_sand_covers_the_solid_beach(self):
        # Both surfaces split along the same diagonals, so checking corners is enough.
        for corners, _ in assets.sand_triangles():
            for x, y, z in corners:
                solid = assets.solid_surface(x, y)
                self.assertGreater(z, assets.FLOOR if solid < .01 else solid-.01, (x, y))

    def test_court_lines_are_regulation(self):
        # The tape is cut to follow the sand, so join each line's pieces again.
        width, seen = .05*32, set()
        for block in assets.court_lines():
            self.assertIn(" bv_line ", block)
            points = [tuple(map(float, p.split())) for p in re.findall(r"\( ([^()]*) \)", block)]
            xs, ys = ([p[axis] for p in points] for axis in (0, 1))
            for name, low, high in (("west", min(xs), max(xs)), ("east", -max(xs), -min(xs))):
                if abs(low+256) < 1e-3 and abs(high+256-width) < 1e-3:
                    seen.add(name)
                    break
            else:
                for name, low, high in (("south", min(ys), max(ys)), ("north", -max(ys), -min(ys))):
                    if abs(low+128) < 1e-3 and abs(high+128-width) < 1e-3:
                        seen.add(name)
                        break
                else:
                    self.fail(f"not a 5 cm boundary line: x {min(xs)}..{max(xs)}, y {min(ys)}..{max(ys)}")
        # Two end lines and two side lines, with no center line.
        self.assertEqual(seen, {"west", "east", "south", "north"})

    def test_every_picture_meets_the_next_without_a_seam(self):
        tile = sand.trampled(77)
        light, size = sand.daylight(tile), sand.GRID
        for name, make in sand.PICTURES.items():
            if not make:
                continue
            field = sand.joined(make(), tile)
            lit = sand.daylight(field)
            for i in range(field.wide):
                for j in (0, field.tall-1):
                    self.assertAlmostEqual(lit[j*field.wide+i], light[j*size+i % size], 4, name)
            for j in range(field.tall):
                for i in (0, field.wide-1):
                    self.assertAlmostEqual(lit[j*field.wide+i], light[j*size+i % size], 4, name)


if __name__ == "__main__":
    unittest.main()
