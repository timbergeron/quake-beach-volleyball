# SPDX-License-Identifier: GPL-2.0-or-later
"""Skeleton, skin weights and volleyball poses for the anatomical athlete.

The CC0 MakeHuman body supplies the bind mesh and weights. Its 163 bones become
a 62-joint game skeleton, because QSS-M skins at most 64 joints on the GPU. The
authored clips drive that skeleton through two-bone IK.
"""
from dataclasses import replace
from functools import lru_cache
import json
import math

import player_assets as player
from anatomy_mesh import triangulate
from player_assets import add, sub, mul, dot, cross, unit, rotate, transform, mix, smooth, iqm_harness

iqm_harness()
from iqmharness import math3
from iqmharness.skin import halfway

IDENTITY = math3.IDENTITY
# The IK solver's limb lengths. The bind mesh is fitted to them once, so a
# posed limb never stretches.
ARM, LEG = (10.6, 10.2), (15.4, 14.6)
HIP_JOINT = (0, 3.5, -2)
HEAD_PIVOT_Z = 27
SIDES = ((1, ".L", "left", "lp", "lf"), (-1, ".R", "right", "rp", "rf"))
FINGERS = [f"finger{f}-{j}" for f in range(1, 6) for j in range(1, 4) if (f, j) != (5, 3)]


def axis_rotation(axis, degrees):
    """Rotation rows for a turn about an axis."""
    x, y, z = unit(axis)
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    t = 1-c
    return ((t*x*x+c, t*x*y-s*z, t*x*z+s*y), (t*x*y+s*z, t*y*y+c, t*y*z-s*x), (t*x*z-s*y, t*y*z+s*x, t*z*z+c))


def align(a, b):
    a, b = unit(a), unit(b)
    axis, cosine = cross(a, b), max(-1, min(1, dot(a, b)))
    if dot(axis, axis) < 1e-10:
        return IDENTITY if cosine > 0 else axis_rotation((0, 1, 0), 180)
    return axis_rotation(axis, math.degrees(math.acos(cosine)))


def euler(angles):
    """Rows of the pitch, roll, yaw rotation that player_assets.rotate applies."""
    return math3.transpose(tuple(rotate(a, angles) for a in IDENTITY))


def about(rotation, pivot, target):
    """A skinning transform that carries ``pivot`` to ``target``."""
    return rotation, sub(target, math3.rotate(rotation, pivot))


def limb_frame(along, normal):
    """Columns-to-rows frame of a limb: its direction and its bending plane."""
    along = unit(along)
    normal = unit(sub(normal, mul(along, dot(along, normal))))
    return along, normal, cross(along, normal)


def turn_between(before, after):
    """The rotation that carries one orthonormal frame onto another."""
    return math3.rotation_product(math3.transpose(after), before)


def twist(rotation, axis):
    """The signed angle a rotation turns about an axis, in degrees."""
    x, y, z, w = math3.quaternion(rotation)
    angle = 2*math.degrees(math.atan2(dot((x, y, z), unit(axis)), w))
    return (angle+180) % 360-180


