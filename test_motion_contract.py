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
    def test_ostrava_replays(self):
        from model_review import stroke_reviews
        clips = {c.name: c for c in player_assets.CLIPS}
        for manifest in (player_assets.animation_manifest(), hand_assets.hand_manifest()):
            reviews = {r["name"]: r["order"] for r in stroke_reviews(manifest)}
            for label, name, sample in (("Hit · soft brush", "roll", 2),
                                        ("Hit · scissor", "scissor", 2),
                                        ("Serve · short hop", "hop_serve", 5),
                                        ("Serve · short hop", "hop_serve", 0),
                                        ("Block · overpass", "redirect", 2),
                                        ("Dive · through end line", "skid", 1),
                                        ("Set · lateral bump", "running_bump", 1),
                                        ("Set · retreat", "step_set", 1),
                                        ("Walk · change ends", "duck", 2),
                                        ("Receive · outside R", "rise_r", 1),
                                        ("Dive · one hand", "pancake", 2),
                                        ("Dig · retreat", "overhead_dig", 2),
                                        ("Block · moving right", "block_step_r", 1),
                                        ("Block · one hand left", "solo_l", 3),
                                        ("Set · jump back right", "jump_back_r", 2),
                                        ("Dig · high L", "twist_l", 2),
                                        ("Dig · high R", "twist_r", 2),
                                        ("Set · chest height", "chest_bump", 1),
                                        ("Block · second jump L", "solo_l", 2),
                                        ("Block · second jump R", "cross_r", 1),
                                        ("Block · contest", "joust", 1),
                                        ("Dive · miss L", "spill_l", 1),
                                        ("Dive · miss R", "spill_r", 1),
                                        ("Block · wait and close", "shuffle_l", 1),
                                        ("Set · sliding finish", "bump_slide", 1),
                                        ("Block · open and hit", "backpedal", 1),
                                        ("Set · both knees", "double_knee", 1),
                                        ("Block · challenge", "challenge", 1),
                                        ("Block · counterpress", "counterpress", 1),
                                        ("Dive · raised L", "fly_l", 1),
                                        ("Hit · fall L", "spill_l", 1),
                                        ("Block · wide landing L", "wide_land_l", 1),
                                        ("Dive · raised R", "fly_r", 1),
                                        ("Hit · fall R", "spill_r", 1),
                                        ("Block · wide landing R", "wide_land_r", 1),
                                        ("Dive · recover to cover", "cover", 0)):
                self.assertIn(clips[name].start + sample, reviews[label])
            for label in ("Hit · soft brush", "Hit · cut · thumb up", "Hit · wrist away · thumb down"):
                end = reviews[label].index(clips["attack_swing"].start + clips["attack_swing"].count - 1)
                self.assertEqual(reviews[label][:end+1], reviews["Hit · spike"][:end+1])

    def test_kneeling_support_and_flying_contact(self):
        starts = {c.name: c.start for c in player_assets.CLIPS}
        for suffix, dominant in (("", ".R"), ("_left", ".L")):
            model = load(player_assets.HERE/f"resources/models/bv_athlete{suffix}.iqm")
            for sample in range(3):
                pose = matrices(model, starts["double_knee"] + sample)
                floor = {"knee.L": math.inf, "knee.R": math.inf}
                for mesh in model.meshes:
                    for p, weights in zip(deform(mesh, pose)[0], mesh.weights):
                        bone = model.joints[max(weights, key=weights.get)].name
                        if bone in floor:
                            floor[bone] = min(floor[bone], p[2])
                for z in floor.values():
                    self.assertAlmostEqual(z, -24, delta=0.55)
            for clip, hand, ball in (("challenge", dominant, (21.8, 0, 47.79)),
                                     ("fly_l", ".L", (30.08, 8.28, 12.98)),
                                     ("fly_r", ".R", (30.08, -8.28, 12.98))):
                for side in (".L", ".R"):
                    with self.subTest(suffix=suffix, clip=clip, side=side):
                        vertices = self.hand_vertices(model, starts[clip], side)
                        gap = min(math.dist(p, ball) for p in vertices)
                        if side == hand:
                            self.assertAlmostEqual(gap, 3.4, delta=0.08)
                        else:
                            self.assertGreater(gap, 12)

    def test_backswing_fans_and_missed_dive_braces(self):
        starts = {c.name: c.start for c in player_assets.CLIPS}
        for suffix in ("", "_left"):
            for rig in ("hands", "athlete"):
                model = load(player_assets.HERE/f"resources/models/bv_{rig}{suffix}.iqm")
                joints = {j.name: i for i, j in enumerate(model.joints)}
                for side in (".L", ".R"):
                    with self.subTest(kit=suffix, model=rig, side=side):
                        def span(frame):
                            pose = model.frames[starts["approach"]+frame].pose
                            return math.dist(pose[joints["finger2-2"+side]][1],
                                             pose[joints["finger5-2"+side]][1])
                        self.assertGreater(min(span(i) for i in range(14, 21)), span(0)+.15)
                        if rig == "athlete":
                            start = starts["spill_"+side[-1].lower()]
                            pose = matrices(model, start)
                            forearm = [p for mesh in model.meshes
                                       for p, w in zip(deform(mesh, pose)[0], mesh.weights)
                                       if model.joints[max(w, key=w.get)].name == "lowerarm"+side]
                            self.assertAlmostEqual(min(p[2] for p in forearm), -24, delta=.75)
                            palm = self.hand_vertices(model, start+2, side)
                            self.assertAlmostEqual(min(p[2] for p in palm), -24, delta=.3)

    def test_wrist_turns_on_both_shots(self):
        clips = {c.name: c for c in player_assets.CLIPS}
        for kit, side in (("", ".R"), ("_left", ".L")):
            for model_name, twist in (("hands", "forearm_mid"), ("athlete", "forearm_twist")):
                model = load(player_assets.HERE/f"resources/models/bv_{model_name}{kit}.iqm")
                joints = {j.name: i for i, j in enumerate(model.joints)}
                for name in ("cut", "cut_away"):
                    clip = clips[name]
                    with self.subTest(model=model_name, kit=kit, shot=name):
                        # The wrist and forearm must turn together without a
                        # one-frame flip, including the transition to landing.
                        frames = model.frames[clip.start:clip.start+clip.count]
                        for bone in ("hand", twist):
                            index = joints[bone+side]
                            path = [f.pose[index][0] for f in frames]
                            path.append(model.frames[clips["attack_land"].start].pose[index][0])
                            for i, (a, b) in enumerate(zip(path, path[1:])):
                                cosine = (sum(player_assets.dot(u, v) for u, v in zip(a, b))-1)/2
                                self.assertGreater(cosine, math.cos(math.radians(40)), (bone, i))
                        # The thumb moves with the hand even while the whole
                        # arm drops. Check its direction relative to the wrist.
                        for frame in frames[7:12]:
                            tip = frame.pose[joints["finger1-3"+side]][1]
                            wrist = frame.pose[joints["hand"+side]][1]
                            if name == "cut":
                                self.assertGreater(tip[2], wrist[2]+.5)
                            else:
                                self.assertLess(tip[2], wrist[2]-.5)

    def test_support_foot_on_sand_through_transition(self):
        starts = {c.name: c.start for c in player_assets.CLIPS}
        for suffix, guide, hitting in (("", ".L", ".R"), ("_left", ".R", ".L")):
            model = load(player_assets.HERE/f"resources/models/bv_athlete{suffix}.iqm")
            mesh = model.meshes[0]
            bones = [model.joints[max(w, key=w.get)].name for w in mesh.weights]
            soles = {side: [i for i, bone in enumerate(bones) if bone == "foot"+side]
                     for side in (guide, hitting)}
            # The serve follows handedness. A moving set follows court
            # direction and the knee recovery keeps the low pass's plant.
            cases = (("drift_l", (4,), ".L", ".R"), ("drift_r", (4,), ".R", ".L"),
                     ("serve_land", (0, 1, 2), guide, hitting), ("knee_pop", (1, 2, 3), ".L", ".R"))
            for clip, frames, support, free in cases:
                for frame in frames:
                    with self.subTest(kit=suffix, clip=clip, frame=frame):
                        points = deform(mesh, matrices(model, starts[clip]+frame))[0]
                        floor = 24 + min(points[i][2] for i in soles[support])
                        clearance = 24 + min(points[i][2] for i in soles[free])
                        self.assertLess(abs(floor), .6)
                        self.assertGreater(clearance, 1.25)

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

    def test_overpass_fingertips_and_distal_forearm(self):
        starts = {c.name: c.start for c in player_assets.CLIPS}
        for suffix in ("", "_left"):
            for rig, center in (("athlete", (9.5, 0, 57.2)), ("hands", (14, 0, 9))):
                model = load(player_assets.HERE/f"resources/models/bv_{rig}{suffix}.iqm")
                for side in (".L", ".R"):
                    surface = self.hand_vertices(model, starts["redirect"]+2, side)
                    self.assertAlmostEqual(min(math.dist(center, p) for p in surface), ball_assets.RADIUS, delta=.08)
                if rig == "hands":
                    continue
                for lane, offset in (("block_pike", 0), ("block_l", 5.5), ("block_r", -5.5)):
                    pose = matrices(model, starts[lane]+8)
                    points = [(p, model.joints[max(w, key=w.get)].name) for mesh in model.meshes
                              for p, w in zip(deform(mesh, pose)[0], mesh.weights)]
                    for side in (1, -1):
                        center = (26.05, offset + side*6.5, 41.5)
                        distance, joint = min((math.dist(p, center), j) for p, j in points)
                        self.assertAlmostEqual(distance, ball_assets.RADIUS, delta=.08)
                        self.assertTrue(joint.startswith("forearm"))
                for i in range(4):
                    pose = matrices(model, starts["duck"]+i)
                    self.assertLess(max(p[2] for mesh in model.meshes for p in deform(mesh, pose)[0])+24, 45.76)

    def test_sand_brace_and_getup(self):
        model = load(player_assets.HERE/"resources/models/bv_athlete.iqm")
        starts = {c.name: c.start for c in player_assets.CLIPS}
        for side, other in ((".L", ".R"), (".R", ".L")):
            frame = starts["slide_"+side[-1].lower()]+12
            for pose in (frame, starts["getup"]+3):
                palm = self.hand_vertices(model, pose, side)
                self.assertAlmostEqual(min(p[2] for p in palm), -24, delta=.25)
            balance = self.hand_vertices(model, frame, other)
            self.assertGreater(min(p[2] for p in balance), -5)

    def test_kneeling_support_palm_meets_sand_then_lifts(self):
        starts = {c.name: c.start for c in player_assets.CLIPS}
        for suffix in ("", "_left"):
            model = load(player_assets.HERE/f"resources/models/bv_athlete{suffix}.iqm")
            for name, first in (("knee_drive", 2), ("knee_save", 3)):
                with self.subTest(model=suffix, clip=name):
                    for frame in range(first, 4):
                        palm = self.hand_vertices(model, starts[name]+frame, ".R")
                        self.assertAlmostEqual(min(p[2] for p in palm), -24, delta=.25)
                    lifted = self.hand_vertices(model, starts[name]+4, ".R")
                    self.assertGreater(min(p[2] for p in lifted), -17)

    def test_carry_and_palm_release(self):
        starts = {c.name: c.start for c in player_assets.CLIPS}
        releases = {c.name: player_assets.release_pose(c) for c in player_assets.CLIPS}
        for name, eye in (("bv_athlete", 0), ("bv_hands", 27)):
            model = load(player_assets.HERE/"resources/models"/(name+".iqm"))
            x, y, z = player_assets.CARRY_CENTER
            for clip, side, sample, speed in (("hop_serve", ".L", 0, 140), ("hop_serve", ".R", 0, 140),
                                              ("float_load", ".L", releases["float_load"], 140),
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
                for frame in (1, 2):
                    vertices = self.hand_vertices(model, starts["carry"]+frame, side)
                    gap = min(math.dist(p, (17, 0, 20-eye)) for p in vertices) - ball_assets.RADIUS
                    self.assertLess(abs(gap), .08, (name, frame, side, gap))
        low = self.hand_vertices(model, starts["kneel"]+1, ".R")
        high = self.hand_vertices(model, starts["assist"]+1, ".L")
        # Both face inward from the real stop distance. Ignore the wrists.
        gap = min(math.dist(a, (39-x, -y, z)) for x, y, z in high if x > 17
                  for a in low if a[0] > 17)
        self.assertLess(gap, .2)

    def test_walk_in_tap_and_seated_recovery(self):
        model = load(player_assets.HERE/"resources/models/bv_athlete.iqm")
        starts = {c.name: c.start for c in player_assets.CLIPS}
        mesh = model.meshes[0]
        bones = [model.joints[max(w, key=w.get)].name for w in mesh.weights]

        def surface(clip, frame, joints):
            pts = deform(mesh, matrices(model, starts[clip]+frame))[0]
            return [p for p, bone in zip(pts, bones) if bone.startswith(joints)]

        # Use the actual separation and target poses asserted by BV_CheckPairWalk.
        for clip, partner, frame, distance in (("slap_up", "slap_down", 3, 39),
                                               ("shoulder_tap", "shoulder_tap", 1, 38)):
            palm = [p for p in self.hand_vertices(model, starts[clip]+frame, ".R") if p[0] > distance/2-2]
            other = (self.hand_vertices(model, starts[partner]+frame, ".L") if partner == "slap_down"
                     else surface(partner, frame, ("upperarm.L", "shoulder", "clavicle")))
            reach = max(p[0] for p in palm)
            gap = min(math.dist(a, (distance-x, -y, z)) for x, y, z in other
                      if x > distance-reach-1 for a in palm)
            self.assertLess(gap, .25, clip)
        for i in (2, 3):
            legs = surface("dig", i, ("upperleg", "lowerleg", "knee", "foot"))
            self.assertGreater(min(v[2] for v in legs), -24.5)
        brace = self.hand_vertices(model, starts["dig"]+3, ".R")
        self.assertAlmostEqual(min(p[2] for p in brace), -24, delta=.25)

    def test_sand_clearance_and_set_pop(self):
        starts = {c.name: c.start for c in player_assets.CLIPS}
        for kit in ("athlete", "athlete_left"):
            model = load(player_assets.HERE/f"resources/models/bv_{kit}.iqm")
            mesh = model.meshes[0]
            bones = [model.joints[max(w, key=w.get)].name for w in mesh.weights]
            def soles(name, frame):
                pts = deform(mesh, matrices(model, starts[name]+frame))[0]
                return [min(p[2] for p, b in zip(pts, bones) if b.startswith(("foot", "lowerleg"))
                            and b.endswith(side)) for side in (".L", ".R")]
            for lane, hand in (("l", ".L"), ("r", ".R")):
                palm = self.hand_vertices(model, starts["scoot_"+lane], hand)
                self.assertAlmostEqual(min(p[2] for p in palm), -24, delta=.35)
                for clip in ("scoot_", "seam_"):
                    for i in (0, 1):
                        feet = soles(clip+lane, i)
                        self.assertGreater(min(feet), -24.6, (kit, clip, lane, i))
                        self.assertLess(min(feet), -22, (kit, clip, lane, i))
            self.assertLess(min(soles("set", 0)), -23)
            self.assertGreater(min(soles("set", 3)), -23)
            self.assertLess(min(soles("set", 16)), -23)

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
            for sample, age in ((1, .51), (3, .61), (4, .71)):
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
            for clip in ("set", "set_split", "back_set", "jump_set", "drift_l", "drift_r"):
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
            self.assertEqual(report["motion_checks"]["transitions"], 45)
            self.assertGreater(report["motion_checks"]["measurements"], 400)
            if not view:
                self.assertEqual(report["motion_checks"]["plants"], 14)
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
            if not view:
                for clip, frame in (("approach", 14), ("approach", 20), ("set", 7), ("knee_drive", 3),
                                    ("knee_save", 3), ("cross_l", 5), ("cross_r", 5), ("peel", 0),
                                    ("air_balance", 0), ("scoot_r", 0), ("set", 3),
                                    ("set_load", 2), ("block_l", 9), ("cover", 3)):
                    model.frames[starts[clip]+frame].pose = model.frames[starts["ready"]].pose
            for clip, frame in (("chase_bump", 3),
                                ("carry", 2), ("roof_c", 1), ("dig", 2)):
                model.frames[starts[clip]+frame].pose = model.frames[starts[clip]].pose
            for clip, frame in (("high_save_l", 0), ("high_save_r", 0), ("jump_serve", 15),
                                ("seam_l", 0), ("runout_r", 2)):
                model.frames[starts[clip]+frame].pose = model.frames[starts["ready"]].pose
            issues = check(model, contract=contract, poses=0)["issues"]
            failed_rules = {i.get("rule") for i in issues}
            for rule in ("overhead rescue", "open for balance", "switch support", "close block",
                         "hands lift on recoil", "reload after toss hand.R", "joined seam",
                         "overhead free ball hand.R"):
                self.assertIn(rule, failed_rules)
            if not view:
                failed = {(i.get("clip"), i.get("rule")) for i in issues}
                for pair in (("approach", "track set through close"), ("approach", "brake over hitting leg"),
                             ("approach", "transfer to closing leg"), ("set", "watch release into cover"),
                             ("knee_drive", "brace on sand"), ("knee_save", "brace on sand"),
                             ("cross_l", "cross in front"), ("cross_r", "cross in front"), ("peel", "show block"),
                             ("air_balance", "kick before landing .L"), ("cover", "lower hips"),
                             ("scoot_r", "prop on sand"), ("set", "hop after release .L"),
                             ("set_load", "adjustment step .L"), ("block_l", "opposite leg out")):
                    self.assertIn(pair, failed)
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
                self.assertEqual(order[brace-2], clips["air_balance"].start+i)
                self.assertIn(clips["runout_"+lane].start+2, reviews["Save · third ball "+lane.upper()])
                self.assertIn(clips["seam_"+lane].start, reviews["Receive · seam "+lane.upper()])
                self.assertIn(clips["scoot_"+lane].start, reviews["Save · knee shuffle "+lane.upper()])
            self.assertIn(clips["cover"].start+3, reviews["Set · cover hitter"])
            serve = next(s for s in stroke_reviews(manifest) if s["name"] == "Serve · jump topspin")
            for label, shot in (("cut · thumb up", "cut"), ("wrist away · thumb down", "cut_away")):
                order = reviews["Hit · "+label]
                self.assertIn(clips[shot].start+9, order)
                self.assertIn(clips["attack_land"].start, order)
            self.assertIn(clips["serve_land"].start, serve["order"])
            self.assertNotIn(clips["attack_land"].start, serve["order"])
            for label, clip in (("Set · drift left", "drift_l"), ("Set · drift right", "drift_r"),
                                ("Block · winning point", "block_win"), ("Pass · knee to approach", "knee_pop")):
                self.assertIn(clips[clip].start+2, reviews[label])
            release = serve["order"].index(clips["jump_serve"].start+9)
            hit = serve["order"].index(clips["jump_serve"].start+43)
            self.assertAlmostEqual(serve["times"][hit]-serve["times"][release], 1.04)
            for label, lane in (("center", "c"), ("left", "l"), ("right", "r")):
                order = reviews[f"Block · {label} · two palms"]
                self.assertIn(clips["roof_"+lane].start+1, order)
            self.assertIn(clips["chase_bump"].start+1, reviews["Set · running bump"])
            for label, clip in (("Pass · knee to stride", "knee_drive"), ("Save · low second ball", "knee_save"),
                                ("Defense · cross L", "cross_l"), ("Defense · cross R", "cross_r"),
                                ("Block · pull off", "peel"), ("Defense · split and sit", "dig"),
                                ("Save · overhead L", "high_save_l"), ("Save · overhead R", "high_save_r"),
                                ("Block · pursue R", "cross_r")):
                self.assertIn(clips[clip].start+3, reviews[label])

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
