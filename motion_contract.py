# SPDX-License-Identifier: GPL-2.0-or-later
"""Volleyball technique checks on the decoded IQM, in model or camera space."""
import math

from player_assets import (BALL_OF_FOOT, CLOSE_STEP, CROSS_STRIDE, FIRST_STEP, LONG_STEP, PALM_RELEASE,
                           STRIDE, cross, mul, rotate, sand_times, sub, unit)


def foot_plants(counts):
    """Track the ball of each foot through its stance, including the shuffle wrap."""
    directions = {"run": (1, 0, 0), "jog": (1, 0, 0), "backpedal": (-1, 0, 0),
                  "shuffle_l": (0, 1, 0), "shuffle_r": (0, -1, 0)}
    for name, sign in (("cross_l", 1), ("cross_r", -1)):
        for i, foot in enumerate(("foot.L", "foot.R") if sign > 0 else ("foot.R", "foot.L")):
            yield dict(name="cross plant "+foot, clip=name, point=dict(joint=foot, offset=BALL_OF_FOOT),
                       first=i*6, last=i*6+4, step=(0, sign*CROSS_STRIDE/counts[name], 0), max_drift=.15)
    for clip, stride in STRIDE.items():
        count = counts[clip]
        step = mul(directions[clip], stride/count)
        # The exported foot turns outward as it rolls. The lateral shuffle
        # uses up to 20 degrees of toe-out, versus 5 on a forward run.
        drift = .6 if clip.startswith("shuffle") else .35
        for side, (land, share) in zip((".L", ".R"), sand_times(clip)):
            yield dict(name="foot plant "+side, clip=clip, point=dict(joint="foot"+side, offset=BALL_OF_FOOT),
                       first=math.ceil(land*count) % count, last=math.floor((land+share)*count) % count,
                       step=step, max_drift=drift)


