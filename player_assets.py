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
        hands=(22, -30, -8), lh=(22, -30, -8), rh=(22, 30, 8),
        fingers=.34, lfingers=.34, rfingers=.34)
    state.update(changes)
    return _sync_hands(state, changes)


def pose(base, **changes):
    result = dict(base)
    result.update(changes)
    return _sync_hands(result, changes)


READY = ready()
PASS = ready(hip=(0, 0, -4.2), torso=(18, 0, 0), chest=(8, 0, 0), head=(-22, 0, 0),
             left=(20.5, 1.35, 10.2), right=(20.5, -1.35, 10.2),
             lp=(0, 1, -1), rp=(0, -1, -1),
             lf=(4.2, 6.4, -22.5), rf=(-3.8, -6.4, -22.5), foot_yaw=(15, -18),
             hands=(42, -74, -6), fingers=.88)
SET = ready(hip=(0, 0, -2.8), torso=(-1, 0, 0), chest=(-5, 0, 0), head=(-8, 0, 0),
            left=(7.8, 4.0, 34.5), right=(7.8, -4.0, 34.5),
            lp=(0, 1, 0), rp=(0, -1, 0),
            lf=(-2.5, 5.4, -22.5), rf=(4.4, -5.4, -22.5), foot_yaw=(10, -12),
            hands=(-62, -14, -18), fingers=.48)
SET_RELEASE = pose(SET, hip=(0, 0, 1.0), torso=(-2, 0, 0), chest=(-8, 0, 0),
                   left=(11.5, 4.6, 44.0), right=(11.5, -4.6, 44.0),
                   feet=(16, 16), hands=(-68, -6, -12), fingers=.06)
BACKSWING = ready(hip=(-1.2, 0, -6.8), torso=(24, 0, 0), chest=(9, 0, 0), head=(-24, 0, 0),
                  left=(-16, 9.6, 8.2), right=(-16, -9.6, 8.2),
                  lf=(5.8, 5.4, -22.5), rf=(-5.2, -5.4, -22.5), foot_yaw=(12, -16),
                  hands=(28, -12, 0), fingers=.24)
TAKEOFF = ready(hip=(0, 0, .5), torso=(-4, 0, -8), chest=(-5, 0, -8), head=(2, 0, 12),
                left=(5, 7.8, 42.0), right=(-2, -8.8, 42.5),
                lp=(1, 1, 0), rp=(-1, -1, 0),
                lf=(-4.5, 4.2, -20.5), rf=(-6.5, -4.2, -19.5), feet=(28, 30),
                hands=(-64, -8, 0), fingers=.12)
BOW = pose(TAKEOFF, torso=(-6, 0, -12), chest=(-10, -4, -22), head=(8, 2, 28),
           left=(12.5, 6.8, 42.5), right=(-7.8, -8.6, 36.8),
           lp=(1, 1, 0), rp=(-1, -2, 0),
           lf=(-9.5, 4.2, -17.5), rf=(-12.5, -4.2, -15.5), feet=(34, 36),
           lh=(-56, -10, 10), rh=(-76, 12, -16), lfingers=.14, rfingers=.10)
STRIKE = pose(BOW, torso=(6, 0, 8), chest=(11, 4, 15), head=(-10, -2, -19),
              left=(8.0, 9.8, 19.0), right=(14.0, -2.5, 49.0),
              rp=(-1, -1, 0),
              lf=(3.0, 4.4, -20.5), rf=(-3.5, -4.4, -19.5), feet=(22, 24),
              lh=(18, -28, 12), rh=(-54, 6, 4), lfingers=.40, rfingers=.05)
FOLLOW = pose(STRIKE, torso=(14, 0, 18), chest=(10, 4, 16), head=(-16, -2, -28),
              left=(8.5, 8.2, 16.5), right=(15.5, 6.5, 17.5),
              lf=(4.0, 5.0, -22.0), rf=(-2.0, -5.0, -22.0), feet=(8, 10),
              lh=(20, -25, 8), rh=(28, 22, 32), lfingers=.35, rfingers=.22)
