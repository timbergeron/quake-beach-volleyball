# SPDX-License-Identifier: GPL-2.0-or-later
"""Handedness and exported folds in the first-person volleyball rig."""
import json
import math
import unittest

import hand_assets as hands
import player_assets as player
from iqmharness.format import encode, load, loads
from iqmharness.math3 import apply
from iqmharness.quality import check
from iqmharness.skin import deform, matrices


class HandAssets(unittest.TestCase):
    def test_wait_below_camera_and_lift_on_approach(self):
        model = load(player.HERE/"resources/models/bv_hands.iqm")
        starts = {c.name: c.start for c in player.CLIPS}
        def top(clip, frame):
            vertices, _ = deform(model.meshes[0], matrices(model, starts[clip]+frame))
            return max(z/x for x, y, z in vertices if x > 1)

        # Check the entire surface, including the ends of the forearms.
        # At 4:3 the bottom of the widest menu FOV is -1.30 on the X=1 plane.
        for clip, frame in (("ready", 0), ("run", 10), ("receive_read", 0), ("receive_read", 7), ("split_step", 4),
                            ("pass_load", 3), ("set_load", 4)):
            self.assertLess(top(clip, frame), -1.30, clip)
        self.assertTrue(-.75 < top("set_load", 7) < 0)
        self.assertGreater(top("set_load", 10), .25)
        self.assertLess(top("set", 16), -.75)

    def test_visible_forearm_proportions(self):
        model = load(player.HERE/"resources/models/bv_hands.iqm")
        starts = {c.name: c.start for c in player.CLIPS}
        # Project into the review camera. Compare the distance from the
        # lower edge to the wrist with the hand's projected height.
        for clip, frame, side, limit in (("set", 3, "L", 2.35), ("set_split", 3, "R", 2.35),
                                         ("jump_set", 3, "L", 2.35), ("back_set", 3, "R", 1.5),
                                         ("drift_l", 2, "L", 2.35), ("drift_r", 2, "R", 2.35),
                                         ("spike", 0, "R", 2.7), ("float_serve", 0, "R", 2.4),
                                         ("block_pike", 7, "L", 3)):
            index = starts[clip]+frame
            joint = next(i for i, j in enumerate(model.joints) if j.name == "hand."+side)
            x, y, z = model.frames[index].pose[joint][1]
            wrist = z/x
            vertices, _ = deform(model.meshes[0], matrices(model, index))
            top = max(c/a for a, b, c in vertices if a > 1 and b*y > 0)
            self.assertTrue(-.75 < wrist < top < .75, clip)
            self.assertLess((wrist+.75)/(top-wrist), limit, clip)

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
            angles = hands.motion("set_touch", 1, side)[1]
            palm = player.mul(player.rotate((0, 0, 1), angles), -1)
            self.assertGreater(palm[0], .6)
            self.assertGreater(palm[2], .25)
        palm = player.mul(player.rotate((0, 0, 1), hands.motion("float_serve", 0, -1)[1]), -1)
        self.assertGreater(palm[0], .99)
        toss = player.mul(player.rotate((0, 0, 1), hands.motion("float_load", 1.15*player.PALM_RELEASE/player.FLOAT_TOSS_SECONDS, 1)[1]), -1)
        self.assertGreater(toss[2], .95)

    def test_pass_keeps_thumbs_together_through_lift(self):
        for suffix in ("", "_l", "_r", "_low"):
            for clip, t in (("pass_swing"+suffix, .5), ("pass"+suffix, 0), ("pass"+suffix, .2)):
                thumbs = []
                for side in (1, -1):
                    pose = hands.solve(hands.motion(clip, t, side), side)
                    tip = hands.flip(hands.rig()["bones"]["finger1-3"]["tail"], side)
                    thumbs.append(apply(pose["finger1-3"], tip))
                self.assertLess(math.dist(*thumbs), 1.8, (clip, t))

    def test_contact_transitions_and_block_lanes(self):
        for side in (1, -1):
            for load, follow in (("float_load", "float_serve"), ("jump_serve", "spike"),
                                 ("attack_swing", "spike"), ("block_load", "block_pike"),
                                 ("block_load", "block_l"), ("block_load", "block_r")):
                for a, b in zip(hands.motion(load, 1, side), hands.motion(follow, 0, side)):
                    if isinstance(a, tuple):
                        self.assertLess(math.dist(a, b), 1e-6, (load, follow))
                    else:
                        self.assertAlmostEqual(a, b)
            center = hands.motion("block_pike", .47, side)
            self.assertGreater(center[3], hands.motion("block_load", 1, side)[3])
            for name, lane in (("block_l", 1), ("block_r", -1)):
                press = hands.motion(name, .47, side)
                self.assertGreater(lane*(press[0][1]-center[0][1]), 3)
                self.assertLess(player.rotate((0, 0, -1), press[1])[2], -.25)
        jump_toss = hands.motion("jump_serve", player.PALM_RELEASE/player.JUMP_TOSS_SECONDS, -1)
        self.assertGreater(player.rotate((0, 0, -1), jump_toss[1])[2], .65)
        snap = hands.motion("spike", 1/6, -1)
        self.assertLess(player.rotate((0, 0, -1), snap[1])[2], -.9)

    def test_shared_frames_and_wrist_away_variant(self):
        clips = hands.hand_manifest()["clips"]
        self.assertEqual([(c["name"], c["start"], c["count"]) for c in clips],
                         [(c.name, c.start, c.count) for c in player.CLIPS])
        self.assertEqual(clips[-1]["start"]+clips[-1]["count"], player.FRAME_COUNT)
        cuts = [c for c in clips if c["name"] in ("cut", "cut_away")]
        self.assertEqual(len(cuts), 2)
        self.assertEqual(cuts[0]["count"], cuts[1]["count"])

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
        clips = {c["name"]: c for c in hands.hand_manifest()["clips"]}
        chosen = sorted({clips[name]["start"]+round(phase*(clips[name]["count"]-1)) for name, phase in (
                  ("ready", 0), ("approach", .5), ("set_load", .6), ("set", .17), ("float_load", .8), ("float_serve", .2),
                  ("cut", .25), ("cut_away", .25), ("poke", 0), ("poke", .6), ("spike", .08), ("float_serve", .73),
                  ("approach", 1), ("takeoff", .25), ("takeoff", .7), ("attack_load", 0), ("attack_swing", .3),
                  ("attack_swing", .55), ("attack_swing", .8), ("attack_swing", .92), ("spike", .5), ("attack_land", .5),
                  ("jump_serve", .4))})
        full.frames = [full.frames[i] for i in chosen]
        full.bounds = [full.bounds[i] for i in chosen] if full.bounds else full.bounds
        model = loads(encode(full))
        self.assertLessEqual(len(model.joints), 64)
        report = check(model, contract=dict(frames=len(chosen), triangle_budget=60000), poses=None)
        self.assertEqual([i for i in report["issues"] if i["code"] != "texture.unchecked"], [])


if __name__ == "__main__":
    unittest.main()
