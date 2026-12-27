#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 timbergeron
"""Poses, clips and timing for the original Norwegian-inspired beach athletes.

X faces the net, Y is the athlete's left, Z is up. Origin is the existing
Quake player origin: bare soles at -24. No animation translates the entity.
Two-bone IK preserves limb lengths. `athlete_model.py` turns these poses into
the skeletal IQM, and `hand_assets.py` shares their timing in first person.
"""
import argparse
from collections.abc import Callable
from dataclasses import dataclass
import importlib
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
FPS = 24                        # Held and slow clips; the engine blends between these.
SMOOTH_FPS = 60                 # Running and arm swings show a new pose on every server step.


def iqm_harness():
    """Make iqmharness importable from an install or a sibling checkout."""
    try:
        return importlib.import_module("iqmharness")
    except ModuleNotFoundError:
        sibling = HERE.parent / "iqmharness"
        if not (sibling / "iqmharness/format.py").is_file():
            raise RuntimeError("Install iqmharness or clone it beside this repository") from None
        sys.path.insert(0, str(sibling))
        return importlib.import_module("iqmharness")


def add(a, b):
    return (a[0]+b[0], a[1]+b[1], a[2]+b[2])


def sub(a, b):
    return (a[0]-b[0], a[1]-b[1], a[2]-b[2])


def mul(a, b):
    return (a[0]*b, a[1]*b, a[2]*b)


def dot(a, b):
    return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]


def cross(a, b):
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])


def unit(a):
    return mul(a, 1 / max(math.sqrt(dot(a, a)), 1e-9))


def mix(a, b, t):
    if isinstance(a, (tuple, list)):
        return tuple(mix(x, y, t) for x, y in zip(a, b))
    return a + (b - a) * t


def smooth(t):
    t = max(0, min(1, t))
    return t*t*(3-2*t)


def _through(p, a, b, n, h, u):
    """One monotone cubic step from a to b, given the neighbours p and n."""
    if isinstance(a, (tuple, list)):
        return tuple(_through(None if p is None else p[i], a[i], b[i], None if n is None else n[i], h, u)
                     for i in range(len(a)))

    def slope(before, here, after, left, right):
        if before is None or after is None:
            return 0
        d0, d1 = (here-before)/left, (after-here)/right
        if d0*d1 <= 0:
            return 0
        w0, w1 = 2*right+left, right+2*left
        return (w0+w1)/(w0/d0+w1/d1)
    left, width, right = h
    m0, m1 = slope(p, a, b, left, width)*width, slope(a, b, n, width, right)*width
    v = 1-u
    return a*v*v*(1+2*u) + b*u*u*(1+2*v) + m0*u*v*v - m1*u*u*v


def flow(keys, t):
    """Follow timed poses without stopping at the ones in between.

    Each value keeps its speed through a key while it goes on the same way. It
    rests only where the motion turns or holds, and at the ends. Keys before 0
    or after 1 belong to the neighbouring clip and carry its speed across.
    """
    for i, ((ta, a), (tb, b)) in enumerate(zip(keys, keys[1:])):
        if t <= tb:
            break
    else:
        return keys[-1][1]
    before, after = keys[i-1] if i else None, keys[i+2] if i+2 < len(keys) else None
    h = (ta-before[0] if before else 0, tb-ta, after[0]-tb if after else 0)
    u = max(0, min(1, (t-ta)/(tb-ta)))
    if isinstance(a, dict):
        return {k: _through(before[1][k] if before else None, a[k], b[k], after[1][k] if after else None, h, u)
                for k in a}
    return _through(before[1] if before else None, a, b, after[1] if after else None, h, u)


def rotate(p, angles):
    # Local pitch, roll, then axial rotation. Degrees are convenient to author.
    pitch, roll, yaw = (math.radians(a) for a in angles)
    x, y, z = p
    x, z = x*math.cos(pitch)+z*math.sin(pitch), -x*math.sin(pitch)+z*math.cos(pitch)
    y, z = y*math.cos(roll)-z*math.sin(roll), y*math.sin(roll)+z*math.cos(roll)
    return (x*math.cos(yaw)-y*math.sin(yaw), x*math.sin(yaw)+y*math.cos(yaw), z)


def transform(p, axes, origin):
    a, b, c = axes
    x, y, z = p
    return (origin[0]+x*a[0]+y*b[0]+z*c[0],
            origin[1]+x*a[1]+y*b[1]+z*c[1],
            origin[2]+x*a[2]+y*b[2]+z*c[2])


def ik(start, target, lengths, pole):
    delta = sub(target, start)
    distance = math.sqrt(dot(delta, delta))
    direction = unit(delta)
    a, b = lengths
    distance = max(abs(a-b)+.03, min(a+b-.03, distance))
    end = add(start, mul(direction, distance))
    along = (a*a-b*b+distance*distance)/(2*distance)
    height = math.sqrt(max(0, a*a-along*along))
    bend = unit(sub(pole, mul(direction, dot(pole, direction))))
    joint = add(start, add(mul(direction, along), mul(bend, height)))
    return joint, end


def _sync_hands(state, changes):
    if "hands" in changes:
        p, r, y = changes["hands"]
        if "lh" not in changes:
            state["lh"] = (p, r, y)
        if "rh" not in changes:
            state["rh"] = (p, -r, -y)
    if "fingers" in changes:
        if "lfingers" not in changes:
            state["lfingers"] = changes["fingers"]
        if "rfingers" not in changes:
            state["rfingers"] = changes["fingers"]
    return state


# The hitting arm can follow measured directions instead of a wrist target: weight,
# then the upper arm and forearm. Each has a side-view angle, 0 straight up and
# positive toward the net, and a lean out to the athlete's right.
AIM_DRAWN = (0, -124, 30, 22, 10)


def ready(**changes):
    # Athletic FIVB beach ready stance: wide balanced base, knees bent, torso
    # hinged slightly forward, arms hanging low and poised in front of hips.
    state = dict(
        hip=(0, 0, -1.2), torso=(11, 0, 0), chest=(4, 0, 0), head=(-13, 0, 0),
        left=(9.5, 8.8, 6.2), right=(9.5, -8.8, 6.2), lp=(1, 1, -1), rp=(1, -1, -1),
        lf=(2.5, 6.0, -22.5), rf=(-2.5, -6.0, -22.5), feet=(0, 0), foot_yaw=(12, -12),
        lknee=(1, .28, 0), rknee=(1, -.28, 0),
        elbows=0, spread=0, dish=0, thumb_fan=0, joined=0, platform_arc=(0, 0, 0), aim=AIM_DRAWN,
        hands=(22, -30, -8), lh=(22, -30, -8), rh=(22, 30, 8),
        fingers=.34, lfingers=.34, rfingers=.34, loose=0, carry=0)
    state.update(changes)
    return _sync_hands(state, changes)


def pose(base, **changes):
    result = dict(base)
    result.update(changes)
    return _sync_hands(result, changes)


def mix_pose(a, b, t):
    return {k: mix(a[k], b[k], t) for k in a}


READY = ready()
SPINE = (-.79, 0, 5.54)       # Mid-spine joint, about which the chest turns.

def shoulders(state, drop=0):
    """Where a pose carries the two shoulder joints, left then right.

    The collarbones ride forward with the reach, and up as the arms rise.
    """
    lift = 8*(1-smooth((state["torso"][0]-40)/25))
    result = []
    for side in (1, -1):
        p = add(SPINE, rotate(sub((.9, side*6.6, 17.2-.019*drop), SPINE), state["chest"]))
        result.append(add(add(state["hip"], (0, 0, lift)), rotate(p, state["torso"])))
    return result


def grip_angles(drop, roll, turn=0):
    """Pitch a rolled grip as one unit. Express Y-pitch after X-roll in our
    usual pitch/roll/yaw order, keeping the roll on the palms-up branch.
    """
    down, twist = map(math.radians, (drop, roll))
    c, s = math.cos(down), math.sin(down)
    pitch = math.atan2(-s, -c*math.cos(twist))
    bank = math.copysign(math.pi, twist) - math.asin(c*math.sin(twist))
    yaw = math.atan2(s*math.sin(twist), -math.cos(twist))
    return math.degrees(pitch), math.degrees(bank), turn+math.degrees(yaw)


def platform(state, drop, turn=0, cock=10, reach=21.45):
    """Join the wrists at the end of two locked arms.

    ``drop`` is how far the arms point below the horizon and ``turn`` how far
    they swing to the athlete's left. The farther shoulder sets the distance,
    so neither elbow has to fold to keep the hands together.
    """
    left, right = shoulders(state, drop)
    middle = mix(left, right, .5)
    down, yaw = math.radians(drop), math.radians(turn)
    aim = (math.cos(down)*math.cos(yaw), math.cos(down)*math.sin(yaw), -math.sin(down))
    across = (-math.sin(yaw), math.cos(yaw), 0)
    length = reach
    while max(math.dist(add(middle, mul(aim, length)), s) for s in (left, right)) > reach:
        length -= .05
    hands = add(middle, mul(aim, length))
    # Cup the left palm around the right fist with the thumbs side by side.
    return pose(state, left=add(hands, mul(across, 1.1)),
                right=sub(sub(hands, mul(across, 1.1)), mul(aim, .38)),
                lp=(0, .3, -1), rp=(0, -.3, -1), elbows=.65, fingers=.88, spread=-2,
                joined=1, platform_arc=(drop, turn, cock),
                lh=grip_angles(drop+cock, -112, turn-4), rh=grip_angles(drop+cock, 112, turn+4))


# Forearm passing follows elite beach serve receive. The wrists join late with
# the arms hanging long between the knees, the locked platform swings up into
# the ball, and it stays joined near shoulder height while the ball leaves.
PASS_STANCE = ready(hip=(0, 0, -6.4), torso=(19, 0, 0), chest=(8, 0, 0), head=(-21, 0, 0),
                    lf=(6.0, 8.4, -22.5), rf=(-5.4, -8.6, -22.5), foot_yaw=(16, -22),
                    lknee=(1, .42, 0), rknee=(1, -.42, 0))
PASS_GATHER = pose(PASS_STANCE, left=(15, 6, -1), right=(15, -6, -1),
                   hands=grip_angles(53, -102), fingers=.36)