def fit_limbs(data):
    """Give the bind mesh the exact limb lengths and hip joints that IK uses."""
    bones, moves = data["bones"], {}
    for side, suffix, *_ in SIDES:
        def chain(names, start, lengths, offset, tail):
            for (group, end), length in zip(names, lengths):
                a, b = bones[start]["head"], bones[end]["head"]
                axis = sub(b, a)
                stretch = mul(unit(axis), length-math.sqrt(dot(axis, axis)))
                for name in group:
                    moves[name] = (a, axis, offset, stretch)
                offset, start = add(offset, stretch), end
            for name in bones:
                if name.endswith(suffix) and name.startswith(tail):
                    moves[name] = ((0, 0, 0), (1, 0, 0), offset, (0, 0, 0))
        s = suffix
        chain((((f"upperarm01{s}", f"upperarm02{s}"), f"lowerarm01{s}"),
               ((f"lowerarm01{s}", f"lowerarm02{s}"), f"wrist{s}")), f"upperarm01{s}", ARM, (0, 0, 0),
              ("wrist", "metacarpal", "finger"))
        hip = bones[f"upperleg01{s}"]["head"]
        joint = (HIP_JOINT[0], side*HIP_JOINT[1], HIP_JOINT[2])
        moves[f"pelvis{s}"] = ((0, 0, 0), hip, (0, 0, 0), mul(sub(joint, hip), .35))
        chain((((f"upperleg01{s}", f"upperleg02{s}"), f"lowerleg01{s}"),
               ((f"lowerleg01{s}", f"lowerleg02{s}"), f"foot{s}")), f"upperleg01{s}", LEG, sub(joint, hip),
              ("foot", "toe"))

    def moved(point, weights):
        total = (0, 0, 0)
        for name, weight in weights.items():
            if name in moves:
                start, axis, offset, stretch = moves[name]
                t = max(0, min(1, dot(sub(point, start), axis)/dot(axis, axis)))
                total = add(total, mul(add(offset, mul(stretch, t)), weight))
        return add(point, total)

    data["vertices"] = [moved(p, w) for p, w in zip(data["vertices"], data["weights"])]
    for name, bone in list(bones.items()):
        # A joint sits at the start of its own segment.
        bones[name] = dict(bone, head=moved(bone["head"], {name: 1}), tail=moved(bone["tail"], {name: 1}))


def joint_name(bone):
    """The game joint that carries a MakeHuman bone."""
    stem, _, side = bone.partition(".")
    side = "."+side if side else ""
    if stem.startswith("finger"):
        return "finger5-2"+side if stem == "finger5-3" else bone
    for prefixes, target in ((("clavicle", "shoulder"), "clavicle"), (("upperarm",), "upperarm"),
                             (("lowerarm",), "lowerarm"), (("wrist", "metacarpal"), "hand"),
                             (("pelvis",), "pelvis"), (("upperleg",), "upperleg"),
                             (("lowerleg",), "lowerleg"), (("foot", "toe"), "foot")):
        if stem.startswith(prefixes):
            return target+side
    return "torso" if stem.startswith(("root", "spine", "breast")) else "head"


def skeleton():
    """Joint names and parents, in file order."""
    result = [("torso", None), ("neck", "torso"), ("head", "torso")]
    for _, s, *_ in SIDES:
        result += [("clavicle"+s, "torso"), ("shoulder_a"+s, "clavicle"+s), ("shoulder_b"+s, "clavicle"+s),
                   ("upperarm"+s, "clavicle"+s), ("elbow"+s, "upperarm"+s), ("lowerarm"+s, "upperarm"+s),
                   ("forearm_twist"+s, "lowerarm"+s), ("wrist"+s, "lowerarm"+s), ("hand"+s, "lowerarm"+s)]
        result += [(name+s, "hand"+s if name[-1] == "1" else name[:-1]+str(int(name[-1])-1)+s) for name in FINGERS]
        result += [("pelvis"+s, "torso"), ("hip"+s, "pelvis"+s), ("upperleg"+s, "pelvis"+s), ("knee"+s, "upperleg"+s),
                   ("lowerleg"+s, "upperleg"+s), ("ankle"+s, "lowerleg"+s), ("foot"+s, "lowerleg"+s)]
    return result


JOINTS = skeleton()


def route(weights, bases, chain):
    """Spread a base-to-end blend over the helper joints between them."""
    end = weights.get(chain[-1], 0)
    held = {name: weights[name] for name in bases if weights.get(name, 0) > 0}
    base = sum(held.values())
    if not end or not base:
        return weights
    result = {k: w for k, w in weights.items() if k not in held and k != chain[-1]}
    position = end/(end+base)*len(chain)
    low = min(len(chain)-1, int(position))
    for index, share in ((low, 1-(position-low)), (low+1, position-low)):
        if share <= 0:
            continue
        if index:
            result[chain[index-1]] = result.get(chain[index-1], 0)+share*(end+base)
        else:
            for name, weight in held.items():
                result[name] = result.get(name, 0)+share*(end+base)*weight/base
    return result