def stroke_contract(clips, bones, *, view):
    """Build a JSON-compatible iqmharness contract from the fitted bind bones."""
    # Earlier releases silently ignore unknown contract fields.
    try:
        from iqmharness.motion import check_plants
    except ImportError as error:
        raise RuntimeError("Update iqmharness for plant_checks and clip-relative transitions") from error
    rules, joins = [], []
    counts = {c["name"]: c["count"] for c in clips}
    seconds = {c["name"]: c["seconds"] for c in clips}

    def at(clip, phase):
        """The exported pose nearest a phase, whatever rate the clip is sampled at."""
        return round(phase*(counts[clip]-1))

    def measure(clip, name, points, first, last, **limits):
        rules.append(dict(name=name, clip=clip, points=points, first=first, last=last, **limits))

    def join(before, after, **frames):
        joins.append({"from": before, "to": after, "max_dist": .02, "max_deg": .1, **frames})

    def tip(side, finger=1):
        joint = f"finger{finger}-3"
        bone = bones[joint if view else joint+side]
        offset = sub(bone["tail"], bone["head"])
        if view and side == ".L":
            offset = (offset[0], -offset[1], offset[2])
        return dict(joint=joint+side, offset=offset)

    def palm(clip, frame, side, axis, minimum):
        # The view mesh is authored with the palm facing -Z. The body has
        # its own bind axes, defined by the middle finger and knuckles.
        normal = (0, 0, -1)
        if not view:
            forward = unit(sub(bones["finger3-3"+side]["tail"], bones["wrist"+side]["head"]))
            across = sub(bones["finger2-1"+side]["head"], bones["finger5-1"+side]["head"])
            normal = mul(unit(cross(forward, across)), 1 if side == ".L" else -1)
        joint = "hand"+side
        measure(clip, "palm direction "+side, [joint, dict(joint=joint, offset=normal)],
                frame, frame, axis=axis, min=minimum)

    if view:
        # X points forward. The lower edge at the widest menu FOV (120°
        # horizontal at 4:3) is Z = -X * 0.75 * tan(60°).
        for clip in ("ready", "run", "jog", "shuffle_l", "shuffle_r", "backpedal", "split_step", "receive_read", "land",
                     "pass_load", "set_load"):
            last = {"pass_load": 3, "set_load": 4}.get(clip, counts[clip]-1)
            for side in (".L", ".R"):
                for finger in (1, 3):
                    measure(clip, f"below view {finger} {side}", [tip(side, finger)], 0, last,
                            axis=(1.3, 0, 1), max=0)
        for side in (".L", ".R"):
            measure("set_load", "lift into view "+side, [tip(side, 3)], 7, 9, axis=(.75, 0, 1), min=0)

    for suffix in ("", "_l", "_r", "_low"):
        swing, follow = "pass_swing"+suffix, "pass"+suffix
        # Resolve left/right across the turned platform. A screen-space Y
        # test alone mistakes the staggered grip for crossed thumbs.
        yaw = (20 if view else 36) * {"_l": 1, "_r": -1}.get(suffix, 0)
        across = rotate((0, 1, 0), (0, 0, yaw))
        join("pass_load", swing)
        join(swing, follow)
        for clip, last in ((swing, counts[swing]-1), (follow, int(.48*(counts[follow]-1)))):
            measure(clip, "joined wrists", ["hand.L", "hand.R"], 0, last, min=1.6, max=2.6)
            measure(clip, "thumb pads", [tip(".L"), tip(".R")], 0, last, min=.25, max=1.8 if view else 1.4)
            if clip == follow:
                measure(clip, "thumb order", [tip(".R"), tip(".L")], 0, last, axis=across, min=0)
            if not view:
                for side in (".L", ".R"):
                    measure(clip, "extended elbow "+side, ["upperarm"+side, "lowerarm"+side, "hand"+side],
                            0, last, min=145)

    up, forward = (0, 0, 1), (1, 0, 0)
    # The low platform stays down. Standing receivers carry joined wrists
    # above the shoulders before the hands part.
    for lane in ("pass", "pass_l", "pass_r"):
        for side in (".L", ".R"):
            measure(lane, "high finish "+side, ["hand"+side] if view else ["upperarm"+side, "hand"+side],
                    at(lane, .25), at(lane, .4), axis=up, min=1 if view else 5)
    for label, lead, trail in (("l", ".L", ".R"), ("r", ".R", ".L")):
        clip = "drift_"+label
        join("set_touch", clip)
        for hand in ("hand.L", "hand.R"):
            measure(clip, "traveling release "+hand, [hand] if view else ["head", hand],
                    2, 2, axis=up, min=-.25 if view else 15)
        if not view:
            measure(clip, "split through release", ["foot"+trail, "foot"+lead], 2, 3, axis=forward, min=10)
            measure(clip, "lead foot first", ["foot"+lead, "foot"+trail], 4, 4, axis=up, min=3)
    if not view:
        measure("serve_land", "trail behind", ["foot.R", "foot.L"], 0, 1, axis=forward, min=11)
        measure("serve_land", "trail airborne", ["foot.L", "foot.R"], 0, 1, axis=up, min=8)
        measure("serve_land", "support planted", ["foot.L"], 0, 2, axis=up, max=-21)
        measure("receive_read", "open arms", ["hand.R", "hand.L"], 7, 7, axis=(0, 1, 0), min=29)
        measure("receive_read", "low arms", ["hand.R", "hand.L"], 0, 0, axis=(0, 1, 0), max=20)
        for side in (".L", ".R"):
            measure("knee_pop", "no brace "+side, ["hand"+side], 0, 3, axis=up, min=-9)
            measure("block_win", "both fists "+side, ["hand"+side], 1, 2, axis=up, min=16)
            measure("block_win", "clench "+side, ["finger3-1"+side, tip(side, 3)], 1, 2, max=3)
    measure("double_knee", "joined kneeling platform", ["hand.L", "hand.R"], 0, 1, min=1.6, max=2.6)
    measure("challenge", "free arm trails the reaching hand", ["hand.L", "hand.R"],
            0, 1, axis=up, min=15 if view else 30)
    for lane, lead, trail in (("l", ".L", ".R"), ("r", ".R", ".L")):
        hand = "hand"+lead
        measure("double_knee", "lift from the knees "+lead, [hand], 1, 1, axis=up, min=2 if view else 17)
        measure("counterpress", "load the elbows "+lead, [hand], 0, 0, axis=forward, max=12 if view else 17)
        measure("counterpress", "drive over tape "+lead, [hand], 1, 1, axis=forward, min=16 if view else 22)
        measure("fly_"+lane, "one arm above shoulder", ["hand"+trail, hand], 0, 0, axis=up, min=19)
        measure("fly_"+lane, "wrist follows through", [hand], 1, 1, axis=up, max=-4)
        if not view:
            measure("fly_"+lane, "trailing heel rises", ["foot"+trail], 1, 1, axis=up, min=2)
            measure("double_knee", "shin stays down "+lead, ["lowerleg"+lead], 0, 2, axis=up, max=-22)
            measure("bump_slide", "slide on knees "+lead, ["lowerleg"+lead], 0, 1, axis=up, max=-21)
            measure("wide_land_"+lane, "stagger foot contact", ["foot"+lead, "foot"+trail],
                    0, 0, axis=up, min=9)
            measure("wide_land_"+lane, "wide base", ["foot.L", "foot.R"], 1, 1, min=25)
    # Check the actual contact and first recovery samples on both rigs.
    wrists = ["hand.R", "hand.L"]
    measure("chest_bump", "level platform", ["hand.L", "hand.R"], 0, 1, min=1.6, max=2.6)
    measure("chest_bump", "separate after lift", wrists, 2, 2, min=10)
    measure("joust", "narrow press", wrists, 0, 0, min=7, max=10)
    measure("joust", "first wrist gives", ["hand.L", "hand.R"], 1, 1, axis=forward, min=2)
    for side in (".L", ".R"):
        measure("approach", "open backswing "+side, ["finger2-2"+side, "finger5-2"+side],
                14, 20, min=3 if view else 3.2)
        measure("chest_bump", "lift above face "+side, ["hand"+side], 1, 1, axis=up, min=4 if view else 42)
        measure("joust", "press over tape "+side, ["hand"+side], 0, 0, axis=up, min=1 if view else 46)
    if not view:
        measure("chest_bump", "rear heel rises", ["foot.L"], 1, 1, axis=up, min=-20)
    measure("dive", "locked dive reach", wrists, 8, 8, min=1.6, max=2.6)
    measure("carry", "switch support", wrists, 2, 2, axis=up, max=-.9)
    measure("dig", "hands lift on recoil", ["hand.L"], 2, 2, axis=up, min=1 if view else 9)
    measure("chase_bump", "open for balance", wrists, 3, 3, axis=(0, 1, 0), min=21 if view else 32)
    for hand in wrists:
        measure("jump_serve", "reload after toss "+hand, [hand], 15, 15, axis=forward, max=-2 if view else -12)
    if not view:
        measure("jump_serve", "serve brake", ["foot.L", "foot.R"], 12, 12, axis=forward, min=16)
        measure("jump_serve", "serve close", ["foot.R", "foot.L"], 15, 15, axis=forward, min=2)
        measure("split_step", "widen on read", ["foot.R", "foot.L"], 6, 6, axis=(0, 1, 0), min=24)
        measure("dig", "seat behind heels", ["torso"], 2, 2, axis=forward, max=-3)
        measure("dig", "brace seated dig", ["hand.R"], 3, 3, axis=up, max=-20)
        measure("shoulder_tap", "reach shoulder", ["hand.R"], 1, 1, axis=forward, min=24)
    for lane in "clr":
        measure("roof_"+lane, "close block", wrists, 1, 1, axis=(0, 1, 0), max=8.5)
        measure("roof_"+lane, "release outside", wrists, 2, 2, axis=(0, 1, 0), min=22)
    measure("dig", "joined at impact", wrists, 0, 0, max=2.6)
    measure("dig", "early hand separation", wrists, 1, 1, axis=(0, 1, 0), min=10)
    measure("carry", "roll around held center", wrists, 1, 1, axis=up, min=.9)
    if not view:
        measure("dig", "absorb low", ["torso"], 0, 2, axis=up, max=-1.8)
        measure("yield", "check reach", wrists, 1, 1, min=20)
        measure("yield", "stay low", ["torso"], 0, 1, axis=up, max=-1.8)
        for hand in wrists:
            measure("signal", "behind shorts "+hand, [hand], 0, 1, axis=forward, max=-5)
            measure("signal", "at hip "+hand, [hand], 0, 1, axis=up, min=2, max=6)
        for clip, hand in (("kneel", "hand.R"), ("assist", "hand.L")):
            measure(clip, "low tap", [hand], 1, 1, axis=up, max=0)
            measure(clip, "reach partner", [hand], 1, 1, axis=forward, min=15)
        measure("signal", "hinge over hips", ["torso", "head"], 0, 1, axis=forward, min=12)
        measure("chase_bump", "raise free leg", ["foot.R", "foot.L"], 1, 1, axis=up, min=8)
        for i, side in enumerate((".L", ".R")):
            other = ".R" if not i else ".L"
            measure("balance", "single foot landing "+side, ["foot"+side, "foot"+other], i, i, axis=up, min=10)
            lane = "r" if i else "l"
            measure("air_balance", "kick before landing "+side, ["foot"+side, "foot"+other], i, i, axis=up, min=8)
            measure("air_balance", "free foot forward "+side, ["foot"+side, "foot"+other], i, i, axis=forward, min=10)
            measure("seam_"+lane, "lateral split", ["foot.R", "foot.L"], 0, 1, axis=(0, 1, 0), min=27)
            measure("scoot_"+lane, "prop on sand", ["hand"+side], 0, 0, axis=up, max=-18)
            measure("scoot_"+lane, "stay under ball", ["torso"], 0, 1, axis=up, max=-4)
            measure("block_"+lane, "opposite leg out", ["foot"+other], 8, 10, axis=(0, 1 if i else -1, 0), min=10)
            measure("set", "hop after release "+side, ["foot"+side], 3, 3, axis=up, min=-18.8)
            measure("set_load", "adjustment step "+side, ["foot"+side], 7 if i else 2, 7 if i else 2, axis=up, min=-20.5)
        measure("cover", "lower hips", ["torso"], 3, 3, axis=up, max=-5)
        measure("cover", "low open hands", wrists, 3, 3, min=9)
    for lane in "lr":
        measure("seam_"+lane, "joined seam", wrists, 0, 1, max=2.6)
        measure("scoot_"+lane, "gather from knee", wrists, 1, 1, max=2.6)
        for hand in wrists:
            measure("runout_"+lane, "overhead free ball "+hand, [hand], 2, 2, axis=up, min=4 if view else 35)
    measure("chase_bump", "joined at contact", wrists, 0, 0, max=2.6)
    for hand in wrists:
        measure("chase_bump", "overhead lift "+hand, [hand], 1, 1, axis=up, min=4 if view else 39)
    for lane in "clr":
        for side in (".L", ".R"):
            measure("roof_"+lane, "both wrists press "+side, ["hand"+side, tip(side, 3)],
                    1, 1, axis=up, max=3)
    join("dive", "getup")
    for lane, lead, other, sign in (("l", ".L", ".R", 1), ("r", ".R", ".L", -1)):
        slide = "slide_"+lane
        join(slide, "rise_"+lane)
        join("spill_"+lane, "rise_"+lane)
        measure("twist_"+lane, "turn joined", wrists, 0, 1, min=1.6, max=2.6)
        measure("twist_"+lane, "cross shoulder", ["hand"+lead], 1, 1, axis=(0, sign, 0),
                min=10 if view else 5)
        measure("twist_"+lane, "separate on recoil", wrists, 2, 2, min=15)
        measure("spill_"+lane, "low arm", ["hand"+lead], 0, 1, axis=up, max=-11 if view else -21)
        if not view:
            measure("spill_"+lane, "land on forearm", ["lowerarm"+lead], 0, 0, axis=up, max=-21)
            measure("spill_"+lane, "trail extended", ["foot"+other], 0, 0, axis=forward, max=-18)
            measure("spill_"+lane, "gather knee", ["foot"+other], 1, 1, axis=forward, min=-13)
            measure("twist_"+lane, "sink on recoil", ["torso"], 2, 2, axis=up, max=-4)
        reach, balance = "hand"+lead, "hand"+other
        measure("high_save_"+lane, "overhead rescue", [reach], 0, 1, axis=up, min=2 if view else 36)
        measure("high_save_"+lane, "counterbalance", [balance], 0, 0, axis=forward, max=8 if view else -7)
        measure("save_"+lane, "leading arm", [balance, reach], 0, 0, axis=forward, min=11 if view else 34)
        measure("runout_"+lane, "joined through brake", wrists, 0, 1, max=2.6)
        measure("runout_"+lane, "infield angle", [reach], 0, 0, axis=(0, sign, 0), min=7 if view else 12)
        measure(slide, "lateral reach", [reach], 6, 6, axis=(0, sign, 0), min=7 if view else 20)
        measure(slide, "joined platform", [reach, balance], 6, 6, max=2.6)
        measure(slide, "low brace", [reach], 12, 12, axis=up, max=-14 if view else -21)
        measure(slide, "free arm up", [reach, balance], 12, 12, axis=up, min=3 if view else 18)
        measure("block_load", "dip before takeoff "+lead, [reach], 3, 3, axis=up, max=-16 if view else -8)
        if not view:
            measure(slide, "hip settles", ["torso"], 12, 12, axis=up, max=-17)
            measure("getup", "push from sand "+lead, [reach], 3, 3, axis=up, max=-20)
    if not view:
        measure("getup", "step under hips", ["foot.R", "foot.L"], 3, 3, axis=forward, min=15)
    for toss in ("float_load", "jump_serve"):
        join("carry", toss)
    for lane in "clr":
        for side, other in ((".L", ".R"), (".R", ".L")):
            clip = f"fold_{lane}_{side[-1].lower()}"
            measure(clip, "contact arm stays farther forward", ["hand"+other, "hand"+side],
                    1, 2, axis=forward, min=2)
            measure(clip, "contacted fingertips fold first", [tip(side, 3), tip(other, 3)],
                    1, 2, axis=up, min=2.5)
            measure(clip, "keep the opposite hand up", ["hand"+other, tip(other, 3)],
                    1, 2, axis=up, min=3)
    if not view:
        for shuffle in ("shuffle_l", "shuffle_r"):
            measure(shuffle, "do not cross feet", ["foot.R", "foot.L"],
                    0, counts[shuffle]-1, axis=(0, 1, 0), min=5)
        for side in (".L", ".R"):
            measure("receive_read", "hands near knees "+side, ["hand"+side], 0, 4, axis=up, max=0)
            measure("receive_read", "open on toss "+side, ["hand"+side], at("receive_read", 1), at("receive_read", 1), axis=up, min=5)
        for gesture, side in (("slap_up", ".R"), ("slap_down", ".L")):
            measure(gesture, "reach teammate", [tip(side, 3)], at(gesture, .5), at(gesture, .5), axis=forward, min=20)
        measure("pump", "raise fist", ["hand.R"], 2, 2, axis=up, min=19)

    # Measure the dish relative to the brow on the body. A rising torso
    # can hide the depth of the wrist drop in absolute coordinates.
    for touch in ("set_touch", "set_touch_split"):
        join("set_load", touch)
        end = counts[touch]-1
        measure(touch, "set thumb window", [tip(".R"), tip(".L")], 0, end, axis=(0, 1, 0), min=.8, max=2.8)
        for side in (".L", ".R"):
            hand = "hand"+side
            height = [hand] if view else ["head", hand]
            # The thumb supports the underside of the ball. A correct gap
            # between tips alone can also describe two upright thumbs.
            inward = (0, -1 if side == ".L" else 1, 0)
            measure(touch, "thumb under ball "+side, [tip(side), tip(side, 2)], 0, end,
                    axis=up, min=2.2)
            measure(touch, "open thumb "+side, ["finger1-1"+side, tip(side)], 0, end,
                    axis=inward, min=2.9)
            # The body rolls farther around the sides than the camera rig.
            # As the index turns forward, its lateral projection shortens.
            measure(touch, "index around ball "+side, [hand, tip(side, 2)], 0, end,
                    axis=inward, min=2.7 if view else 2, max=3.7)
            measure(touch, "middle above thumb "+side, [tip(side), tip(side, 3)],
                    end, end, axis=up, min=3.9)
            measure(touch, "high fingertips "+side, [hand, tip(side, 3)],
                    end, end, axis=up, min=4.1)
            measure(touch, "high window "+side, height, 0, 0, axis=up, min=-1.25 if view else 9)
            measure(touch, "deep dish "+side, height, end, end, axis=up,
                    min=-5.5 if view else 4, max=-4 if view else 7)
            measure(touch, "fan around ball "+side, ["finger2-3"+side, "finger5-2"+side],
                    0, end, min=3 if view else 3.3)
            measure(touch, "cup index "+side, [f"finger2-{i}"+side for i in (1, 2, 3)],
                    end, end, min=130, max=149)
            palm(touch, end, side, up, .27 if view else .13)
            palm(touch, end, side, inward, .68 if view else .88)
            if not view:
                measure(touch, "elbows outside wrists "+side, ["lowerarm"+side, hand],
                        end, end, axis=inward, min=6.4)
                measure(touch, "soft elbows "+side, ["upperarm"+side, "lowerarm"+side, hand],
                        end, end, min=55, max=90)

    for clip in ("set", "set_split", "back_set", "jump_set"):
        join("set_touch_split" if clip == "set_split" else "set_touch", clip)
        last = (counts[clip]-1)//2
        for side in (".L", ".R"):
            hand = "hand"+side
            measure(clip, "held set "+side, [hand] if view else ["head", hand], 3, last,
                    axis=up, min=-.25 if view else 15)
            measure(clip, "extend index "+side, [f"finger2-{i}"+side for i in (1, 2, 3)],
                    3, last, min=158)
            if clip == "back_set":
                measure(clip, "back release "+side, [hand], 3, last, axis=forward, max=13 if view else -2)
                palm(clip, 3, side, up, .3)
            else:
                measure(clip, "forward release "+side, [hand], 3, last, axis=forward, min=15 if view else 11)
            if view:
                measure(clip, "compact reach "+side, [hand], 2, last, axis=forward, max=18)
            if not view:
                measure(clip, "reach through set "+side, ["upperarm"+side, "lowerarm"+side, hand],
                        3, last, min=150)

    for clip, lane in (("block_pike", 0), ("block_l", 1), ("block_r", -1)):
        join("block_load", clip)
        # Branch at the first fully pressed sample, before wrist retraction.
        contact = next(c["contact"] for c in clips if c["name"] == clip)
        press = math.ceil(contact*(counts[clip]-1))
        label = {0: "c", 1: "l", -1: "r"}[lane]
        for finish in (f"roof_{label}", f"fold_{label}_l", f"fold_{label}_r"):
            join(clip, finish, from_frame=press)
        for side, sign in ((".L", 1), (".R", -1)):
            hand = "hand"+side
            measure(clip, "overhead reach "+side, [hand], 4, 11, axis=(0, 0, 1), min=1 if view else 41)
            measure(clip, "press lane "+side, [hand], 7, 10, axis=(0, sign, 0),
                    min=4+lane*sign*4, max=8+lane*sign*5)
            # At the normal blocking distance the tape is 22 units ahead.
            # The viewmodel uses a shorter camera-space reach.
            measure(clip, "rise before press "+side, [hand], 3, 3, axis=forward, max=13 if view else 11)
            measure(clip, "press wrists "+side, [hand], 7, 10, axis=forward, min=15 if view else 23)
            measure(clip, "press fingertips "+side, [tip(side, 3)], 7, 10,
                    axis=forward, min=18 if view else 27)
            measure(clip, "spread fingers "+side, ["finger2-3"+side, "finger5-2"+side],
                    7, 10, min=3.7 if view else 4)
            measure(clip, "open thumb "+side, [tip(side), "finger5-2"+side],
                    7, 10, min=4.9 if view else 5.6)
            palm(clip, 7, side, (0, 0, -1), .25)
            if not view:
                shoulder, hip, ankle = "upperarm"+side, "upperleg"+side, "foot"+side
                measure(clip, "reach through elbows "+side, [shoulder, "lowerarm"+side, hand],
                        7, 10, min=165)
                measure(clip, "pike at hips "+side, [shoulder, hip, ankle], 7, 10, min=125, max=145)
                measure(clip, "long legs "+side, [hip, "lowerleg"+side, ankle], 7, 10, min=165)
                measure(clip, "feet forward "+side, [hip, ankle], 7, 10, axis=forward, min=7)

    for lane, lead, trail in (("l", ".L", ".R"), ("r", ".R", ".L")):
        jump = "jump_back_"+lane
        join("set_touch", jump)
        for hand in wrists:
            measure(jump, "backward release "+hand, [hand], 1, 2, axis=forward, max=13 if view else -1)
            measure(jump, "high release "+hand, [hand], 1, 2, axis=up, min=-.4 if view else 40)
        measure("solo_"+lane, "one hand above tape", ["hand"+trail, "hand"+lead],
                3, 4, axis=up, min=9 if view else 19)
        if not view:
            measure(jump, "outside foot first", ["foot"+lead, "foot"+trail], 4, 4, axis=up, min=3)
            measure("block_step_"+lane, "staggered landing", ["foot"+lead, "foot"+trail],
                    0, 1, axis=up, min=4)
    # The wide receive joins the existing split platform and one-handed
    # rise. Check the new in-between actions on the shipping skeletons.
    measure("skid", "joined dig", wrists, 0, 0, max=2.6)
    measure("skid", "part before landing", wrists, 1, 1, min=16)
    measure("running_bump", "joined running pass", wrists, 0, 1, max=2.6)
    measure("redirect", "narrow overpass", wrists, 2, 2, min=5, max=9.5)
    for side in (".L", ".R"):
        palm("hop_serve", 0, side, up, .94)
        measure("redirect", "fold down "+side, ["hand"+side, tip(side, 3)], 3, 3, axis=up, max=3)
        measure("step_set", "sustain release "+side, ["hand"+side], 1, 2, axis=up, min=.5 if view else 39)
        if not view:
            measure("skid", "lift heels "+side, ["foot"+side], 1, 1, axis=up, min=-13)
            measure("step_set", "up onto toes "+side, ["foot"+side], 1, 1, axis=up, min=-21)
    if not view:
        measure("running_bump", "trail foot continues", ["foot.R"], 1, 1, axis=up, min=-17)
        measure("duck", "below net", ["head"], 0, 3, axis=up, max=14)
    measure("pancake", "lead hand forward", ["hand.L", "hand.R"], 2, 2, axis=forward, min=7)
    measure("overhead_dig", "high retreat", ["hand.R"], 2, 2, axis=up, min=3 if view else 41)
    measure("roll", "brush high", ["hand.R"], 2, 4, axis=up, min=.5 if view else 39)
    palm("roll", 2, ".R", up, .18)
    palm("hop_serve", counts["hop_serve"]-1, ".R", forward, .94)
    if not view:
        measure("scissor", "kick through drive", ["foot.R", "foot.L"], 2, 2, axis=forward, min=14)
        measure("pancake", "heels up", ["foot.R"], 3, 3, axis=up, min=-10)
        measure("hop_serve", "trailing toe lifts", ["foot.R"], 5, 5, axis=up, min=-20)

    # Every jumping hit is one swing cut into clips that share their end poses.
    join("takeoff", "attack_load")
    join("attack_load", "attack_swing")
    join("jump_serve", "spike")
    for hit in ("spike", "roll", "cut", "cut_away"):
        join("attack_swing", hit)
    # Measure the thumb tip itself, not the authored Euler roll. Mirroring
    # swaps the striking hand and lateral axis but keeps the vertical cue.
    for shot, sign in (("cut", 1), ("cut_away", -1)):
        palm(shot, 0, ".R", forward, .94)
        first, last = at(shot, .24), at(shot, .36)
        measure(shot, "thumb through turn", ["hand.R", tip(".R")], first, last,
                axis=(0, 0, sign), min=1)
        measure(shot, "thumb edge leads", ["finger5-1.R", tip(".R")], first, last,
                axis=(0, 0, sign), min=1.6)
        measure(shot, "follow shot direction", ["hand.R"], first, last,
                axis=(0, sign, 0), min=.75 if view else 7)
    join("float_load", "float_serve")
    palm("float_load", at("float_load", PALM_RELEASE/seconds["float_load"]), ".L", (0, 0, 1), .94)
    palm("jump_serve", at("jump_serve", PALM_RELEASE/seconds["jump_serve"]), ".R", (0, 0, 1), .65)
    palm("float_serve", 0, ".R", (1, 0, 0), .98)
    palm("float_serve", at("float_serve", .27), ".R", (1, 0, 0), .94)
    palm("spike", 0, ".R", (1, 0, 0), .94)
    palm("spike", at("spike", 1/6), ".R", (0, 0, -1), .9)
    measure("knee_save", "joined low save", wrists, 0, 1, max=2.6)
    if not view:
        sight = ["head", dict(joint="head", offset=(1, 0, 0))]
        measure("approach", "track set through close", sight, 14, 28, axis=up, min=.42, max=.72)
        measure("approach", "brake over hitting leg", ["torso"], 14, 14, axis=(0, 1, 0), max=-1)
        measure("approach", "transfer to closing leg", ["torso"], 20, 20, axis=(0, 1, 0), min=.6)
        measure("approach", "sink through close", ["torso"], 20, 20, axis=up, max=-1.5)
        measure("approach", "drive from both legs", ["torso"], 34, 36, axis=up, min=10)
        measure("set", "watch release into cover", sight, 4, 13, axis=up, min=.32)
        for clip in ("knee_drive", "knee_save"):
            measure(clip, "brace on sand", ["hand.R"], 3, 3, axis=up, max=-21)
            measure(clip, "push up", ["torso"], 5, 5, axis=up, min=1)
        measure("peel", "show block", ["hand.R"], 0, 0, axis=up, min=24)
        measure("peel", "drop into read", ["torso"], 4, 4, axis=up, max=3)
        for name, lead, trail in (("cross_l", "foot.L", "foot.R"), ("cross_r", "foot.R", "foot.L")):
            measure(name, "cross in front", [lead, trail], 4, 6, axis=forward, min=8)
            measure(name, "cross midline", ["foot.L", "foot.R"], 4, 6, axis=(0, 1, 0), min=6)
    # Both arms stay behind the torso through the plant. The hitting
    # elbow draws back again after takeoff, ahead of the snapping wrist.
    first, long, close = (at("approach", t) for t in (FIRST_STEP, LONG_STEP, CLOSE_STEP))
    planted, laid = (long, close), at("attack_swing", .575)
    if not view:
        feet = ["foot.R", "foot.L"]
        measure("approach", "setup foot ahead", feet, first, first, axis=forward, min=12)
        measure("approach", "setup supports stride", feet, first, first, axis=up, max=-5)
        measure("approach", "long braking step", feet, long, long, axis=forward, max=-18)
        measure("approach", "free knee through", feet, long, long, axis=up, min=4)
        measure("approach", "close ahead", feet, close, close, axis=forward, min=4, max=7)
        measure("approach", "base width", feet, close, close, axis=(0, 1, 0), min=10, max=14)
        for foot in feet:
            measure("approach", "two-foot load "+foot, [foot], close, close+2, axis=up, max=-21)
        measure("approach", "hips behind front foot", ["torso", "foot.L"], close, close, axis=forward, min=6)
    for side in (".L", ".R"):
        hand = "hand"+side
        if view:
            measure("approach", "sweep behind camera "+side, [hand], *planted, axis=forward, max=0)
        else:
            shoulder = "upperarm"+side
            measure("approach", "long backswing "+side, [hand, shoulder], *planted, axis=forward, min=19)
            measure("approach", "high backswing "+side, [shoulder, hand], *planted, axis=up, min=-3.5, max=3)
    if view:
        measure("attack_load", "draw past ear", ["hand.R"], 0, counts["attack_load"]-1, axis=forward, max=3)
        measure("attack_swing", "late striking arm", ["hand.R"], laid, laid, axis=forward, max=7)
    else:
        measure("attack_load", "elbow behind shoulder", ["lowerarm.R", "upperarm.R"],
                0, counts["attack_load"]-1, axis=forward, min=7)
        # In the footage the elbow waits just below the shoulder, not above it.
        measure("attack_load", "elbow below shoulder", ["lowerarm.R", "upperarm.R"],
                0, counts["attack_load"]-1, axis=up, min=2, max=8)
        measure("attack_swing", "wrist behind shoulder", ["hand.R", "upperarm.R"], laid, laid,
                axis=forward, min=12)
    measure("attack_swing", "guide hand drops", ["hand.L", "hand.R"], laid, laid, axis=(0, 0, 1), min=6)
    if not view:
        measure("attack_swing", "elbow leads", ["hand.R", "lowerarm.R"], laid, at("attack_swing", .95), axis=(1, 0, 0), min=3)
        # Eleven o'clock from the side: a long arm over the shoulder with the hand
        # still a little behind the elbow, then through one o'clock on the snap.
        measure("spike", "eleven o'clock contact", ["upperarm.R", "hand.R"], 0, 0, axis=forward, min=-4, max=.5)
        measure("spike", "hand behind elbow at contact", ["hand.R", "lowerarm.R"], 0, 0, axis=forward, min=1.5, max=4)
        measure("spike", "long arm at contact", ["upperarm.R", "lowerarm.R", "hand.R"], 0, 0, min=150)
        measure("spike", "drive through one o'clock", ["upperarm.R", "hand.R"],
                at("spike", .1), at("spike", .1), axis=forward, min=8)
        measure("spike", "high contact", ["upperarm.R", "hand.R"], 0, 0, axis=(0, 0, 1), min=15)
    return dict(clips=[{k: c[k] for k in ("name", "start", "count", "loop")} for c in clips],
                transitions=joins, pose_checks=rules, plant_checks=[] if view else list(foot_plants(counts)))


