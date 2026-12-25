# SPDX-License-Identifier: GPL-2.0-or-later
"""Exercise the same motion contracts as the exporters on the shipped bytes."""
import unittest

import athlete_rig
import hand_assets
import player_assets
from iqmharness.format import load
from iqmharness.quality import check
from motion_contract import stroke_contract


class StrokeContract(unittest.TestCase):
    def test_exported_athlete_and_viewmodel(self):
        for view in (False, True):
            name = "bv_hands" if view else "bv_athlete"
            model = load(player_assets.HERE/"resources/models"/(name+".iqm"))
            clips = (hand_assets.hand_manifest() if view else player_assets.animation_manifest())["clips"]
            rig = hand_assets.rig() if view else athlete_rig.rig()
            contract = stroke_contract(clips, rig["bones"], view=view)
            # Skip the expensive mesh pass here. All landmark checks still run.
            report = check(model, contract=contract, poses=0)
            self.assertEqual([i for i in report["issues"] if i["severity"] == "error"], [], name)
            self.assertEqual(report["motion_checks"]["transitions"], 20)
            self.assertGreater(report["motion_checks"]["measurements"], 400)

            # Simulate a grip opening halfway through the receive, then a
            # dropped guard between preparation and a lateral block.
            starts = {c["name"]: c["start"] for c in clips}
            mid = starts["pass_swing_r"]+2
            model.frames[mid].pose = model.frames[starts["ready"]].pose
            model.frames[starts["block_l"]].pose = model.frames[starts["ready"]].pose
            # A shallow set and a back set that follows the forward path
            # still look like valid meshes. Both should fail technique checks.
            dish = starts["set_touch_split"] + next(c["count"] for c in clips if c["name"] == "set_touch_split") - 1
            model.frames[dish].pose = model.frames[starts["set_touch_split"]].pose
            model.frames[starts["back_set"]+4].pose = model.frames[starts["set"]+4].pose
            issues = check(model, contract=contract, poses=0)["issues"]
            self.assertTrue(any(i.get("rule") == "thumb pads" and i["frame"] == mid for i in issues))
            self.assertTrue(any(i["code"] == "motion.transition" and i["clip"] == "block_l" for i in issues))
            self.assertTrue(any(i.get("rule") == "deep dish .L" and i["frame"] == dish for i in issues))
            self.assertTrue(any(i.get("rule") == "back release .R" and i["frame"] == starts["back_set"]+4
                                for i in issues))

    def test_set_reviews_share_contact_and_release_timing(self):
        from model_review import stroke_reviews
        athlete, hands = player_assets.animation_manifest(), hand_assets.hand_manifest()
        clips = {clip["name"]: clip for clip in athlete["clips"]}
        def sets(manifest):
            return {s["name"]: s["order"] for s in stroke_reviews(manifest) if s["name"].startswith("Set · ")}
        self.assertEqual(sets(athlete), sets(hands))
        for name, finish in (("front", "set"), ("split", "set_split"), ("back", "back_set"), ("jump", "jump_set")):
            order = sets(athlete)["Set · "+name]
            touch = clips["set_touch_split" if name == "split" else "set_touch"]
            self.assertEqual(clips[finish]["contact"], 0)
            self.assertEqual(order[0], clips["set_load"]["start"])
            self.assertEqual(order[order.index(clips[finish]["start"]+1)-1], touch["start"]+touch["count"]-1)
