# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 timbergeron
"""The scenery must fit engine limits, loop smoothly and leave the court clear."""
import unittest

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


if __name__ == "__main__":
    unittest.main()