# Reflect the absolute joint transforms, keeping the mesh, kit lettering and
# court-relative defensive clips intact. Both rigs share the same frame IDs.
DOMINANT_CLIPS = {"challenge", "approach", "takeoff", "attack_load", "attack_swing", "spike",
                  "roll", "cut", "cut_away", "attack_land", "carry", "float_load",
                  "float_serve", "jump_serve", "serve_land", "scissor", "pancake", "hop_serve"}


def opposite(name):
    if name.endswith((".L", ".R")):
        return name[:-1] + ("L" if name.endswith(".R") else "R")
    return name


def reflect(v):
    return v[0], -v[1], v[2]


def left_variant(model, contract):
    from copy import deepcopy
    from dataclasses import replace
    from iqmharness.skin import pose_bounds

    def mirror(transform):
        rotation, position, *scale = transform
        # Reflect both the bone's local axes and the world axes.
        x, y, z = map(reflect, rotation)
        return ((x, tuple(-v for v in y), z), reflect(position), *scale)

    indices = {joint.name: i for i, joint in enumerate(model.joints)}
    source = [indices[opposite(joint.name)] for joint in model.joints]
    left = replace(model, frames=list(model.frames))
    for clip in contract["clips"]:
        if clip["name"] in DOMINANT_CLIPS:
            for i in range(clip["start"], clip["start"] + clip["count"]):
                frame = model.frames[i]
                left.frames[i] = replace(frame, pose=[mirror(frame.pose[j]) for j in source])
    left.bounds = pose_bounds(left)
    checks = deepcopy(contract)
    for rule in checks["pose_checks"]:
        if rule["clip"] in DOMINANT_CLIPS:
            rule["points"] = [opposite(p) if isinstance(p, str) else
                              dict(joint=opposite(p["joint"]), offset=reflect(p["offset"]))
                              for p in rule["points"]]
            if "axis" in rule:
                rule["axis"] = reflect(rule["axis"])
            rule["name"] = opposite(rule["name"])
    return left, checks


def export_pair(name, model, game, contract, reports):
    from pathlib import Path
    from iqmharness.quality import export, save_json

    def write(label, asset, checks):
        path = Path(game)/"progs"/f"bv_{label}.iqm"
        report = export(asset, path, game, checks, poses=None if reports else 24)
        if reports:
            save_json(Path(reports)/f"{label}.contract.json", checks)
            save_json(Path(reports)/f"{label}.report.json", report)
        return report

    report = write(name, model, contract)
    write(name + "_left", *left_variant(model, contract))
    return report