PASS_LOW = platform(PASS_STANCE, 60, cock=6)
PASS = platform(pose(PASS_STANCE, hip=(.4, 0, -6.0), torso=(17, 0, 0), head=(-17, 0, 0)), 22)
PASS_LIFT = platform(pose(PASS_STANCE, hip=(1.0, 0, -3.6), torso=(10, 0, 0), chest=(4, 0, 0), head=(-15, 0, 0)), -3)
# Wide to the left: load the near leg, trail a long far leg, lean back inside.
PASS_LEFT = platform(ready(hip=(.6, 3.4, -7.4), torso=(14, 7, 14), chest=(8, 2, 20), head=(-18, -6, -30),
                           lf=(5.0, 12.4, -22.2), rf=(-6.0, -14.6, -21.3), feet=(0, 14), foot_yaw=(30, -34),
                           lknee=(1, .55, 0), rknee=(1, -.2, 0)), 16, 36)
PASS_LEFT_LIFT = platform(pose(PASS_LEFT, hip=(1.2, 4.6, -5.0), torso=(8, 8, 16), chest=(4, 2, 24), head=(-14, -8, -50)), -4, 40)
# Wide to the right: step across, then sink the back knee toward the sand.
PASS_RIGHT = platform(ready(hip=(.8, -1.8, -8.0), torso=(12, -5, -14), chest=(8, -2, -20), head=(-16, 5, 30),
                            lf=(-13.0, 5.6, -19.2), rf=(9.6, -9.8, -22.0), feet=(38, 0), foot_yaw=(6, -26),
                            lknee=(1, .2, -.4), rknee=(1, -.4, 0)), 12, -34)
PASS_RIGHT_LIFT = platform(pose(PASS_RIGHT, hip=(1.2, -2.0, -9.6), torso=(5, -5, -16), chest=(3, -2, -24), head=(-8, 5, 48)), -5, -40)
# Short and low: drop to the back knee and slide the platform under the ball.
PASS_DEEP = platform(ready(hip=(1.6, 0, -11.4), torso=(33, 0, 0), chest=(8, 0, 0), head=(-34, 0, 0),
                           lf=(12.0, 7.4, -22.0), rf=(-13.0, -6.0, -18.6), feet=(0, 48), foot_yaw=(18, -8),
                           lknee=(1, .5, 0), rknee=(1, -.25, -.6)), 27, cock=16)
PASS_DEEP_LIFT = platform(pose(PASS_DEEP, hip=(2.4, 0, -11.8), torso=(28, 0, 0), head=(-34, 0, 0)), 8, cock=18)
# Hand setting follows the same footage. The forearms fold up in front of the
# chest while the last step lands, the body waits low with the elbows forward,
# the legs drive up from under the ball, and the reach is held on the toes.
# The right foot leads, as it does with the net on the setter's right. Where the
# elbows point is part of the technique, so these poses ask for it. Overhead, a
# strong ask would only twist the shoulder and tear the shirt.
SET_GATHER = ready(hip=(0, 0, -3.0), torso=(5, 0, 0), chest=(2, 0, 0), head=(-14, 0, 0),
                   left=(11.6, 4.4, 18.5), right=(11.6, -4.4, 20.0),
                   lp=(0, .3, -1), rp=(0, -.3, -1), elbows=1,
                   lf=(-8.5, 5.6, -21.4), rf=(5.4, -5.2, -22.5), feet=(18, 0), foot_yaw=(16, -10),
                   hands=(-48, -40, -14), fingers=.36)
# Meet the ball high. As the hips rise, flare the elbows and roll the
# palms inward. Keep the thumbs underneath as the longer fingers
# reach above the equator.
SET_WINDOW_ANGLES = (-103, 18, -19)
SET_DISH_ANGLES = (-101, 34, -66.8)
SET_PUSH_ANGLES = (-83, 14, -12)
SET_BACK_ANGLES = (-112, 14, -12)
SET_WAIT = pose(SET_GATHER, hip=(-1.6, 0, -7.6), torso=(-1, 0, 0), chest=(-4, 0, 0), head=(-24, 0, 0),
                left=(8.8, 5.6, 31.5), right=(8.8, -5.6, 31.5),
                lp=(.8, .42, -.6), rp=(.8, -.42, -.6),
                lf=(-5.4, 5.6, -21.8), feet=(8, 0), hands=SET_WINDOW_ANGLES, fingers=.18, spread=4, dish=1)
SET = pose(SET_WAIT, hip=(-.6, 0, -4.4), torso=(1, 0, 0), chest=(-5, 0, 0), head=(-36, 0, 0),
           left=(9.58, 4.39, 30.61), right=(9.58, -4.39, 30.61), lp=(.8, 1.65, -.6), rp=(.8, -1.65, -.6),
           hands=SET_DISH_ANGLES, fingers=.361, spread=4.15, thumb_fan=18)
SET_RELEASE = pose(SET, hip=(1.0, 0, 5.2), torso=(3, 0, 0), chest=(-5, 0, 0), head=(-16, 0, 0),
                   left=(11.6, 5.2, 50.2), right=(11.6, -5.2, 50.2),
                   lf=(-4.0, 5.4, -19.8), rf=(4.0, -5.2, -20.2), feet=(32, 26),
                   elbows=.1, lp=SET_WAIT["lp"], rp=SET_WAIT["rp"], hands=SET_PUSH_ANGLES, fingers=.06, spread=3, dish=0, thumb_fan=0)
SET_FOLD = pose(SET_RELEASE, hip=(.4, 0, -.8), torso=(5, 0, 0), chest=(0, 0, 0), head=(-14, 0, 0),
                left=(10.8, 6.2, 27.0), right=(10.8, -6.2, 28.5), lp=(.1, .3, -1), rp=(.1, -.3, -1), elbows=1,
                lf=(-3.6, 5.8, -22.5), rf=(3.4, -5.6, -22.5), feet=(0, 0), hands=(-50, -34, -14), fingers=.26, spread=0)
SET_TUCK = pose(READY, left=(10.0, 7.4, 13.5), right=(10.0, -7.4, 13.5), lp=(-.2, .3, -1), rp=(-.2, -.3, -1), elbows=1,
                hands=(-12, -34, -10))
# Arriving late: the lead knee loads over a long trailing leg.
SET_SPLIT = pose(SET, hip=(-.6, 0, -8.6), torso=(2, 0, 0), left=(11.13, 4.39, 26.71), right=(11.13, -4.39, 26.71),
                 lf=(-20.5, 5.8, -19.2), rf=(8.6, -5.4, -22.5), feet=(32, 0), rknee=(1, -.35, 0))
SET_SPLIT_RELEASE = pose(SET_RELEASE, hip=(2.0, 0, -1.4), torso=(9, 0, 0), left=(14.4, 5.2, 43.6), right=(14.4, -5.2, 43.6),
                         lf=(-17.5, 5.8, -18.2), rf=(8.0, -5.4, -22.5), feet=(44, 0))
# A second ball too low for the hands: the platform carries on overhead, then opens.
BUMP_REACH = platform(pose(PASS_STANCE, hip=(1.6, 0, .4), torso=(2, 0, 0), chest=(-4, 0, 0), head=(-14, 0, 0),
                           lf=(-7.0, 5.6, -19.4), rf=(3.6, -4.8, -22.5), feet=(36, 0)), -58)
BUMP_OPEN = pose(BUMP_REACH, joined=0, elbows=0, hip=(1.8, 0, 1.4), left=(5.0, 9.0, 47.0), right=(5.0, -9.0, 47.0),
                 lp=(0, 1, 0), rp=(0, -1, 0), rf=(3.6, -4.8, -21.0), feet=(40, 20), hands=(-70, -60, 8), fingers=.3)
# A right-hander's attack, from Beach Pro Tour footage. The last two steps are a
# long right and a quick closing left. Both arms reach back to shoulder height as
# the right heel lands, then swing through together and lift the body off its toes.
# First step under the pass. The opposite leg is already recovering
# behind the body when the left foot starts pushing into the long right.
APPROACH_FIRST = ready(hip=(0, 1, -2), torso=(14, 0, 4), chest=(4, 0, 5), head=(-20, 0, -8),
                       left=(5, 10, 5), right=(12, -8, 9),
                       lf=(7, 4.8, -22.5), rf=(-10, -4, -15), feet=(0, 48))
APPROACH_STEP = ready(hip=(.6, 0, -2.6), torso=(15, 0, -4), chest=(5, 0, -4), head=(-20, 0, 8),
                      left=(-7.5, 11.0, 4.6), right=(-6.5, -10.5, 4.0), lp=(.2, 1, -.4), rp=(.2, -1, -.4),
                      lf=(-9.0, 5.0, -19.8), rf=(8.5, -4.8, -17.0), feet=(34, 4), foot_yaw=(8, -14),
                      hands=(112, -8, 0), fingers=.22)
# The long step sweeps both wrists behind the shoulders. Keep the
# second arm high through the two-foot plant instead of dropping it early.
BACKSWING = pose(APPROACH_STEP, hip=(-3.4, 0, -6.6), torso=(18, 0, -10), chest=(6, 0, -10), head=(-28, 0, 18),
                 left=(-17.6, 10.7, 18.6), right=(-20.4, -10, 15.2),
                 lf=(-12.0, 5.2, -19.0), rf=(10.5, -5.2, -21.6), feet=(38, -12), foot_yaw=(6, -24),
                 lh=(183, 0, 0), rh=(171, 0, 0), fingers=.18)
# Both feet down, the left just ahead: the deepest point, with the arms still behind.
LOADED = pose(BACKSWING, hip=(-2.6, 0, -8.8), torso=(16, 0, -10), head=(-28, 0, 18),
              left=(-17.5, 10.6, 15.4), right=(-20.2, -10, 12.1),
              lf=(6.0, 6.2, -22.5), rf=(.5, -5.4, -22.5), feet=(0, 0), foot_yaw=(-14, -26),
              lh=(175, 0, 0), rh=(164, 0, 0))
DRIVE = pose(LOADED, hip=(-.8, 0, -5.4), torso=(15, 0, -8), chest=(3, 0, -6), head=(-24, 0, 12),
             left=(10.0, 7.6, 3.6), right=(9.0, -8.2, 2.0), lp=(0, 1, -.6), rp=(0, -1, -.6),
             feet=(10, 12), hands=(52, -10, 0), fingers=.2)
LIFT = pose(DRIVE, hip=(.4, 0, 4.9), torso=(-1, 0, -8), chest=(-5, 0, -6), head=(-6, 0, 12),
            left=(8.4, 3.8, 49.5), right=(6.6, -4.4, 48.5), lp=(.3, 1, 0), rp=(.3, -1, 0),
            lf=(3.2, 5.2, -19.4), rf=(-1.4, -5.0, -19.6), feet=(36, 36),
            hands=(-80, -10, 0), fingers=.12)