LAND = ready(hip=(0, 0, -6.0), torso=(16, 0, 0), chest=(6, 0, 0), head=(-18, 0, 0),
             left=(9.5, 9.2, 13.0), right=(9.5, -9.2, 13.0),
             lf=(3.0, 5.8, -22.5), rf=(-2.0, -5.8, -22.5), foot_yaw=(15, -15),
             hands=(22, -28, -6), fingers=.30)
BLOCK = ready(hip=(0, 0, 0), torso=(6, 0, 0), chest=(3, 0, 0), head=(-8, 0, 0),
              left=(10.5, 7.6, 46.5), right=(10.5, -7.6, 46.5),
              lp=(1, 1, 0), rp=(1, -1, 0), hands=(-80, -8, -4), fingers=0,
              lf=(7.5, 4.8, -20.0), rf=(7.5, -4.8, -20.0), feet=(26, 26))
PIKE = pose(BLOCK, hip=(-2.2, 0, 0), torso=(13, 0, 0), chest=(9, 0, 0), head=(-16, 0, 0),
            left=(17.0, 7.4, 45.0), right=(17.0, -7.4, 45.0),
            lf=(17.5, 4.8, -14.0), rf=(17.5, -4.8, -14.0), feet=(28, 28))
PRONE = ready(hip=(-1, 0, -12), torso=(76, 0, 0), chest=(-16, 0, 0), head=(-32, 0, 0),
              left=(31.5, 2.4, -15), right=(31.5, -2.4, -15),
              lp=(0, 1, 0), rp=(0, -1, 0), lf=(-18, 5, -15), rf=(-18, -5, -15),
              feet=(35, 35), hands=(18, -45, 0), fingers=.35)
FLOAT = ready(hip=(0, 0, -.6), torso=(-4, 0, -10), chest=(-6, 0, -14), head=(6, 0, 20),
              left=(14.5, 5.5, 36.5), right=(-6.5, -7.2, 37.5),
              lp=(1, 1, 0), rp=(-1, -2, 0),
              lf=(5.0, 5.0, -22.5), rf=(-5.5, -5.2, -22.5), foot_yaw=(8, -22),
              lh=(-18, 165, 10), rh=(-84, 4, -8), lfingers=.12, rfingers=.05)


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


