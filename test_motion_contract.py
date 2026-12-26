# SPDX-License-Identifier: GPL-2.0-or-later
"""Exercise the same motion contracts as the exporters on the shipped bytes."""
import math
import unittest

import athlete_rig
import ball_assets
import hand_assets
import player_assets
from iqmharness.format import load
from iqmharness.quality import check
from iqmharness.skin import deform, matrices
from motion_contract import stroke_contract


class StrokeContract(unittest.TestCase):
    def test_planted_feet_cancel_world_travel(self):
        model = load(player_assets.HERE/"resources/models/bv_athlete.iqm")
        names = [j.name for j in model.joints]
        directions = {"run": (1, 0, 0), "backpedal": (-1, 0, 0),
                      "shuffle_l": (0, 1, 0), "shuffle_r": (0, -1, 0)}
        for clip in player_assets.CLIPS:
            if clip.name not in directions:
                continue
            stride, direction = player_assets.STRIDE[clip.name], directions[clip.name]
            for side, offset in ((".L", 0), (".R", .5)):
                joint = names.index("foot"+side)
                planted = []
                for i in range(clip.count):
                    phase = (i/clip.count + offset) % 1
                    if phase <= 1/3:
                        foot = model.frames[clip.start+i].pose[joint][1]
                        world = player_assets.add(foot, player_assets.mul(direction, stride*phase))
                        planted.append((foot, world))
                with self.subTest(clip=clip.name, side=side):
                    self.assertGreaterEqual(len(planted), 5)
                    for _, world in planted:
                        self.assertLess(math.dist(planted[0][1], world), .02)
                    # Two server samples, rounded to the nearest source frame.
                    # The client interpolates while the root keeps moving.
                    # At 155 units/s the right shuffle enters toe-off
                    # before the end of the blend (15 frames, half-cycle offset).
                    speeds = (80, 100, 120)
                    if len(planted) == 6 or stride == 60:
                        speeds += (155,)
                    for speed in speeds:
                        travel = speed*.1
                        end = round(travel*clip.count/stride)
                        self.assertLess(end, len(planted))
                        for t in (.25, .5, .75, 1):
                            foot = player_assets.mix(planted[0][0], planted[end][0], t)
                            position = player_assets.add(foot, player_assets.mul(direction, travel*t))
                            self.assertLess(math.dist(position, planted[0][0]), stride/clip.count/2 + .02)

    @staticmethod
    def hand_vertices(model, frame, side):
        names = [j.name for j in model.joints]
        transforms = matrices(model, frame)
        result = []
        for mesh in model.meshes:
            for point, weights in zip(deform(mesh, transforms)[0], mesh.weights):
                bone = names[max(weights, key=weights.get)]
                if bone.endswith(side) and bone.startswith(("hand", "finger")):
                    result.append(point)
        return result

    def test_carry_and_palm_release(self):
        starts = {c.name: c.start for c in player_assets.CLIPS}
        for name, eye in (("bv_athlete", 0), ("bv_hands", 27)):
            model = load(player_assets.HERE/"resources/models"/(name+".iqm"))
            x, y, z = player_assets.CARRY_CENTER
            for clip, side, sample, speed in (("float_load", ".L", 3, 140), ("jump_serve", ".R", 2, 150)):
                held = self.hand_vertices(model, starts["carry"], side)
                release = self.hand_vertices(model, starts[clip]+sample, side)
                # Default toss over twelve 120 Hz steps, including the lift
                # checked independently in BV_CheckCarry in the live VM.
                for i in range(13):
                    t = i/12
                    center = (x+.85*t, y, z-eye + (speed*.1+3.91)*t - 1.7*t*t)
                    gap = min(math.dist(player_assets.mix(a, b, t), center)
                              for a, b in zip(held, release)) - ball_assets.RADIUS
                    with self.subTest(model=name, clip=clip, step=i):
                        self.assertAlmostEqual(gap, 0, delta=.9 if i else .08)

    def test_block_contact_and_retraction(self):
        model = load(player_assets.HERE/"resources/models/bv_athlete.iqm")
        for clip in player_assets.CLIPS:
            if not clip.name.startswith("fold_"):
                continue
            _, lane, hit = clip.name.split("_")
            # A ball reaching the net at a blocker depth of 22, as in
            # BV_CheckBlockFold. Resolve the two hands separately.
            y = {"c": 0, "l": 5.5, "r": -5.5}[lane] + (5 if hit == "l" else -5)
            for side in ("l", "r"):
                points = self.hand_vertices(model, clip.start, "."+side.upper())
                gap = min(math.dist(p, (22, y, 50)) for p in points) - ball_assets.RADIUS
                with self.subTest(clip=clip.name, side=side):
                    if hit == side:
                        self.assertLess(abs(gap), 1.4)
                    else:
                        self.assertGreater(gap, 3)
            # Check the last jump age at which a full wrist fold can start.
            for sample, age in ((2, .51), (4, .61), (6, .71)):
                height = 24 + age*(math.sqrt(2*313.92*20.8) - 313.92*age/2)
                transforms = matrices(model, clip.start+sample)
                for mesh in model.meshes:
                    points = deform(mesh, transforms)[0]
                    self.assertFalse(any(x >= 20 and z+height <= 77.76 for x, _, z in points),
                                     (clip.name, sample, mesh.name))

    def test_block_clears_tape_before_crossing(self):
        model = load(player_assets.HERE/"resources/models/bv_athlete.iqm")
        # Default jump in physics.qc, with the animation lead in BV_AnimateBlock.
        # Face the net at the closest player position allowed by player.qc.
        gravity, jump, tape, distance = 313.92, 20.8, 77.76, 20
        speed = math.sqrt(2*gravity*jump)
        for clip in player_assets.CLIPS:
            if clip.name not in ("block_pike", "block_l", "block_r"):
                continue
            for i in range(clip.count):
                age = max(0, clip.seconds*i/(clip.count-1) - .08)
                height = 24 + age*(speed - gravity*age/2)
                transforms = matrices(model, clip.start+i)
                for mesh in model.meshes:
                    vertices, _ = deform(mesh, transforms)
                    with self.subTest(clip=clip.name, frame=i, mesh=mesh.name):
                        self.assertLess(max(x for x, _, z in vertices if z+height <= tape), distance)

    def test_setting_hands_fit_the_ball(self):
        # Fit a stationary ball in the dish for this pose check only. The
        # viewmodel has its own camera-space wrist and finger proportions.
        for name, forward in (("bv_athlete", .4), ("bv_hands", .6)):
            model = load(player_assets.HERE/"resources/models"/(name+".iqm"))
            names = [j.name for j in model.joints]
            for clip in ("set", "set_split"):
                frame = next(c.start for c in player_assets.CLIPS if c.name == clip)
                wrist = model.frames[frame].pose[names.index("hand.L")][1]
                center = (wrist[0]+forward, 0, wrist[2]+4.75)
                transforms = matrices(model, frame)
                gaps = {}
                for mesh in model.meshes:
                    vertices, _ = deform(mesh, transforms)
                    for point, weights in zip(vertices, mesh.weights):
                        joint = names[max(weights, key=weights.get)]
                        if joint.startswith("finger"):
                            key = (joint[-2:], int(joint[6]))
                            gap = math.dist(point, center)-ball_assets.RADIUS
                            gaps[key] = min(gap, gaps.get(key, math.inf))
                for side in (".L", ".R"):
                    for finger, tolerance in ((1, .2), (2, .2), (3, .55)):
                        with self.subTest(model=name, clip=clip, side=side, finger=finger):
                            self.assertAlmostEqual(gaps[side, finger], 0, delta=tolerance)
                self.assertGreater(min(gaps.values()), -.08)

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
            self.assertEqual(report["motion_checks"]["transitions"], 22)
            self.assertGreater(report["motion_checks"]["measurements"], 400)

            # Simulate a grip opening halfway through the receive, then a
            # dropped guard between preparation and a lateral block.
            starts = {c["name"]: c["start"] for c in clips}
            mid = starts["pass_swing_r"]+2
            model.frames[mid].pose = model.frames[starts["ready"]].pose
            model.frames[starts["block_l"]].pose = model.frames[starts["ready"]].pose
            # A vertical reach alone cannot seal the net.
            press = starts["block_r"]+8
            model.frames[press].pose = model.frames[starts["block_r"]+3].pose
            # A shallow set and a back set that follows the forward path
            # still look like valid meshes. Both should fail technique checks.
            dish = starts["set_touch_split"] + next(c["count"] for c in clips if c["name"] == "set_touch_split") - 1
            model.frames[dish].pose = model.frames[starts["set_touch_split"]].pose
            model.frames[starts["back_set"]+4].pose = model.frames[starts["set"]+4].pose
            model.frames[starts["fold_c_l"]+2].pose = model.frames[starts["fold_c_r"]+2].pose
            issues = check(model, contract=contract, poses=0)["issues"]
            self.assertTrue(any(i.get("rule") == "contacted fingertips fold first" for i in issues))
            self.assertTrue(any(i.get("rule") == "thumb pads" and i["frame"] == mid for i in issues))
            self.assertTrue(any(i["code"] == "motion.transition" and i["clip"] == "block_l" for i in issues))
            self.assertTrue(any(i.get("rule") == "press wrists .R" and i["frame"] == press for i in issues))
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
