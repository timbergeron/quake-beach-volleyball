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
# Fold ring and pinky distal tips into their middle phalanges so two joints
# are freed for an articulated lumbar/thoracic spine within QSS-M's 64-joint cap.
FINGERS = [f"finger{f}-{j}" for f in range(1, 6) for j in range(1, 4)
           if (f, j) not in ((4, 3), (5, 3))]


def axis_rotation(axis, degrees):
    """Rotation rows for a turn about an axis."""
    x, y, z = unit(axis)
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    t = 1-c
    return ((t*x*x+c, t*x*y-s*z, t*x*z+s*y), (t*x*y+s*z, t*y*y+c, t*y*z-s*x), (t*x*z-s*y, t*y*z+s*x, t*z*z+c))


def tuck_thumb(local, lateral, dorsal, grip):
    """Bring the thumb forward alongside the index and flatten the pad."""
    if not grip:
        return local
    tuck = math3.rotation_product(axis_rotation(dorsal, -25*grip), axis_rotation(lateral, -25*grip))
    return math3.rotation_product(tuck, local)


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


def sculpt_athlete(data):
    """Subtle athletic sculpting on the bind mesh: deltoids, arms, quads, calves, jaw.

    Preserves exact standing height, sole elevation, limb bone lengths, UVs and
    topology while replacing the soft default physique with lean beach-athlete
    muscle contours.
    """
    bones = data["bones"]
    segments = []
    for side, s, *_ in SIDES:
        sh = bones["upperarm01"+s]["head"]
        el = bones["lowerarm01"+s]["head"]
        wr = bones["wrist"+s]["head"]
        hip = bones["upperleg01"+s]["head"]
        kn = bones["lowerleg01"+s]["head"]
        an = bones["foot"+s]["head"]
        segments.append((side, s, sh, el, wr, hip, kn, an))

    def proj(p, a, b):
        ab = sub(b, a)
        ab2 = max(dot(ab, ab), 1e-9)
        t = dot(sub(p, a), ab)/ab2
        closest = add(a, mul(ab, max(0, min(1, t))))
        radial = sub(p, closest)
        r = math.sqrt(dot(radial, radial))
        return t, radial, r

    sculpted = []
    for p, w in zip(data["vertices"], data["weights"]):
        dx, dy, dz = 0.0, 0.0, 0.0
        x, y, z = p
        # Subtle masculine jaw/chin definition and athletic trapezius transition.
        if 20.8 < z < 24.4 and x > 0.2 and abs(y) < 3.2:
            jaw = math.exp(-((z-22.4)/.85)**2)*smooth((x-.5)/1.8)*smooth((abs(y)-.6)/1.0)
            dy += math.copysign(.11*jaw, y)
            dx += .05*jaw
        if 17.5 < z < 21.8 and abs(y) < 5.2 and x < 1.2:
            trap = math.exp(-((z-19.2)/1.4)**2)*math.exp(-((abs(y)-2.8)/1.7)**2)*smooth((1.2-x)/2.2)
            dz += .18*trap
            dx -= .06*trap

        for side, s, sh, el, wr, hip, kn, an in segments:
            if side*y <= 0.2:
                continue
            # Upper arm: deltoid cap, bicep/tricep separation, lean elbow taper.
            if any(k.startswith(("upperarm", "shoulder", "clavicle")) and k.endswith(s) for k in w):
                t, radial, r = proj(p, sh, el)
                if -.15 < t < 1.05 and r > .2:
                    u = unit(radial)
                    # Rounded lateral-anterior deltoid cap.
                    deltoid = math.exp(-((t-.14)/.18)**2)*smooth((side*u[1]+.35)/1.1)
                    # Bicep anterior (+X) and tricep posterior-lateral (-X) contour.
                    bicep = math.exp(-((t-.52)/.20)**2)*max(0, u[0])**.8
                    tricep = math.exp(-((t-.46)/.22)**2)*max(0, -u[0]+.25*side*u[1])**.9
                    # Subtle narrowing above elbow so the arm does not read tubular.
                    elbow_taper = math.exp(-((t-.90)/.12)**2)
                    push = .24*deltoid + .14*bicep + .15*tricep - .08*elbow_taper
                    dx += u[0]*push
                    dy += u[1]*push
                    dz += u[2]*push
            # Forearm: proximal brachioradialis fullness tapering cleanly to wrist.
            if any(k.startswith("lowerarm") and k.endswith(s) for k in w):
                t, radial, r = proj(p, el, wr)
                if 0.0 < t < 1.0 and r > .2:
                    u = unit(radial)
                    belly = math.exp(-((t-.28)/.20)**2)*smooth((side*u[1]+u[0]+.6)/1.6)
                    wrist_trim = math.exp(-((t-.84)/.16)**2)
                    push = .13*belly - .08*wrist_trim
                    dx += u[0]*push
                    dy += u[1]*push
                    dz += u[2]*push
            # Thigh: athletic vastus lateralis & rectus femoris quad sweep.
            if any(k.startswith("upperleg") and k.endswith(s) for k in w):
                t, radial, r = proj(p, hip, kn)
                if .15 < t < .95 and r > .3:
                    u = unit(radial)
                    quad = math.exp(-((t-.58)/.22)**2)*max(0, .75*u[0]+.45*side*u[1])**.9
                    knee_trim = math.exp(-((t-.90)/.10)**2)*max(0, -u[0]+.2)
                    push = .20*quad - .09*knee_trim
                    dx += u[0]*push
                    dy += u[1]*push
                    dz += u[2]*push
            # Lower leg: sculpted gastrocnemius calf tapering to a lean Achilles tendon.
            if any(k.startswith("lowerleg") and k.endswith(s) for k in w):
                t, radial, r = proj(p, kn, an)
                if .05 < t < .95 and r > .2:
                    u = unit(radial)
                    calf_back = max(0, -u[0]+.25*abs(u[1]))**.85
                    calf = math.exp(-((t-.33)/.16)**2)*calf_back
                    # Medial/lateral gastroc heads slightly fuller than center groove.
                    gastroc_split = math.exp(-((t-.36)/.15)**2)*max(0, -u[0])*smooth((abs(u[1])-.2)/.5)
                    achilles = math.exp(-((t-.78)/.15)**2)*(1-.4*max(0, u[0]))
                    push = .24*calf + .10*gastroc_split - .14*achilles
                    dx += u[0]*push
                    dy += u[1]*push
                    dz += u[2]*push
        sculpted.append((x+dx, y+dy, z+dz))
    data["vertices"] = sculpted