def clips():
    result = [Clip("ready", 1.2, [(0, READY),
                                 (.5, pose(READY, hip=(0, 0, -.7), chest=(3, 0, 0),
                                           left=(9.8, 8.9, 6.8), right=(9.8, -8.9, 6.8))),
                                 (1, READY)], True)]
    for name, lateral, backward in (("run", 0, False), ("shuffle_l", 1, False),
                                     ("shuffle_r", -1, False), ("backpedal", 0, True)):
        keys = []
        for i in range(5):
            t = i/4
            phase = t*math.tau
            step = math.cos(phase)*(7.2 if not lateral else 6.2)
            lift_l, lift_r = max(0, math.sin(phase))*4.6, max(0, -math.sin(phase))*4.6
            x = -1 if backward else 1
            # Natural hip-shoulder counter-rotation and bent-arm athletic pump.
            twist = (-step*1.6 if not lateral else lateral*step*.5)
            # Heel strike dorsiflexion vs toe-off plantarflexion.
            pitch_l = -10*max(0, math.cos(phase)) + 24*max(0, -math.sin(phase)) if not lateral else 4
            pitch_r = -10*max(0, -math.cos(phase)) + 24*max(0, math.sin(phase)) if not lateral else 4
            if lateral:
                arm_l = (9.5, 9.0+lateral*1.4, 7.6)
                arm_r = (9.5, -9.0+lateral*1.4, 7.6)
                torso_a = (15, -lateral*4, 0)
                chest_a = (6, 0, twist)
            else:
                arm_l = (4.5-x*step*1.15, 8.6, 12.0+max(0, -x*step)*.45)
                arm_r = (4.5+x*step*1.15, -8.6, 12.0+max(0, x*step)*.45)
                torso_a = (14 if not backward else 4, 0, -twist*.35)
                chest_a = (6 if not backward else 2, 0, twist)
            state = ready(
                hip=(0, 0, -1.8+abs(math.sin(phase))*1.0), torso=torso_a, chest=chest_a,
                head=(-torso_a[0]-chest_a[0]+2, 0, -torso_a[2]-chest_a[2]),
                lf=(x*step if not lateral else 0, 5.4+lateral*step, -22.5+lift_l),
                rf=(-x*step if not lateral else 0, -5.4-lateral*step, -22.5+lift_r),
                feet=(pitch_l, pitch_r),
                foot_yaw=(12 if not lateral else 16, -12 if not lateral else -16),
                left=arm_l, right=arm_r, fingers=.42)
            keys.append((t, state))
        result.append(Clip(name, .64, keys, True, note="In-place; pace follows horizontal travel."))
    result += [
        Clip("split_step", .36, [(0, READY),
                                 (.4, pose(READY, hip=(0, 0, 1.2), lf=(0, 7.2, -20.5), rf=(0, -7.2, -20.5), feet=(18, 18))),
                                 (.7, LAND), (1, READY)]),
        Clip("pass_load", .25, [(0, READY), (1, PASS)], note="Join thumbs; rotate straight forearms into a level platform."),
        Clip("pass", .24, [(0, PASS),
                           (.38, pose(PASS, hip=(0, 0, -.3), torso=(8, 0, 0), chest=(3, 0, 0),
                                      left=(21.5, 1.35, 18.8), right=(21.5, -1.35, 18.8))),
                           (1, READY)], contact=0),
        Clip("set_load", .32, [(0, READY), (.55, pose(SET, hip=(0, 0, -4.2))), (1, SET)], note="Deep dish under the forehead; palms cup inward, thumbs behind the ball."),
        Clip("set", .28, [(0, SET), (.32, SET_RELEASE), (.65, SET_RELEASE), (1, READY)], contact=0,
             note="Coordinated ankle/knee/hip extension, then elbows/wrists; no held ball."),
        Clip("back_set", .42, [(0, SET),
                               (.3, pose(SET_RELEASE, torso=(-8, 0, 0), chest=(-16, 0, 0),
                                         left=(-2.5, 4.6, 44.5), right=(-2.5, -4.6, 44.5))),
                               (.55, pose(SET_RELEASE, torso=(-5, 0, 0), chest=(-10, 0, 0))),
                               (1, READY)], contact=0),
        Clip("jump_set", .46, [(0, SET),
                               (.35, pose(SET_RELEASE, lf=(-3, 4.2, -18.5), rf=(-3, -4.2, -18.5), feet=(26, 26))),
                               (.65, SET_RELEASE), (1, LAND)], contact=.2),
        Clip("approach", .55, [(0, READY),
                               (.35, pose(BACKSWING, rf=(7.5, -5.2, -22.5), lf=(-6.5, 5.2, -19.5), feet=(14, -8))),
                               (.7, BACKSWING), (1, TAKEOFF)],
             note="Right-left closing steps: BOTH arms sweep behind hips before driving upward."),
        Clip("takeoff", .26, [(0, BACKSWING), (.7, TAKEOFF), (1, BOW)]),
        Clip("attack_load", .27, [(0, TAKEOFF), (1, BOW)], note="Guide arm tracks the ball; hitting elbow draws back independently."),
        Clip("spike", .5, [(0, STRIKE), (.2, FOLLOW), (.55, FOLLOW), (.8, LAND), (1, READY)], contact=0,
             note="Trunk rotation, elbow extension, wrist snap; hitting arm follows across the body."),
        Clip("roll", .36, [(0, pose(STRIKE, chest=(4, 2, 8), right=(12.5, -2.8, 45.5), rh=(-36, 8, 6), rfingers=.26)),
                           (.35, pose(FOLLOW, torso=(4, 0, 6), chest=(4, 2, 8), right=(18.5, -1.5, 34.0), rh=(-18, 12, 16))),
                           (1, READY)], contact=0),
        Clip("cut", .5, [(0, pose(STRIKE, torso=(6, -4, 14), chest=(6, -8, 18), right=(15.5, 5.5, 45.5), rh=(-60, 28, 22))),
                         (.3, pose(FOLLOW, torso=(12, -4, 20), chest=(8, -6, 18), right=(16.5, 11.5, 22.0), rh=(10, 42, 38))),
                         (.7, LAND), (1, READY)], contact=0),
        Clip("poke", .34, [(0, pose(STRIKE, rfingers=.95)),
                           (.35, pose(STRIKE, right=(18.5, -2.0, 41.5), rfingers=.95)),
                           (1, READY)], contact=0,
             note="Closed knuckles for a beach pokey; no open-finger tip."),
        Clip("float_load", .40, [(0, READY),
                                 (.3, pose(FLOAT, left=(15.5, 5.2, 29.0), lh=(-8, 175, 12))),
                                 (1, FLOAT)]),
        Clip("float_serve", .45, [(0, pose(STRIKE, torso=(2, 0, 2), chest=(4, 0, 6), head=(-4, 0, -6),
                                           left=(11.5, 7.5, 18.0), right=(15.0, -2.5, 44.0),
                                           lf=(6.0, 5.0, -22.5), rf=(-4.5, -5.2, -22.5), feet=(0, 12),
                                           lh=(16, -24, 10), rh=(-86, 2, 0), rfingers=.05)),
                                  (.23, pose(FOLLOW, torso=(7, 0, 6), chest=(6, 0, 8),
                                             right=(19.0, -1.5, 36.0), rh=(-78, 2, 2), rfingers=.06,
                                             lf=(5.5, 5.0, -22.5), rf=(-3.5, -5.2, -22.5), feet=(0, 8))),
                                  (1, READY)], contact=0),
        Clip("jump_serve", .75, [(0, READY), (.2, FLOAT), (.43, BACKSWING), (.6, TAKEOFF), (.8, BOW), (1, STRIKE)], contact=1),
        Clip("block_load", .28, [(0, READY),
                                 (.6, pose(LAND, hip=(0, 0, -7.2), torso=(20, 0, 0), chest=(8, 0, 0),
                                           left=(10.0, 8.2, 16.5), right=(10.0, -8.2, 16.5), hands=(-35, -12, 0))),
                                 (1, pose(LAND, hip=(0, 0, -5.2), torso=(14, 0, 0), chest=(5, 0, 0),
                                          left=(10.0, 7.8, 30.5), right=(10.0, -7.8, 30.5), hands=(-66, -8, -4)))]),
        Clip("block_pike", .62, [(0, LAND), (.23, BLOCK), (.47, PIKE), (.65, PIKE), (.82, BLOCK), (1, LAND)], contact=.47,
             note="Hips close into a pike; feet forward, shoulders and spread palms penetrate over the tape."),
        Clip("block_l", .62, [(0, LAND), (.23, BLOCK),
                              (.47, pose(PIKE, torso=(13, -6, 0), chest=(9, -7, 0), left=(16, 13, 44), right=(16, -3, 44))),
                              (.75, BLOCK), (1, LAND)], contact=.47),
        Clip("block_r", .62, [(0, LAND), (.23, BLOCK),
                              (.47, pose(PIKE, torso=(13, 6, 0), chest=(9, 7, 0), left=(16, 3, 44), right=(16, -13, 44))),
                              (.75, BLOCK), (1, LAND)], contact=.47),
        Clip("peel", .55, [(0, pose(READY, left=(9.5, 8.0, 28.0), right=(9.5, -8.0, 28.0), hands=(-50, -8, 0))),
                           (.45, ready(torso=(12, 0, 22), chest=(6, 0, 14), lf=(-8, 6, -22.5), rf=(6, -6, -21), foot_yaw=(24, -10))),
                           (1, PASS)], note="Drop off the net into a defensive platform."),
        Clip("dive", .48, [(0, PASS), (.28, pose(PRONE, hip=(-1, 0, -8), torso=(50, 0, 0), chest=(-8, 0, 0))), (.65, PRONE), (1, PRONE)]),
        Clip("pancake", .48, [(0, PASS), (.45, PRONE),
                              (.7, pose(PRONE, left=(32, 6, -21), right=(27, -8, -16), lh=(4, 0, 0), rh=(18, 25, 0), lfingers=0, rfingers=.3)),
                              (1, PRONE)], contact=.7),
        Clip("getup", .67, [(0, PRONE), (.32, pose(PRONE, torso=(46, 0, 0), chest=(-10, 0, 0), left=(12, 8, -15), right=(12, -8, -15))), (.68, LAND), (1, READY)]),
        Clip("land", .3, [(0, TAKEOFF), (.45, LAND), (1, READY)]),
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
             f"float BV_ANIM_FPS = {FPS};", f"float BV_ANIM_FRAMES = {FRAME_COUNT};"]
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
