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
from dataclasses import dataclass
import importlib
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
FPS = 24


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


def ready(**changes):
    # Athletic FIVB beach ready stance: wide balanced base, knees bent, torso
    # hinged slightly forward, arms hanging low and poised in front of hips.
    state = dict(
        hip=(0, 0, -1.2), torso=(11, 0, 0), chest=(4, 0, 0), head=(-13, 0, 0),
        left=(9.5, 8.8, 6.2), right=(9.5, -8.8, 6.2), lp=(1, 1, -1), rp=(1, -1, -1),
        lf=(2.5, 6.0, -22.5), rf=(-2.5, -6.0, -22.5), feet=(0, 0), foot_yaw=(12, -12),
        lknee=(1, .28, 0), rknee=(1, -.28, 0),
        elbows=0, spread=0, dish=0, thumb_fan=0, joined=0, platform_arc=(0, 0, 0), hands=(22, -30, -8), lh=(22, -30, -8), rh=(22, 30, 8),
        fingers=.34, lfingers=.34, rfingers=.34)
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
# Bow and arrow: the left arm aims at the ball while the right elbow draws back at
# shoulder height, the chest opens and arches, and both heels tuck up behind.
BOW = pose(TAKEOFF, hip=(1.2, 0, 4.0), torso=(-9, 0, -16), chest=(-15, -2, -26), head=(4, 2, 38),
           left=(14.4, 3.4, 44.0), right=(-9.1, -10.6, 38.0), lp=(.2, 1, -.2), rp=(-1, -.35, -.1), elbows=1,
           lf=(-14.0, 4.4, -11.5), rf=(-16.4, -4.8, -8.0), feet=(48, 52),
           lh=(-52, -20, 6), rh=(-78, 20, 12), lfingers=.14, rfingers=.13, spread=3)
# Hips and chest turn first: the elbow leads up past the ear with the hand still behind.
WHIP = pose(BOW, torso=(-3, -3, -4), chest=(-6, -6, -4), head=(-4, 3, 8),
            left=(11.5, 6.4, 24.0), right=(-15.5, -9.8, 40.5), lp=(0, 1, -1), rp=(1, -.5, 1), elbows=.4,
            lf=(-7.6, 4.4, -17.5), rf=(-10.0, -4.6, -15.5), feet=(42, 44),
            lh=(-20, -30, 10), rh=(-151, 10, 0), lfingers=.34, rfingers=.06, spread=4)
STRIKE = pose(WHIP, hip=(.4, 0, 4.0), torso=(4, -6, 8), chest=(8, -8, 12), head=(-12, 6, -16),
              left=(7.6, 6.6, 17.5), right=(12.8, -3.6, 53.0), lp=(-.6, 1, -.4), rp=(.2, -1, 0), elbows=0,
              lf=(-.5, 4.4, -20.8), rf=(-4.2, -4.4, -20.0), feet=(36, 38),
              lh=(4, -46, -20), rh=(-78, 2, 2), lfingers=.45, rfingers=.05, spread=2)
# The trunk folds and keeps turning, so the arm crosses to the left hip and the
# right leg swings through in front, ready to land on the left foot.
SNAP = pose(STRIKE, hip=(.2, 0, 3.6), torso=(12, -3, 15), chest=(13, 0, 17), head=(-20, 2, -26),
            left=(5.6, 9.6, 16.0), right=(23.5, -.5, 39.0),
            lf=(-2.0, 4.2, -20.8), rf=(3.5, -4.4, -18.6), feet=(30, 30), rh=(18, 8, 8), rfingers=.22, spread=0)
FOLLOW = pose(SNAP, hip=(-.6, 0, 2.8), torso=(18, 0, 24), chest=(14, 2, 20), head=(-26, -2, -36),
              left=(1.5, 11.4, 14.5), right=(9.4, 10.4, 12.0), rp=(.4, -.8, -.4),
              lf=(-2.6, 3.6, -21.2), rf=(12.5, -4.4, -14.0), feet=(22, 16), rh=(58, 30, 46), rfingers=.28)
