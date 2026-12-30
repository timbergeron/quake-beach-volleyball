#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Anatomical first-person hands, with authored volleyball-specific poses.

The trimmed bind mesh, UVs and joint weights are CC0 MakeHuman assets. The
skeleton, forearms and motion are original. Both hands live in one skinned IQM.
Its first frames match the athlete's, so body and view model animate
together without changing ball physics.
"""
import argparse
from collections import Counter
from functools import lru_cache
import json
import math
from pathlib import Path

from anatomy_mesh import refine_quads, triangulate
from athlete_rig import about, align, axis_rotation, euler, tuck_thumb
from player_assets import REGRIP, HERE, FPS, FRAME_COUNT, cut_turn, add, sub, mul, dot, cross, unit, mix, rotate, smooth, flow, grip_angles
from player_assets import (SWING_SECONDS, ATTACK_SECONDS, PALM_RELEASE, FLOAT_TOSS_SECONDS, JUMP_TOSS_SECONDS, JUMP_LOAD,
                           TAKEOFF_DRIVE, TAKEOFF_LIFT)
from player_assets import SET_WINDOW_ANGLES, SET_PUSH_ANGLES, SET_BACK_ANGLES
from kit_texture import noise
from surface_kit import Surface, corners, occlusion, surfels
from iqmharness.format import Frame, Joint, Mesh, Model
from iqmharness.math3 import IDENTITY, REST, concat, rotation_product
from iqmharness.materials import write_tga
from iqmharness.quality import save_json
from motion_contract import export_pair, stroke_contract
from iqmharness.skin import add_cull_bounds, halfway, merge, reduce_weights, route_weights

VIEW_EXTENSION_SCALE = .74
FOREARM_LENGTH = 26
ELBOW = (8, 11.5, -15)          # Natural elbow anchor below/outside camera.
SIDES = ((1, ".L"), (-1, ".R"))
FINGERS = [f"finger{f}-{j}" for f in range(1, 6) for j in range(1, 4)]
# Knuckle and middle joints bend furthest, so each gets a halfway helper.
KNUCKLES = [f"finger{f}-{j}" for f in range(1, 6) for j in (1, 2)]
CONTRACT = dict(frames=FRAME_COUNT, skins=1, triangle_budget=60000)


def hand_manifest():
    from player_assets import animation_manifest
    manifest = animation_manifest()
    notes = dict(
        ready="Relax the arms below the camera between touches.",
        pass_load="Wait below the camera and join the platform on the last step.",
        set_load="Gather low, then lift into view and open a window above the forehead.",
        set_touch="Spread fingers and opposed thumbs yield into a deep cradle as the ball arrives.",
        set="Fingers extend through release, the reach is held, then the hands fold down past the face.",
        float_load="The guide palm lifts under the toss while the hitting hand draws back with relaxed fingers.",
        float_serve="A firm palm pushes straight through contact before a relaxed return.",
        approach="Both hands sweep back out of view, then swing up together into the lift.",
        attack_load="The left hand tracks the ball while the hitting hand waits by the ear, elbow back.",
        attack_swing="The hitting hand drops back behind the head, then whips over the top as the left hand pulls down.",
        spike="The wrist snaps through and the hitting hand crosses to the left hip.",
        attack_land="Hands stay across the body through the landing, then return to ready.",
        cut="Turn thumb up across the ball.", cut_away="Turn thumb down to the hitting side.")
    for clip in manifest["clips"]:
        if clip["name"] in notes:
            clip["note"] = notes[clip["name"]]
    return manifest


def motion(clip, t, side):
    """Camera-space wrist, finger direction, dorsal roll, three curl angles,
    finger spread, thumb opposition, and anatomical elbow anchor.

    Note: the MakeHuman bind mesh starts with ~5 deg of natural finger splay,
    so negative spread (-5) closes fingers tightly together for firm serves,
    passes and spikes, while positive spread (+4) widens them for sets/blocks.
    Elbow anchors steer the forearms as the wrists rise into the camera.
    """
    # Let the arms hang outside the field of view between strokes. This is
    # also the origin for the reach, so high hands stay close to the eyes.
    elbow_neutral = (2.5, side*10.0, -12.5)
    neutral = ((6, side*6, -18.5), (24, -side*58, -side*7), (15, 21, 12), -1.8, 12, elbow_neutral)
    def compact(parameters, keep_y=False):
        # Retract stroke X/Z extension toward neutral so arms stay compact.
        # Clasped passes keep their exact Y alignment so hands stay joined.
        w = mix(neutral[0], parameters[0], VIEW_EXTENSION_SCALE)
        e = mix(elbow_neutral, parameters[5], VIEW_EXTENSION_SCALE)
        if keep_y:
            w = (w[0], parameters[0][1], w[2])
            e = (e[0], parameters[5][1], e[2])
        return (w, *parameters[1:5], e)
    # Lower the elbows with the wrists to receive the ball in a deep dish.
    # Camera-space reach is compacted, but the palm turns match the body.
    def setting(angles):
        pitch, roll, yaw = angles
        return pitch, side*roll, side*yaw
    gather = ((7.2, side*5.8, -17.8), (4, -side*47, -side*10), (15, 22, 13), 1.2, 18, (4.8, side*10, -16))
    # Negative opposition opens the thumb sideways under the ball.
    window = ((16, side*4.95, 5.2), setting(SET_WINDOW_ANGLES), (8, 12, 7), 4, -24, (12.8, side*9.6, -10.6))
    # The shorter view hands need a little less roll to seat the same
    # four pads. Keep the elbows outside the wrists through compression.
    dish = ((15.47, side*3.93, 1.05), setting((-111.2, 32, -38.7)), (18, 24.25, 15), 3.9, -45, (14.4, side*13, -11))
    release = ((19.4, side*5.4, 7.4), setting(SET_PUSH_ANGLES), (2, 6, 3), 3, 14, (11.5, side*9.4, -10.8))
    if clip == "back_set" or clip.startswith("jump_back_"):
        release = ((13.7, side*5.4, 6.5), setting(SET_BACK_ANGLES), (2, 6, 3), 3, 14, (13.6, side*9.5, -10))
    elif clip in ("set_touch_split", "set_split"):
        dish = (add(dish[0], (1.8, 0, -.8)), *dish[1:])
        release = (add(release[0], (2, 0, -1)), *release[1:])
    fold = ((13.6, side*6.4, -7.2), (-62, -side*18, -side*10), (10, 15, 9), .6, 15, (8.6, side*11.0, -13.8))
    # Attack: both arms swing up together, the left hand then tracks the ball while
    # the right draws back past the ear, whips over and crosses to the left hip.
    # Once it has shown the ball, the left hand hangs loose off its wrist.
    backswing = ((-6, side*11.6, -12), (146, -side*22, -side*4), (12, 17, 10), -2.5, 10, (1, side*12, -15))
    if clip in ("approach", "takeoff"):
        backswing = (*backswing[:2], (5, 7, 4), 8, -6, backswing[-1])
    sweep = ((17.6, side*6.4, -11.4), (-6, -side*22, -side*6), (10, 14, 9), -1.5, 11, (8.4, side*11.2, -17.4))
    lift = ((19.6, side*4.6, 6.6), (-74, side*10, -side*8), (6, 9, 5), -1.0, 12, (15.8, side*10.2, -10.8))
    bow = (((1, -12, 6), (-108, 14, -14), (8, 12, 7), 1.5, 10, (2, -16, -9.5)) if side < 0 else
           ((21.4, 3.6, 7.2), (-38, -14, 4), (15, 25, 13), -.8, 13, (15.6, 9.8, -11.0)))
    # The elbow leads: the hand first drops back out of view, then comes over the top.
    arch = (((-5, -13, 6), (-124, 14, -14), (6, 9, 5), 2.4, 10, (3, -17, -6)) if side < 0 else
            ((21.2, 5.0, 2.6), (-20, -26, 0), (19, 31, 16), -.6, 14, (13.4, 10.6, -12.4)))
    whip = (((-7, -12, 8.5), (-152, 9, -10), (5, 7, 4), 3.0, 10, (8, -15.5, -5)) if side < 0 else
            ((18.4, 6.6, -2.2), (-10, -40, -4), (21, 33, 17), -.6, 14, (10.6, 11.4, -13.6)))
    strike = (((22.0, -3.6, 8.0), (-80, 4, -4), (4, 6, 3), 1.8, 10, (17.5, -8.5, -10.0)) if side < 0 else
              ((14.4, 7.6, -10.2), (0, -58, -10), (22, 34, 18), -.6, 14, (7.5, 12.2, -15.5)))
    # The wrist breaks while the elbow is still high, then the arm
    # decelerates across the chest. Frame two survives the 100 ms blend.
    snap = ((24, -.6, 3.4), (8, 8, 9), (11, 16, 9), .4, 10, (13, -5.2, -8.6)) if side < 0 else strike
    # Coming over the ear, already overhead and still behind the elbow.
    over = ((9, -8.5, 14.5), (-128, 7, -8), (4, 6, 3), 2.4, 10, (14.5, -12, -6.5)) if side < 0 else strike
    follow = (((21.6, 5.4, -5.4), (16, 28, 34), (14, 20, 12), -3.8, 12, (12.0, -2.6, -14.0)) if side < 0 else
              ((11.6, 8.6, -14.0), (4, -70, -16), (22, 34, 18), -.6, 14, (5.6, 12.6, -17.2)))
    finish = (((15.2, 6.0, -13.5), (34, 34, 40), (15, 21, 13), -3.0, 12, (8.4, -4.4, -17.2)) if side < 0 else follow)
    rest = (((14.6, 6.0, -14.2), (34, 34, 40), (15, 21, 13), -3.0, 12, (8.0, -4.6, -17.5)) if side < 0 else follow)
    # One timeline of the hit, in seconds from contact, shared with the body.
    swing = [(-SWING_SECONDS, bow), (-.14, arch), (-.073, whip), (-.032, over), (0, strike)]
    hit = swing + [(.083, snap), (.21, follow), (.36, finish), (.5, rest)]

    def stroke(keys, first, last):
        return [((time-first)/(last-first), value) for time, value in keys]
    toss = ((20, 1.6, 13.2), (8, -175, -8), (8, 14, 7), -1.5, 16, (9.5, 11.0, -15.2))
    float_bow = ((12.5, -7.2, 3.6), (-86, 4, -6), (3, 5, 2), -5.8, 10, (11.5, -12.2, -11.2))
    float_back = ((7, -10, 8), (-142, 8, -10), (5, 7, 4), 3.0, 10, (11, -14, -8))
    float_strike = ((21.8, -3.4, 6.8), (-91, 2, 0), (3, 5, 2), -5.8, 10, (18.8, -8.2, -11.2))
    float_follow = ((24.2, -2.6, 4.6), (-82, 2, 2), (4, 6, 3), -5.2, 10, (19.5, -7.5, -11.8))
    keys = [(0, neutral), (1, neutral)]
    keep_y = False
    cradle = ((13, side*3.6, -10.5), (0, -144*side, -16*side), (10, 15, 7),
              3, 5, (6, side*10, -18))
    if clip == "hop_serve":
        u = PALM_RELEASE/FLOAT_TOSS_SECONDS
        palm = motion("float_load", u, 1)
        if side < 0:
            w, a, curls, spread, thumb, e = palm
            palm = ((w[0], -w[1], w[2]), (a[0], -a[1], -a[2]), curls, spread, thumb, (e[0], -e[1], e[2]))
        target = motion("float_load", u+(1-u)*t, side)
        return tuple(mix(x, y, smooth(t/.4)) for x, y in zip(palm, target))
    if clip == "double_knee":
        return flow([(0, motion("pass", 0, side)), (1/3, motion("pass", .33, side)),
                     (2/3, gather), (1, neutral)], t)
    if clip == "bump_slide":
        return flow([(0, motion("running_bump", .4, side)), (.5, gather), (1, neutral)], t)
    if clip == "challenge":
        if side > 0:
            return neutral
        w, a, *grip, e = motion("joust", 0, side)
        return flow([(0, (add(w, (0, 3, 0)), a, *grip, e)),
                     (.5, (add(w, (-3, 2, -3)), (-114, -18, 10), *grip, e)), (1, neutral)], t)
    if clip == "counterpress":
        w, a, *grip, e = motion("joust", 0, side)
        return flow([(0, (add(w, (-3, 0, -2)), (-89, side*10, -side*10), *grip, e)),
                     (1, (add(w, (2, 0, 0)), (-35, side*8, -side*7), *grip, e))], t)
    if clip.startswith("fly_"):
        hit = motion("high_save"+clip[-2:], 0, side)
        brace = motion("dive", 1, side)
        return flow([(0, hit), (.5, motion("save"+clip[-2:], 0, side)), (1, brace)], t)
    if clip.startswith("wide_land_"):
        return flow([(0, motion("block"+clip[-2:], .85, side)), (1, neutral)], t)
    if clip == "chest_bump":
        contact = motion("pass", 0, side)
        wrist, angles, curls, spread, thumb, elbow = contact
        level = (add(wrist, (0, 0, 3)), angles, curls, spread, thumb, add(elbow, (0, 0, 3)))
        opened = compact(((18, side*8, 11), (-58, -side*48, 0), (9, 15, 9), 3, 6, (9, side*10, -6)))
        return flow([(0, level), (.5, motion("bump_set", .18, side)), (1, opened)], t)
    if clip == "joust":
        press = compact(((17, side*4.4, 9), (-74, side*12, -side*16),
                         (5, 6, 4), 9, -12, (12, side*9, -10)))
        w, a, *rest = press
        give = (add(w, (-3, 2, -1)), (-98, 12, -10), *rest) if side > 0 else press
        return flow([(0, press), (.5, give), (1, motion("block_pike", .84, side))], t)
    if clip.startswith("twist_"):
        lane = 1 if clip.endswith("_l") else -1
        w, a, *grip, e = motion("pass"+clip[-2:], 0, side)
        high = (add(w, (0, 0, 5)), a, *grip, add(e, (0, 0, 5)))
        turn = (add(w, (-2, lane*4, 9)), a, *grip, add(e, (-1, lane*3, 8)))
        return flow([(0, high), (1/3, turn), (2/3, turn if side == lane else neutral), (1, neutral)], t)
    if clip.startswith("spill_"):
        lane = 1 if clip.endswith("_l") else -1
        brace = motion("rise"+clip[-2:], 0, side)
        low = ((16, lane*10, -10), (1, 0, -lane*12), (7, 9, 5), 4, 8, (6, lane*10, -11))
        return flow([(0, compact(low) if side == lane else neutral), (1, brace)], t)
    if clip == "running_bump":
        return motion("bump_set", t, side)
    if clip == "step_set":
        return motion("set", t, side)
    if clip == "skid":
        return flow([(0, motion("dive", 8/12, side)),
                     (1/3, compact(((22, side*11, -3), (8, 0, 0), (6, 9, 4), 5, 4, (7, side*10, -13)))),
                     (1, motion("dive", 1, side))], t)
    if clip == "redirect":
        high = ((15, side*3.9, 10), (-96, side*20, -side*30), (6, 10, 7), 6, -11, (10, side*10, -10))
        return flow([(0, motion("block_pike", 0, side)), (.2, motion("block_pike", .22, side)),
                     (.4, compact(high)), (.6, motion("roof_c", .5, side)),
                     (.8, motion("roof_c", .5, side)), (1, motion("roof_c", 1, side))], t)
    if clip == "scissor":
        return motion("spike", .44+.56*t, side)
    if clip.startswith("block_step_"):
        return motion("block_pike", .86+.14*min(1, t*1.5), side)
    if clip == "overhead_dig":
        high = ((12, side*3.8, 11), (-94, side*6, -side*6), (7, 10, 5), 7, -10, (9, side*10, -9))
        return flow([(0, neutral), (.2, compact(window)), (.4, compact(high)),
                     (.6, compact((add(high[0], (-3, 3*side, -2)), *high[1:]))), (1, neutral)], t)
    if clip == "pancake":
        reach = ((24, -4, -8), (4, 0, 0), (3, 4, 3), 2, 8, (10, -7, -13))
        brace = ((12, 10, -14), (22, -10, -6), (7, 8, 6), 2, 9, (3, 12, -16))
        base = motion("dive", 1, side)
        return flow([(0, base), (.5, compact(reach if side < 0 else brace)),
                     (.75, compact(brace) if side > 0 else compact(reach)), (1, base)], t)
    if clip == "carry":
        def grip(sign):
            name, rotation = ("left", "lh") if sign > 0 else ("right", "rh")
            x, y, z = REGRIP[name]
            pitch, roll, yaw = REGRIP[rotation]
            return ((x, y*side*sign, z-27), (pitch, roll*side*sign, yaw*side*sign), *cradle[2:])
        return flow([(0, cradle), (1/3, grip(side)), (2/3, grip(-side)), (1, cradle)], t)
    if clip.startswith("high_save_"):
        if clip.endswith("_l") != (side > 0):
            return neutral
        reach = ((22, side*7, 11), (0, -side*148, -side*6), (18, 23, 14), 2, 14, (12, side*10, -8))
        flick = ((17, side*9, 11), (-22, -side*144, -side*8), *reach[2:])
        return flow([(0, compact(reach)), (1/3, compact(flick)), (2/3, gather), (1, neutral)], t)
    if clip.startswith("save_"):
        if clip.endswith("_l") != (side > 0):
            return neutral
        reach = ((23, side*6, -3), (5, -side*148, -side*6), (31, 40, 24), -2, 17, (9, side*8, -8))
        scoop = (add(reach[0], (-1, 0, 7)), (-18, -side*148, -side*6), *reach[2:])
        return flow([(0, compact(reach)), (1/3, compact(scoop)), (2/3, neutral), (1, neutral)], t)
    if clip.startswith("runout_"):
        lane = "pass"+clip[-2:]
        return flow([(0, motion(lane, 0, side)), (.25, motion(lane, .25, side)),
                     (.5, motion("bump_set", .18, side)), (.75, motion("bump_set", .36, side)),
                     (1, neutral)], t)
    if clip.startswith("seam_"):
        return motion("pass_low", t*.4, side)
    if clip.startswith("scoot_"):
        return flow([(0, motion("rise"+clip[-2:], 0, side)), (1, motion("pass_low", 0, side))], t)
    if clip == "air_balance":
        return rest
    if clip == "cover":
        return flow([(0, neutral), (1, compact(gather))], t)
    if clip == "knee_pop":
        return flow([(0, motion("pass_low", .4, side)), (1/3, compact(gather)), (1, neutral)], t)
    if clip in ("knee_drive", "knee_save"):
        # Keep the rebound on the low passing grip before the support hand opens.
        impact = motion("pass_low", 0, side)
        lift = motion("pass_low", .4, side)
        brace = motion("rise_r", 0, side)
        if clip == "knee_save":
            return flow([(0, impact), (.2, lift), (.6, brace), (1, neutral)], t)
        return flow([(0, lift), (.4, brace), (.6, brace), (1, neutral)], t)
    if clip == "peel":
        return flow([(0, compact(gather)), (.5, neutral), (1, neutral)], t)
    if clip in ("dig", "yield"):
        apart = ((14, side*6, -10), (12, -side*86, -side*8), (15, 20, 15), -2, 16, (6, side*10, -14))
        if clip == "yield":
            return flow([(0, compact(apart)), (.5, neutral), (1, neutral)], t)
        up = ((16, side*8, 9), (-30, -side*85, 0), *apart[2:])
        return flow([(0, motion("pass_low", 0, side)), (.2, compact(apart)), (.4, compact(up)),
                     (.6, motion("rise_r", 0, side)), (.8, neutral), (1, neutral)], t)
    if clip == "ready":
        breathe = (add(neutral[0], (0, 0, .4)), *neutral[1:5], add(elbow_neutral, (0, 0, .3)))
        keys = [(0, neutral), (.5, breathe), (1, neutral)]
    elif clip == "set_load":
        keys = [(0, neutral), (.42, gather), (1, window)]
    elif clip.startswith("set_touch"):
        keys = [(0, window), (1, dish)]
    elif clip.startswith("jump_back_") or clip in ("jump_set", "drift_l", "drift_r"):
        keys = [(0, dish), (.24, release), (.55, release), (1, neutral)]
    elif clip in ("set", "set_split", "back_set"):
        # Extend through the ball, hold the reach, then fold past the face.
        keys = [(0, dish), (.15, release), (.5, release), (.74, fold), (1, neutral)]
    elif clip in ("float_load", "float_serve"):
        toss_lift = ((21, 3.2, 16.8), (28, -158, -6), (4, 8, 4), 1, 12, (12.2, 10, -11.5))
        toss_drop = ((17.2, 7, -6.5), (-24, -56, -12), (10, 15, 8), -1.8, 12, (8.2, 11.8, -15))
        contact = float_strike if side < 0 else toss_drop
        stop = float_follow if side < 0 else neutral
        if clip == "float_load":
            keys = [(0, cradle), (PALM_RELEASE/FLOAT_TOSS_SECONDS, toss if side > 0 else float_bow),
                    (.5, toss_lift if side > 0 else float_bow),
                    (.76, toss_drop if side > 0 else float_back), (1, contact), (1.23, stop)]
        else:
            keys = [(-.24, toss_drop if side > 0 else float_back), (0, contact), (.23, stop), (.46, stop), (1, neutral)]
    elif clip == "approach":
        keys = [(0, neutral), (.3, backswing), (.55, backswing), (.78, sweep), (1, lift), (1.2, lift)]
    elif clip == "takeoff":
        keys = [(0, backswing), (TAKEOFF_DRIVE, sweep), (TAKEOFF_LIFT, lift), (1, bow)]
    elif clip == "attack_load":
        keys = [(0, bow), (1, bow)]
    elif clip == "attack_swing":
        keys = stroke(hit, -SWING_SECONDS, 0)
    elif clip == "balance":
        return motion("rise_l" if t < .5 else "rise_r", 0, side)
    elif clip == "chase_bump":
        high = motion("bump_set", .18, side)
        opened = ((10, side*14, 9), (-42, -side*60, 0), *high[2:])
        return flow([(0, motion("bump_set", 0, side)), (.2, high), (.4, motion("bump_set", .36, side)),
                     (.6, opened), (.8, gather), (1, neutral)], t)
    elif clip == "attack_land":
        keys = [(0, rest), (.3, rest), (1, neutral)]
    elif clip == "jump_serve":
        flick = ((18.2, -1.9, 12.2), (38, 155, 4), (3, 6, 3), 2, 12, (12, -10, -12))
        # Drop the tossing hand outside the cheek and swing both arms through.
        keys = stroke([(-JUMP_TOSS_SECONDS, cradle), (PALM_RELEASE-JUMP_TOSS_SECONDS, flick if side < 0 else backswing),
                       (JUMP_LOAD-JUMP_TOSS_SECONDS, backswing), (.195-JUMP_TOSS_SECONDS, sweep),
                       (.225-JUMP_TOSS_SECONDS, lift)] + hit, -JUMP_TOSS_SECONDS, 0)
    elif clip in ("cut", "cut_away"):
        if side > 0:
            return motion("spike", t, side)
        away = clip == "cut_away"
        direction = -1 if away else 1
        # Carry the elbow under the wrist, then let the fingers curl as
        # the hand slows. The thumb edge turns with the whole forearm.
        brush = ((23, -3.6+direction*2.8, 6), strike[1], (6, 9, 5), .8, -4,
                 (16, -6, -9))
        turn = ((22, -2+direction*7, 1.6), strike[1], (10, 16, 8), .5, -10,
                (13, -3, -8.5))
        drop = ((18, -3+direction*8, -9), strike[1], (15, 21, 12), -2, 13,
                (10, -5, -13))
        keys = [(0, strike), (.065, brush), (.15, turn), (.31, drop), (ATTACK_SECONDS, rest)]
        seconds = t*ATTACK_SECONDS
        wrist, _, *fingers = flow(keys, seconds)
        pitch, roll, yaw = cut_turn(away, seconds, strike[1], rest[1])
        # Seen along the forearm, the outside brush would hide behind the
        # wrist. Open the silhouette through the turn only, leaving both
        # ends of the stroke aligned with the ordinary spike.
        reveal = flow([(0, 0), (.04, .18), (.13, 1), (.22, .72), (.34, 0)], seconds)
        angles = pitch, roll + direction*8*reveal, yaw + direction*(27 if away else 12)*reveal
        return compact((wrist, angles, *fingers))
    elif clip in ("spike", "roll"):
        if clip == "roll":
            roll_strike = (((21.2, -3.4, 9.1), (-108, 6, -6), (9, 14, 8), -4.5, 11, (15.5, -9.2, -10.2)) if side < 0 else strike)
            roll_follow = (((22.4, -1.2, 6.8), (-58, 14, 14), (14, 20, 12), -4.0, 12, (13.8, -7.8, -11.5)) if side < 0 else neutral)
            keys = stroke(swing[:-1]+[(0, strike), (.05, roll_strike), (.15, roll_follow), (.24, roll_follow), (.36, neutral)], 0, .36)
        else:
            keys = stroke(hit, 0, ATTACK_SECONDS)
    elif clip.startswith(("block", "fold_", "roof_", "solo_")):
        guard = ((15, side*7.4, -5), (-81, side*6, -6*side), (8, 12, 6), 3, 12, (10, side*11, -17))
        if clip == "block_load":
            sit = ((13, side*5, -19), (-30, -side*35, 0), (12, 16, 8), 0, 13, (8, side*11, -18))
            keys = [(0, neutral), (.45, sit), (1, guard)]
        else:
            lane = {"l": 1, "r": -1}.get(clip.split("_")[1], 0)
            reach = ((14.8, side*7, 10), (-84, side*4, -6*side), (2, 4, 2), 10, -8, (10, side*10, -11))
            press = ((19.2, side*6.3+lane*5.5, 8.1), (-67, side*3-lane*4, -7*side-lane*5),
                     (2, 4, 2), 13, -19, (13, side*9+lane*3, -10))
            keys = [(0, guard), (.22, reach), (.47, press), (.72, press), (.84, reach), (1, neutral)]
            if clip.startswith("solo_") and side != lane:
                keys = [(0, guard), (.18, reach), (.5, guard), (.7, gather), (1, neutral)]
            if clip.startswith(("fold_", "roof_")):
                hit = clip.startswith("roof_") or side == (1 if clip.endswith("_l") else -1)
                wrist = ((19.8 if hit else 16, side*(3.6 if hit else 5.4)+lane*5.5, 7.9 if hit else 11),
                         (-18 if hit else -54, side*4-lane*5, -side*10-lane*6),
                         (19, 24, 15) if hit else (7, 10, 5), 8, -14, press[-1])
                out = ((13, side*14, 0), *guard[1:])
                keys = [(0, press), (.25, wrist), (.5, wrist), (.75, reach), (1, out)]
    elif clip == "getup":
        start = motion("dive", 1, side)
        brace = compact(((14, side*9, -11), (8, 0, 0), (6, 9, 4), 5, 4, (5, side*10, -16)))
        if t <= .31:
            return tuple(mix(x, y, smooth(t/.31)) for x, y in zip(start, brace))
        return tuple(mix(x, y, smooth((t-.31)/.43)) for x, y in zip(brace, neutral))
    elif clip.startswith(("slide_", "rise_")):
        lead = 1 if clip.endswith("_l") else -1
        brace = ((13, side*11, -15), (6, 0, 0), (6, 9, 4), 5, 4, (5, side*10, -16))
        if side != lead:
            brace = ((10, side*15, -9), (18, -side*34, 0), (12, 15, 7), 4, 6, (4, side*11, -15))
        if clip.startswith("rise"):
            keys = [(0, brace), (.28, brace), (1, neutral)]
        else:
            # Reuse the off-center passing grip before the hands separate.
            start = motion("pass", 0, side)
            reach = motion("pass"+clip[-2:], 0, side)
            if t <= .64:
                return tuple(mix(x, y, smooth(t/.42)) for x, y in zip(start, reach))
            return tuple(mix(x, y, smooth((t-.64)/.36)) for x, y in zip(reach, compact(brace)))
    elif clip.startswith("pass") or clip in ("bump_set", "dive", "pancake", "poke"):
        # Supinate both forearms before joining. Offset the cupping hand
        # slightly forward, then carry the grip and elbows as a unit.
        keep_y = clip.startswith("pass") or clip in ("bump_set", "dive", "pancake")
        def grip(x, z, tilt, elbow_x, elbow_z):
            wrist = (x + .68*side, .95*side, z)
            curls = (38, 48, 28) if side > 0 else (50, 63, 42)
            return (wrist, grip_angles(tilt, -side*123, -side*6), curls, -3.3, 22, (elbow_x, side*4.2, elbow_z))
        pass_low = grip(19, -10, 2, 7, -14)
        platform = grip(21, -1, -8, 8, -8)
        pass_lift = grip(22.85, 2.2, -17, 9, -7)
        if clip == "poke":
            platform = ((20.5, side*3.6, 6.2), (-78, side*8, -side*8), (36, 48, 28), -3.2, 22, (16.0, side*9.2, -11.0))
        def lane(parameters):
            """Carry the joined platform to where this clip meets the ball."""
            turn, drop = (20 if clip.endswith("_l") else -20 if clip.endswith("_r") else 0,
                          2.6 if clip.endswith("_low") else 0)
            w, a, *fingers, e = parameters
            return (add(rotate(w, (0, 0, turn)), (0, 0, -drop)), (a[0], a[1], a[2]+turn), *fingers,
                    add(rotate(e, (0, 0, turn*.6)), (0, 0, -drop*.5)))
        if clip == "pass_load":
            gather = ((7.2, 4.8*side, -18), grip_angles(12, -side*106), (19, 26, 15), -2, 17, (3.8, side*9, -14.5))
            keys = [(0, neutral), (.52, gather), (1, pass_low)]
        elif clip.startswith("pass_swing"):
            keys = [(0, pass_low), (1, lane(platform))]
        elif clip == "bump_set":
            # The platform carries on overhead, then opens and drops back into view.
            overhead = lane(pass_lift)
            overhead = (add(overhead[0], (-1.6, 0, 10.5)), grip_angles(-45, -side*123), *overhead[2:5], add(overhead[5], (1.5, 0, 6.5)))
            keys = [(0, platform), (.18, overhead), (.36, overhead), (.72, fold), (1, neutral)]
        elif clip.startswith("pass"):
            # Keep the low dig down. Let the shoulders carry a standing pass higher.
            if clip != "pass_low":
                pass_lift = grip(21, 10, -32, 9, -3)
            keys = [(0, lane(platform)), (.2, lane(pass_lift)), (.48, lane(pass_lift)), (.9, neutral), (1, neutral)]
        else:
            keys = [(0, neutral if clip == "pass_load" else platform),
                    (1, neutral if clip == "poke" else platform)]
    elif clip in ("shuffle_l", "shuffle_r", "cross_l", "cross_r"):
        # Both hands lift a little as the feet leave the sand and gather.
        lift = -math.cos((t - (.03 if clip.endswith("_l") else .53))*math.tau)*.7
        return (add(neutral[0], (0, 0, lift)), *neutral[1:5], add(elbow_neutral, (0, 0, lift*.5)))
    elif clip in ("run", "jog", "backpedal"):
        # Each hand swings against its own foot, which lands at the start of the left stride.
        amplitude = math.sin(t*math.tau)*1.0
        # Backwards, that foot lands behind the hips and the hand is forward.
        swing = math.cos(t*math.tau)*(.55 if clip == "backpedal" else -.55)
        return (add(neutral[0], (side*swing, 0, side*amplitude)), *neutral[1:5],
                add(elbow_neutral, (side*swing*.5, 0, side*amplitude*.5)))
    # The cradle is fitted to the held ball, so it keeps its full reach.
    return flow([(time, value if value is cradle else compact(value, keep_y=keep_y)) for time, value in keys], t)


def flip(point, side):
    """The source is one hand; reflect it to make the athlete's left."""
    return (point[0], -point[1], point[2]) if side > 0 else tuple(point)


