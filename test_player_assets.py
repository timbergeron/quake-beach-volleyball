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
        for state in (player.READY, player.SET, player.BACKSWING, player.BOW, player.WHIP, player.STRIKE, player.KICK, player.PIKE, player.PRONE):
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

    def test_attack_steps_draws_swings_and_lands_on_the_left_foot(self):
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
        # Bow and arrow: guide arm up and long, hitting elbow back at shoulder height, heels tucked.
        at = joints("attack_load", 0)
        self.assertGreater(at("hand.L")[0]-at("upperarm.L")[0], 8)
        self.assertGreater(at("hand.L")[2]-at("upperarm.L")[2], 10)
        self.assertLess(at("lowerarm.R")[0]-at("upperarm.R")[0], -4)
        self.assertGreater(at("lowerarm.R")[2]-at("upperarm.R")[2], -2)
        self.assertLess(bend(at, "upperarm.R", "lowerarm.R", "hand.R"), 75)
        for side in (".L", ".R"):
            self.assertLess(at("foot"+side)[0]-at("lowerleg"+side)[0], -6, side)
        # The elbow leads the hand, then the arm meets the ball long and high.
        at = joints("attack_swing", .5)
        self.assertGreater(at("lowerarm.R")[0], at("hand.R")[0])
        at = joints("attack_swing", 1)
        self.assertGreater(bend(at, "upperarm.R", "lowerarm.R", "hand.R"), 165)
        self.assertGreater(at("hand.R")[2]-at("upperarm.R")[2], 15)
        self.assertLess(at("hand.L")[2], at("upperarm.L")[2])
        for key in ("hip", "left", "right", "lf", "rf"):
            self.assertLess(math.dist(rig.sample(clips["attack_swing"], 1)[key], rig.sample(clips["spike"], 0)[key]), 1e-6, key)
        # The arm finishes across the body, and the right leg lands last.
        at = joints("spike", 1)
        self.assertGreater(at("hand.R")[1], 4)
        for name, t in (("spike", 1), ("attack_land", .2)):
            at = joints(name, t)
            self.assertGreater(at("foot.R")[0]-at("foot.L")[0], 10, name)
            self.assertGreater(at("foot.R")[2]-at("foot.L")[2], 5, name)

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