TAKEOFF = pose(LIFT, hip=(0, 0, 4.4), torso=(-4, 0, -10), chest=(-7, 0, -10), head=(-2, 0, 17),
               left=(10.4, 4.4, 49.0), right=(4.0, -5.6, 47.5),
               lf=(-3.4, 4.2, -20.6), rf=(-6.4, -4.2, -19.4), feet=(40, 42))
# The swing is measured from slow-motion side views of the same attack, live time in
# seconds from contact. Bow and arrow: the left arm aims at the ball while the right
# elbow draws back to just below the shoulder and the hand waits by the ear. The chest
# arches over leading hips, with the legs trailing long and the right heel a little higher.
# The guide hand hangs `loose` off its wrist from here until the landing.
BOW = pose(TAKEOFF, hip=(1.0, 0, 4.0), torso=(-9, 0, -16), chest=(-14, -2, -26), head=(-3, 2, 38),
           left=(14.4, 3.4, 44.0), right=(-3.6, -13.0, 36.5), lp=(.2, 1, -.2), rp=(-1, -.35, -.4),
           lf=(-9.6, 4.6, -16.0), rf=(-13.0, -5.2, -13.4), feet=(46, 52), aim=(1, *AIM_DRAWN[1:]),
           lh=(-26, -20, 6), rh=(-66, 16, 10), lfingers=.32, rfingers=.13, spread=3, loose=.7)
DRAWN = pose(BOW, hip=(1.6, 0, 4.0), chest=(-16, -2, -29), aim=(1, -130, 30, 19, 10),
             lf=(-9.2, 4.6, -16.8), rf=(-12.6, -5.2, -14.4))
# Hips first: the guide arm falls away and the elbow rises while the hand drops back.
ARCH = pose(DRAWN, hip=(2.3, 0, 4.0), torso=(-9, -2, -11), chest=(-15, -4, -20), head=(-6, 3, 26),
            left=(16.5, 6.2, 33.0), lp=(0, 1, -.6), lf=(-7.2, 4.6, -18.2), rf=(-10.8, -5.0, -16.2), feet=(44, 48),
            lh=(-2, -26, 4), rh=(-100, 14, 6), lfingers=.40, rfingers=.08, spread=4, loose=1)
# The elbow leads up past the ear with the forearm still laid back behind the head.
WHIP = pose(ARCH, hip=(2.8, 0, 4.0), torso=(-5, -4, -3), chest=(-8, -6, -5), head=(-12, 4, 5),
            left=(10.5, 7.6, 22.5), right=(-15.5, -9.8, 40.5), lp=(0, 1, -1), rp=(1, -.5, 1),
            lf=(-4.4, 4.5, -19.8), rf=(-7.6, -4.8, -18.4), feet=(41, 44),
            lh=(10, -36, -6), rh=(-160, 8, 2), lfingers=.42, rfingers=.06)
# Contact is at eleven o'clock from the side: the arm long, the palm just behind the
# shoulder line and the ball still ahead of the drive.
STRIKE = pose(WHIP, hip=(3.0, 0, 4.0), torso=(-2, -6, 6), chest=(-3, -7, 9), head=(-20, 6, -12),
              left=(7.4, 7.0, 17.5), right=(1.5, -6.0, 57.0), lp=(-.6, 1, -.4), rp=(1, -.6, 0),
              lf=(-1.5, 4.4, -20.8), rf=(-5.2, -4.4, -20.0), feet=(36, 38),
              lh=(16, -46, -18), rh=(-98, 2, 2), lfingers=.44, rfingers=.05, spread=2)
# The trunk folds and keeps turning, so the arm crosses to the left hip. In the
# footage neither knee comes up: both legs hang long under the hips and reach for
# the sand, the left a touch before the right.
SNAP = pose(STRIKE, hip=(1.8, 0, 3.6), torso=(10, -3, 15), chest=(12, 0, 17), head=(-22, 2, -26),
            left=(5.6, 9.6, 16.0), right=(26.5, -1.5, 41.0), rp=(.5, -1, .4), aim=(1, 60, 2, 53, -4),
            lf=(-2.0, 4.2, -20.8), rf=(-3.4, -4.6, -20.6), feet=(34, 36), rh=(14, 8, 8), rfingers=.22, spread=0)
FOLLOW = pose(SNAP, hip=(-.2, 0, 2.8), torso=(18, 0, 24), chest=(14, 2, 20), head=(-26, -2, -36),
              left=(1.5, 11.4, 14.5), right=(9.4, 10.4, 12.0), rp=(.4, -.8, -.4), aim=(0, 60, 2, 53, -4),
              lf=(-1.4, 4.2, -21.4), rf=(-1.2, -4.8, -21.2), feet=(28, 30), rh=(58, 30, 46), rfingers=.28)
HANG = pose(FOLLOW, hip=(-1.2, 0, 1.6), torso=(15, 0, 24), left=(2.5, 12.0, 11.0), right=(8.0, 10.0, 8.5),
            lf=(-.2, 4.4, -21.8), rf=(1.4, -5.0, -21.4), feet=(20, 22))
# Nothing freezes on the way down: the arms sink and the toes lift to meet the sand.
DESCEND = pose(HANG, hip=(-1.4, .3, .6), torso=(16, 0, 23), left=(2.9, 12.0, 10.2), right=(8.6, 9.2, 7.6),
               lf=(.4, 4.6, -22.0), rf=(2.8, -5.2, -21.4), feet=(8, 11))
# Seconds from contact, then the upper arm's angle and lean, the forearm's angle and
# lean, and how far the hand bends past the forearm. The forearm trails the elbow by
# up to 70 degrees and only passes it after the ball has gone.
ARM_SWING = [(t, tuple(map(float, row))) for t, *row in (
    (-.200, -130, 30, 19, 10, 5), (-.163, -126, 31, 1, 11, 0), (-.145, -120, 32, -12, 12, -4),
    (-.127, -111, 32, -25, 12, -8), (-.109, -99, 31, -40, 11, -12), (-.090, -82, 29, -56, 10, -15),
    (-.073, -58, 26, -70, 8, -17), (-.055, -30, 22, -75, 6, -16), (-.036, -11, 18, -64, 4, -12),
    (-.018, 0, 14, -42, 1, -5), (0, 7, 11, -15, -1, 5), (.018, 14, 9, 1, -2, 14),
    (.036, 24, 7, 16, -3, 27), (.060, 42, 4, 35, -4, 44), (.090, 63, 1, 56, -5, 50),
    (.130, 84, -4, 77, -8, 46), (.170, 100, -10, 94, -12, 40))]
SWING_SECONDS = .2


def swing_arm(state, seconds, release=(.05, .16)):
    """Put the measured hitting arm on a pose, handing over to its own follow-through."""
    if seconds < ARM_SWING[0][0]:
        return state        # Still drawing back; the poses carry their own aim.
    share = 1-smooth((seconds-release[0])/(release[1]-release[0]))
    if not share:
        return state | dict(aim=(0, *state["aim"][1:]))
    upper, out, fore, lean, bend = flow(ARM_SWING, seconds)
    _, roll, yaw = state["rh"]
    return state | dict(aim=(share, upper, out, fore, lean),
                        rh=(mix(state["rh"][0], fore-90+bend, share), roll, yaw))


def stroke(keys, first, last, release=(.05, .16)):
    """Cut a clip from one timeline of hitting poses, in seconds from contact."""
    span = last-first
    return dict(seconds=span, fps=SMOOTH_FPS, arc=True, keys=[((t-first)/span, state) for t, state in keys],
                path=lambda u, state: swing_arm(state, first+u*span, release))


HIT = [(-.2, DRAWN), (-.14, ARCH), (-.073, WHIP), (0, STRIKE)]
SPIKE = HIT + [(.083, SNAP), (.21, FOLLOW), (.36, HANG), (.5, DESCEND)]
LAND_LEFT = pose(DESCEND, hip=(-1.4, .8, -3.4), torso=(18, 0, 20), chest=(10, 0, 14), head=(-24, 0, -28),
                 lf=(.6, 4.8, -22.5), rf=(3.4, -5.4, -22.0), feet=(0, 3), foot_yaw=(8, -10))
LAND_CLOSE = pose(LAND_LEFT, hip=(-.4, 0, -5.8), torso=(17, 0, 8), chest=(7, 0, 5), head=(-20, 0, -10),
                  left=(6.5, 11.0, 8.5), right=(10.0, -2.0, 9.0), rp=(1, -1, -1),
                  lf=(.6, 5.0, -22.5), rf=(3.4, -5.8, -22.5), feet=(0, 0), loose=.5, lh=(20, -34, -8), rh=(30, 20, 20))
# Standing overhead contacts keep both feet under the body.
SERVE_HIT = pose(ready(), torso=(6, 0, 8), chest=(11, 4, 15), head=(-10, -2, -19),
                 left=(8.0, 9.8, 19.0), right=(14.0, -2.5, 49.0), lp=(1, 1, 0), rp=(-1, -1, 0),
                 hip=(0, 0, .5), lf=(3.0, 4.4, -20.5), rf=(-3.5, -4.4, -19.5), feet=(22, 24),
                 lh=(18, -28, 12), rh=(-54, 6, 4), lfingers=.40, rfingers=.05)
SERVE_FOLLOW = pose(SERVE_HIT, torso=(14, 0, 18), chest=(10, 4, 16), head=(-16, -2, -28),
                    left=(8.5, 8.2, 16.5), right=(15.5, 6.5, 17.5),
                    lf=(4.0, 5.0, -22.0), rf=(-2.0, -5.0, -22.0), feet=(8, 10),
                    lh=(20, -25, 8), rh=(28, 22, 32), lfingers=.35, rfingers=.22)
LAND = ready(hip=(0, 0, -6.0), torso=(16, 0, 0), chest=(6, 0, 0), head=(-18, 0, 0),
             left=(9.5, 9.2, 13.0), right=(9.5, -9.2, 13.0),
             lf=(3.0, 5.8, -22.5), rf=(-2.0, -5.8, -22.5), foot_yaw=(15, -15),
             hands=(22, -28, -6), fingers=.30)
# The blocker waits low, then leads with the palms. Keep the hands up
# through the press and draw them back on our own side before landing.
BLOCK_SIT = pose(LAND, hip=(-3, 0, -15), torso=(30, 0, 0), head=(-38, 0, 0),
                 lf=(1, 6.4, -22.5), rf=(1, -6.4, -22.5),
                 left=(11, 4, -10), right=(11, -4, -10), hands=(32, -30, 0))
