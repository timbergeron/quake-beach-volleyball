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
from motion_contract import left_variant, stroke_contract


class StrokeContract(unittest.TestCase):
    def test_attack_setup_brake_and_close(self):
        clip = next(c for c in player_assets.CLIPS if c.name == "approach")
        # Identify each landing from the actual sole vertices. The first and
        # last foot are the guide side, the braking heel is the hitting side.
        for suffix, guide, hitting in (("", ".L", ".R"), ("_left", ".R", ".L")):
            model = load(player_assets.HERE/f"resources/models/bv_athlete{suffix}.iqm")
            mesh = model.meshes[0]
            names = [j.name for j in model.joints]
            bones = [names[max(w, key=w.get)] for w in mesh.weights]
            soles = {side: [i for i, name in enumerate(bones) if name == "foot"+side]
                     for side in (guide, hitting)}
            contacts = []
            for frame in (4, 14, 20, 23):
                pose = model.frames[clip.start+frame].pose
                points = deform(mesh, matrices(model, clip.start+frame))[0]
                grounded = set()
                for side, indices in soles.items():
                    height = 24 + min(points[i][2] for i in indices)
                    self.assertGreater(height, -.6)
                    if height < .5:
                        grounded.add(side)
                contacts.append(grounded)
                lead = (pose[names.index("foot"+guide)][1][0] -
                        pose[names.index("foot"+hitting)][1][0])
                with self.subTest(hand=hitting, frame=frame):
                    if frame == 14:
                        self.assertLess(lead, -18)
                    else:
                        self.assertGreater(lead, 4)
            self.assertEqual(contacts, [{guide}, {hitting}, {guide, hitting}, {guide, hitting}])

    def test_planted_feet_cancel_world_travel(self):
        model = load(player_assets.HERE/"resources/models/bv_athlete.iqm")
        names = [j.name for j in model.joints]
        directions = {"run": (1, 0, 0), "jog": (1, 0, 0), "backpedal": (-1, 0, 0),
                      "shuffle_l": (0, 1, 0), "shuffle_r": (0, -1, 0)}
        for clip in player_assets.CLIPS:
            if clip.name not in directions:
                continue
            stride, direction = player_assets.STRIDE[clip.name], directions[clip.name]
            # A runner rolls onto the ball of the foot while it holds the sand.
            pitch = {side: [clip.sample(i/clip.count)["feet"][k] for i in range(clip.count)]
                     for k, side in enumerate((".L", ".R"))}
            for side, (lands, share) in zip((".L", ".R"), player_assets.sand_times(clip.name)):
                joint = names.index("foot"+side)
                planted = []
                for i in sorted(range(clip.count), key=lambda i: (i/clip.count - lands) % 1):
                    phase = (i/clip.count - lands) % 1
                    if phase <= share:
                        ankle = model.frames[clip.start+i].pose[joint][1]
                        x, z = player_assets.rolled(pitch[side][i])
                        foot = (ankle[0]-x, ankle[1], ankle[2]-z)
                        world = player_assets.add(foot, player_assets.mul(direction, stride*phase))
                        planted.append((foot, world))
                with self.subTest(clip=clip.name, side=side):
                    self.assertGreaterEqual(len(planted), 5)
                    for _, world in planted:
                        self.assertLess(math.dist(planted[0][1], world), .02)
                    # A sprint shows these poses one by one. Below BV_SMOOTH_PACE two
                    # server samples a tenth of a second apart are blended by the client while the root keeps moving.
                    for speed in (30, 50, 70):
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

    def test_sand_brace_and_getup(self):
        model = load(player_assets.HERE/"resources/models/bv_athlete.iqm")
        starts = {c.name: c.start for c in player_assets.CLIPS}
        for side, other in ((".L", ".R"), (".R", ".L")):
            frame = starts["slide_"+side[-1].lower()]+12
            for pose in (frame, starts["getup"]+5):
                palm = self.hand_vertices(model, pose, side)
                self.assertAlmostEqual(min(p[2] for p in palm), -24, delta=.25)
            balance = self.hand_vertices(model, frame, other)
            self.assertGreater(min(p[2] for p in balance), -5)

    def test_carry_and_palm_release(self):
        starts = {c.name: c.start for c in player_assets.CLIPS}
        releases = {c.name: player_assets.release_pose(c) for c in player_assets.CLIPS}
        for name, eye in (("bv_athlete", 0), ("bv_hands", 27)):
            model = load(player_assets.HERE/"resources/models"/(name+".iqm"))
            x, y, z = player_assets.CARRY_CENTER
            for clip, side, sample, speed in (("float_load", ".L", releases["float_load"], 140),
                                              ("jump_serve", ".R", releases["jump_serve"], 150)):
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

    def test_grip_turn_and_low_partner_tap(self):
        starts = {c.name: c.start for c in player_assets.CLIPS}
        for name, eye in (("hands", 27), ("athlete", 0)):
            model = load(player_assets.HERE/f"resources/models/bv_{name}.iqm")
            for side in (".L", ".R"):
                vertices = self.hand_vertices(model, starts["carry"]+1, side)
                gap = min(math.dist(p, (17, 0, 20-eye)) for p in vertices) - ball_assets.RADIUS
                self.assertLess(abs(gap), .08, (name, side, gap))
        low = self.hand_vertices(model, starts["kneel"]+1, ".R")
        high = self.hand_vertices(model, starts["assist"]+1, ".L")
        # Both face inward from the real stop distance. Ignore the wrists.
        gap = min(math.dist(a, (39-x, -y, z)) for x, y, z in high if x > 17
                  for a in low if a[0] > 17)
        self.assertLess(gap, .2)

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
        # Rest the uncompressed ball on the same thumb pads before the
        # underside gives. These offsets are measured from each wrist.
        for name, forward, height in (("bv_athlete", -1.63, 2.75), ("bv_hands", .1, 3.08)):
            model = load(player_assets.HERE/"resources/models"/(name+".iqm"))
            names = [j.name for j in model.joints]
            for clip in ("set", "set_split"):
                frame = next(c.start for c in player_assets.CLIPS if c.name == clip)
                wrist = model.frames[frame].pose[names.index("hand.L")][1]
                center = (wrist[0]+forward, 0, wrist[2]+height)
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
                    for finger, tolerance in ((1, .2), (2, .2), (3, .2), (4, .2), (5, .45)):
                        with self.subTest(model=name, clip=clip, side=side, finger=finger):
                            self.assertAlmostEqual(gaps[side, finger], 0, delta=tolerance)
                self.assertGreater(min(gaps.values()), -.08)

    def test_set_pocket_on_compressed_cover(self):
        # These centers also run through BV_CheckSetPocket in the VM.
        root = player_assets.HERE/"resources/models"
        ball = load(root/"bv_ball.iqm")
        mesh = ball.meshes[0]
        shell = deform(mesh, matrices(ball, 6))[0]
        cover = [p for p, w in zip(shell, mesh.weights) if len(ball.joints)-1 not in w]
        starts = {c.name: c.start for c in player_assets.CLIPS}
        for name, dish, split in (("bv_athlete", (7.95, 0, 33.28), (9.5, 0, 29.38)),
                                  ("bv_hands", (13.11, 0, -1.03), (14.44, 0, -1.62))):
            model = load(root/(name+".iqm"))
            names = [j.name for j in model.joints]
            for clip in ("set", "set_split", "back_set", "jump_set"):
                center = split if clip == "set_split" else dish
                pads = {}
                transforms = matrices(model, starts[clip])
                for mesh in model.meshes:
                    for point, weights in zip(deform(mesh, transforms)[0], mesh.weights):
                        joint = names[max(weights, key=weights.get)]
                        if joint.startswith(("finger1-", "finger2-", "finger3-", "finger4-")):
                            key = (joint[-2:], joint[6])
                            relative = player_assets.sub(point, center)
                            if key not in pads or math.hypot(*relative) < math.hypot(*pads[key]):
                                pads[key] = relative
                self.assertEqual(len(pads), 8)
                for side in (".L", ".R"):
                    # Thumb below, index across the side, middle and ring
                    # curled around the upper half of the actual cover.
                    self.assertLess(pads[side, "1"][2], -2)
                    self.assertGreater(pads[side, "2"][2], .25)
                    for digit in ("3", "4"):
                        self.assertGreater(pads[side, digit][2], .8)
                for finger, pad in pads.items():
                    with self.subTest(model=name, clip=clip, finger=finger):
                        self.assertLess(min(math.dist(pad, p) for p in cover), .19)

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
            self.assertEqual(report["motion_checks"]["transitions"], 39 if view else 38)
            self.assertGreater(report["motion_checks"]["measurements"], 400)
            if not view:
                self.assertEqual(report["motion_checks"]["plants"], 10)
                self.assertEqual(report["motion_checks"]["plant_samples"], 104)

            # Run the mirrored constraints on the shipped left-handed bytes.
            _, mirrored = left_variant(model, contract)
            left = load(player_assets.HERE/"resources/models"/(name+"_left.iqm"))
            report = check(left, contract=mirrored, poses=0)
            self.assertTrue(report["passed"], report["issues"])

            # Simulate a grip opening halfway through the receive, then a
            # dropped guard between preparation and a lateral block.
            starts = {c["name"]: c["start"] for c in clips}
            mid = starts["pass_swing_r"]+2
            model.frames[mid].pose = model.frames[starts["ready"]].pose
            model.frames[starts["block_l"]].pose = model.frames[starts["ready"]].pose
            # A vertical reach alone cannot seal the net.
            press = starts["block_r"]+8
            model.frames[press].pose = model.frames[starts["block_r"]+3].pose
            if not view:
                # The trailing right foot stays down across the shuffle loop.
                model.frames[starts["shuffle_l"]].pose = model.frames[starts["ready"]].pose
            # A shallow set and a back set that follows the forward path
            # still look like valid meshes. Both should fail technique checks.
            dish = starts["set_touch_split"] + next(c["count"] for c in clips if c["name"] == "set_touch_split") - 1
            model.frames[dish].pose = model.frames[starts["set_touch_split"]].pose
            model.frames[starts["back_set"]+4].pose = model.frames[starts["set"]+4].pose
            model.frames[starts["fold_c_l"]+2].pose = model.frames[starts["fold_c_r"]+2].pose
            model.frames[starts["approach"]+17].pose = model.frames[starts["ready"]].pose
            model.frames[starts["slide_l"]+12].pose = model.frames[starts["slide_r"]+12].pose
            model.frames[starts["save_l"]].pose = model.frames[starts["save_r"]].pose
            model.frames[starts["dig"]+1].pose = model.frames[starts["dig"]].pose
            issues = check(model, contract=contract, poses=0)["issues"]
            branches = {i["clip"] for i in issues if i["code"] == "motion.transition"
                        and i["previous_frame"] == press}
            self.assertEqual(branches, {"roof_r", "fold_r_l", "fold_r_r"})
            if not view:
                self.assertTrue(any(i["code"] == "motion.plant" and i["rule"] == "foot plant .R"
                                    and i["frame"] == starts["shuffle_l"] for i in issues))
            for rule in ("leading arm", "early hand separation"):
                self.assertTrue(any(i.get("rule") == rule for i in issues), rule)
            backswing = "sweep behind camera .R" if view else "long backswing .R"
            self.assertTrue(any(i.get("rule") == backswing for i in issues))
            self.assertTrue(any(i.get("rule") == "low brace" for i in issues))
            self.assertTrue(any(i.get("rule") == "contacted fingertips fold first" for i in issues))
            self.assertTrue(any(i.get("rule") == "thumb pads" and i["frame"] == mid for i in issues))
            self.assertTrue(any(i["code"] == "motion.transition" and i["clip"] == "block_l" for i in issues))
            self.assertTrue(any(i.get("rule") == "press wrists .R" and i["frame"] == press for i in issues))
            self.assertTrue(any(i.get("rule") == "deep dish .L" and i["frame"] == dish for i in issues))
            self.assertTrue(any(i.get("rule") == "palm direction .L" and i["frame"] == dish for i in issues))
            if not view:
                self.assertTrue(any(i.get("rule") == "elbows outside wrists .L" and i["frame"] == dish
                                    for i in issues))
            self.assertTrue(any(i.get("rule") == "back release .R" and i["frame"] == starts["back_set"]+4
                                for i in issues))

    def test_scramble_reviews_match_both_rigs(self):
        from model_review import stroke_reviews
        clips = {c.name: c for c in player_assets.CLIPS}
        for manifest in (player_assets.animation_manifest(), hand_assets.hand_manifest()):
            reviews = {s["name"]: s["order"] for s in stroke_reviews(manifest)}
            for i, (label, lane) in enumerate((("left", "l"), ("right", "r"))):
                order = reviews["Hit · brace "+label]
                brace = order.index(clips["rise_"+lane].start)
                self.assertEqual(order[brace-1], clips["balance"].start+i)
            for label, lane in (("center", "c"), ("left", "l"), ("right", "r")):
                order = reviews[f"Block · {label} · two palms"]
                self.assertIn(clips["roof_"+lane].start+1, order)
            self.assertIn(clips["chase_bump"].start+1, reviews["Set · running bump"])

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