KICK = pose(FOLLOW, hip=(-1.2, 0, 1.6), torso=(15, 0, 24), left=(2.5, 12.0, 11.0), right=(8.0, 10.0, 8.5),
            lf=(-.8, 2.8, -21.6), rf=(17.5, -5.0, -9.5), feet=(12, 6))
LAND_LEFT = pose(KICK, hip=(-1.4, .8, -3.4), torso=(18, 0, 20), chest=(10, 0, 14), head=(-24, 0, -28),
                 lf=(-.4, 2.4, -22.5), rf=(17.0, -5.4, -11.0), feet=(0, 4), foot_yaw=(4, -10))
LAND_CLOSE = pose(LAND_LEFT, hip=(-.4, 0, -5.8), torso=(17, 0, 8), chest=(7, 0, 5), head=(-20, 0, -10),
                  left=(6.5, 11.0, 8.5), right=(10.0, -2.0, 9.0), rp=(1, -1, -1),
                  lf=(-1.0, 4.6, -22.5), rf=(8.5, -6.0, -22.0), feet=(0, 0), lh=(20, -34, -8), rh=(30, 20, 20))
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
                   left=(17, 2.5, 32), right=(-5, -10, 35), lp=(0, 1, -1), rp=(-1, -2, 0),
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
# Topspin: the hitting hand sends the ball ahead before both arms sweep back.
JUMP_TOSS = ready(hip=(1, 0, -3), torso=(13, 0, 6), chest=(4, 0, 8), head=(-32, 0, -11),
                  left=(5, 10, 11), right=(14.5, -3, 23.5), rh=(12, 166, 6), rfingers=.16,
                  lf=(6, 5, -22.5), rf=(-6, -5, -21), feet=(0, 18))