def flip_rotation(rows, side):
    if side < 0:
        return rows
    return tuple(tuple(v*(-1 if (r == 1) != (c == 1) else 1) for c, v in enumerate(row)) for r, row in enumerate(rows))


@lru_cache(maxsize=1)
def rig():
    """The source hand with a full forearm, as one smooth skinned surface."""
    data = json.loads((HERE/"resources/hands/hand-rig.json").read_text())
    for _ in range(2):
        refine_quads(data, lambda p: p[0] > -3, min_edge=.12)
    # Strengthen the narrow MakeHuman wrist & distal forearm so the wrist-to-palm
    # ratio reads as a sturdy athletic male arm rather than a pinched doll wrist.
    arm_axis = unit(data["bones"]["lowerarm01"]["head"])
    sculpted = []
    for p in data["vertices"]:
        x, y, z = p
        if x < 2.2:
            # Project onto the forearm shaft centerline so we widen radially.
            t_shaft = max(0.0, dot(p, arm_axis))
            center_p = mul(arm_axis, t_shaft)
            rad = sub(p, center_p)
            # Peak widening right through the thin wrist (x = -3..+0.4), fading to 0 at palm.
            girth = smooth((2.2-x)/2.6) * (.18 - .04*smooth((-3.0-x)/3.0))
            p = add(center_p, (rad[0]*(1+girth*.5), rad[1]*(1+girth*1.25), rad[2]*(1+girth*1.05)))
        sculpted.append(p)
    data["vertices"] = sculpted
    triangulate(data)

    def joint(name):
        return "hand" if name.startswith(("wrist", "metacarpal")) else "forearm_mid" if name.startswith("lowerarm") else name

    weights = []
    for p, source in zip(data["vertices"], data["weights"]):
        w = {}
        for name, value in source.items():
            w[joint(name)] = w.get(joint(name), 0)+value
        # Broaden the wrist blend band across x = -2.0..+1.0 so dorsal/palmar
        # wrist flexion rolls smoothly instead of creasing at a sharp hinge.
        if -2.4 < p[0] < 1.2 and not any(k.startswith("finger") for k in w):
            t_wrist = smooth((p[0]+2.2)/3.2)
            w = {"forearm_mid": 1-t_wrist, "hand": t_wrist}
        w = route_weights(w, "forearm_mid", "hand", "wrist")
        for name in KNUCKLES:
            parent = "hand" if name[-1] == "1" else name[:-1]+"1"
            w = route_weights(w, parent, name, name+"_half")
        weights.append(w)
    surface = Surface(data["vertices"], weights, data["geometric"])
    surface.uv = [tuple(tuple(data["corners"][i][1:]) for i in t) for t in data["triangles"]]

    # Continue the cropped forearm to an elbow behind the camera. The new rings
    # share the crop's own vertices, so shading runs across the join unbroken.
    axis = unit(data["bones"]["lowerarm01"]["head"])
    edge = Counter(tuple(sorted(e)) for f in surface.faces for e in zip(f, f[1:]+f[:1]))
    following = {a: b for f in surface.faces for a, b in zip(f, f[1:]+f[:1])
                 if edge[tuple(sorted((a, b)))] == 1 and max(surface.p[a][0], surface.p[b][0]) < -4.5}
    loop = [min(following)]
    while following[loop[-1]] != loop[0]:
        loop.append(following[loop[-1]])
    if len(loop) != len(following):
        raise ValueError("forearm boundary must be one closed loop")
    # Sample skin a little inside the crop, clear of the island's filtered edge.
    crop_uv = {i: mix(c, tuple(sum(v[a] for v in uv)/3 for a in range(2)), .8)
               for f, uv in zip(surface.faces, surface.uv) for i, c in zip(f, uv) if i in following}
    center = mul(tuple(sum(surface.p[i][a] for i in loop) for a in range(3)), 1/len(loop))
    radial = []
    for i in loop:
        offset = sub(surface.p[i], center)
        radial.append((sub(offset, mul(axis, dot(offset, axis))), dot(offset, axis)))
    lengths = [math.sqrt(dot(r, r)) for r, _ in radial]
    mean = sum(lengths)/len(lengths)
    # Local anatomical cross-section axes perpendicular to the forearm shaft:
    # u_rad points toward thumb (+Y), u_dor points toward dorsum (+Z).
    u_rad = unit(sub((0, 1, 0), mul(axis, dot((0, 1, 0), axis))))
    u_dor = unit(cross(u_rad, axis))
    if dot(u_dor, (0, 0, 1)) < 0:
        u_dor = mul(u_dor, -1)
    rows, previous = 20, loop
    x0, y0, x1, y1 = data["forearm_uv_rect"]

    def forearm_uv(column, row):
        return x0+(x1-x0)*column/len(loop), y0+(y1-y0)*row/rows
    for row in range(1, rows+1):
        t = row/rows
        # Sturdy, proportional athletic forearm contour without bloating near
        # the bottom of the camera frustum.
        base_size = 1.0 + .22*(1-math.exp(-t*4.0)) - .08*smooth((t-.72)/.28)
        arch = add(mul(u_rad, .14*math.sin(t*math.pi)), mul(u_dor, -.10*math.sin(t*math.pi)))
        ring = []
        for (r, along), length in zip(radial, lengths):
            ring.append(len(surface.p))
            ur = unit(r)
            ry, rz = dot(ur, u_rad), dot(ur, u_dor)
            oval = mix(length, mean, .35*smooth(t*2.4))
            brachio = .15*math.exp(-((t-.56)/.26)**2)*max(0, .82*ry + .45*rz)**1.3
            flexor = .14*math.exp(-((t-.50)/.25)**2)*max(0, -.75*ry - .58*rz)**1.2
            extensor = .09*math.exp(-((t-.45)/.24)**2)*max(0, .25*ry + .92*rz)**1.3
            ulnar_flat = -.05*smooth(t/.25)*smooth((1-t)/.25)*max(0, -.78*ry + .55*rz)**1.4
            styloid = .04*math.exp(-((t-.05)/.06)**2)*max(0, -.7*ry + .65*rz)**1.5
            radius = oval*(base_size + brachio + flexor + extensor + ulnar_flat + styloid)
            pos = add(add(center, mul(axis, along*(1-smooth(t*3))+FOREARM_LENGTH*t)), add(arch, mul(ur, radius)))
            surface.p.append(pos)
            w_prox = smooth((t-.15)/.65)
            surface.w.append({"lowerarm": w_prox, "forearm_mid": 1-w_prox} if 0 < w_prox < 1 else
                             ({"lowerarm": 1} if w_prox >= 1 else {"forearm_mid": 1}))
        for column in range(len(loop)):
            after = (column+1) % len(loop)
            a, b, c, d = previous[column], previous[after], ring[column], ring[after]
            ua, ub = forearm_uv(column, row-1), forearm_uv(column+1, row-1)
            uc, ud = forearm_uv(column, row), forearm_uv(column+1, row)
            surface.faces += [(b, a, c), (b, c, d)]
            surface.uv += [(ub, ua, uc), (ub, uc, ud)]
        previous = ring
    data.update(surface=surface, crop=[crop_uv[i] for i in loop])
    return data