def joint_name(bone):
    """The game joint that carries a MakeHuman bone."""
    stem, _, side = bone.partition(".")
    side = "."+side if side else ""
    if stem.startswith("finger"):
        if stem == "finger4-3":
            return "finger4-2"+side
        return "finger5-2"+side if stem == "finger5-3" else bone
    for prefixes, target in ((("clavicle", "shoulder"), "clavicle"), (("upperarm",), "upperarm"),
                             (("lowerarm",), "lowerarm"), (("wrist", "metacarpal"), "hand"),
                             (("pelvis",), "pelvis"), (("upperleg",), "upperleg"),
                             (("lowerleg",), "lowerleg"), (("foot", "toe"), "foot")):
        if stem.startswith(prefixes):
            return target+side
    if stem in ("spine01",) or stem.startswith("breast"):
        return "chest"
    if stem in ("spine02", "spine03"):
        return "spine"
    return "torso" if stem.startswith(("root", "spine")) else "head"


def skeleton():
    """Joint names and parents, in file order."""
    result = [("torso", None), ("spine", "torso"), ("chest", "spine"), ("neck", "chest"), ("head", "chest")]
    for _, s, *_ in SIDES:
        result += [("clavicle"+s, "chest"), ("shoulder_a"+s, "clavicle"+s), ("shoulder_b"+s, "clavicle"+s),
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
        result = route(result, ("chest", "spine", "torso", "clavicle"+s), ("shoulder_a"+s, "shoulder_b"+s, "upperarm"+s))
        result = route(result, ("upperarm"+s,), ("elbow"+s, "lowerarm"+s))
        result = route(result, ("forearm_twist"+s,), ("wrist"+s, "hand"+s))
        result = route(result, ("torso", "pelvis"+s), ("hip"+s, "upperleg"+s))
        result = route(result, ("upperleg"+s,), ("knee"+s, "lowerleg"+s))
        result = route(result, ("lowerleg"+s,), ("ankle"+s, "foot"+s))
    result = route(result, ("chest", "spine", "torso"), ("neck", "head"))
    return {name: w for name, w in result.items() if w > 1e-6}


@lru_cache(maxsize=1)
def rig():
    """The fitted body: triangles, UV corners, joint weights and bind joints."""
    data = json.loads((player.HERE/"resources/anatomy/body-rig.json").read_text())
    fit_limbs(data)
    sculpt_athlete(data)
    triangulate(data)
    data["joint_weights"] = [game_weights(p, w, data["bones"]) for p, w in zip(data["vertices"], data["weights"])]
    bones, bind = data["bones"], {"torso": (0, 0, 0)}
    head = bones["head"]
    center = mix(head["head"], head["tail"], .5)
    data["head_center"] = center
    bind["spine"] = tuple(bones["spine03"]["head"])
    bind["chest"] = tuple(bones["spine01"]["head"])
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


def _shoulder_world(state, side):
    torso_rot = euler(state["torso"])
    chest_angles = state.get("chest", (0, 0, 0))
    hip = add(state["hip"], (0, 0, 8*(1-smooth((state["torso"][0]-40)/25))))
    p = (0, side*6.6, 16.1)
    if any(chest_angles):
        spine_p = (-0.79, 0, 5.54)
        p = add(spine_p, rotate(sub(p, spine_p), chest_angles))
    return add(hip, math3.rotate(torso_rot, p))


def shoulder_joint(state, chest, side, target):
    """The collarbone's turn toward a wrist target, and the shoulder it carries.

    Real shoulders rise with overhead reach, protract slightly when reaching
    forward (pass platform, pike block) and retract on the bow windup.
    """
    s, bind = ".L" if side > 0 else ".R", rig()["bind"]
    clavicle, shoulder = bind["clavicle"+s], bind["upperarm"+s]
    ur = unit(math3.rotate(math3.transpose(chest[0]), sub(target, math3.apply(chest, shoulder))))
    lift = 24*smooth((ur[2]+.35)/1.25)
    protract = 10*max(-1, min(1, ur[0]*.85 - .15*max(0, -ur[0])))
    turn = math3.rotation_product(axis_rotation((0, 0, 1), -side*protract), axis_rotation((1, 0, 0), side*lift))
    moved = math3.concat(chest, about(turn, clavicle, clavicle))
    return moved, math3.apply(moved, shoulder)


def trunk(state):
    """Skinning transforms of the torso, spine and chest."""
    bind = rig()["bind"]
    # Tall athlete proportions: hips about a metre above the sand. Prone poses
    # keep their low hip origin.
    hip = add(state["hip"], (0, 0, 8*(1-smooth((state["torso"][0]-40)/25))))
    torso = euler(state["torso"]), hip
    chest_angles = state.get("chest", (0, 0, 0))
    # Split thoracic arch/flexion and hip-shoulder separation smoothly across
    # the mid-spine and upper ribcage joints.
    spine = math3.concat(torso, about(euler(mul(chest_angles, .45)), bind["spine"], bind["spine"]))
    chest = math3.concat(spine, about(euler(mul(chest_angles, .55)), bind["chest"], bind["chest"]))
    return torso, spine, chest


def aimed(state):
    """Place the hitting wrist and elbow from a pose's measured arm directions."""
    share, *angles = state["aim"]
    if share <= 0:
        return state
    upper, fore = ((math.sin(math.radians(a))*math.cos(math.radians(out)), -math.sin(math.radians(out)),
                    math.cos(math.radians(a))*math.cos(math.radians(out))) for a, out in zip(angles[::2], angles[1::2]))
    reach = add(mul(upper, ARM[0]), mul(fore, ARM[1]))
    chest = trunk(state)[2]
    # The collarbone follows the direction of the reach, not its exact end.
    target = add(math3.apply(chest, rig()["bind"]["upperarm.R"]), reach)
    for _ in range(4):
        target = add(shoulder_joint(state, chest, -1, target)[1], reach)
    pole = unit(sub(upper, mul(unit(reach), dot(upper, unit(reach)))))
    return state | dict(right=mix(state["right"], target, share), rp=mix(unit(state["rp"]), pole, share))


def around_shoulder(clip, t, state):
    """Carry both hands around the shoulders at a steady speed through the keys.

    The side-view angle turns the short way from each key to the next, 0 hanging
    and positive in front, while the reach and sideways offset follow along.
    """
    for side, _, hand_key, *_ in SIDES:
        keys, last = [], None
        for time, pose in clip.keys:
            x, y, z = sub(pose[hand_key], _shoulder_world(pose, side))
            angle = math.degrees(math.atan2(x, -z))
            if last is not None:
                angle = last+(angle-last+180) % 360-180
            last = angle
            keys.append((time, (angle, math.hypot(x, z), y)))
        angle, reach, y = player.flow(keys, t)
        angle = math.radians(angle)
        state[hand_key] = add(_shoulder_world(state, side), (reach*math.sin(angle), y, -reach*math.cos(angle)))
    return state


def sample(clip, t):
    """One authored state, with arms that swing past the shoulder in an arc.

    Hand keys interpolate in a straight line. From behind the hips to overhead
    that line runs through the shoulder, which would fold the arm flat.
    """
    state = clip.sample(t)
    if clip.arc:
        return aimed(around_shoulder(clip, t, state))
    for (ta, a), (tb, b) in zip(clip.keys, clip.keys[1:]):
        if ta <= t <= tb and tb > ta:
            break
    # Linear wrist interpolation cuts inside the arc and buckles both
    # elbows, especially while turning into a wide receive.
    if a["joined"] == b["joined"] == 1:
        arc = player.platform(state, *state["platform_arc"])
        # Keep the interpolated elbow poles selected by natural_arms.
        # Restoring the authored poles here twists the shoulders at the join.
        for key in ("left", "right", "lh", "rh"):
            state[key] = arc[key]
        return state
    share = smooth((t-ta)/(tb-ta))
    for side, _, hand_key, *_ in SIDES:
        size = lambda v: math.sqrt(dot(v, v))
        wanted = min(19, mix(size(sub(a[hand_key], _shoulder_world(a, side))),
                             size(sub(b[hand_key], _shoulder_world(b, side))), share))
        reach = sub(state[hand_key], _shoulder_world(state, side))
        missing = wanted-size(reach)
        if missing > 2:
            forward = math.sqrt(max(0, wanted**2-size(reach)**2))*smooth((missing-2)/4)
            state[hand_key] = add(state[hand_key], (forward, 0, 0))
    return state


def solve(state, data=None):
    """Skinning transforms (bind to pose) for one authored state, plus wrists."""
    data = data or rig()
    bones, bind = data["bones"], data["bind"]
    torso, spine, chest = trunk(state)
    hip, chest_angles = torso[1], state.get("chest", (0, 0, 0))
    result, wrists = {"torso": torso, "spine": spine, "chest": chest}, []
    upper_world = lambda p: math3.apply(chest, p)
    foot_yaws = state.get("foot_yaw", (10, -10))
    for side, s, hand_key, pole_key, foot_key in SIDES:
        target = state[hand_key]
        hand_angles = state["lh"] if side > 0 and "lh" in state else (
            state["rh"] if side < 0 and "rh" in state else state["hands"])
        pitch, roll, yaw = hand_angles
        # If explicit per-hand angles were given, apply them directly without
        # re-mirroring roll/yaw; shared `hands` mirrors left/right automatically.
        if (side > 0 and "lh" in state) or (side < 0 and "rh" in state):
            hand_rot_angles = (pitch, roll, yaw)
        else:
            hand_rot_angles = (pitch, side*roll, side*yaw)
        finger_val = state["lfingers"] if side > 0 and "lfingers" in state else (
            state["rfingers"] if side < 0 and "rfingers" in state else state["fingers"])
        result["clavicle"+s], shoulder = shoulder_joint(state, chest, side, target)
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
        columns = [rotate(a, hand_rot_angles) for a in IDENTITY]
        columns[1] = mul(columns[1], -side)
        if state["carry"]:
            # A runner's hand is carried in line with the forearm, thumb on top.
            along = unit(sub(wrist, elbow))
            thumb = (.35, -side*.25, 1)
            thumb = unit(sub(thumb, mul(along, dot(thumb, along))))
            columns = [along, thumb, mul(cross(along, thumb), -side)]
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
            # Natural human cascade: index slightly straighter, pinky slightly more curled.
            # A limp hand curls more from index to pinky, mostly at the middle joint.
            loose = state["loose"] if side > 0 else 0
            cascade = mix((1.0, .88, .96, 1.04, 1.12)[number-1], (1.0, .66, .88, 1.12, 1.32)[number-1], loose)
            curl = min(finger_val*cascade, .64)*mix((48, 65, 40)[joint-1], (38, 66, 34)[joint-1], loose)
            # Wrap the outer fingers from the knuckles, leaving the index
            # and thumb open around the lower half of the ball.
            if joint == 1 and number >= 3:
                wrap = smooth((finger_val-.18)/.18)
                curl += mix(9, (4, 17, 30)[number-3], wrap)*state["dish"]
            bend = unit(cross(sub(bone["tail"], bone["head"]), mul(dorsal, -1)))
            local = axis_rotation(bend, curl*(.35 if number == 1 else 1))
            if joint == 1 and number > 1 and state["spread"]:
                # Fan at the knuckles in the palm plane. The guide hand
                # closes as the hitting hand opens.
                spread = state["spread"]*(1-loose)
                if spread > 0:
                    # A setter cups a sphere with spread, flexed fingers.
                    spread *= 1-(1-state["dish"])*smooth((finger_val-.15)/.25)
                local = math3.rotation_product(axis_rotation(dorsal, -side*spread*(3.3-number)), local)
            if number == 1 and joint == 1:
                local = math3.rotation_product(axis_rotation(longitudinal, -side*finger_val*18), local)
                # Spread from the base of the thumb to support the ball
                # from below while the fingers wrap up around its sides.
                thumb_angle = 27*state["dish"] + state["thumb_fan"]
                if thumb_angle:
                    local = math3.rotation_product(axis_rotation(dorsal, -side*thumb_angle), local)
                local = tuck_thumb(local, mul(lateral, -side), mul(dorsal, -side), state["joined"])
            result[name+s] = math3.concat(parent, about(local, bone["head"], bone["head"]))
        root = add(hip, (HIP_JOINT[0], side*HIP_JOINT[1], HIP_JOINT[2]))
        knee_pole = state.get("lknee" if side > 0 else "rknee", (1, side*.22, 0))
        knee, ankle = player.ik(root, add(state[foot_key], (0, 0, data["ankle_lift"])), LEG, knee_pole)
        result["pelvis"+s] = (math3.slerp(torso[0], IDENTITY, .45), hip)
        for name, start, end, following in (("upperleg", root, knee, "lowerleg"), ("lowerleg", knee, ankle, "foot")):
            swing = align(sub(bind[following+s], bind[name+s]), sub(end, start))
            result[name+s] = about(swing, bind[name+s], start)
        foot_pitch = state["feet"][0 if side > 0 else 1]
        foot_yaw = foot_yaws[0 if side > 0 else 1]
        foot = euler((foot_pitch, 0, -foot_yaw))
        result["foot"+s] = about(foot, bind["foot"+s], ankle)
        for helper, first, second, amount in (("shoulder_a", "clavicle", "upperarm", 1/3),
                                              ("shoulder_b", "clavicle", "upperarm", 2/3),
                                              ("elbow", "upperarm", "lowerarm", .5),
                                              ("wrist", "forearm_twist", "hand", .5), ("hip", "pelvis", "upperleg", .5),
                                              ("knee", "upperleg", "lowerleg", .5), ("ankle", "lowerleg", "foot", .5)):
            result[helper+s] = halfway(result[first+s], result[second+s], bind[helper+s], amount)
        wrists.append(wrist)
    angles = tuple(a+b+c for a, b, c in zip(state["torso"], chest_angles, state["head"]))
    result["head"] = about(euler(angles), bind["head"], upper_world(bind["head"]))
    result["neck"] = halfway(result["chest"], result["head"], bind["neck"])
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
    elbow = math3.apply(math3.invert(pose["chest"]), joint)
    if elbow[2] < 19:
        strain += 4*max(0, 1-(abs(elbow[1]) if elbow[0] > -6 else 9)/9)**2*10*(elbow[0] < 6)
    return strain+max(0, 3-side*elbow[1])**2*.2


def natural_arms(state):
    """Choose each elbow's direction. Authored poses fix hands, not elbows.

    A pose with ``elbows`` set also asks for its own direction, which then
    outweighs comfort by that much.
    """
    result = aimed(state)
    state = result = dict(result)
    for side, _, hand_key, pole_key, _ in SIDES:
        if side < 0 and state["aim"][0] == 1:
            continue        # Measured along with the wrist.
        direction = unit(sub(state[hand_key], _shoulder_world(state, side)))
        first = unit(cross(direction, (0, 0, 1) if abs(direction[2]) < .95 else (1, 0, 0)))
        second = cross(direction, first)
        wanted = state[pole_key]
        wanted = unit(sub(wanted, mul(direction, dot(wanted, direction))))
        options = []
        for step in range(36):
            angle = math.tau*step/36
            pole = add(mul(first, math.cos(angle)), mul(second, math.sin(angle)))
            asked = 12*state["elbows"]*(1-dot(pole, wanted))
            options.append((arm_strain({**result, pole_key: pole}, side)+asked, step, pole))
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