BLOCK_GUARD = pose(BLOCK_SIT, hip=(-1, 0, -6), torso=(11, 0, 0), head=(-21, 0, 0),
                   left=(11, 7.6, 25), right=(11, -7.6, 25), lp=(0, 1, -1), rp=(0, -1, -1),
                   elbows=.8, hands=(-83, 6, -6), fingers=.12, spread=4)
BLOCK = pose(BLOCK_GUARD, hip=(0, 0, 3), torso=(2, 0, 0), chest=(2, 0, 0), head=(-13, 0, 0),
             left=(9, 7, 50), right=(9, -7, 50), elbows=0,
             lp=(1, 1, 0), rp=(1, -1, 0), hands=(-84, 3, -4), fingers=.02, spread=10, thumb_fan=12,
             lf=(2, 4.8, -21.6), rf=(2, -4.8, -21.6), feet=(30, 30))
# Hinge at the hips, keeping the shoulders and toes ahead of the pelvis.
# The wrists clear the tape from the usual 22-unit blocking position.
PIKE = pose(BLOCK, hip=(2.4, 0, 4.9), torso=(23, 0, 0), chest=(5, 0, 0), head=(-36, 0, 0),
            left=(25, 6.3, 46.8), right=(25, -6.3, 46.8), hands=(-52, 4, -8),
            fingers=.05, spread=13, thumb_fan=18,
            lf=(12.2, 4.6, -19), rf=(10.8, -4.6, -19.8), feet=(20, 23))
BLOCK_RETRACT = pose(BLOCK, hip=(0, 0, 1), left=(8, 8, 40), right=(8, -8, 40),
                     hands=(-83, 3, -6), fingers=.12, spread=4)


def block_press(lane):
    # Seal with the outside hand turned back in toward the court.
    if not lane:
        return PIKE
    return pose(PIKE, torso=(23, -lane*4, 0), chest=(5, -lane*5, 0),
                head=(-36, lane*8, lane*6),
                left=(25, 6.3+lane*5.5, 46.8), right=(25, -6.3+lane*5.5, 46.8),
                lh=(-52, 3-lane*6, -12-lane*9), rh=(-52, -3-lane*6, 12-lane*9))


PRONE = ready(hip=(-1, 0, -12), torso=(76, 0, 0), chest=(-16, 0, 0), head=(-32, 0, 0),
              left=(31.5, 2.4, -15), right=(31.5, -2.4, -15),
              lp=(0, 1, 0), rp=(0, -1, 0), lf=(-18, 5, -15), rf=(-18, -5, -15),
              feet=(35, 35), hands=(18, -45, 0), fingers=.35)
# Float: toss with the left palm, step through behind the right shoulder,
# and stop a firm hand on the line of flight. Keep the toss roll unwrapped.
FLOAT_TOSS = ready(hip=(-1, 0, -1), torso=(-2, 0, -9), chest=(-4, 0, -13), head=(-12, 0, 18),
                   left=(17, 2.5, 32.4), right=(-5, -10, 35), lp=(0, 1, -1), rp=(-1, -2, 0),
                   lf=(5, 5, -22.5), rf=(-5.5, -5.2, -22.5), foot_yaw=(8, -22),
                   lh=(8, -175, -8), rh=(-88, 4, -8), lfingers=.22, rfingers=.09)
FLOAT = pose(FLOAT_TOSS, torso=(-4, 0, -10), chest=(-6, 0, -14),
             left=(15, 2, 39), right=(-7, -9, 38), lh=(30, -158, -6), lfingers=.05)
FLOAT_DRIVE = pose(FLOAT, hip=(.4, 0, .4), torso=(-3, -3, -3), chest=(-3, -3, -4),
                   head=(-10, 4, 5), left=(13, 6, 24), right=(-3, -9, 42),
                   lp=(0, 1, -1), rp=(1, -1, 1), elbows=.4,
                   lh=(-4, -64, -10), rh=(-115, 4, -4), lfingers=.32)
FLOAT_CONTACT = pose(SERVE_HIT, torso=(2, -4, 2), chest=(4, -5, 6), head=(-15, 6, -6),
                     left=(10, 7.5, 18), right=(14, -3, 49), lf=(5, 5, -22.5),
                     rf=(-4.5, -5.2, -20.8), feet=(0, 18), lh=(16, -24, 10), rh=(-88, 2, 0))
FLOAT_STOP = pose(FLOAT_CONTACT, hip=(1.6, 0, .2), torso=(6, -3, 6), chest=(6, -2, 8),
                  head=(-14, 3, -12), right=(19.5, -2, 42), rh=(-78, 2, 2),
                  rf=(-3.5, -5.2, -20), feet=(0, 24))
# Topspin: the hitting hand sends the ball up off loaded legs while the left arm
# sweeps back. Both arms then finish the lift together, into the attack's own bow.
JUMP_TOSS = ready(hip=(1, 0, -3), torso=(13, 0, 6), chest=(4, 0, 8), head=(-32, 0, -11),
                  left=(5, 10, 11), right=(14.5, -3, 23.5), rh=(12, 166, 6), rfingers=.16,
                  lf=(6, 5, -22.5), rf=(-6, -5, -21), feet=(0, 18))
JUMP_RELEASE = pose(JUMP_TOSS, hip=(-1.6, 0, -6.4), torso=(9, 0, 2), chest=(2, 0, 4), head=(-33, 0, -8), left=(-13.5, 11.4, 8.0),
                    lh=(150, 0, 0), lf=(6, 5.6, -22.5), rf=(-1.5, -5.2, -22.5), feet=(0, 4),
                    right=(15, -3, 30.6), rh=(40, 155, 4), rfingers=.04, spread=3)


# Clip suffix, contact pose, finish pose and a note for each place a ball arrives.
PASS_LANES = (("", PASS, PASS_LIFT, "in front of the body."),
              ("_l", PASS_LEFT, PASS_LEFT_LIFT, "over a lunge to the left."),
              ("_r", PASS_RIGHT, PASS_RIGHT_LIFT, "over a split step to the right."),
              ("_low", PASS_DEEP, PASS_DEEP_LIFT, "from one knee, under a short ball."))
PASS_SECONDS = .75


def pass_follow(contact, lift):
    """Contact, a rising platform, a held finish, then hands parting on the way up."""
    held = platform(pose(lift, hip=add(lift["hip"], (0, 0, .5))), *lift["platform_arc"])
    parting = pose(mix_pose(lift, READY, .5), fingers=.5,
                   left=add(mix(lift["left"], READY["left"], .5), (1.5, 2.6, -1)),
                   right=add(mix(lift["right"], READY["right"], .5), (1.5, -2.6, -1)))
    return [(0, contact), (.2, lift), (.48, held), (.72, parting), (1, READY)]


# Clip suffix, contact pose, release pose and a note for each way of arriving.
SET_FEET = (("", SET, SET_RELEASE, "over planted feet."),
            ("_split", SET_SPLIT, SET_SPLIT_RELEASE, "over a long split step."))
SET_SECONDS = .75
# The game times its cues by these three.
APPROACH_SECONDS, TAKEOFF_SECONDS, ATTACK_SECONDS = .6, .28, .5
# How far through takeoff the arms pass the hips, and finish the two-arm lift.
TAKEOFF_DRIVE, TAKEOFF_LIFT = .24, .5
# The palm lets go of a toss after a tenth of a second. The rest of the clip runs to
# the apex under default gravity.
PALM_RELEASE, FLOAT_TOSS_SECONDS, JUMP_TOSS_SECONDS = .1, .446, .478
JUMP_LOAD = .12                 # The server stays loaded here until the feet leave the sand.


def set_follow(contact, release):
    """Contact, a full reach, a held finish, then hands folding down past the face."""
    fold = pose(SET_FOLD, lf=mix(release["lf"], SET_FOLD["lf"], .6), feet=tuple(mix(release["feet"], (0, 0), .7)))
    return [(0, contact), (.15, release), (.5, pose(release, hip=add(release["hip"], (0, 0, -.4)))), (.74, fold), (.87, SET_TUCK), (1, READY)]


@dataclass
class Clip:
    name: str
    seconds: float
    keys: list
    loop: bool = False
    contact: float | None = None
    note: str = ""
    start: int = 0
    fps: float = FPS
    # Replaces parts of the interpolated state that have an exact path.
    path: Callable | None = None
    # Swing the hands around the shoulders instead of along straight lines.
    arc: bool = False

    @property
    def count(self):
        return max(2, round(self.seconds*self.fps) + (0 if self.loop else 1))

    def sample(self, t):
        t = max(0, min(1, t))
        state = flow(self.keys, t)
        return self.path(t, state) if self.path else state


# Travel per complete stride. The stance foot cancels entity translation while
# it is planted. The other foot swings through.
STRIDE = {"run": 98, "jog": 68, "backpedal": 62, "shuffle_l": 60, "shuffle_r": 60}
GAIT_POSES = {"run": 36, "jog": 32, "backpedal": 30, "shuffle_l": 30, "shuffle_r": 30}
# Share of the stride each foot spends on the sand. Under half leaves a flight.
STANCE = {"run": .27, "jog": .34, "backpedal": .36}
# In a side step the leading foot pulls and the trailing foot pushes. After the
# lead lands at the start of the stride, the trail finishes its push, both feet
# leave the sand and gather, and the trail comes down first.
LEAD_SAND, TRAIL_SAND = (0, .33), (.67, .34)


def sand_times(name):
    """When the left and the right foot land, and the share of the stride each stays."""
    if name in STANCE:
        return (0, STANCE[name]), (.5, STANCE[name])
    if name == "shuffle_l":
        return LEAD_SAND, TRAIL_SAND
    # The right foot leads half a stride later, so each foot keeps its beat in a turn.
    return tuple(((start+.5) % 1, share) for start, share in (TRAIL_SAND, LEAD_SAND))



def gait(name, t):
    return running(name, t) if name in RUNNING else sliding(name, t)