def joint_list():
    result = []
    for _, s in SIDES:
        result += [("hand"+s, None), ("lowerarm"+s, "hand"+s), ("forearm_mid"+s, "hand"+s), ("wrist"+s, "hand"+s)]
        for name in FINGERS:
            parent = "hand" if name[-1] == "1" else name[:-1]+str(int(name[-1])-1)
            if name in KNUCKLES:
                result.append((name+"_half"+s, parent+s))
            result.append((name+s, parent+s))
    return result


JOINTS = joint_list()


def solve(parameters, side):
    """Skinning transforms for one hand, keyed without its side suffix."""
    bones = rig()["bones"]
    if len(parameters) == 6:
        wrist, angles, curls, spread, opposition, elbow = parameters
    else:
        wrist, angles, curls, spread, opposition = parameters
        elbow = (ELBOW[0], side*ELBOW[1], ELBOW[2])
    result = {"hand": REST}
    # Subtle natural human cascade across index..pinky when fingers are flexed.
    flex_avg = sum(curls)/3
    cascade_strength = smooth((flex_avg-8)/14)
    # Both blocks and sets open the thumb. Only a flexed hand cups the ball.
    dish = smooth(-opposition/24) * smooth(flex_avg/8)
    grip = smooth((flex_avg-25)/12) * smooth((abs(angles[1])-80)/30)
    for name in FINGERS:
        finger, joint = map(int, name[6:].split("-"))
        bone = bones[name]
        bone_dir = sub(bone["tail"], bone["head"])
        if finger == 1:
            # Anatomical thumb kinematics: flex inward across the palm toward
            # the index/middle fingers (not straight down like a claw), and
            # oppose at the CMC joint with natural pad rotation.
            thumb_plane = unit((0.0, 0.58, -0.82))
            bend = unit(cross(bone_dir, thumb_plane))
            local = axis_rotation(bend, curls[joint-1]*(.22, .45, .52)[joint-1])
            if joint == 1:
                # Swing thumb gently across/forward into opposition rather than drooping.
                opp_swing = axis_rotation((0.25, -0.25, 0.94), -opposition*.55)
                opp_roll = axis_rotation(unit(bone_dir), opposition*.45)
                local = rotation_product(opp_swing, rotation_product(opp_roll, local))
                # A deep grip lays the thumbs along the top of the fist.
                local = tuck_thumb(local, (0, 1, 0), (0, 0, 1), grip)
            elif joint == 2 and grip:
                local = rotation_product(axis_rotation((0, 1, 0), -23*grip), local)
        else:
            bend = unit(cross(bone_dir, (0, 0, -1)))
            scale = 1 + cascade_strength*(-.08, 0.0, .06, .12)[finger-2]
            curl = curls[joint-1]*scale
            if joint == 1 and finger >= 3:
                # Close the ulnar side progressively as the wrists yield.
                wrap = smooth((-opposition-24)/21)
                curl += mix(9, (5, 14, 24)[finger-3], wrap)*dish
            local = axis_rotation(bend, curl)
            if joint == 1:
                # Apply abduction/adduction in knuckle plane, plus subtle palm
                # cupping on ring/pinky when opposing.
                cup = max(0, finger-3)*abs(opposition)*.12
                abduct = axis_rotation((0, 0, 1), spread*(3.3-finger))
                if cup > 0:
                    abduct = rotation_product(axis_rotation((1, 0, 0), cup), abduct)
                local = rotation_product(abduct, local)
        parent = result["hand" if joint == 1 else name[:-1]+str(joint-1)]
        result[name] = concat(parent, about(local, bone["head"], bone["head"]))
        if name in KNUCKLES:
            result[name+"_half"] = halfway(parent, result[name], bone["head"])
    # Swing the forearm from the palm toward the pose's anatomical elbow, and
    # spread forearm pronation/supination smoothly across forearm_mid & wrist.
    hand = euler(angles)
    toward = sub(elbow, wrist)
    toward = flip(tuple(sum(hand[r][c]*toward[r] for r in range(3)) for c in range(3)), side)
    forearm_axis = unit(bones["lowerarm01"]["head"])
    swing = align(forearm_axis, toward)
    untwist = -max(-28, min(28, angles[1]*side*.34))
    lower_rot = rotation_product(swing, axis_rotation(forearm_axis, untwist))
    result["lowerarm"] = lower_rot, (0, 0, 0)
    result["forearm_mid"] = halfway(result["lowerarm"], (swing, (0, 0, 0)), (0, 0, 0))
    result["wrist"] = halfway(result["forearm_mid"], result["hand"], (0, 0, 0))
    place = hand, wrist
    return {name: concat(place, (flip_rotation(r, side), flip(t, side))) for name, (r, t) in result.items()}


