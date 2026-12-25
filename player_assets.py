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


def ready(**changes):
    state = dict(hip=(0, 0, -.5), torso=(6, 0, 0), head=(-4, 0, 0),
        left=(8, 9, 8), right=(8, -9, 8), lp=(1, 1, -1), rp=(1, -1, -1),
        lf=(2, 5, -22.5), rf=(-2, -5, -22.5), feet=(0, 0),
        hands=(20, -35, 0), fingers=.15)
    state.update(changes)
    return state


def pose(base, **changes):
    result = dict(base)
    result.update(changes)
    return result


READY = ready()
PASS = ready(hip=(0, 0, -3), torso=(13, 0, 0), left=(19, 1.8, 13), right=(19, -1.8, 13),
             lp=(0, 1, -1), rp=(0, -1, -1), hands=(42, -55, -8), fingers=.9)
SET = ready(hip=(0, 0, -2), torso=(-3, 0, 0), left=(7, 4.2, 34), right=(7, -4.2, 34),
            lp=(0, 1, 0), rp=(0, -1, 0), hands=(-60, 0, -18), fingers=.50)
SET_RELEASE = pose(SET, hip=(0, 0, 1), left=(11, 4.8, 43), right=(11, -4.8, 43), hands=(-66, 0, -12), fingers=.08)
BACKSWING = ready(hip=(-1, 0, -6), torso=(23, 0, 0), left=(-14, 9, 7), right=(-14, -9, 7),
                 lf=(5, 5, -22.5), rf=(-5, -5, -22.5), hands=(20, 0, 0))
TAKEOFF = ready(hip=(0, 0, 0), torso=(-6, 0, -10), left=(3, 8, 42), right=(-3, -9, 43),
               lp=(1, 1, 0), rp=(-1, -1, 0), lf=(-4, 4, -21), rf=(-6, -4, -20),
               hands=(-62, 0, 0), fingers=.12)
BOW = pose(TAKEOFF, torso=(-12, 0, -24), left=(11, 7, 42), right=(-6, -7, 37),
           lp=(1, 1, 0), rp=(-1, -2, 0), lf=(-7, 4, -18), rf=(-10, -4, -16))
STRIKE = pose(BOW, torso=(5, 0, 8), left=(9, 10, 24), right=(13, -3, 48),
              hands=(-58, 0, 0), rp=(-1, -1, 0), lf=(2, 4, -21), rf=(-4, -4, -20), fingers=.04)
FOLLOW = pose(STRIKE, torso=(18, 0, 25), left=(9, 8, 18), right=(15, 6, 18),
              hands=(25, 0, 0), lf=(4, 5, -22), rf=(-2, -5, -22), fingers=.2)
LAND = ready(hip=(0, 0, -6), torso=(17, 0, 0), left=(8, 9, 13), right=(8, -9, 13))
BLOCK = ready(hip=(0, 0, 0), torso=(7, 0, 0), left=(10, 8, 46), right=(10, -8, 46),
              lp=(1, 1, 0), rp=(1, -1, 0), hands=(-80, 0, 0), fingers=0,
              lf=(8, 5, -20), rf=(8, -5, -20))
PIKE = pose(BLOCK, hip=(-2, 0, 0), torso=(16, 0, 0), left=(16, 8, 45), right=(16, -8, 45),
            lf=(17, 5, -14), rf=(17, -5, -14), feet=(-20, -20))
PRONE = ready(hip=(-1, 0, -12), torso=(76, 0, 0), head=(-43, 0, 0),
              left=(31, 2.8, -15), right=(31, -2.8, -15),
              lp=(0, 1, 0), rp=(0, -1, 0), lf=(-18, 5, -15), rf=(-18, -5, -15),
              hands=(20, 0, 0), fingers=.35)
