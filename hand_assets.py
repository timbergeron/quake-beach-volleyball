#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Anatomical first-person hands, with authored volleyball-specific poses.

The trimmed bind mesh, UVs and joint weights are CC0 MakeHuman assets. The
skeleton, forearms and motion are original. Both hands live in one skinned IQM.
Its first 389 frames match the athlete's, so body and view model animate
together without changing ball physics.
"""
import argparse
from collections import Counter
from functools import lru_cache
import json
import math
from pathlib import Path

from anatomy_mesh import refine_quads, triangulate
from athlete_rig import about, align, axis_rotation, euler
from player_assets import HERE, CLIPS, FPS, FRAME_COUNT, add, sub, mul, dot, cross, unit, mix, smooth
from kit_texture import noise
from surface_kit import Surface, corners, occlusion, surfels
from iqmharness.format import Frame, Joint, Mesh, Model
from iqmharness.math3 import IDENTITY, REST, concat, rotation_product
from iqmharness.materials import write_tga
from iqmharness.quality import export, save_json
from iqmharness.skin import add_cull_bounds, halfway, merge, reduce_weights, route_weights

CUT_CLIP = next(c for c in CLIPS if c.name == "cut")
HAND_FRAME_COUNT = FRAME_COUNT + CUT_CLIP.count
VIEW_EXTENSION_SCALE = .85
FOREARM_LENGTH = 27
ELBOW = (4, 12, -15)            # Below and outside the camera.
SIDES = ((1, ".L"), (-1, ".R"))
FINGERS = [f"finger{f}-{j}" for f in range(1, 6) for j in range(1, 4)]
# Knuckle and middle joints bend furthest, so each gets a halfway helper.
KNUCKLES = [f"finger{f}-{j}" for f in range(1, 6) for j in (1, 2)]
CONTRACT = dict(frames=HAND_FRAME_COUNT, skins=1, triangle_budget=60000)


def hand_manifest():
    from player_assets import animation_manifest
    manifest = animation_manifest()
    manifest["frames"] = HAND_FRAME_COUNT
    notes = dict(
        set_load="Hands rise near the forehead; spread fingers and opposed thumbs yield into a deep cradle.",
        set="Fingers extend through release, then wrists and hands return to the relaxed pose.",
        float_load="The guide palm lifts under the toss while the hitting hand draws back with relaxed fingers.",
        float_serve="A firm palm pushes straight through contact before a relaxed return.",
        cut="Forearm and wrist turn inward; the hitting arm follows across the body.")
    for clip in manifest["clips"]:
        if clip["name"] in notes:
            clip["note"] = notes[clip["name"]]
    manifest["clips"].append(dict(name="cut_away", start=FRAME_COUNT,
        count=CUT_CLIP.count, seconds=CUT_CLIP.seconds, loop=False, contact=0,
        note="Wrist-away cut: forearm turns outward and follows to the hitting side."))
    return manifest


def motion(clip, t, side):
    """Camera-space wrist, finger direction, dorsal roll, three curl angles.

    Setting yields under the forehead, then extends through the ball. A float
    serve keeps the palm firm through contact. A cut has lateral wrist rotation
    rather than the float's straight push. Each returns to the same relaxed pose.
    """
    neutral = ((16, side*6.0, -10.5), (15, 0, -side*10), (10, 18, 10), 3, 8)
    def compact(parameters):
        # Retract stroke extension toward the relaxed wrists. Keep the hand
        # anatomy and palm rotation intact while reducing the long-arm view.
        return (mix(neutral[0], parameters[0], VIEW_EXTENSION_SCALE), *parameters[1:])
    # Parameters: wrist xyz, pitch/roll/yaw (X is forward), MCP/PIP/DIP
    # flexion in degrees, finger spread, and thumb opposition.
    load = ((16, side*4.8, 0.2), (-105, -side*23, -side*22), (18, 30, 18), 9, 22)
    dish = ((15.4, side*4.4, -.5), (-112, -side*26, -side*24), (23, 34, 20), 10, 27)
    release = ((21, side*5.4, 7), (-85, -side*12, -side*14), (3, 8, 4), 7, 12)
    bow = ((10, side*7, 4) if side < 0 else (19, side*6, 4),
           (-85, -side*10, -side*6), (5, 10, 5), 3, 8)
    strike = ((23, side*4.2, 9) if side < 0 else (18, side*8, -4),
              (-79, -side*3, 0) if side < 0 else (-20, 0, 10), (4, 7, 4), 2, 8)
    follow = ((25, 4, -5) if side < 0 else (16, side*8, -9),
              (12, 12, 28) if side < 0 else (15, 0, -10), (12, 18, 10), 2, 10)
    toss = ((18, 6, -4), (-10, 180, 15), (10, 18, 8), 7, 20)
    float_bow = ((12, -7, 4), (-87, 0, -6), (3, 6, 3), 1, 6)
    float_strike = ((23, -3.5, 8), (-92, 0, 0), (3, 6, 3), 1, 6)
    float_follow = ((27, -2.5, 4), (-82, 0, 1), (4, 7, 4), 1, 6)
    cut_strike = ((23, -1, 8), (-90, 32, 24), (9, 14, 8), 3, 12)
    cut_follow = ((24, 9, -1), (-8, 52, 47), (24, 32, 18), 2, 14)
    keys = [(0, neutral), (1, neutral)]
    if clip == "set_load":
        keys = [(0, neutral), (.65, load), (1, dish)]
    elif clip in ("set", "back_set", "jump_set"):
        keys = [(0, dish), (.33, release), (.62, release), (1, neutral)]
    elif clip == "float_load":
        keys = [(0, neutral), (.35, toss if side > 0 else float_bow),
                (.72, ((22, 6, 6), (-25, 155, 15), (4, 10, 4), 7, 12) if side > 0 else float_bow),
                (1, ((20, 7, 3), (-70, -15, -8), (7, 12, 6), 3, 8) if side > 0 else float_bow)]
    elif clip == "float_serve":
        keys = [(0, float_strike if side < 0 else ((20, 7, 3), (-70, -15, -8), (7, 12, 6), 3, 8)),
                (.28, float_follow if side < 0 else neutral), (.5, float_follow if side < 0 else neutral), (1, neutral)]
    elif clip in ("attack_load", "takeoff"):
        keys = [(0, neutral), (.65, bow), (1, bow)]
    elif clip == "approach":
        keys = [(0, neutral), (.7, ((4, side*9, -15), (20, 0, 0), (14, 20, 10), 2, 8)), (1, bow)]
    elif clip == "jump_serve":
        keys = [(0, neutral), (.2, toss if side > 0 else bow), (.55, neutral), (.8, bow), (1, strike)]
    elif clip in ("cut", "cut_away"):
        if clip == "cut_away":
            cut_strike = ((23, -7, 8), (-90, -32, -24), (9, 14, 8), 3, 12)
            cut_follow = ((24, -13, -1), (-8, -42, -35), (24, 32, 18), 2, 14)
        keys = [(0, cut_strike if side < 0 else strike), (.32, cut_follow if side < 0 else neutral), (.64, cut_follow if side < 0 else neutral), (1, neutral)]
    elif clip in ("spike", "roll"):
        keys = [(0, strike), (.32, follow), (.64, follow), (1, neutral)]
    elif clip.startswith("block"):
        block = ((21, side*7, 8), (-72, -side*5, 0), (0, 4, 2), 10, 10)
        keys = [(0, neutral), (.35, block), (.7, block), (1, block if clip == "block_load" else neutral)]
    elif clip in ("pass_load", "pass", "peel", "dive", "pancake", "poke"):
        platform = ((22, side*2.0, -8), (3, -side*65, -side*8), (30, 40, 25), 0, 35)
        if clip == "poke":
            platform = ((22, side*4, 7), (-78, 0, 0), (30, 40, 25), 0, 32)
        keys = [(0, neutral if clip in ("pass_load", "peel") else platform), (1, neutral if clip in ("pass", "poke") else platform)]
    elif clip in ("run", "shuffle_l", "shuffle_r", "backpedal"):
        amplitude = math.sin(t*math.tau)*1.1
        return (add(neutral[0], (0, 0, side*amplitude)), *neutral[1:])
    for (ta, a), (tb, b) in zip(keys, keys[1:]):
        if t <= tb:
            u = smooth((t-ta)/(tb-ta))
            return compact(tuple(mix(x, y, u) for x, y in zip(a, b)))
    return compact(keys[-1][1])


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
    triangulate(data)

    def joint(name):
        return "hand" if name.startswith(("wrist", "metacarpal")) else "lowerarm" if name.startswith("lowerarm") else name

    weights = []
    for source in data["weights"]:
        w = {}
        for name, value in source.items():
            w[joint(name)] = w.get(joint(name), 0)+value
        w = route_weights(w, "lowerarm", "hand", "wrist")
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
    rows, previous = 14, loop
    x0, y0, x1, y1 = data["forearm_uv_rect"]

    def forearm_uv(column, row):
        return x0+(x1-x0)*column/len(loop), y0+(y1-y0)*row/rows
    for row in range(1, rows+1):
        t = row/rows
        # Keep the wrist's taper going into the muscle, so light crosses the
        # join without a step, then narrow again at the elbow.
        size = 1+.42*(1-math.exp(-t*5))-.12*smooth((t-.7)/.3)
        ring = []
        for (r, along), length in zip(radial, lengths):
            ring.append(len(surface.p))
            shape = mul(unit(r), mix(length, mean, smooth(t*2))*size)
            surface.p.append(add(add(center, mul(axis, along*(1-smooth(t*3))+FOREARM_LENGTH*t)), shape))
            surface.w.append({"lowerarm": 1})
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
        result += [("hand"+s, None), ("lowerarm"+s, "hand"+s), ("wrist"+s, "hand"+s)]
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
    wrist, angles, curls, spread, opposition = parameters
    result = {"hand": REST}
    for name in FINGERS:
        finger, joint = map(int, name[6:].split("-"))
        bone = bones[name]
        bend = unit(cross(sub(bone["tail"], bone["head"]), (0, 0, -1)))
        if finger == 1:
            local = axis_rotation(bend, curls[joint-1]*.32)
            if joint == 1:
                local = rotation_product(axis_rotation((1, 0, 0), -opposition*.45), local)
        else:
            local = axis_rotation(bend, curls[joint-1])
            if joint == 1:
                local = rotation_product(axis_rotation((0, 0, 1), spread*(3.5-finger)), local)
        parent = result["hand" if joint == 1 else name[:-1]+str(joint-1)]
        result[name] = concat(parent, about(local, bone["head"], bone["head"]))
        if name in KNUCKLES:
            result[name+"_half"] = halfway(parent, result[name], bone["head"])
    # Swing the forearm from the palm, so the wrist bends but never wrings.
    hand = euler(angles)
    toward = sub((ELBOW[0], side*ELBOW[1], ELBOW[2]), wrist)
    toward = flip(tuple(sum(hand[r][c]*toward[r] for r in range(3)) for c in range(3)), side)
    result["lowerarm"] = align(bones["lowerarm01"]["head"], toward), (0, 0, 0)
    result["wrist"] = halfway(result["lowerarm"], result["hand"], (0, 0, 0))
    place = hand, wrist
    return {name: concat(place, (flip_rotation(r, side), flip(t, side))) for name, (r, t) in result.items()}


def bind_point(name):
    stem = name.replace("_half", "")
    return rig()["bones"][stem]["head"] if stem.startswith("finger") else (0, 0, 0)


@lru_cache(maxsize=1)
def geometry():
    surface, names = rig()["surface"], [n for n, _ in JOINTS]
    normals = surface.normals()
    light = [max(.5, v) for v in occlusion(surface.p, normals, surfels(surface, .35), .55, 1.6)]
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
    """Paint the forearm's island from the skin at the crop, so no band shows."""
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
    for y in range(max(0, int(y0*height)-4), min(height, int(y1*height)+4)):
        fade = smooth(((y+.5)/height-y0)/(y1-y0)*2.2)
        for x in range(max(0, int(x0*width)-4), min(width, int(x1*width)+4)):
            position = ((x+.5)/width-x0)/(x1-x0)*len(crop)
            i, t = math.floor(position), position % 1
            grain = 5*(noise(x, y)-.5)+3*(noise(x//3, y//3, 1)-.5)
            j = at(x, y)
            for c in range(3):
                value = mix(mix(crop[i % len(crop)][c], crop[(i+1) % len(crop)][c], t), mean[c], fade)
                pixels[j+c] = max(0, min(255, round(value+grain)))
    # The writer takes RGBA; the source is BGRA.
    pixels[0::4], pixels[2::4] = pixels[2::4], pixels[0::4]
    if not top:
        pixels = b"".join(pixels[y*width*4:(y+1)*width*4] for y in range(height-1, -1, -1))
    write_tga(path, width, height, bytes(pixels))


def generate_hands(game, reports=None):
    progs = Path(game)/"progs"
    progs.mkdir(parents=True, exist_ok=True)
    texture(progs/"bv_hands.tga")
    report = export(model(), progs/"bv_hands.iqm", game, CONTRACT, poses=None if reports else 24)
    save_json(progs/"bv_hands.animations.json", hand_manifest())
    if reports:
        save_json(Path(reports)/"hands.report.json", report)
    print(f"Hands: {report['joints']} joints, {report['triangles']} triangles, {report['frames']} poses, "
          f"{report['bytes']/1e6:.1f} MB", flush=True)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE/"build/hand-candidate")
    parser.add_argument("--reports", type=Path, default=HERE/"build/model-quality")
    args = parser.parse_args()
    generate_hands(args.output, args.reports)