# Averaged running cycles, 24 samples from one foot strike to the next, measured
# from the CMU Graphics Lab motion capture database (mocap.cs.cmu.edu): subjects 9,
# 35 and 127 for the run, 16 and 35 for the jog, 6 for the backpedal. Lengths are in leg or arm lengths.
# x, z: ankle ahead of the hips and above its planted height. foot: heel raise.
# hips: bounce. pelvis, chest: this side turned forward. hand: wrist from shoulder.
RUN_CYCLE = dict(
    left_sand=.29,
    x=(.15, .03, -.09, -.18, -.29, -.39, -.46, -.53, -.59, -.62, -.63, -.60, -.53, -.46, -.36, -.26, -.18, -.09, .01, .13, .23, .29, .29, .24),
    z=(0, 0, 0, .01, .04, .08, .11, .16, .21, .27, .33, .38, .42, .44, .42, .39, .34, .27, .20, .13, .09, .06, .03, .01),
    foot=(0, 2, 5, 9, 16, 29, 42, 56, 57, 54, 48, 41, 37, 35, 40, 51, 60, 56, 40, 21, 6, -5, -6, -4),
    hips=(1.11, 1.09, 1.08, 1.08, 1.09, 1.11, 1.13, 1.15, 1.17, 1.17, 1.16, 1.15, 1.12, 1.10, 1.09, 1.09, 1.10, 1.12, 1.14, 1.17, 1.18, 1.17, 1.14, 1.13),
    pelvis=(-5, -5, -5, -4, -4, -3, -2, 0, 1, 2, 3, 4, 5, 5, 5, 4, 4, 3, 2, 0, -1, -3, -4, -5),
    chest=(-10, -9, -7, -5, -2, 2, 5, 7, 8, 9, 9, 8, 8, 7, 6, 4, 1, -3, -6, -8, -9, -10, -11, -11),
    hand_x=(-.10, -.01, .09, .15, .20, .21, .22, .22, .21, .20, .18, .15, .12, .07, 0, -.06, -.10, -.14, -.16, -.18, -.19, -.20, -.19, -.15),
    hand_z=(-.65, -.64, -.63, -.60, -.55, -.51, -.48, -.47, -.48, -.50, -.54, -.59, -.65, -.69, -.72, -.73, -.72, -.70, -.68, -.66, -.65, -.64, -.64, -.64))
JOG_CYCLE = dict(
    left_sand=.31,
    x=(.20, .09, -.01, -.10, -.19, -.29, -.35, -.41, -.46, -.49, -.51, -.50, -.47, -.41, -.33, -.25, -.16, -.06, .02, .13, .22, .28, .30, .27),
    z=(0, 0, 0, .01, .03, .06, .10, .14, .18, .22, .26, .29, .30, .31, .29, .27, .23, .18, .14, .09, .06, .05, .04, .02),
    foot=(0, 2, 4, 7, 13, 23, 36, 51, 59, 59, 59, 58, 56, 59, 62, 64, 57, 42, 29, 14, 3, -3, -5, -2),
    hips=(1.15, 1.12, 1.10, 1.10, 1.11, 1.13, 1.16, 1.19, 1.21, 1.21, 1.21, 1.19, 1.16, 1.13, 1.10, 1.09, 1.09, 1.11, 1.14, 1.17, 1.18, 1.19, 1.19, 1.17),
    pelvis=(-6, -6, -4, -1, 0, 2, 3, 5, 6, 7, 7, 8, 8, 8, 7, 6, 5, 4, 2, -1, -2, -3, -5, -6),
    chest=(-10, -9, -7, -4, 1, 5, 8, 11, 13, 14, 15, 15, 15, 14, 12, 10, 7, 3, 0, -2, -5, -8, -11, -12),
    hand_x=(.02, .07, .12, .16, .19, .21, .22, .23, .23, .22, .21, .20, .19, .17, .14, .11, .08, .05, .03, .01, 0, -.01, -.02, 0),
    hand_z=(-.57, -.56, -.55, -.53, -.50, -.47, -.45, -.43, -.43, -.43, -.45, -.47, -.50, -.53, -.56, -.57, -.57, -.57, -.57, -.56, -.55, -.55, -.56, -.57))
# The backpedal lands on the toes behind the hips. Its takes dribble a ball, so the
# arms are the player's own: ready in front, with a small swing against the legs.
BACK_CYCLE = dict(
    left_sand=.56,
    x=(-.30, -.25, -.20, -.14, -.09, -.04, .01, .06, .11, .16, .21, .27, .32, .37, .38, .35, .27, .17, .05, -.06, -.16, -.24, -.31, -.35),
    z=(.05, .03, .02, .01, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, .01, .03, .06, .09, .12, .13, .12, .10),
    foot=(20, 11, 6, 3, 1, 1, 1, 0, 0, 0, 0, 0, -6, -11, -15, -16, -9, 0, 9, 19, 27, 34, 39, 34),
    hips=(1.15, 1.15, 1.15, 1.15, 1.16, 1.16, 1.17, 1.17, 1.17, 1.17, 1.16, 1.16, 1.15, 1.15, 1.15, 1.15, 1.16, 1.16, 1.17, 1.17, 1.17, 1.17, 1.16, 1.15),
    pelvis=(-5, -6, -5, -4, -3, -3, -3, -4, -4, -5, -5, -5, -3, -3, -3, -2, -3, -3, -3, -2, -2, -2, -2, -3),
    chest=(-2, -2, -2, -2, -3, -3, -5, -6, -7, -9, -11, -11, -11, -10, -9, -7, -6, -5, -4, -3, -2, 0, 2, 3),
    hand_x=tuple(.30+.07*math.cos(math.tau*(i/24-.06)) for i in range(24)),
    hand_z=tuple(-.62+.03*math.cos(math.tau*(i/24-.06)) for i in range(24)))
# Sand and speed on top of the capture. A chase leans further and drives the knee
# higher than the treadmill-smooth takes, as the Beach Pro Tour footage shows.
RUNNING = {
    "run": dict(cycle=RUN_CYCLE, strike=6.4, reach=1.06, fold=1.0, drive=5.0, width=3.4, hips=-.3, bounce=.7,
                lean=15, pump=1.3, hands=(1.5, 0)),
    "jog": dict(cycle=JOG_CYCLE, strike=5.8, reach=.92, fold=.95, drive=1.5, width=4.2, hips=-.2, bounce=.6,
                lean=10, pump=1.1, hands=(1.0, 0)),
    "backpedal": dict(cycle=BACK_CYCLE, strike=-10.5, reach=1.05, fold=1.35, drive=0, width=4.8, hips=-2.4, bounce=1.0,
                      lean=15, pump=1.0, hands=(3.0, 0), way=-1)}
LEG_LENGTH, ARM_LENGTH = 30.0, 20.8
BALL_OF_FOOT = (5.0, 0, -2.5)    # From the ankle, on a flat foot.


def around(values, t):
    """A closed curve through evenly spaced samples."""
    u = (t % 1)*len(values)
    i, u = int(u), u % 1
    a, b, c, d = (values[(i+k) % len(values)] for k in (-1, 0, 1, 2))
    return b + .5*u*(c-a + u*(2*a-5*b+4*c-d + u*(3*(b-c)+d-a)))


def rolled(heel):
    """The ankle over a planted ball of the foot, for a heel raised by some degrees."""
    c, s = math.cos(math.radians(heel)), math.sin(math.radians(heel))
    reach, _, drop = BALL_OF_FOOT
    return -reach*c - drop*s, reach*s - drop*c


# Sample numbers in the 36 intervals of the approach. The planted
# right foot takes the horizontal load before the quicker left closes.
FIRST_STEP, LONG_STEP, CLOSE_STEP = 4/36, 14/36, 20/36


def approach_feet(t, state):
    """Roll under the long step while the other knee comes through low."""
    left = flow([(0, (1, -17, 14)), (FIRST_STEP, (7, -22.5, 0)),
                 (.22, (-1, -22.5, 0)), (.32, (-10, -19, 38)),
                 (LONG_STEP, (-12, -16, 48)), (.47, (-2, -16.5, 24)),
                 (CLOSE_STEP, (6, -22.5, 0)), (.64, (4.2, -22.5, 0)),
                 (.79, (3.5, -21.6, 11)), (1, (3.2, -19.4, 36))], t)
    right = flow([(0, (-6, -20, 27)), (FIRST_STEP, (-10, -15, 48)),
                  (.23, (1, -13.8, 20)), (.32, (10.5, -17, -8)),
                  (LONG_STEP, (11, -22.1, -10)), (.46, (6, -22.5, 0)),
                  (CLOSE_STEP, (.5, -22.5, 0)), (.64, (-1.3, -22.5, 0)),
                  (.79, (-2, -21.5, 12)), (1, (-1.4, -19.6, 36))], t)
    # Turn the closing foot across the approach before it takes weight.
    yaw = flow([(0, (7, -9)), (.3, (5, -22)), (LONG_STEP, (3, -26)),
                (CLOSE_STEP, (-18, -26)), (1, (-14, -26))], t)
    return pose(state, lf=(left[0], state["lf"][1], left[1]),
                rf=(right[0], state["rf"][1], right[1]),
                feet=(left[2], right[2]), foot_yaw=yaw)


def footstep(planted, captured, stance, t):
    """Join a captured swing to a foot that is fixed to the sand for its stance."""
    if t <= stance:
        return planted(t)
    # Leave the sand and meet it again exactly at the planted path, at its speed.
    span, e = 1-stance, 1e-4
    u = (t-stance)/span
    result = []
    for k in range(3):
        off, on = planted(stance)[k], planted(0)[k]
        off_speed, on_speed = (off-planted(stance-e)[k])/e*span, (planted(e)[k]-on)/e*span
        value = [captured(x)[k] for x in (0, e, 1-e, 1)]
        gaps = (off-value[0], off_speed-(value[1]-value[0])/e, on-value[3], on_speed-(value[3]-value[2])/e)
        # A correction that fades within the first and last thirds of the swing.
        fade, rise = min(1, u*3), max(0, u*3-2)
        early = gaps[0]*(1-smooth(fade)) + gaps[1]*(fade*(1-fade)**2)/3
        late = gaps[2]*smooth(rise) + gaps[3]*(rise**2*(rise-1))/3
        result.append(captured(u)[k]+early+late)
    return tuple(result)


def running_foot(name, t):
    """Ankle ahead of the hips, its height above a flat foot, and the heel raise."""
    style, stance, stride = RUNNING[name], STANCE[name], STRIDE[name]*RUNNING[name].get("way", 1)
    cycle, t = style["cycle"], t % 1
    left = cycle["left_sand"]
    def planted(t):
        heel = max(0, around(cycle["foot"], t*left/stance))
        if stride > 0:
            heel *= smooth(t/stance*3)
        x, z = rolled(heel)
        # The ball of the foot stays put on the sand while the body passes over it.
        return style["strike"] + BALL_OF_FOOT[0] - stride*t + x, z + BALL_OF_FOOT[2], heel
    def captured(u):
        u = left + u*(1-left)
        lift = style["fold"]*LEG_LENGTH*around(cycle["z"], u)
        # Drive the knee: carry the foot higher as it passes under the hips.
        lift += style["drive"]*math.exp(-((u-.74)/.09)**2)
        return style["reach"]*LEG_LENGTH*around(cycle["x"], u), lift, around(cycle["foot"], u)
    return footstep(planted, captured, stance, t)