def bind_point(name):
    stem = name.replace("_half", "")
    return rig()["bones"][stem]["head"] if stem.startswith("finger") else (0, 0, 0)


@lru_cache(maxsize=1)
def geometry():
    surface, names = rig()["surface"], [n for n, _ in JOINTS]
    normals = surface.normals()
    light = [max(.62, v) for v in occlusion(surface.p, normals, surfels(surface, .35), .42, 1.5)]
    source = corners(surface, normals, lambda c: c, light)
    meshes = []
    for side, s in SIDES:
        weights = [reduce_weights({names.index(n+s): v for n, v in w.items()}) for w in source["weights"]]
        # Reflection reverses winding; IQM faces run clockwise from outside.
        triangles = source["triangles"] if side > 0 else [(a, c, b) for a, b, c in source["triangles"]]
        meshes.append(Mesh("hands", ["progs/bv_hands"], [flip(p, side) for p in source["positions"]],
                           [flip(n, side) for n in source["normals"]], source["uv"], weights, list(triangles),
                           [(v, v, v, 1) for v in source["colors"]]))
    joints = [Joint(name, names.index(parent) if parent else -1,
                    (IDENTITY, tuple(map(float, flip(bind_point(name[:-2]), 1 if name.endswith(".L") else -1)))))
              for name, parent in JOINTS]
    return joints, meshes