FLOAT = ready(torso=(-9, 0, -17), left=(13, 6, 38), right=(-6, -6, 38),
              lp=(1, 1, 0), rp=(-1, -2, 0), hands=(-66, 0, 0), fingers=.05)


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
    result = [Clip("ready", 1.2, [(0, READY), (.5, pose(READY, hip=(0, 0, -.2))), (1, READY)], True)]
    for name, lateral, backward in (("run", 0, False), ("shuffle_l", 1, False),
                                     ("shuffle_r", -1, False), ("backpedal", 0, True)):
        keys = []
        for i in range(5):
            t = i/4
            step = math.cos(t*math.tau)*6
            lift_l, lift_r = max(0, math.sin(t*math.tau))*3, max(0, -math.sin(t*math.tau))*3
            x = -1 if backward else 1
            state = ready(hip=(0, 0, -1.5+abs(math.sin(t*math.tau))*.6), torso=(13 if not backward else -4, 0, 0),
                lf=(x*step if not lateral else 0, 5+lateral*step, -22.5+lift_l),
                rf=(-x*step if not lateral else 0, -5-lateral*step, -22.5+lift_r),
                left=(-step, 9, 9), right=(step, -9, 9))
            keys.append((t, state))
        result.append(Clip(name, .64, keys, True, note="In-place; pace follows horizontal travel."))
    result += [
        Clip("split_step", .36, [(0, READY), (.4, pose(READY, hip=(0, 0, 1), lf=(0, 7, -21), rf=(0, -7, -21))), (.7, LAND), (1, READY)]),
        Clip("pass_load", .25, [(0, READY), (1, PASS)], note="Join thumbs; rotate straight forearms into a level platform."),
        Clip("pass", .24, [(0, PASS), (.35, pose(PASS, hip=(0, 0, -1), left=(21, 1.8, 18), right=(21, -1.8, 18))), (1, READY)], contact=0),
        Clip("set_load", .32, [(0, READY), (.55, pose(SET, hip=(0, 0, -4))), (1, SET)], note="Deep dish under the forehead; palms cup inward, thumbs behind the ball."),
        Clip("set", .28, [(0, SET), (.32, SET_RELEASE), (.65, SET_RELEASE), (1, READY)], contact=0,
             note="Coordinated ankle/knee/hip extension, then elbows/wrists; no held ball."),
        Clip("back_set", .42, [(0, SET), (.3, pose(SET_RELEASE, torso=(-19, 0, 0), left=(-3, 4.8, 44), right=(-3, -4.8, 44))), (.55, pose(SET_RELEASE, torso=(-12, 0, 0))), (1, READY)], contact=0),
        Clip("jump_set", .46, [(0, SET), (.35, pose(SET_RELEASE, lf=(-3, 4, -19), rf=(-3, -4, -19))), (.65, SET_RELEASE), (1, LAND)], contact=.2),
        Clip("approach", .55, [(0, READY), (.35, pose(BACKSWING, rf=(7, -5, -22.5), lf=(-6, 5, -20))), (.7, BACKSWING), (1, TAKEOFF)],
             note="Right-left closing steps: BOTH arms sweep behind hips before driving upward."),
        Clip("takeoff", .26, [(0, BACKSWING), (.7, TAKEOFF), (1, BOW)]),
        Clip("attack_load", .27, [(0, TAKEOFF), (1, BOW)], note="Guide arm tracks the ball; hitting elbow draws back independently."),
        Clip("spike", .5, [(0, STRIKE), (.2, FOLLOW), (.55, FOLLOW), (.8, LAND), (1, READY)], contact=0,
             note="Trunk rotation, elbow extension, wrist snap; hitting arm follows across the body."),
        Clip("roll", .36, [(0, pose(STRIKE, right=(12, -3, 45), hands=(-35, 0, 0), fingers=.28)), (.35, pose(FOLLOW, right=(18, -2, 33), torso=(4, 0, 5))), (1, READY)], contact=0),
        Clip("cut", .5, [(0, pose(STRIKE, torso=(7, -8, 19), right=(15, 6, 45))), (.3, pose(FOLLOW, right=(16, 11, 22))), (.7, LAND), (1, READY)], contact=0),
        Clip("poke", .34, [(0, pose(STRIKE, fingers=.95)), (.35, pose(STRIKE, right=(18, -2, 41), fingers=.95)), (1, READY)], contact=0,
             note="Closed knuckles for a beach pokey; no open-finger tip."),
        Clip("float_load", .40, [(0, READY), (.3, pose(FLOAT, left=(15, 5, 31))), (1, FLOAT)]),
        Clip("float_serve", .45, [(0, pose(STRIKE, torso=(2, 0, 0), lf=(4, 5, -22.5), rf=(-4, -5, -22.5))), (.23, pose(FOLLOW, torso=(9, 0, 9))), (1, READY)], contact=0),
        Clip("jump_serve", .75, [(0, READY), (.2, FLOAT), (.43, BACKSWING), (.6, TAKEOFF), (.8, BOW), (1, STRIKE)], contact=1),
        Clip("block_load", .28, [(0, READY), (.6, pose(LAND, left=(9, 8, 27), right=(9, -8, 27), hands=(-60, 0, 0))), (1, BLOCK)]),
        Clip("block_pike", .62, [(0, LAND), (.23, BLOCK), (.47, PIKE), (.65, PIKE), (.82, BLOCK), (1, LAND)], contact=.47,
             note="Hips close into a pike; feet forward, shoulders and spread palms penetrate over the tape."),
        Clip("block_l", .62, [(0, LAND), (.23, BLOCK), (.47, pose(PIKE, torso=(16, -10, 0), left=(15, 13, 44), right=(15, -3, 44))), (.75, BLOCK), (1, LAND)], contact=.47),
        Clip("block_r", .62, [(0, LAND), (.23, BLOCK), (.47, pose(PIKE, torso=(16, 10, 0), left=(15, 3, 44), right=(15, -13, 44))), (.75, BLOCK), (1, LAND)], contact=.47),
        Clip("peel", .55, [(0, pose(READY, left=(9, 8, 28), right=(9, -8, 28), hands=(-50, 0, 0))), (.45, ready(torso=(12, 0, 30), lf=(-8, 6, -22.5), rf=(6, -6, -21))), (1, PASS)], note="Drop off the net into a defensive platform."),
        Clip("dive", .48, [(0, PASS), (.28, pose(PRONE, hip=(-1, 0, -8), torso=(50, 0, 0))), (.65, PRONE), (1, PRONE)]),
        Clip("pancake", .48, [(0, PASS), (.45, PRONE), (.7, pose(PRONE, left=(32, 6, -21), right=(27, -8, -16), hands=(4, 0, 0), fingers=0)), (1, PRONE)], contact=.7),
        Clip("getup", .67, [(0, PRONE), (.32, pose(PRONE, torso=(46, 0, 0), left=(12, 8, -15), right=(12, -8, -15))), (.68, LAND), (1, READY)]),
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
