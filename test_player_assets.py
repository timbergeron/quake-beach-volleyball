# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 timbergeron
"""Regressions for folded joints, limb lengths, kits, frame agreement and scale."""
import math
import unittest

import athlete_model as athlete
import athlete_rig as rig
import kit_texture as kit
import player_assets as player
from iqmharness.format import encode, loads
from iqmharness.math3 import apply
from iqmharness.quality import check
from iqmharness.skin import CULL_JOINT


class PlayerAssets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = athlete.model()

    def test_deep_folds_survive_encoding(self):
        # In-between samples 117 and 354 once inverted an inner elbow and knee
        # even though the key poses looked valid.
        starts = {c.name: c.start for c in player.CLIPS}
        chosen = sorted({0, 117, 354, *(starts[n] for n in ("set", "attack_load", "spike", "block_pike", "pancake", "dive")),
                         *(starts[n]-1 for n in ("spike", "dive", "getup"))})
        model, full = loads(encode(self.model)), self.model
        self.assertEqual(len(model.frames), player.FRAME_COUNT)
        self.assertEqual([f.name for f in model.frames], [f.name for f in full.frames])
        model.frames, model.bounds = [model.frames[i] for i in chosen], [model.bounds[i] for i in chosen]
        contract = dict(athlete.CONTRACT, frames=len(chosen))
        report = check(model, contract=contract, poses=None)
        self.assertEqual([i for i in report["issues"] if i["code"] != "texture.unchecked"], [])

    def test_engine_limits_and_skin_slots(self):
        self.assertLessEqual(len(self.model.joints), 64)
        self.assertLessEqual(self.model.vertices, 65535)
        for mesh in self.model.meshes:
            self.assertEqual(len(mesh.skins), len(kit.SKINS), mesh.name)
            self.assertLessEqual(max(map(len, mesh.weights)), 4)
        clothing = [m.skins for m in self.model.meshes if m.skins[0].endswith(kit.SKINS[0])]
        self.assertTrue(clothing)
        for skins in clothing:
            self.assertEqual([s.rsplit("/", 1)[-1] for s in skins], kit.SKINS)

    def test_limbs_keep_their_length(self):
        bind = rig.rig()["bind"]
        for state in (player.READY, player.SET, player.BOW, player.PIKE, player.PRONE):
            pose, _ = rig.solve(state)
            for side in (".L", ".R"):
                for a, b in (("upperarm", "lowerarm"), ("lowerarm", "hand"), ("upperleg", "lowerleg"), ("lowerleg", "foot")):
                    a, b = a+side, b+side
                    self.assertAlmostEqual(math.dist(apply(pose[a], bind[a]), apply(pose[a], bind[b])),
                                           math.dist(bind[a], bind[b]), places=5)
                    # The child starts exactly where its parent ends.
                    self.assertLess(math.dist(apply(pose[a], bind[b]), apply(pose[b], bind[b])), .05, (a, b))

    def test_animation_frames_match_game_contract(self):
        self.assertEqual((player.HERE/"src/animation_frames.qc").read_text(), player.qc_constants())
        self.assertLessEqual(player.FRAME_COUNT, 1024)
        dive = next(c for c in player.CLIPS if c.name == "dive")
        self.assertGreater(dive.start, 255)

    def test_rest_proportions_and_origin(self):
        from iqmharness.skin import deform, matrices
        cull = [j.name for j in self.model.joints].index(CULL_JOINT)
        visible = lambda positions: [p[2] for m, points in zip(self.model.meshes, positions)
                                     for p, w in zip(points, m.weights) if cull not in w]
        standing = visible([m.positions for m in self.model.meshes])
        height = (max(standing)-min(standing))/32
        self.assertGreater(height, 1.92)
        self.assertLess(height, 1.99)
        # The ready stance bends the knees, with both soles on the sand.
        transforms = matrices(self.model, 0)
        ready = visible([deform(m, transforms)[0] for m in self.model.meshes])
        self.assertAlmostEqual(min(ready), -24, delta=.05)
        self.assertGreater((max(ready)-min(ready))/32, height*.93)


if __name__ == "__main__":
    unittest.main()
