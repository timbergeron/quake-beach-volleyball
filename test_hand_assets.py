# SPDX-License-Identifier: GPL-2.0-or-later
"""Handedness and exported folds in the first-person volleyball rig."""
import json
import math
import unittest

import hand_assets as hands
import player_assets as player
from iqmharness.format import encode, loads
from iqmharness.math3 import apply
from iqmharness.quality import check


class HandAssets(unittest.TestCase):
    def test_extended_strokes_keep_compact_wrist_reach(self):
        for side in (1, -1):
            neutral = (16, side*6, -10.5)
            self.assertEqual(hands.motion("ready", 0, side)[0], neutral)
            for clip in hands.hand_manifest()["clips"]:
                for frame in range(clip["count"]):
                    t = frame/(clip["count"] if clip["loop"] else clip["count"]-1)
                    wrist = hands.motion(clip["name"], t, side)[0]
                    self.assertLess(wrist[0], 25.5, (clip["name"], frame, side))
                    self.assertLess(math.dist(wrist, neutral), 18, (clip["name"], frame, side))

    def test_dorsal_basis_and_contact_palms(self):
        rig, source = hands.rig(), json.loads((player.HERE/"resources/hands/hand-rig.json").read_text())
        # A nail-bevel landmark in the pinned source must be on the dorsal
        # side of its distal bone, so flexing toward -Z closes into the palm.
        point = source["vertices"][624]
        bone = rig["bones"]["finger5-3"]
        axis = player.sub(bone["tail"], bone["head"])
        t = player.dot(player.sub(point, bone["head"]), axis)/player.dot(axis, axis)
        center = player.add(bone["head"], player.mul(axis, t))
        self.assertGreater(point[2]-center[2], .04)
        for side in (1, -1):
            angles = hands.motion("set_load", 1, side)[1]
            palm = player.mul(player.rotate((0, 0, 1), angles), -1)
            self.assertGreater(palm[0], .6)
            self.assertGreater(palm[2], .25)
        palm = player.mul(player.rotate((0, 0, 1), hands.motion("float_serve", 0, -1)[1]), -1)
        self.assertGreater(palm[0], .99)
        toss = player.mul(player.rotate((0, 0, 1), hands.motion("float_load", .35, 1)[1]), -1)
        self.assertGreater(toss[2], .95)

    def test_shared_frames_and_wrist_away_variant(self):
        clips = hands.hand_manifest()["clips"]
        self.assertEqual([(c["name"], c["start"], c["count"]) for c in clips[:-1]],
                         [(c.name, c.start, c.count) for c in player.CLIPS])
        self.assertEqual(clips[-1]["start"], player.FRAME_COUNT)
        self.assertEqual(clips[-1]["start"]+clips[-1]["count"], hands.HAND_FRAME_COUNT)

    def test_both_thumbs_are_on_medial_side(self):
        for side in (1, -1):
            pose = hands.solve(hands.motion("ready", 0, side), side)
            def tip(name):
                return apply(pose[name], hands.flip(hands.rig()["bones"][name]["tail"], side))[1]
            self.assertLess(side*tip("finger1-3"), side*tip("finger5-3"))

    def test_folded_poses_survive_encoding(self):
        """Check the transition that once inverted the inner wrist, the deepest
        curl, contact poses, and both opposed cut-shot wrists."""
        full = hands.model()
        starts = {c["name"]: c["start"] for c in hands.hand_manifest()["clips"]}
        chosen = [starts[name]+offset for name, offset in (("ready", 0), ("approach", 7), ("set_load", 6),
                  ("set", 3), ("float_load", 8), ("float_serve", 2), ("cut", 3), ("cut_away", 3),
                  ("poke", 0), ("poke", 5), ("spike", 1), ("float_serve", 8))]
        full.frames = [full.frames[i] for i in chosen]
        full.bounds = [full.bounds[i] for i in chosen] if full.bounds else full.bounds
        model = loads(encode(full))
        self.assertLessEqual(len(model.joints), 64)
        report = check(model, contract=dict(frames=len(chosen), triangle_budget=60000), poses=None)
        self.assertEqual([i for i in report["issues"] if i["code"] != "texture.unchecked"], [])


if __name__ == "__main__":
    unittest.main()
