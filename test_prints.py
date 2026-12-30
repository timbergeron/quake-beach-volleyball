# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 timbergeron
"""Marks in the sand must match the feet that make them and the sand they lie on."""
import math
import re
import unittest

import assets
import player_assets as player
import prints
from iqmharness.format import encode, loads
from iqmharness.quality import check
from iqmharness.skin import deform, matrices

SOURCE = (player.HERE/"src/sand.qc").read_text()


def constant(name):
    return float(re.search(rf"const float {name} = ([-\d.]+);", SOURCE)[1])


class Prints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = loads(encode(prints.model()))

    def test_model_shows_one_mark_a_frame(self):
        report = check(self.model, contract=dict(frames=len(prints.MARKS), triangle_budget=400), poses=4)
        self.assertEqual([i for i in report["issues"] if i["code"] != "texture.unchecked"], [])
        self.assertLessEqual(len(self.model.joints), 64)
        mesh = self.model.meshes[0]
        for frame, (*_, width) in enumerate(prints.MARKS):
            points = deform(mesh, matrices(self.model, frame))[0]
            for mark in range(len(prints.MARKS)):
                reach = max(abs(p[0]) for p in points[4*mark:4*mark+4])
                if mark == frame:
                    self.assertAlmostEqual(reach, width/2, delta=.05)
                else:
                    self.assertLess(reach, .1)

    def test_game_uses_the_same_frames(self):
        for kind, first in prints.FIRST.items():
            self.assertEqual(constant(f"BV_PRINT_{kind.upper()}"), first, kind)
        counts = {kind: count for kind, count, _ in prints.KINDS}
        for name, kind in (("HEADINGS", "left"), ("HEADINGS", "right"), ("SCUFFS", "scuff"), ("LANDINGS", "landing"),
                           ("BALLS", "ball"), ("DIVES", "dive")):
            self.assertEqual(constant("BV_PRINT_"+name), counts[kind])

    def test_marks_follow_the_drawn_sand(self):
        self.assertEqual((player.HERE/"src/sand_relief.qc").read_text(), prints.relief_qc())
        # The grid must have the same corners as the triangles in the map.
        for x in (-400, -20, 0, 380):
            for y in (-240, 0, 220):
                self.assertEqual(assets.patch_size(x, y), prints.PITCH)
                self.assertEqual(assets.sand_point(x, y)[2], assets.sand_height(x, y))

    def test_steps_land_under_the_feet(self):
        """Pose the athlete halfway through each stance and find the sole."""
        rows = re.findall(r"clip == BV_ANIM_(\w+)\) \{ (.*?) \}", SOURCE)
        self.assertEqual({name for name, _ in rows}, {"RUN", "JOG", "BACKPEDAL", "SHUFFLE_L", "SHUFFLE_R", "CROSS_L", "CROSS_R"})
        model = loads((player.HERE/"dist/beachvolley/progs/bv_athlete.iqm").read_bytes())
        joints = {j.name: i for i, j in enumerate(model.joints)}
        clips = {c.name: c for c in player.CLIPS}
        frames = (player.HERE/"src/animation_frames.qc").read_text()
        for name, row in rows:
            values = {}
            for part in row.split(";"):
                *names, value = [p.strip() for p in part.split("=")]
                values.update({n: float(value) for n in names if n})
            count = int(re.search(rf"BV_ANIM_{name}_COUNT = (\d+)", frames)[1])
            for side, letter in (("left", "L"), ("right", "R")):
                transforms = matrices(model, clips[name.lower()].start+round(values[side]*count) % count)
                sole = [p for mesh in model.meshes for p, w in zip(deform(mesh, transforms)[0], mesh.weights)
                        if w.get(joints[f"foot.{letter}"], 0) > .5]
                self.assertLess(min(p[2] for p in sole), -23.8, f"{name} {side} foot is in the air")
                middle = [(min(p[i] for p in sole)+max(p[i] for p in sole))/2 for i in (0, 1)]
                self.assertLess(math.dist(middle, (values[side+"_x"], values[side+"_y"])), 1.2, f"{name} {side}")


if __name__ == "__main__":
    unittest.main()