JUMP_RELEASE = pose(JUMP_TOSS, torso=(5, 0, 4), head=(-33, 0, -11), left=(-7, 11, 8),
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
APPROACH_SECONDS, TAKEOFF_SECONDS, ATTACK_SECONDS = .6, .24, .5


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

    @property
    def count(self):
        return max(2, round(self.seconds*FPS) + (0 if self.loop else 1))

    def sample(self, t):
        t = max(0, min(1, t))
        for (ta, a), (tb, b) in zip(self.keys, self.keys[1:]):
            if t <= tb:
                return {k: mix(a[k], b[k], smooth((t-ta)/(tb-ta))) for k in a}
        return self.keys[-1][1]


# Travel per complete stride. The stance foot cancels entity translation
# for the first third of its cycle. The other foot swings through.
STRIDE = {"run": 60, "backpedal": 48, "shuffle_l": 48, "shuffle_r": 48}


def foot_cycle(t, stride):
    t %= 1
    half = stride/6
    if t <= 1/3:
        return half - t*stride, 0
    swing = (t-1/3)*1.5
    return half*(2*smooth(swing)-1), math.sin(math.pi*swing)**2


def gait(name, t):
    lateral = {"shuffle_l": 1, "shuffle_r": -1}.get(name, 0)
    direction = -1 if name == "backpedal" else 1
    a, up = foot_cycle(t, STRIDE[name])
    b, down = foot_cycle(t+.5, STRIDE[name])
    if lateral:
        return ready(hip=(0, 0, -4+.8*(up+down)), torso=(16, -lateral*4, 0),
                     head=(-18, lateral*4, 0),
                     lf=(1, 11+lateral*a, -22.5+4*up), rf=(-1, -11+lateral*b, -22.5+4*down),
                     left=(11, 10, 9+down), right=(11, -10, 9+up))
    swing = direction*(a-b)*.5
    lean = 14 if direction > 0 else 5
    return ready(hip=(0, 0, -2.3+1.2*(up+down)), torso=(lean, 0, swing*.5),
                 chest=(6, 0, -1.6*swing), head=(-lean-4, 0, 1.1*swing),
                 lf=(direction*a, 5.4, -22.5+6*up), rf=(direction*b, -5.4, -22.5+6*down),
                 feet=(18*up, 18*down), left=(5-swing, 8.6, 12+max(0, -swing)*.45),
                 right=(5+swing, -8.6, 12+max(0, swing)*.45), fingers=.42)


# Ball centre relative to the server, in model space.
CARRY_CENTER = (17, 0, 20)
CARRY = ready(torso=(4, 0, 0), chest=(0, 0, 0), head=(-4, 0, 0),
              left=(13, 3.6, 16.5), right=(13, -3.6, 16.5),
              hands=(0, -144, -16), fingers=.24, spread=3)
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
        hit = sign == side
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


def clips():
    result = [Clip("ready", 1.2, [(0, READY),
                                 (.5, pose(READY, hip=(0, 0, -.7), chest=(3, 0, 0),
                                           left=(9.8, 8.9, 6.8), right=(9.8, -8.9, 6.8))),
                                 (1, READY)], True)]
    for name in STRIDE:
        keys = [(i/15, gait(name, i/15)) for i in range(16)]
        result.append(Clip(name, .64, keys, True, note="Pace follows distance travelled."))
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
        Clip("approach", APPROACH_SECONDS, [(0, READY), (.2, APPROACH_STEP), (.4, BACKSWING), (.55, LOADED), (.78, DRIVE), (1, LIFT)],
             note="Long right step with both arms straight back, quick left close, then both arms drive up as the legs extend."),
        Clip("takeoff", TAKEOFF_SECONDS, [(0, pose(DRIVE, hip=(.2, 0, 3.6), torso=(8, 0, -8), left=(12.5, 7.0, 11.0), right=(11.5, -7.6, 9.5), lf=LIFT["lf"], rf=LIFT["rf"], feet=LIFT["feet"])),
                                          (.3, TAKEOFF), (1, BOW)],
             note="Both arms finish the lift, then the hitting elbow draws back."),
        Clip("attack_load", .25, [(0, BOW), (1, pose(BOW, chest=(-17, -2, -29), right=(-10.7, -10.3, 38.7), lf=(-13.5, 4.4, -13.5), rf=(-16.0, -4.6, -11.0)))],
             note="Bow and arrow: guide arm on the ball, hitting elbow high and back, chest open, heels tucked."),
        Clip("attack_swing", .17, [(0, BOW), (.5, WHIP), (1, STRIKE)], contact=1,
             note="Trunk turns first, the elbow leads past the ear, and the arm arrives with the ball."),
        Clip("spike", ATTACK_SECONDS, [(0, STRIKE), (1/6, SNAP), (.42, FOLLOW), (.72, KICK), (1, KICK)], contact=0,
             note="Wrist snap and trunk fold; the arm crosses to the left hip as the right leg swings through."),
        Clip("attack_land", .5, [(0, LAND_LEFT), (.2, pose(LAND_LEFT, hip=(-1.2, .6, -5.4), rf=(15.0, -5.6, -14.5))),
                                 (.55, LAND_CLOSE), (1, READY)],
             note="Land on the left foot with the right leg still in front, then step down."),
        Clip("roll", .36, [(0, pose(STRIKE, chest=(4, -4, 8), right=(12.0, -3.4, 51.5), rh=(-40, 8, 6), rfingers=.26)),
                           (.4, pose(SNAP, torso=(5, -2, 8), chest=(4, 0, 8), head=(-10, 2, -14), right=(19.5, -2.0, 37.0), rh=(-18, 12, 16),
                                     rf=(-1.5, -4.4, -20.0))),
                           (1, pose(SNAP, hip=(0, 0, 2.0), torso=(8, 0, 6), chest=(4, 0, 6), head=(-14, 0, -10), right=(15.0, -3.0, 19.0), rh=(10, 12, 12),
                                    lf=(1.5, 5.0, -21.6), rf=(-1.0, -5.0, -21.4), feet=(20, 20)))], contact=0,
             note="A softer, taller swing that lands on both feet."),
        Clip("cut", ATTACK_SECONDS, [(0, pose(STRIKE, torso=(5, -8, 14), chest=(6, -10, 18), right=(14.0, 3.0, 50.5), rh=(-60, 28, 22))),
                                     (.3, pose(FOLLOW, torso=(12, -4, 24), chest=(8, -6, 20), right=(15.5, 12.0, 21.0), rh=(10, 42, 38),
                                               rf=(6.0, -4.4, -17.0))),
                                     (.72, pose(KICK, torso=(13, -2, 24), chest=(10, -2, 20))), (1, KICK)], contact=0),
        Clip("poke", .34, [(0, pose(SERVE_HIT, rfingers=.95)),
                           (.35, pose(SERVE_HIT, right=(18.5, -2.0, 41.5), rfingers=.95)),
                           (1, READY)], contact=0,
             note="Closed knuckles for a beach pokey; no open-finger tip."),
        Clip("float_load", .40, [(0, CARRY), (.3, FLOAT_TOSS), (.55, FLOAT), (.8, FLOAT_DRIVE), (1, FLOAT_CONTACT)],
             note="Left-hand toss, elbow leads up, firm right palm meets the ball."),
        Clip("float_serve", .45, [(0, FLOAT_CONTACT), (.23, FLOAT_STOP), (.46, FLOAT_STOP), (1, READY)], contact=0,
             note="Stop the palm behind the ball before lowering the arm."),
        Clip("jump_serve", .75, [(0, CARRY), (.06, JUMP_TOSS), (.12, JUMP_RELEASE), (.27, APPROACH_STEP), (.4, BACKSWING),
                                 (.47, LOADED), (.6, TAKEOFF), (.8, BOW), (.92, WHIP), (1, STRIKE)], contact=1,
             note="Right-hand toss ahead of the step-close, two-arm lift and topspin swing."),
        Clip("block_load", .28, [(0, READY), (.45, BLOCK_SIT), (1, BLOCK_GUARD)]),
        *(Clip(name, .62, [(0, BLOCK_GUARD), (.22, BLOCK), (.47, block_press(lane)),
                           (.72, block_press(lane)), (.84, BLOCK), (.94, BLOCK_RETRACT), (1, LAND)], contact=.47,
               note="Reach straight up, press over the tape with spread fingers, then retract before landing.")
          for name, lane in (("block_pike", 0), ("block_l", 1), ("block_r", -1))),
        Clip("peel", .55, [(0, pose(READY, left=(9.5, 8.0, 28.0), right=(9.5, -8.0, 28.0), hands=(-50, -8, 0))),
                           (.45, ready(torso=(12, 0, 22), chest=(6, 0, 14), lf=(-8, 6, -22.5), rf=(6, -6, -21), foot_yaw=(24, -10))),
                           (1, PASS)], note="Drop off the net into a defensive platform."),
        Clip("dive", .48, [(0, PASS), (.28, pose(PRONE, hip=(-1, 0, -8), torso=(50, 0, 0), chest=(-8, 0, 0))), (.65, PRONE), (1, PRONE)]),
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
        Clip("carry", .1, [(0, CARRY), (1, CARRY)]),
        Clip("receive_read", .55, [(0, READ), (.45, READ), (1, OPEN)]),
        *(Clip("fold_"+lane_name+"_"+hand, .25,
               [(0, block_press(lane)), (.32, fold(lane, side)), (.55, fold(lane, side)),
                (.8, BLOCK), (1, BLOCK_RETRACT)])
          for lane_name, lane in (("c", 0), ("l", 1), ("r", -1))
          for hand, side in (("l", 1), ("r", -1))),
        Clip("ack", .6, [(0, ACK), (.45, pose(ACK, head=(12, 0, 0))), (1, ACK)]),
        Clip("pump", .65, [(0, ACK), (.32, PUMP), (.62, pose(PUMP, right=(7, -9, 12))), (1, ACK)]),
        *(Clip("slap_"+label, .55, [(0, ACK), (.45, touch), (.58, touch), (1, ACK)])
          for label, touch in (("up", pose(ACK, right=(16, -2, 10), rh=(0, 176, 20), rfingers=.08)),
                               ("down", pose(ACK, left=(16, 2, 12), lh=(0, 0, -20), lfingers=.08)))),
        *slide_clips(1), *slide_clips(-1),
    ]
    start = 0
    for clip in result:
        clip.start = start
        start += clip.count
    return result


CLIPS = clips()
FRAME_COUNT = sum(c.count for c in CLIPS)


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