def game_weights(point, weights, bones):
    """Map a vertex's MakeHuman weights onto the game skeleton."""
    result = {}
    for name, weight in weights.items():
        name = joint_name(name)
        result[name] = result.get(name, 0)+weight
    for _, s, *_ in SIDES:
        arm = result.get("lowerarm"+s, 0)
        if arm:
            a, b = bones["lowerarm01"+s]["head"], bones["wrist"+s]["head"]
            axis = sub(b, a)
            turning = arm*smooth((dot(sub(point, a), axis)/dot(axis, axis)-.12)/.80)
            result["lowerarm"+s], result["forearm_twist"+s] = arm-turning, turning
        result = route(result, ("torso", "clavicle"+s), ("shoulder_a"+s, "shoulder_b"+s, "upperarm"+s))
        result = route(result, ("upperarm"+s,), ("elbow"+s, "lowerarm"+s))
        result = route(result, ("forearm_twist"+s,), ("wrist"+s, "hand"+s))
        result = route(result, ("torso", "pelvis"+s), ("hip"+s, "upperleg"+s))
        result = route(result, ("upperleg"+s,), ("knee"+s, "lowerleg"+s))
        result = route(result, ("lowerleg"+s,), ("ankle"+s, "foot"+s))
    result = route(result, ("torso",), ("neck", "head"))
    return {name: w for name, w in result.items() if w > 1e-6}


@lru_cache(maxsize=1)
def rig():
    """The fitted body: triangles, UV corners, joint weights and bind joints."""
    data = json.loads((player.HERE/"resources/anatomy/body-rig.json").read_text())
    fit_limbs(data)
    triangulate(data)
    data["joint_weights"] = [game_weights(p, w, data["bones"]) for p, w in zip(data["vertices"], data["weights"])]
    bones, bind = data["bones"], {"torso": (0, 0, 0)}
    head = bones["head"]
    center = mix(head["head"], head["tail"], .5)
    data["head_center"] = center
    bind["neck"] = bind["head"] = bones["neck02"]["head"]
    for _, s, *_ in SIDES:
        for joint, bone in (("clavicle", "clavicle"), ("shoulder_a", "upperarm01"), ("shoulder_b", "upperarm01"),
                            ("upperarm", "upperarm01"), ("elbow", "lowerarm01"), ("lowerarm", "lowerarm01"),
                            ("forearm_twist", "wrist"), ("wrist", "wrist"), ("hand", "wrist"),
                            ("pelvis", "pelvis"), ("hip", "upperleg01"), ("upperleg", "upperleg01"),
                            ("knee", "lowerleg01"), ("lowerleg", "lowerleg01"), ("ankle", "foot"), ("foot", "foot")):
            bind[joint+s] = tuple(bones[bone+s]["head"])
        for name in FINGERS:
            bind[name+s] = tuple(bones[name+s]["head"])
    data["bind"] = bind
    # Authored foot targets put the ankle 1.5 units above the sand. Raise them
    # by whatever this body's own ankle height adds, so soles rest on it.
    sole = min(p[2] for p, w in zip(data["vertices"], data["weights"]) if any(n.startswith("foot") for n in w))
    data["ankle_lift"] = bind["foot.L"][2]-sole-1.5
    return data


def sample(clip, t):
    """One authored state, with arms that swing past the shoulder in an arc.

    Hand keys interpolate in a straight line. From behind the hips to overhead
    that line runs through the shoulder, which would fold the arm flat.
    """
    state = clip.sample(t)
    for (ta, a), (tb, b) in zip(clip.keys, clip.keys[1:]):
        if ta <= t <= tb and tb > ta:
            break
    share = smooth((t-ta)/(tb-ta))
    for side, _, hand_key, *_ in SIDES:
        shoulder = lambda s: add(add(s["hip"], (0, 0, 8)), rotate((0, side*6.6, 16.1), s["torso"]))
        size = lambda v: math.sqrt(dot(v, v))
        wanted = min(19, mix(size(sub(a[hand_key], shoulder(a))), size(sub(b[hand_key], shoulder(b))), share))
        reach = sub(state[hand_key], shoulder(state))
        missing = wanted-size(reach)
        if missing > 2:
            forward = math.sqrt(max(0, wanted**2-size(reach)**2))*smooth((missing-2)/4)
            state[hand_key] = add(state[hand_key], (forward, 0, 0))
    return state


