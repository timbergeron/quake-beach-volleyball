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
            self.assertEqual(report["motion_checks"]["transitions"], 14)
            self.assertGreater(report["motion_checks"]["measurements"], 200)

            # Simulate a grip opening halfway through the receive, then a
            # dropped guard between preparation and a lateral block.
            starts = {c["name"]: c["start"] for c in clips}
            mid = starts["pass_swing_r"]+2
            model.frames[mid].pose = model.frames[starts["ready"]].pose
            model.frames[starts["block_l"]].pose = model.frames[starts["ready"]].pose
            issues = check(model, contract=contract, poses=0)["issues"]
            self.assertTrue(any(i.get("rule") == "thumb pads" and i["frame"] == mid for i in issues))
            self.assertTrue(any(i["code"] == "motion.transition" and i["clip"] == "block_l" for i in issues))