def soft_knee(x, z, root):
    """Keep a trailing leg just short of locked, easing in so the knee never snaps."""
    drop = root+21.5-z
    length = math.hypot(x, drop)
    easy, most = LEG_LENGTH-1.8, LEG_LENGTH-.35
    if length <= easy:
        return x, z
    scale = (easy + (most-easy)*(1-math.exp(-(length-easy)/(most-easy))))/length
    return x*scale, root+21.5-drop*scale


def running(name, t):
    """One pose of a captured run, planted on the sand at the stride's exact pace."""
    style = RUNNING[name]
    cycle = style["cycle"]
    warp = lambda p: (p % 1)*cycle["left_sand"]/STANCE[name] if p % 1 <= STANCE[name] else (
        cycle["left_sand"] + (p % 1 - STANCE[name])*(1-cycle["left_sand"])/(1-STANCE[name]))
    left, right = t % 1, (t+.5) % 1
    both = lambda key: (around(cycle[key], warp(left)), around(cycle[key], warp(right)))
    (a, up, heel), (b, down, toe) = running_foot(name, left), running_foot(name, right)
    height = sum(both("hips"))/2 - sum(cycle["hips"])/len(cycle["hips"])
    pelvis, chest = (.5*(x-y)*style["pump"] for x, y in (both("pelvis"), both("chest")))
    lean, (out, raised) = style["lean"], style["hands"]
    root = 6.0 + style["hips"] + style["bounce"]*LEG_LENGTH*height
    (a, up), (b, down) = (soft_knee(x, z, root) if phase > STANCE[name] else (x, z)
                          for x, z, phase in ((a, up, left), (b, down, right)))
    hands = []
    for side, x, z in zip((1, -1), both("hand_x"), both("hand_z")):
        x = .05+(x-.02)*style["pump"]
        # A hand that comes forward also comes up and in, toward the breastbone.
        ahead = max(0, x+.05)
        hands.append((3.6+lean*.17+ARM_LENGTH*x, side*(9.4+out-10*ahead),
                      22.2+style["hips"]+raised+ARM_LENGTH*z+7*ahead))
    return ready(hip=(0, 0, style["hips"]+style["bounce"]*LEG_LENGTH*height), torso=(lean, 0, -pelvis),
                 chest=(5, 0, pelvis-chest), head=(-lean-5, 0, chest),
                 lf=(a, style["width"], -22.5+up), rf=(b, -style["width"], -22.5+down),
                 feet=(heel, toe), foot_yaw=(5, -5), lknee=(1, .1, 0), rknee=(1, -.1, 0),
                 left=hands[0], right=hands[1], lp=(-1, .35, -.5), rp=(-1, -.35, -.5), fingers=.62, carry=1)


# Averaged swings of a defensive slide from the same database, subject 78, in nine
# samples from push to landing: foot along the travel from the hips and above the
# sand in leg lengths, and the heel raise. Loose sand keeps the gather a little wider.
SLIDE_LEAD = ((.02, .01, .07, .20, .39, .56, .66, .67, .63),
              (0, .031, .040, .029, .021, .034, .054, .028, 0),
              (30, 34, 34, 32, 24, 11, 1, 2, 5))
SLIDE_TRAIL = ((-.83, -.82, -.75, -.62, -.47, -.33, -.22, -.18, -.19),
               (0, .028, .044, .055, .065, .072, .057, .012, 0),
               (32, 33, 30, 26, 25, 27, 28, 25, 13))


def through(values, u):
    """An open curve through evenly spaced samples."""
    u *= len(values)-1
    i = min(int(u), len(values)-2)
    u -= i
    b, c = values[i], values[i+1]
    a = values[i-1] if i else 2*b-c
    d = values[i+2] if i+2 < len(values) else 2*c-b
    return b + .5*u*(c-a + u*(2*a-5*b+4*c-d + u*(3*(b-c)+d-a)))


def sliding_foot(name, t, lands, share, strike, swing, heels):
    """Distance along the travel from the hips, height, and the heel raise."""
    def planted(t):
        heel = mix(*heels, smooth(t/share))
        return strike - STRIDE[name]*t, rolled(heel)[1] + BALL_OF_FOOT[2], heel
    def captured(u):
        return (LEG_LENGTH*through(swing[0], u), 1.6*LEG_LENGTH*through(swing[1], u) +
                rolled(through(swing[2], u))[1] + BALL_OF_FOOT[2], through(swing[2], u))
    return footstep(planted, captured, share, (t-lands) % 1)


def sliding(name, t):
    """One pose of a captured side step: pull, push, then gather in the air."""
    way = 1 if name == "shuffle_l" else -1
    t = (t if way > 0 else t-.5) % 1
    a, up, heel = sliding_foot(name, t, *LEAD_SAND, 20, SLIDE_LEAD, (5, 30))
    b, down, toe = sliding_foot(name, t, *TRAIL_SAND, -1.5, SLIDE_TRAIL, (13, 32))
    # The hips sink into the push and rise as the feet gather.
    air = .5-.5*math.cos(math.tau*(t-.03))
    feet = [(1.2+rolled(heel)[0]+BALL_OF_FOOT[0], way*a, -22.5+up), (-1.2+rolled(toe)[0]+BALL_OF_FOOT[0], way*b, -22.5+down)]
    pitch, turn, knee = [heel, toe], [20*way, -8*way], [(1, .5*way, 0), (1, -.3*way, 0)]
    if way < 0:
        for pair in (feet, pitch, turn, knee):
            pair.reverse()
    return ready(hip=(0, -.8*way*(1-air), -5.6+2.4*air), torso=(20, -way*(7-3*air), 0), chest=(6, 0, 0), head=(-22, way*(6-2*air), 0),
                 lf=feet[0], rf=feet[1], feet=tuple(pitch), foot_yaw=tuple(turn), lknee=knee[0], rknee=knee[1],
                 left=(12, 10+1.6*air, 7+3*air), right=(12, -10-1.6*air, 7+3*air))


# Ball centre relative to the server, in model space.
CARRY_CENTER = (17, 0, 20)
CARRY = ready(torso=(4, 0, 0), chest=(0, 0, 0), head=(-4, 0, 0),
              left=(13, 3.6, 16.5), right=(13, -3.6, 16.5),
              hands=(0, -144, -16), fingers=.24, spread=3)
# Both palms turn eight degrees around the ball's forward axis.
REGRIP = pose(CARRY, left=(13, 4.052, 17.035), right=(13, -3.078, 16.033),
              lh=(-3.04, -136.35, -17.95), rh=(2.50, 151.72, 14.67))
READ = ready(hip=(-3, 0, -6), torso=(29, 0, 0), chest=(6, 0, 0), head=(-35, 0, 0),
             lf=(0, 10, -22.5), rf=(0, -10, -22.5),
             left=(10, 9, -1), right=(10, -9, -1), hands=(54, -23, -12), fingers=.23)
OPEN = pose(READ, hip=(-2, 0, -4), torso=(18, 0, 0), head=(-25, 0, 0),
            left=(10, 13, 6), right=(10, -13, 6), hands=(18, -52, -18))
ACK = ready(torso=(3, 0, 0), chest=(0, 0, 0), head=(-4, 0, 0),
            left=(3, 9, 6), right=(6, -8, 8))
PUMP = pose(ACK, right=(11, -8, 22), rh=(-61, 44, 8), rfingers=.95,
            chest=(6, 0, 13), head=(-6, 0, -16))


def fold(lane, side):
    # The contacted wrist rolls over first. Keep the other hand high.
    press = block_press(lane)
    changes = {}
    for sign, wrist, hand in ((1, "left", "lh"), (-1, "right", "rh")):
        hit = not side or sign == side
        changes[wrist] = (26, lane*5.5 + sign*(4.5 if hit else 6), 45 if hit else 47)
        changes[hand] = (-8 if hit else -41, sign*4-lane*5, -sign*12-lane*6)
    return pose(press, fingers=.12, spread=10, **changes)


def slide_clips(side):
    """Keep the chest open while the leading hip and hand arrest the slide."""
    label = "l" if side > 0 else "r"
    lead, trail = ("left", "right") if side > 0 else ("right", "left")
    def feet(plant, trailing):
        return dict(zip(("lf", "rf") if side > 0 else ("rf", "lf"), (plant, trailing)))

    reach = platform(ready(hip=(0, side*2, -14), torso=(32, -side*21, side*20),
                           chest=(8, 0, side*16), head=(-21, side*15, -side*12),
                           **feet((12, side*12, -22), (-10, -side*15, -20))), 30, side*48)
    brace = ready(hip=(0, side*3, -25.35), torso=(21, -side*32, side*10),
                  chest=(4, 0, -side*8), head=(-14, side*20, -side*8),
                  **feet((18, side*12, -22.5), (-9, -side*16, -22)),
                  **{lead: (6, side*19, -22.05), trail: (8, -side*15, 1)},
                  hands=(0, 0, 0), fingers=.1, spread=6)
    push = pose(brace, hip=(-1, side*2, -18), torso=(37, -side*18, 0),
                **feet((10, side*10, -22.5), (-10, -side*9, -21)),
                **{lead: (10, side*16, -22), trail: (15, -side*10, 3)})
    return (Clip("slide_"+label, .48, [(0, PASS), (.42, reach), (.64, reach), (1, brace)]),
            Clip("rise_"+label, .67, [(0, brace), (.28, push), (.68, LAND), (1, READY)]))