def solve(state, data=None):
    """Skinning transforms (bind to pose) for one authored state, plus wrists."""
    data = data or rig()
    bones, bind = data["bones"], data["bind"]
    # Tall athlete proportions: hips about a metre above the sand. Prone poses
    # keep their low hip origin.
    hip = add(state["hip"], (0, 0, 8*(1-smooth((state["torso"][0]-40)/25))))
    torso = euler(state["torso"]), hip
    result, wrists = {"torso": torso}, []
    world = lambda p: math3.apply(torso, p)
    pitch, roll, yaw = state["hands"]
    for side, s, hand_key, pole_key, foot_key in SIDES:
        target = state[hand_key]
        # Real shoulders rise with the arm. Without this, overhead arms leave
        # the trapezius flat and the armpit torn open.
        clavicle, shoulder = bind["clavicle"+s], bind["upperarm"+s]
        reach = math3.rotate(math3.transpose(torso[0]), sub(target, world(shoulder)))
        lift = 24*smooth((unit(reach)[2]+.35)/1.25)
        result["clavicle"+s] = math3.concat(torso, about(axis_rotation((1, 0, 0), side*lift), clavicle, clavicle))
        shoulder = math3.apply(result["clavicle"+s], shoulder)
        elbow, wrist = player.ik(shoulder, target, ARM, state[pole_key])
        # Orient both bones by the bending plane, so the forearm always folds
        # toward the inside of the elbow.
        upper, lower = (sub(bind[b+s], bind[a+s]) for a, b in (("upperarm", "lowerarm"), ("lowerarm", "hand")))
        rest, plane = cross(upper, lower), cross(state[pole_key], sub(wrist, shoulder))
        for name, before, start, end in (("upperarm", upper, shoulder, elbow), ("lowerarm", lower, elbow, wrist)):
            turn = turn_between(limb_frame(before, rest), limb_frame(sub(end, start), plane))
            result[name+s] = about(turn, bind[name+s], start)
        bind_wrist = bind["hand"+s]
        longitudinal = unit(sub(bones["finger3-3"+s]["tail"], bind_wrist))
        lateral = sub(bones["finger2-1"+s]["head"], bones["finger5-1"+s]["head"])
        lateral = unit(sub(lateral, mul(longitudinal, dot(lateral, longitudinal))))
        dorsal = mul(cross(longitudinal, lateral), -side)
        columns = [rotate(a, (pitch, side*roll, side*yaw)) for a in IDENTITY]
        columns[1] = mul(columns[1], -side)
        hand = math3.rotation_product(math3.transpose(columns), (longitudinal, lateral, dorsal))
        result["hand"+s] = about(hand, bind_wrist, wrist)
        # Carry half of the wrist's turn along the forearm, as the radius does.
        lower = result["lowerarm"+s]
        axis = sub(bind_wrist, bind["lowerarm"+s])
        relative = math3.rotation_product(math3.transpose(lower[0]), hand)
        turned = math3.rotation_product(lower[0], axis_rotation(axis, .5*twist(relative, axis)))
        result["forearm_twist"+s] = about(turned, bind_wrist, wrist)
        for name in FINGERS:
            number, joint = int(name[6]), int(name[8])
            parent = result["hand"+s if joint == 1 else name[:-1]+str(joint-1)+s]
            bone = bones[name+s]
            curl = min(state["fingers"], .62)*(48, 65, 40)[joint-1]
            bend = unit(cross(sub(bone["tail"], bone["head"]), mul(dorsal, -1)))
            local = axis_rotation(bend, curl*(.35 if number == 1 else 1))
            if number == 1 and joint == 1:
                local = math3.rotation_product(axis_rotation(longitudinal, -side*state["fingers"]*18), local)
            result[name+s] = math3.concat(parent, about(local, bone["head"], bone["head"]))
        root = add(hip, (HIP_JOINT[0], side*HIP_JOINT[1], HIP_JOINT[2]))
        knee, ankle = player.ik(root, add(state[foot_key], (0, 0, data["ankle_lift"])), LEG, (1, 0, 0))
        result["pelvis"+s] = (math3.slerp(torso[0], IDENTITY, .5), hip)
        for name, start, end, following in (("upperleg", root, knee, "lowerleg"), ("lowerleg", knee, ankle, "foot")):
            swing = align(sub(bind[following+s], bind[name+s]), sub(end, start))
            result[name+s] = about(swing, bind[name+s], start)
        foot = euler((state["feet"][0 if side > 0 else 1], 0, -side*8))
        result["foot"+s] = about(foot, bind["foot"+s], ankle)
        for helper, first, second, amount in (("shoulder_a", "clavicle", "upperarm", 1/3),
                                              ("shoulder_b", "clavicle", "upperarm", 2/3),
                                              ("elbow", "upperarm", "lowerarm", .5),
                                              ("wrist", "forearm_twist", "hand", .5), ("hip", "pelvis", "upperleg", .5),
                                              ("knee", "upperleg", "lowerleg", .5), ("ankle", "lowerleg", "foot", .5)):
            result[helper+s] = halfway(result[first+s], result[second+s], bind[helper+s], amount)
        wrists.append(wrist)
    angles = tuple(a+b for a, b in zip(state["torso"], state["head"]))
    result["head"] = about(euler(angles), bind["head"], world(bind["head"]))
    result["neck"] = halfway(result["torso"], result["head"], bind["neck"])
    return result, wrists