def model():
    joints, meshes = geometry()
    frames = []
    for clip in hand_manifest()["clips"]:
        for frame in range(clip["count"]):
            t = frame/(clip["count"] if clip["loop"] else clip["count"]-1)
            pose = {}
            for side, s in SIDES:
                pose.update({n+s: v for n, v in solve(motion(clip["name"], t, side), side).items()})
            frames.append(Frame(f"{clip['name']}{frame:03d}", [concat(pose[j.name], j.bind) for j in joints]))
    return add_cull_bounds(Model(list(joints), [merge("hands", ["progs/bv_hands"], meshes)], frames, FPS))


def texture(path):
    """Feather the forearm strip's wrist seam while preserving authored skin detail."""
    data = bytearray((HERE/"resources/hands/bv_hands.tga").read_bytes())
    width, height = int.from_bytes(data[12:14], "little"), int.from_bytes(data[14:16], "little")
    pixels, top = data[18+data[0]:], data[17] & 32

    def at(x, y):
        return ((y if top else height-1-y)*width+x)*4

    def color(u, v):
        x, y = min(width-1, max(0, int(u*width))), min(height-1, max(0, int(v*height)))
        near = [pixels[at(min(width-1, max(0, x+i)), min(height-1, max(0, y+j))):][:3] for i in (-3, 0, 3) for j in (-3, 0, 3)]
        return [sum(p[c] for p in near)/9 for c in range(3)]
    crop = [color(*c) for c in rig()["crop"]]
    # Ignore samples that fall on an island's edge.
    mean = [sorted(p[c] for p in crop)[len(crop)//2] for c in range(3)]
    crop = [p if max(abs(a-b) for a, b in zip(p, mean)) < 40 else mean for p in crop]
    x0, y0, x1, y1 = rig()["forearm_uv_rect"]
    # Measure mean RGB of the authored forearm strip so we preserve its fine
    # pores, hairs and veins while feathering any colour shift at the wrist join.
    strip_samples = [[], [], []]
    for y in range(int(y0*height)+8, int(y1*height)-8, 4):
        for x in range(int(x0*width)+8, int(x1*width)-8, 4):
            j = at(x, y)
            for c in range(3):
                strip_samples[c].append(pixels[j+c])
    strip_mean = [sum(s)/max(1, len(s)) for s in strip_samples]
    for y in range(max(0, int(y0*height)-4), min(height, int(y1*height)+4)):
        # Smoothly feather the exact wrist-ring colour into the strip over the top 28%.
        fade = smooth(((y+.5)/height-y0)/(y1-y0)*3.5)
        for x in range(max(0, int(x0*width)-4), min(width, int(x1*width)+4)):
            position = ((x+.5)/width-x0)/(x1-x0)*len(crop)
            i, t = math.floor(position), position % 1
            j = at(x, y)
            for c in range(3):
                seam_target = mix(mix(crop[i % len(crop)][c], crop[(i+1) % len(crop)][c], t), mean[c], fade)
                detail = pixels[j+c] - strip_mean[c]
                pixels[j+c] = max(0, min(255, round(seam_target + detail)))
    # The writer takes RGBA; the source is BGRA.
    pixels[0::4], pixels[2::4] = pixels[2::4], pixels[0::4]
    if not top:
        pixels = b"".join(pixels[y*width*4:(y+1)*width*4] for y in range(height-1, -1, -1))
    write_tga(path, width, height, bytes(pixels))


def generate_hands(game, reports=None):
    progs = Path(game)/"progs"
    progs.mkdir(parents=True, exist_ok=True)
    texture(progs/"bv_hands.tga")
    manifest = hand_manifest()
    contract = dict(CONTRACT, **stroke_contract(manifest["clips"], rig()["bones"], view=True))
    report = export_pair("hands", model(), game, contract, reports)
    save_json(progs/"bv_hands.animations.json", manifest)
    print(f"Hands: {report['joints']} joints, {report['triangles']} triangles, {report['frames']} poses, "
          f"{report['bytes']/1e6:.1f} MB", flush=True)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE/"build/hand-candidate")
    parser.add_argument("--reports", type=Path, default=HERE/"build/model-quality")
    args = parser.parse_args()
    generate_hands(args.output, args.reports)