def chase_clips(side):
    """A trailing arm balances the single-hand save. On three, join and
    turn both arms back into court as the outside foot takes the weight.
    """
    label = "l" if side > 0 else "r"
    contact, lift = (PASS_LEFT, PASS_LEFT_LIFT) if side > 0 else (PASS_RIGHT, PASS_RIGHT_LIFT)
    def step(front, back):
        return dict(zip(("lf", "rf") if side > 0 else ("rf", "lf"), (front, back)))

    lead, trail = ("left", "right") if side > 0 else ("right", "left")
    stretch = ready(hip=(2, side*2, -7), torso=(26, -side*10, side*8),
                    chest=(8, 0, -side*16), head=(-27, side*6, side*12),
                    **step((12, side*8, -22), (-13, -side*6, -16)),
                    **{lead: (33, side*9, 10), trail: (-6, -side*16, 6)},
                    hands=(5, -148, -6), fingers=.58)
    scoop = pose(stretch, **{lead: (30, side*9, 19), trail: (-4, -side*14, 4)},
                 torso=(21, -side*8, side*8), head=(-33, side*4, -side*10))
    plant = pose(lift, **step((9, side*12, -22), (-11, -side*7, -17)))
    brake = pose(READ, **step((4, side*12, -22), (-7, -side*6, -21)),
                 chest=(6, 0, side*18), head=(-35, 0, side*25))
    return (Clip("save_"+label, .36, [(0, stretch), (1/3, scoop), (2/3, brake), (1, READY)], fps=9),
            Clip("runout_"+label, .36, [(0, contact), (1/3, plant), (2/3, brake), (1, READY)], fps=9))


def recovery_clips():
    recoil = pose(PASS_DEEP, joined=0, left=(22, 6, 2), right=(22, -6, 2),
                  hands=(8, -94, -10), fingers=.3, head=(-43, 0, 0))
    check = pose(recoil, left=(12, 12, -4), right=(12, -12, -4),
                 hands=(38, -35, -10), hip=(0, 0, -10))
    signal = pose(READ, hip=(-4, 0, -3), torso=(58, 0, 0), chest=(6, 0, 0), head=(-40, 0, 0),
                  left=(-8, 3, 4), right=(-8, -3, 4), lp=(-1, 1, 0), rp=(-1, -1, 0),
                  hands=(70, 4, -10), fingers=.75)
    # Low right/left palm tap, facing one another about 39 units apart.
    down = pose(check, right=(16, -2, -3), rh=(0, 176, 18), rfingers=.09, head=(-40, 0, 0))
    help_up = pose(READ, left=(16, 2, -1), lh=(0, 0, -18), lfingers=.09, head=(-10, 0, 0))
    # These poses change only on the engine's 100 ms blends. Store the
    # actual targets and leave the high-rate frame budget for the swings.
    return [*chase_clips(1), *chase_clips(-1),
            Clip("dig", .45, [(0, PASS_DEEP), (1/3, recoil), (2/3, check), (1, READ)], fps=7),
            Clip("yield", .3, [(0, recoil), (.5, check), (1, OPEN)], fps=7),
            Clip("signal", .2, [(0, signal), (1, pose(signal, rfingers=.36))], fps=5),
            Clip("kneel", .2, [(0, check), (1, down)], fps=5),
            Clip("assist", .2, [(0, READ), (1, help_up)], fps=5)]


def scramble_clips():
    # A retreating setter brakes on the right leg, lifts the left knee
    # and drives the platform up and back before turning to face the net.
    drive = platform(pose(BUMP_REACH, torso=(-10, 0, 0), head=(-24, 0, 0),
                          lf=(10, 6, -10), feet=(35, 0)), -78)
    opened = pose(BUMP_OPEN, hip=(0, 0, -1), torso=(-12, 0, 10), lf=(7, 6, -14),
                  left=(-4, 8, 45), right=(-4, -8, 45))
    yield Clip("chase_bump", .36, [(0, PASS), (1/3, drive), (2/3, opened), (1, READY)], fps=9, contact=0)
    # Each of these poses leads into the corresponding hand-braced rise.
    def kick(sign):
        lead, free = ("lf", "rf") if sign > 0 else ("rf", "lf")
        return pose(LAND_LEFT, hip=(0, sign*2, -9), torso=(22, -sign*22, sign*10),
                    chest=(6, 0, 0), head=(-20, sign*12, -sign*10),
                    left=(10, 16, -1), right=(10, -16, -1),
                    **{lead: (4, sign*7, -22.5), free: (17, -sign*10, -6)}, feet=(0, 0))
    yield Clip("balance", .1, [(0, kick(1)), (1, kick(-1))], fps=10)
    for label, lane in (("c", 0), ("l", 1), ("r", -1)):
        yield Clip("roof_"+label, .2, [(0, block_press(lane)), (.5, fold(lane, 0)),
                                      (1, BLOCK_RETRACT)], fps=10)