def arm_strain(state, side):
    """How far a pose turns one arm from comfort: shoulder and wrist twist."""
    s = ".L" if side > 0 else ".R"
    bind, (pose, _) = rig()["bind"], solve(state)
    strain = 0
    for parent, child, axis, limit in (("clavicle", "upperarm", ("upperarm", "lowerarm"), 55),
                                       ("lowerarm", "hand", ("lowerarm", "hand"), 60)):
        relative = math3.rotation_product(math3.transpose(pose[parent+s][0]), pose[child+s][0])
        strain += (twist(relative, sub(bind[axis[1]+s], bind[axis[0]+s]))/limit)**2
    # Relaxed elbows hang. Keep them out of the chest and off the midline too.
    joint = math3.apply(pose["lowerarm"+s], bind["lowerarm"+s])
    shoulder, hand = math3.apply(pose["upperarm"+s], bind["upperarm"+s]), math3.apply(pose["hand"+s], bind["hand"+s])
    strain += .14*max(0, joint[2]-(shoulder[2]+hand[2])/2+3)*smooth((shoulder[2]-hand[2]+2)/6)
    elbow = math3.apply(math3.invert(pose["torso"]), joint)
    if elbow[2] < 19:
        strain += 4*max(0, 1-(abs(elbow[1]) if elbow[0] > -6 else 9)/9)**2*10*(elbow[0] < 6)
    return strain+max(0, 3-side*elbow[1])**2*.2


def natural_arms(state):
    """Choose each elbow's direction. Authored poses fix hands, not elbows."""
    result = dict(state)
    for side, _, hand_key, pole_key, _ in SIDES:
        direction = unit(sub(state[hand_key], add(state["hip"], rotate((0, side*7, 24), state["torso"]))))
        first = unit(cross(direction, (0, 0, 1) if abs(direction[2]) < .95 else (1, 0, 0)))
        second = cross(direction, first)
        options = []
        for step in range(36):
            angle = math.tau*step/36
            pole = add(mul(first, math.cos(angle)), mul(second, math.sin(angle)))
            options.append((arm_strain({**result, pole_key: pole}, side), step, pole))
        result[pole_key] = min(options)[2]
    return result


@lru_cache(maxsize=1)
def clips():
    """The authored clips with anatomical elbows."""
    cache, result = {}, []
    for clip in player.CLIPS:
        keys = []
        for time, state in clip.keys:
            key = repr(sorted(state.items()))
            if key not in cache:
                cache[key] = natural_arms(state)
            keys.append((time, cache[key]))
        result.append(replace(clip, keys=keys))
    return result
