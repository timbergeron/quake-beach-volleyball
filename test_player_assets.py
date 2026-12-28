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
        # In-between samples of set_load and pancake once inverted an inner
        # elbow and knee even though the key poses looked valid.
        starts = {c.name: c.start for c in player.CLIPS}
        chosen = sorted({0, starts["set_load"]+4, starts["pancake"]+3,
                         *(c.start+f for c in player.CLIPS if c.name.startswith(("pass", "set", "bump_set", "back_set", "approach", "takeoff", "attack", "spike", "cut")) for f in range(0, c.count, 4)), *(starts[n] for n in ("set", "attack_load", "spike", "block_pike", "pancake", "dive")),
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
        for state in (player.READY, player.SET, player.BACKSWING, player.BOW, player.WHIP, player.STRIKE, player.FOLLOW, player.HANG, player.PIKE, player.PRONE):
            pose, _ = rig.solve(state)
            for side in (".L", ".R"):
                for a, b in (("upperarm", "lowerarm"), ("lowerarm", "hand"), ("upperleg", "lowerleg"), ("lowerleg", "foot")):
                    a, b = a+side, b+side
                    self.assertAlmostEqual(math.dist(apply(pose[a], bind[a]), apply(pose[a], bind[b])),
                                           math.dist(bind[a], bind[b]), places=5)
                    # The child starts exactly where its parent ends.
                    self.assertLess(math.dist(apply(pose[a], bind[b]), apply(pose[b], bind[b])), .05, (a, b))

    def test_forearm_platform_is_locked_joined_and_held(self):
        bind = rig.rig()["bind"]

        def arms(state):
            pose, _ = rig.solve(state)
            at = lambda name: apply(pose[name], bind[name])
            bends = []
            for side in (".L", ".R"):
                a, b = (player.unit(player.sub(at(n+side), at("lowerarm"+side))) for n in ("upperarm", "hand"))
                bends.append(math.degrees(math.acos(max(-1, min(1, player.dot(a, b))))))
            return min(bends), math.dist(at("hand.L"), at("hand.R")), pose
        clips = {c.name: c for c in rig.clips()}
        for suffix in ("", "_l", "_r", "_low"):
            swing, follow = clips["pass_swing"+suffix], clips["pass"+suffix]
            # A straight interpolation of the wrists buckles the elbows
            # halfway through a lateral swing, even with perfect endpoints.
            for frame in range(swing.count):
                t = frame/(swing.count-1)
                bend, gap, pose = arms(rig.sample(swing, t))
                self.assertGreater(bend, 145, (suffix, t))
                self.assertLess(gap, 2.6, (suffix, t))
                thumbs = [apply(pose["finger1-3"+side], rig.rig()["bones"]["finger1-3"+side]["tail"])
                          for side in (".L", ".R")]
                self.assertLess(math.dist(*thumbs), 1.4, (suffix, t))
            # The swing ends exactly where the follow-through begins.
            for key in ("hip", "left", "right", "lf", "rf"):
                self.assertLess(math.dist(rig.sample(swing, 1)[key], rig.sample(follow, 0)[key]), 1e-6, (suffix, key))
            for t in (0, .1, .2, .35, .48):
                bend, gap, pose = arms(rig.sample(follow, t))
                self.assertGreater(bend, 145, (suffix, t))
                self.assertLess(gap, 3.2, (suffix, t))
                soles = [apply(pose["foot"+s], bind["foot"+s])[2] for s in (".L", ".R")]
                self.assertGreater(min(soles), -24, (suffix, t))
            # At least a third of a second passes before the hands part.
            self.assertGreaterEqual(.48*follow.seconds, 1/3)
            rise = rig.sample(follow, .2)["left"][2]-rig.sample(follow, 0)["left"][2]
            self.assertGreater(rise, 3, suffix)

    def test_setting_dips_drives_and_holds_the_reach(self):
        bind = rig.rig()["bind"]

        def joints(state):
            pose, _ = rig.solve(state)
            at = lambda name: apply(pose[name], bind[name])
            def bend(a, b, c):
                u, v = (player.unit(player.sub(at(n), at(b))) for n in (a, c))
                return math.degrees(math.acos(max(-1, min(1, player.dot(u, v)))))
            elbow = min(bend("upperarm"+s, "lowerarm"+s, "hand"+s) for s in (".L", ".R"))
            knee = min(bend("upperleg"+s, "lowerleg"+s, "foot"+s) for s in (".L", ".R"))
            return elbow, knee, at("hand.L")
        clips = {c.name: c for c in rig.clips()}
        # The forearms stay folded all the way up; the arms never swing up straight.
        for t in (.3, .42, .6, .8, 1):
            self.assertLess(joints(rig.sample(clips["set_load"], t))[0], 105, t)
        waiting = joints(rig.sample(clips["set_load"], 1))
        for suffix in ("", "_split"):
            touch, follow = clips["set_touch"+suffix], clips["set"+suffix]
            for key in ("hip", "left", "right", "lf", "rf"):
                self.assertLess(math.dist(rig.sample(touch, 1)[key], rig.sample(follow, 0)[key]), 1e-6, (suffix, key))
            release, held = (joints(rig.sample(follow, t)) for t in (.15, .5))
            for elbow, _, hand in (release, held):
                self.assertGreater(elbow, 140, suffix)
                self.assertGreater(hand[2]-waiting[2][2], 10, suffix)
            self.assertGreaterEqual((.5-.15)*follow.seconds, .25)
        self.assertLess(waiting[1], 95)
        # Waiting, the elbows point ahead under upright forearms, not out to the sides.
        pose, _ = rig.solve(rig.sample(clips["set_load"], 1))
        shoulder, elbow, wrist = (apply(pose[n+".L"], bind[n+".L"]) for n in ("upperarm", "lowerarm", "hand"))
        self.assertGreater(elbow[0]-shoulder[0], 2*abs(elbow[1]-shoulder[1]))
        self.assertLess(abs(wrist[0]-elbow[0]), .25*(wrist[2]-elbow[2]))
        self.assertGreater(joints(rig.sample(clips["set"], .15))[1], 160)

    def test_attack_steps_draws_swings_and_lands(self):
        bind = rig.rig()["bind"]
        clips = {c.name: c for c in rig.clips()}

        def joints(name, t):
            pose, _ = rig.solve(rig.sample(clips[name], t))
            return lambda joint: apply(pose[joint], bind[joint])

        def bend(at, a, b, c):
            u, v = (player.unit(player.sub(at(n), at(b))) for n in (a, c))
            return math.degrees(math.acos(max(-1, min(1, player.dot(u, v)))))
        # The long step is the right foot, with both arms straight behind.
        at = joints("approach", .4)
        self.assertGreater(at("foot.R")[0]-at("foot.L")[0], 15)
        for side in (".L", ".R"):
            self.assertLess(at("hand"+side)[0]-at("upperarm"+side)[0], -14, side)
        self.assertGreater(at("hand.L")[2], at("hand.R")[2])
        # The left foot then closes ahead of it.
        at = joints("approach", .55)
        self.assertGreater(at("foot.L")[0], at("foot.R")[0])
        # Both arms lift overhead together as the legs extend.
        at = joints("approach", 1)
        for side in (".L", ".R"):
            self.assertGreater(at("hand"+side)[2]-at("upperarm"+side)[2], 12, side)
            self.assertGreater(bend(at, "upperleg"+side, "lowerleg"+side, "foot"+side), 140, side)
        # Bow and arrow: guide arm up and long, hitting elbow back just below the shoulder, legs trailing.
        at = joints("attack_load", 0)
        self.assertGreater(at("hand.L")[0]-at("upperarm.L")[0], 8)
        self.assertGreater(at("hand.L")[2]-at("upperarm.L")[2], 10)
        self.assertLess(at("lowerarm.R")[0]-at("upperarm.R")[0], -4)
        self.assertLess(at("lowerarm.R")[2], at("upperarm.R")[2])
        self.assertGreater(at("lowerarm.R")[2]-at("upperarm.R")[2], -8)
        self.assertLess(bend(at, "upperarm.R", "lowerarm.R", "hand.R"), 75)
        for side in (".L", ".R"):
            self.assertLess(at("foot"+side)[0]-at("lowerleg"+side)[0], -6, side)
        # The elbow leads the hand, then the arm meets the ball long and high.
        at = joints("attack_swing", .5)
        self.assertGreater(at("lowerarm.R")[0], at("hand.R")[0])
        at = joints("attack_swing", 1)
        self.assertGreater(bend(at, "upperarm.R", "lowerarm.R", "hand.R"), 150)
        self.assertGreater(at("hand.R")[2]-at("upperarm.R")[2], 15)
        self.assertLess(at("hand.L")[2], at("upperarm.L")[2])
        for key in ("hip", "left", "right", "lf", "rf"):
            self.assertLess(math.dist(rig.sample(clips["attack_swing"], 1)[key], rig.sample(clips["spike"], 0)[key]), 1e-6, key)
        # The arm finishes across the body.
        at = joints("spike", 1)
        self.assertGreater(at("hand.R")[1], 4)
        # Neither knee kicks up during a hit: the thighs hang and the feet stay level.
        for name in ("attack_swing", "spike", "cut", "cut_away", "roll"):
            for i in range(11):
                at = joints(name, i/10)
                for side in (".L", ".R"):
                    thigh = player.sub(at("lowerleg"+side), at("upperleg"+side))
                    self.assertLess(math.degrees(math.atan2(thigh[0], -thigh[2])), 40, (name, side, i))
                    self.assertGreater(bend(at, "upperleg"+side, "lowerleg"+side, "foot"+side), 120, (name, side, i))
                self.assertLess(abs(at("foot.R")[2]-at("foot.L")[2]), 3, (name, i))
        # The jump serve is the attack after its toss: loaded legs, both arms up, then the same bow.
        serve = clips["jump_serve"]
        at = joints("jump_serve", player.PALM_RELEASE/serve.seconds)
        standing = joints("carry", 0)
        self.assertLess(at("upperleg.R")[2]-at("foot.R")[2], standing("upperleg.R")[2]-standing("foot.R")[2]-2)
        self.assertLess(at("hand.L")[0], at("upperarm.L")[0]-10)
        ours, theirs = joints("jump_serve", .25/serve.seconds), joints("attack_load", 0)
        for joint in ("hand.L", "hand.R", "foot.L", "foot.R"):
            self.assertLess(math.dist(ours(joint), theirs(joint)), .5, joint)
        for i in range(round(player.JUMP_LOAD/serve.seconds*(serve.count-1)), serve.count):
            at = joints("jump_serve", i/(serve.count-1))
            for side in (".L", ".R"):
                self.assertLess(at("foot"+side)[0]-at("upperleg"+side)[0], 6, (side, i))
        # Left foot first, by a moment, then both share the landing.
        at = joints("attack_land", 0)
        self.assertGreater(at("foot.R")[2], at("foot.L")[2])
        self.assertLess(abs(at("foot.R")[0]-at("foot.L")[0]), 6)
        # The guide hand hangs below its forearm with the fingers curled, more so toward the pinky.
        for name, t in (("attack_swing", .4), ("attack_swing", 1), ("spike", .5)):
            solved, _ = rig.solve(rig.sample(clips[name], t))
            def turn(n):
                # Trace of the finger's rotation relative to the hand.
                hand, finger = solved["hand.L"][0], solved[f"finger{n}-2.L"][0]
                trace = sum(hand[i][j]*finger[i][j] for i in range(3) for j in range(3))
                return math.degrees(math.acos(max(-1, min(1, (trace-1)/2))))
            curls = [turn(n) for n in (2, 3, 4, 5)]
            self.assertTrue(all(b > a for a, b in zip(curls, curls[1:])), (name, curls))
            self.assertGreater(min(curls), 20, (name, curls))
            self.assertLess(max(curls), 75, (name, curls))

    def test_hitting_arm_follows_the_footage(self):
        """Side-view angles digitized from the slow-motion attack in the reference video.

        Seconds from contact, then the upper arm and forearm from vertical,
        positive toward the net. The camera is not exactly side-on.
        """
        footage = ((-.18, -126, 15), (-.145, -120, -12), (-.127, -111, -25), (-.109, -100, -39), (-.09, -84, -56),
                   (-.073, -61, -73), (-.036, -10, -65), (-.018, 2, -44), (0, 6, -15))
        bind = rig.rig()["bind"]
        clips = {c.name: c for c in rig.clips()}
        def angles(name, t):
            pose, _ = rig.solve(rig.sample(clips[name], t))
            a, b, c = (apply(pose[j], bind[j]) for j in ("upperarm.R", "lowerarm.R", "hand.R"))
            return [math.degrees(math.atan2(q[0]-p[0], q[2]-p[2])) for p, q in ((a, b), (b, c))]
        swing, serve = clips["attack_swing"], clips["jump_serve"]
        for seconds, *wanted in footage:
            for name, clip in (("attack_swing", swing), ("jump_serve", serve)):
                for got, want in zip(angles(name, 1+seconds/clip.seconds), wanted):
                    self.assertLess(abs(got-want), 9, (name, seconds))
        # The elbow only ever comes forward, and the forearm lays back once.
        path = [angles("attack_swing", i/40) for i in range(41)]
        self.assertTrue(all(b[0] >= a[0]-.5 for a, b in zip(path, path[1:])))
        turns = [b[1]-a[1] for a, b in zip(path, path[1:])]
        self.assertEqual(sum(a*b < 0 for a, b in zip(turns, turns[1:])), 1)

    def leg(self, clip, i, side):
        """Ankle position, thigh swing and knee bend of one exported pose."""
        bind = rig.rig()["bind"]
        pose, _ = rig.solve(clip.sample(i/clip.count))
        hip, knee, ankle = (apply(pose[j+side], bind[j+side]) for j in ("upperleg", "lowerleg", "foot"))
        u, v = player.sub(knee, hip), player.sub(ankle, knee)
        return (ankle, math.degrees(math.atan2(u[0], -u[2])),
                math.degrees(math.acos(player.dot(player.unit(u), player.unit(v)))))

    def test_backpedal_lands_behind_the_hips_on_the_toes(self):
        clip = next(c for c in player.CLIPS if c.name == "backpedal")
        legs = [self.leg(clip, i, ".L") for i in range(clip.count)]
        lifted = round(player.STANCE["backpedal"]*clip.count)
        self.assertLess(legs[0][0][0], -7)
        self.assertGreater(clip.sample(0)["feet"][0], 12)
        self.assertGreater(legs[lifted][0][0], 9)
        # The knee stays soft on the sand and folds as the foot reaches back.
        knees = [knee for _, _, knee in legs]
        self.assertGreater(min(knees), 30)
        self.assertTrue(80 < max(knees) < 105, max(knees))
        self.assertGreater(knees.index(max(knees)), lifted)
        self.assertGreater(min(thigh for _, thigh, _ in legs), 0)

    def test_side_step_pushes_wide_and_gathers_in_the_air(self):
        for name, way, lead, trail in (("shuffle_l", 1, ".L", ".R"), ("shuffle_r", -1, ".R", ".L")):
            clip = next(c for c in player.CLIPS if c.name == name)
            first = 0 if way > 0 else clip.count//2
            order = [(first+i) % clip.count for i in range(clip.count)]
            front, back = ([self.leg(clip, i, side) for i in order] for side in (lead, trail))
            ahead = [way*ankle[1] for ankle, _, _ in front]
            behind = [way*ankle[1] for ankle, _, _ in back]
            gaps = [a-b for a, b in zip(ahead, behind)]
            self.assertGreater(ahead[0], 18, name)
            self.assertLess(min(behind), -20, name)
            self.assertTrue(5 < min(gaps) < 9 and max(gaps) > 38, (name, min(gaps), max(gaps)))
            # The feet come together while both are off the sand and the hips are high.
            times = player.sand_times(name)
            aloft = [all((i/clip.count-lands) % 1 > share for lands, share in times) for i in order]
            self.assertTrue(aloft[gaps.index(min(gaps))], name)
            self.assertTrue(.25 < aloft.count(True)/clip.count < .4, name)
            hips = [clip.sample(i/clip.count)["hip"][2] for i in order]
            self.assertTrue(aloft[hips.index(max(hips))], name)
            for legs in (front, back):
                knees = [knee for _, _, knee in legs]
                self.assertGreater(min(knees), 25, name)
                self.assertLess(max(abs(a-b) for a, b in zip(knees, knees[1:]+knees[:1])), 14, name)

    def test_running_matches_captured_joint_angles(self):
        """Ranges from the CMU capture takes the cycles were averaged from, allowing for sand."""
        bind = rig.rig()["bind"]
        for name, thigh, deepest, straightest, elbow in (("run", (-38, 58), (100, 126), 32, (70, 128)),
                                                         ("jog", (-22, 50), (88, 108), 48, (90, 132))):
            clip = next(c for c in player.CLIPS if c.name == name)
            thighs, knees, elbows, grounded, reach = [], [], [], [], []
            for i in range(clip.count):
                state = clip.sample(i/clip.count)
                pose, _ = rig.solve(state)
                at = lambda joint: apply(pose[joint], bind[joint])
                def swing(a, b):
                    d = player.sub(at(b), at(a))
                    return math.degrees(math.atan2(d[0], -d[2]))
                thighs.append(swing("upperleg.L", "lowerleg.L"))
                knees.append(thighs[-1]-swing("lowerleg.L", "foot.L"))
                u, v = (player.unit(player.sub(at(b), at(a))) for a, b in
                        (("upperarm.L", "lowerarm.L"), ("lowerarm.L", "hand.L")))
                elbows.append(math.degrees(math.acos(player.dot(u, v))))
                grounded.append(any((i/clip.count+k) % 1 <= player.STANCE[name] for k in (0, .5)))
                reach.append(at("hand.L")[0]-at("hand.R")[0])
                # The wrist stays in line with the forearm all the way round.
                hand = player.sub(apply(pose["hand.L"], rig.rig()["bones"]["finger3-1.L"]["head"]), at("hand.L"))
                self.assertGreater(player.dot(player.unit(hand), v), .9, (name, i))
            self.assertGreater(min(thighs), thigh[0], name)
            self.assertLess(max(thighs), thigh[1], name)
            self.assertGreater(max(thighs)-min(thighs), .75*(thigh[1]-thigh[0]), name)
            self.assertTrue(deepest[0] < max(knees) < deepest[1], (name, max(knees)))
            self.assertLess(min(knees[clip.count//6:clip.count//2]), straightest, name)
            self.assertTrue(elbow[0] < min(elbows) and max(elbows) < elbow[1], (name, min(elbows), max(elbows)))
            # Both feet leave the sand between steps, and the arms swing against the legs.
            self.assertGreater(grounded.count(False)/clip.count, .25, name)
            self.assertLess(reach[0], -4, name)
            # Every joint keeps moving smoothly round the loop.
            for values in (thighs, knees):
                turns = [b-a for a, b in zip(values, values[1:]+values[:1])]
                self.assertLess(max(map(abs, turns)), 22, name)
                self.assertLess(max(abs(b-a) for a, b in zip(turns, turns[1:]+turns[:1])), 11, name)

    def test_strokes_never_stop_or_jump_between_poses(self):
        """Judge the poses as the game sends them, one per server step."""
        bind = rig.rig()["bind"]
        clips = {c.name: c for c in rig.clips()}
        def path(name, joints):
            clip, result = clips[name], []
            for i in range(clip.count):
                pose, _ = rig.solve(rig.sample(clip, i/(clip.count-1)))
                result.append([apply(pose[j], bind[j]) for j in joints])
            return result
        def speeds(points, clip):
            step = clip.seconds/(clip.count-1)
            return [math.dist(a[0], b[0])/step for a, b in zip(points, points[1:])]
        # The hand arrives at the ball at full speed and carries on through it.
        swing, spike = path("attack_swing", ["hand.R"]), path("spike", ["hand.R"])
        before, after = speeds(swing, clips["attack_swing"]), speeds(spike, clips["spike"])
        self.assertGreater(before[-1], .9*max(before))
        self.assertLess(abs(after[0]-before[-1]), .3*before[-1])
        self.assertGreater(min(before[-5:]+after[:6]), 200)
        # A limb the engine blends in a straight line keeps its length only if
        # neighbouring poses are close.
        for name in ("approach", "takeoff", "attack_swing", "spike", "roll", "cut", "cut_away", "jump_serve", "float_serve"):
            for side in (".L", ".R"):
                points = path(name, ["upperarm"+side, "lowerarm"+side, "hand"+side])
                if name == "jump_serve":        # The engine blends straight to the release.
                    points = points[player.release_pose(clips[name]):]
                for i, (a, b) in enumerate(zip(points, points[1:])):
                    for start, end in ((0, 1), (1, 2)):
                        u, v = (player.unit(player.sub(p[end], p[start])) for p in (a, b))
                        self.assertGreater(player.dot(u, v), math.cos(math.radians(62)), (name, side, i))

    def test_block_rises_before_the_press_and_retracts(self):
        clips = {c.name: c for c in rig.clips()}
        def hands(name, t):
            return rig.solve(rig.sample(clips[name], t))[1]
        for name, lane in (("block_l", 1), ("block_pike", 0), ("block_r", -1)):
            self.assertEqual(hands("block_load", 1), hands(name, 0))
            for high, press, back in zip(hands(name, .22), hands(name, .47), hands(name, .94)):
                self.assertGreater(press[0]-high[0], 4)
                self.assertGreater(press[2], 42)
                self.assertLess(back[0], press[0]-4)
                if lane:
                    self.assertGreater((press[1]-high[1])*lane, 3)

    def test_serve_and_hit_contact_seams(self):
        clips = {c.name: c for c in rig.clips()}
        for load, follow in (("jump_serve", "spike"), ("float_load", "float_serve"), ("attack_swing", "spike")):
            before, _ = rig.solve(rig.sample(clips[load], 1))
            after, _ = rig.solve(rig.sample(clips[follow], 0))
            for joint, (rotation, translation) in before.items():
                other_rotation, other_translation = after[joint]
                self.assertLess(math.dist(translation, other_translation), 1e-6, (load, joint))
                for a, b in zip(rotation, other_rotation):
                    self.assertLess(math.dist(a, b), 1e-6, (load, joint))
        # A spike breaks at the wrist before crossing the body. The float
        # stops behind the ball with the palm still facing the net.
        for name, phase, axis in (("spike", 1/6, (0, 0, -1)), ("float_serve", .23, (1, 0, 0))):
            palm = player.rotate((0, 0, -1), rig.sample(clips[name], phase)["rh"])
            self.assertGreater(player.dot(palm, axis), .9)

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