def clips():
    result = [Clip("ready", 1.2, [(0, READY),
                                 (.5, pose(READY, hip=(0, 0, -.7), chest=(3, 0, 0),
                                           left=(9.8, 8.9, 6.8), right=(9.8, -8.9, 6.8))),
                                 (1, READY)], True, fps=10)]
    for name in STRIDE:
        # The keys choose the elbows; every exported pose uses the exact stride.
        keys = [(i/8, gait(name, i/8)) for i in range(-1, 10)]
        result.append(Clip(name, .64, keys, True, note="Pace follows distance travelled.", fps=GAIT_POSES[name]/.64,
                           path=lambda t, state, name=name: gait(name, t) | {k: state[k] for k in ("lp", "rp")}))
    result += [
        Clip("split_step", .36, [(0, OPEN),
                                 (.4, pose(READY, hip=(0, 0, 1.2), lf=(0, 10, -20), rf=(0, -10, -20), feet=(18, 18))),
                                 (.7, READ), (1, OPEN)]),
        Clip("pass_load", .25, [(0, READY), (.52, PASS_GATHER), (1, PASS_LOW)],
             note="Sink into a wide stance; join the wrists low with long arms."),
        *(Clip("pass_swing"+name, .17, [(0, PASS_LOW), (1, contact)],
               note="Swing the locked platform up "+note) for name, contact, _, note in PASS_LANES),
        *(Clip("pass"+name, PASS_SECONDS, pass_follow(contact, lift), contact=0,
               note="Lift to shoulder height and hold the joined finish "+note)
          for name, contact, lift, note in PASS_LANES),
        Clip("set_load", .42, [(0, READY), (.42, SET_GATHER), (1, SET_WAIT)],
             note="Fold the forearms up past the chest over the last step; wait low with the hands above the forehead."),
        *(Clip("set_touch"+name, .17, [(0, SET_WAIT), (1, contact)], note="Soften the elbows and cradle the ball above the brow through contact "+note)
          for name, contact, _, note in SET_FEET),
        *(Clip("set"+name, SET_SECONDS, set_follow(contact, release), contact=0,
               note="Extend legs, arms and wrists; hold the reach, then fold the hands past the face "+note)
          for name, contact, release, note in SET_FEET),
        Clip("bump_set", PASS_SECONDS, [(0, PASS), (.18, BUMP_REACH), (.36, BUMP_OPEN), (.5, BUMP_OPEN), (.74, SET_FOLD), (.87, SET_TUCK), (1, READY)], contact=0,
             note="Carry the platform overhead for a forearm set, then open the arms high."),
        Clip("back_set", SET_SECONDS, set_follow(SET, pose(SET_RELEASE, torso=(-8, 0, 0), chest=(-14, 0, 0),
                                                           left=(-4, 5.2, 52), right=(-4, -5.2, 52),
                                                           hands=SET_BACK_ANGLES)), contact=0,
             note="From the same dish, open the chest and push up behind the head."),
        Clip("jump_set", .46, [(0, SET),
                               (.24, pose(SET_RELEASE, lf=(-3, 4.2, -18.5), rf=(-3, -4.2, -18.5), feet=(26, 26))),
                               (.55, SET_RELEASE), (1, LAND)], contact=0,
             note="Extend from the dish in the air and soften the knees for landing."),
        Clip("approach", APPROACH_SECONDS, [(0, READY), (FIRST_STEP, APPROACH_FIRST), (.24, APPROACH_STEP),
             (LONG_STEP, BACKSWING), (CLOSE_STEP, LOADED), (.78, DRIVE), (1, LIFT), (1.2, TAKEOFF)],
             fps=SMOOTH_FPS, arc=True, path=approach_feet,
             note="Left setup, long right brake, quick left close. Drive up from both feet behind the ball."),
        Clip("takeoff", TAKEOFF_SECONDS, [(0, LOADED), (TAKEOFF_DRIVE, pose(DRIVE, hip=(-.6, 0, 1.0), lf=(3.6, 5.6, -20.8), rf=(-1.0, -5.1, -20.8), feet=(28, 28))),
                                          (TAKEOFF_LIFT, TAKEOFF), (1, BOW), (1.8, DRAWN)], fps=SMOOTH_FPS, arc=True,
             note="Both arms sweep through and finish the lift, then the hitting elbow draws back."),
        Clip("attack_load", .25, [(-.4, TAKEOFF), (0, BOW), (1, DRAWN)],
             note="Bow and arrow: guide arm on the ball, elbow back below the shoulder, hand by the ear, legs trailing."),
        Clip("attack_swing", contact=1, **stroke(SPIKE, -SWING_SECONDS, 0) | dict(fps=80),
             note="Hips and trunk turn first, the elbow leads past the ear, and the long arm meets the ball at eleven o'clock."),
        Clip("spike", contact=0, **stroke(SPIKE, 0, ATTACK_SECONDS),
             note="Drive through the ball and snap the wrist; the arm crosses to the left hip while both legs hang long."),
        Clip("roll", contact=0, **stroke(HIT + [(.144, pose(SNAP, torso=(5, -2, 8), chest=(4, 0, 8), head=(-14, 2, -14), right=(19.5, -2.0, 37.0),
                                                            rh=(-18, 12, 16), aim=AIM_DRAWN)),
                                                (.36, pose(SNAP, hip=(0, 0, 2.0), torso=(8, 0, 6), chest=(4, 0, 6), head=(-14, 0, -10), right=(15.0, -3.0, 19.0), rh=(10, 12, 12),
                                                           lf=(1.5, 5.0, -21.6), rf=(-1.0, -5.0, -21.4), feet=(20, 20), aim=AIM_DRAWN))],
                                         0, .36, (.02, .13)),
             note="The same reach with a softer push over the ball; lands on both feet."),
        Clip("cut", contact=0, **stroke(HIT + [(.15, pose(FOLLOW, hip=(1.0, 0, 3.2), torso=(12, -4, 24), chest=(8, -6, 20), right=(20.0, 13.0, 23.0), rh=(10, 42, 38))),
                                               (.36, pose(HANG, torso=(13, -2, 24), chest=(10, -2, 20))), (.5, DESCEND)],
                                        0, ATTACK_SECONDS, (.02, .12))),
        Clip("jump_serve", contact=1, **stroke([(t-JUMP_TOSS_SECONDS, state) for t, state in (
                (0, CARRY), (.06, JUMP_TOSS), (PALM_RELEASE, JUMP_RELEASE),
                (JUMP_LOAD, pose(JUMP_RELEASE, hip=(-1.4, 0, -7.0), left=(-7.5, 12.0, 3.0), lh=(118, 0, 0), right=(14.2, -3.4, 35.0), rh=(10, 150, 4))),
                (.16, pose(DRIVE, hip=(-.4, 0, 1.4), torso=(7, 0, -6), left=(13.0, 10.0, 12.0), lp=(-.2, 1, -.6), lh=(20, -10, 0), right=(11.0, -4.6, 43.5), rh=(-60, 60, 2),
                           lf=(3.0, 5.4, -20.8), rf=(-1.6, -5.1, -20.8), feet=(28, 28))),
                (.2, pose(TAKEOFF, left=(20.0, 6.4, 32.0), right=(3.0, -7.6, 46.0), lp=(0, 1, -.6), lh=(-40, -14, 2))), (.25, BOW))] + SPIKE,
                -JUMP_TOSS_SECONDS, 0),
             note="Right-hand toss off loaded legs, then the attack's own lift, bow and swing."),
        Clip("float_load", FLOAT_TOSS_SECONDS, [(0, CARRY), (PALM_RELEASE/FLOAT_TOSS_SECONDS, FLOAT_TOSS), (.5, FLOAT), (.76, FLOAT_DRIVE), (1, FLOAT_CONTACT), (1.23, FLOAT_STOP)],
             fps=SMOOTH_FPS, note="Left-hand toss, elbow leads up, firm right palm meets the ball."),
        Clip("float_serve", .45, [(-.24, FLOAT_DRIVE), (0, FLOAT_CONTACT), (.23, FLOAT_STOP), (.46, FLOAT_STOP), (1, READY)], contact=0,
             fps=SMOOTH_FPS, note="Stop the palm behind the ball before lowering the arm."),
        Clip("attack_land", .5, [(0, LAND_LEFT), (.2, pose(LAND_LEFT, hip=(-1.2, .6, -5.8), rf=(3.4, -5.6, -22.5), feet=(0, 0))),
                                 (.55, LAND_CLOSE), (1, READY)],
             note="Land almost together, left foot first, and sink through both knees."),
        Clip("poke", .34, [(0, pose(SERVE_HIT, rfingers=.95)),
                           (.35, pose(SERVE_HIT, right=(18.5, -2.0, 41.5), rfingers=.95)),
                           (1, READY)], contact=0,
             note="Closed knuckles for a beach pokey; no open-finger tip."),
        Clip("block_load", .28, [(0, READY), (.45, BLOCK_SIT), (1, BLOCK_GUARD)]),
        *(Clip(name, .62, [(0, BLOCK_GUARD), (.22, BLOCK), (.47, block_press(lane)),
                           (.72, block_press(lane)), (.84, BLOCK), (.94, BLOCK_RETRACT), (1, LAND)], contact=.47,
               note="Reach straight up, press over the tape with spread fingers, then retract before landing.")
          for name, lane in (("block_pike", 0), ("block_l", 1), ("block_r", -1))),
        Clip("peel", .55, [(0, pose(READY, left=(9.5, 8.0, 28.0), right=(9.5, -8.0, 28.0), hands=(-50, -8, 0))),
                           (.45, ready(torso=(12, 0, 22), chest=(6, 0, 14), lf=(-8, 6, -22.5), rf=(6, -6, -21), foot_yaw=(24, -10))),
                           (1, PASS)], note="Drop off the net into a defensive platform."),
        Clip("dive", .48, [(0, PASS), (.28, pose(PRONE, hip=(-1, 0, -8), torso=(50, 0, 0), chest=(-8, 0, 0))), (.48, platform(PRONE, 31)), (.85, platform(PRONE, 31)), (1, PRONE)]),
        Clip("pancake", .48, [(0, PASS), (.45, PRONE),
                              (.7, pose(PRONE, left=(32, 6, -21), right=(27, -8, -16), lh=(4, 0, 0), rh=(18, 25, 0), lfingers=0, rfingers=.3)),
                              (1, PRONE)], contact=.7),
        Clip("getup", .67, [(0, PRONE),
            (.31, pose(PRONE, hip=(-1, 0, -17), torso=(58, 0, 0), chest=(-10, 0, 0),
                       left=(16, 9, -22.1), right=(16, -9, -22.1), hands=(0, 0, 0),
                       lf=(5, 7, -22.5), rf=(-14, -5, -18), feet=(0, 28), fingers=.09)),
            (.52, pose(LAND, hip=(-1, 0, -14), torso=(36, 0, 0), head=(-31, 0, 0),
                       left=(14, 8, -10), right=(14, -8, -10),
                       lf=(9, 7, -22.5), rf=(-9, -6, -20), feet=(0, 22))),
            (.74, LAND), (1, READY)]),
        Clip("land", .3, [(0, TAKEOFF), (.45, LAND), (1, READY)]),
        Clip("carry", .1, [(0, CARRY), (.5, REGRIP), (1, CARRY)]),
        Clip("receive_read", .55, [(0, READ), (.45, READ), (1, OPEN)]),
        *(Clip("fold_"+lane_name+"_"+hand, .25,
               [(0, block_press(lane)), (.32, fold(lane, side)), (.55, fold(lane, side)),
                (.8, BLOCK), (1, BLOCK_RETRACT)])
          for lane_name, lane in (("c", 0), ("l", 1), ("r", -1))
          for hand, side in (("l", 1), ("r", -1))),
        Clip("ack", .6, [(0, ACK), (.45, pose(ACK, head=(12, 0, 0))), (1, ACK)], fps=10),
        Clip("pump", .65, [(0, ACK), (.32, PUMP), (.62, pose(PUMP, right=(7, -9, 12))), (1, ACK)], fps=12),
        *(Clip("slap_"+label, .55, [(0, ACK), (.45, touch), (.58, touch), (1, ACK)])
          for label, touch in (("up", pose(ACK, right=(16, -2, 10), rh=(0, 176, 20), rfingers=.08)),
                               ("down", pose(ACK, left=(16, 2, 12), lh=(0, 0, -20), lfingers=.08)))),
        *slide_clips(1), *slide_clips(-1), *recovery_clips(), *scramble_clips(),
    ]
    start = 0
    for clip in result:
        clip.start = start
        start += clip.count
    return result


CLIPS = clips()
FRAME_COUNT = sum(c.count for c in CLIPS)


# Clips the game follows on every server step. They must stay side by side.
SMOOTH_STROKES = ("approach", "takeoff", "attack_load", "attack_swing", "spike", "roll", "cut",
                  "jump_serve", "float_load", "float_serve")


def release_pose(clip):
    return round(PALM_RELEASE/clip.seconds*(clip.count-1))


def animation_manifest():
    return dict(schema="beachvolley.animations.v1", fps=FPS, frames=FRAME_COUNT,
        axes="X forward, Y athlete left, Z up; soles -24; entity motion owns translation",
        reference="Anders Mol / Christian Sørum: Norway kit, athletic silhouette, full mirrored sun shield",
        clips=[dict(name=c.name, start=c.start, count=c.count, seconds=c.seconds, loop=c.loop,
                    contact=c.contact, note=c.note) for c in CLIPS])


def qc_constants():
    lines = ["// SPDX-License-Identifier: GPL-2.0-or-later", "// Generated by player_assets.py; do not hand-edit frame ranges.",
             f"float BV_ANIM_FPS = {FPS};", f"float BV_ANIM_FRAMES = {FRAME_COUNT};",
             f"const float BV_CARRY_FORWARD = {CARRY_CENTER[0]};",
             f"const float BV_CARRY_HEIGHT = {CARRY_CENTER[2]};"]
    for name, distance in STRIDE.items():
        lines.append(f"const float BV_STRIDE_{name.upper()} = {distance};")
    for c in CLIPS:
        prefix = "BV_ANIM_"+c.name.upper()
        lines += [f"float {prefix} = {c.start};", f"float {prefix}_COUNT = {c.count};"]
    smooth = [c for c in CLIPS if c.name in SMOOTH_STROKES]
    assert [c.name for c in smooth] == list(SMOOTH_STROKES) and smooth[-1].start-smooth[0].start == sum(c.count for c in smooth[:-1])
    lines += ["// These neighbouring clips have a pose for every server step.",
              f"const float BV_ANIM_SMOOTH = {smooth[0].start};",
              f"const float BV_ANIM_SMOOTH_END = {smooth[-1].start+smooth[-1].count};",
              "// Pose at which each palm lets go of the toss.",
              *(f"const float BV_{c.name.upper()}_RELEASE = {release_pose(c)};" for c in CLIPS if c.name in ("float_load", "jump_serve")),
              "// Setup, braking heel and two-foot plant on the approach clock.",
              f"const float BV_ATTACK_APPROACH = {APPROACH_SECONDS};",
              f"const float BV_APPROACH_FIRST = {FIRST_STEP:.7f};",
              f"const float BV_APPROACH_LONG = {LONG_STEP:.7f};",
              f"const float BV_APPROACH_CLOSE = {CLOSE_STEP:.7f};",
              "// Where the approach hands its arm swing to the takeoff.",
              f"const float BV_TAKEOFF_DRIVE = {TAKEOFF_DRIVE};", f"const float BV_TAKEOFF_LIFT = {TAKEOFF_LIFT};",
              f"const float BV_JUMP_SERVE_LOAD = {JUMP_LOAD/JUMP_TOSS_SECONDS:.4f};",
              f"const float BV_JUMP_SERVE_DRAWN = {1-SWING_SECONDS/JUMP_TOSS_SECONDS:.4f};"]
    lines += ["// Extra first-person wrist-away variant; body uses CUT.",
              f"float BV_VIEW_ANIM_CUT_AWAY = {FRAME_COUNT};"]
    return "\n".join(lines)+"\n"


def generate_players(game, reports=None):
    from athlete_model import generate_athlete
    from hand_assets import generate_hands
    report = generate_athlete(game, reports)
    generate_hands(game, reports)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("dist/beachvolley"), help="Game root (assets go under progs/)")
    parser.add_argument("--reports", type=Path, default=Path("build/model-quality"))
    parser.add_argument("--write-qc", action="store_true", help="Refresh the checked-in animation constants")
    args = parser.parse_args()
    if args.write_qc:
        (HERE / "src/animation_frames.qc").write_text(qc_constants())
    generate_players(args.output, args.reports)


if __name__ == "__main__":
    main()
