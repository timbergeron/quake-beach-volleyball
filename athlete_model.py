# SPDX-License-Identifier: GPL-2.0-or-later
"""Build the beach athlete: one skinned IQM with four team kits.

Entity skins 0-1 are the home pair and 2-3 the away pair, each with its own
number. X faces the net, Y is the athlete's left, Z is up and the soles rest at
-24. Animation never moves the entity.
"""
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import json
import math
from pathlib import Path
import shutil

import player_assets as player
from athlete_rig import JOINTS, clips, rig, sample, solve
import kit_texture as kit
from player_assets import add, sub, mul, dot, cross, unit, mix, smooth
from surface_kit import Surface, corners, hem, occlusion, sheet, surfels, tube
from iqmharness.format import Frame, Joint, Mesh, Model
from iqmharness.math3 import IDENTITY, concat
from iqmharness.materials import write_tga
from iqmharness.quality import export, save_json
from iqmharness.skin import add_cull_bounds, merge, reduce_weights

HEAD = {"head": 1}
CORE_INSET = .8
CONTRACT = dict(frames=player.FRAME_COUNT, skins=len(kit.SKINS), triangle_budget=60000, max_folded=.02)


def neckline(p):
    """Positive above the jersey's neck scoop, which is deeper in front."""
    drop = 16.1 if p[0] > .4 else 17.3
    return p[2]-(drop+(19.2-drop)*min(1, abs(p[1])/3.1)**2.2)


def armhole(p):
    return abs(p[1])-(6.15-.35*smooth((p[2]-13)/3)-.55*smooth((p[2]-15.5)/2))


def cap_line(p):
    return 25.35+.13*(p[0]+1.8)


def hairline(p):
    over_ears = max(24.95-p[2], p[0]-(1.55+.9*(p[2]-24.95)))
    nape = max(p[0]-.25, 22.35-p[2]+.12*abs(p[1]))
    return min(over_ears, nape)


def side_of(p):
    return ".L" if p[1] > 0 else ".R"


def body_surface(data):
    return Surface(data["vertices"], data["joint_weights"], data["geometric"])


def jersey(data):
    cloth = body_surface(data)
    for boundary in (lambda p: -1.6-p[2], armhole, neckline):
        cloth.clip(boundary)
    cloth.keep_largest()
    cloth.drape(lambda p: .34+.30*smooth((7-p[2])/8), passes=14, minimum=.2)
    # The hem hangs clear of the shorts instead of clinging to the hips.
    for i, p in enumerate(cloth.p):
        flare = .34*smooth((4-p[2])/5)
        out = unit((p[0]-.4, p[1], 0))
        cloth.p[i] = add(p, mul(out, flare))
    cloth.smooth_weights(4)
    # A loose vest slides over the shoulder. Skin weights would drag its yoke
    # up the arm, so most of the arm's pull goes back to the collarbone.
    for i, w in enumerate(cloth.w):
        w, s = dict(w), side_of(cloth.p[i])
        for joint, kept in (("shoulder_a", .75), ("shoulder_b", .30), ("upperarm", .15)):
            pull = w.pop(joint+s, 0)
            w[joint+s] = pull*kept
            w["clavicle"+s] = w.get("clavicle"+s, 0)+pull*(1-kept)
        cloth.w[i] = {k: v for k, v in w.items() if v > 1e-6}
    return cloth.map(lambda p: (kit.wrap(p), p[2]), kit.perimeter())


def shorts(data):
    cloth = body_surface(data)
    for boundary in (lambda p: p[2]-1.4, lambda p: -10.4-p[2], lambda p: abs(p[1])-9):
        cloth.clip(boundary)
    cloth.keep_largest()
    cloth.drape(lambda p: .22+.42*smooth((-1-p[2])/7), passes=12, minimum=.16)
    for i, p in enumerate(cloth.p):
        # Each leg opens around its own thigh.
        t = smooth((-2.5-p[2])/7)
        out = (p[0]-.9, p[1]-math.copysign(3.9, p[1]), 0)
        cloth.p[i] = add(p, mul(unit(out), .42*t))
    return cloth.smooth_weights(3).map(lambda p: (kit.wrap(p), p[2]), kit.perimeter())


def head_map(p):
    angle = math.atan2(p[1], p[0]-1.7)
    return angle/math.tau, max(0, min(1, (28.9-p[2])/3.6))


def cap(data):
    crown = body_surface(data)
    crown.clip(lambda p: cap_line(p)-p[2])
    crown.keep_largest()
    # A structured crown stands off the scalp and hides its small features.
    crown.drape(lambda p: .36+.24*smooth((p[2]-26)/2.2), passes=24, minimum=.32)
    crown.w = [HEAD]*len(crown.p)
    rim = [crown.p[i] for i in crown.boundary()]

    def radius(angle):
        """The crown's own edge, so the brim meets it all the way round."""
        near = sorted(rim, key=lambda p: abs(math.atan2(p[1], p[0]-1.7)-angle))[:3]
        return sum(math.hypot(p[0]-1.7, p[1]) for p in near)/3

    def brim(lower):
        def place(u, v):
            angle = (u-.5)*2.5
            inner = radius(angle)-.12
            reach = 3.3*max(0, math.cos((u-.5)*math.pi))**.55
            x, y = 1.7+math.cos(angle)*inner, math.sin(angle)*inner
            x, y = x+reach*v*(.86+.14*math.cos(angle)), y*(1+.10*v)
            z = cap_line((x if v == 0 else 1.7+math.cos(angle)*inner, 0, 0))+.10
            z -= .055*y*y*v+.20*v+.16*v*v                # Curved down at the sides and nose.
            return x, y, z-(.13*(1-.5*v) if lower else 0)
        return place
    top, under = sheet(28, 6, brim(False), HEAD), sheet(28, 6, brim(True), HEAD)
    for surface, up in ((top, 1), (under, -1)):
        flat = surface.normals()
        if sum(n[2] for n in flat)*up < 0:
            surface.faces = [(a, c, b) for a, b, c in surface.faces]
            surface.uv = [(a, c, b) for a, b, c in surface.uv]
    # Close the outer edge between both sheets.
    edge = Surface()
    for u in range(29):
        for surface in (top, under):
            edge.p.append(surface.p[6*29+u])
            edge.w.append(HEAD)
    for u in range(28):
        a, b, c, d = 2*u, 2*u+1, 2*u+2, 2*u+3
        for face in ((a, b, c), (c, b, d)):
            n = cross(sub(edge.p[face[1]], edge.p[face[0]]), sub(edge.p[face[2]], edge.p[face[0]]))
            if dot(n, n) > 1e-10:
                edge.faces.append(face if n[0] >= 0 else (face[0], face[2], face[1]))
                edge.uv.append(((.5, 1),)*3)
    button = Surface()
    summit = max(crown.p, key=lambda p: p[2])
    ball = sheet(10, 5, lambda u, v: add((summit[0], 0, summit[2]-.04),
                 (.24*math.cos(math.tau*u)*math.sin(v*math.pi/2), .24*math.sin(math.tau*u)*math.sin(v*math.pi/2),
                  .16*math.cos(v*math.pi/2))), HEAD)
    if sum(n[2] for n in ball.normals()) < 0:
        ball.faces = [(a, c, b) for a, b, c in ball.faces]
    crown.map(head_map, 1)
    return crown, top, under, edge, ball


def hair(data):
    scalp = body_surface(data)
    scalp.clip(hairline)
    scalp.clip(lambda p: p[2]-cap_line(p)-.5)
    scalp.clip(lambda p: abs(p[1])-2.62 if p[2] < 25 else -1)
    scalp.keep_largest()
    scalp.drape(lambda p: .03+.17*smooth((p[2]-22.4)/2.2)*smooth((2.5-p[0])/1.2), passes=5, minimum=.02)
    scalp.w = [HEAD]*len(scalp.p)
    return scalp.map(head_map, 1)


def eyewear():
    """A wraparound shield with a rim and temple arms that reach the ears."""
    def height(u):
        end = abs(2*u-1)
        nose = math.exp(-((u-.5)/.085)**2)
        top = 25.42-.10*end**2-.50*max(0, end-.80)/.20
        bottom = 23.72+.78*nose+.62*end**3+.35*max(0, end-.80)/.20
        return top, bottom

    def point(u, v, inset=0.0):
        angle = (u-.5)*2.52
        top, bottom = height(u)
        z = mix(top, bottom, v)
        bulge = .10*math.sin(v*math.pi)-.22*v
        return (2.15+(3.92+bulge-inset)*math.cos(angle), (2.98+bulge-inset)*math.sin(angle), z)
    front = sheet(48, 8, point, HEAD)
    back = sheet(48, 8, lambda u, v: point(u, v, .10), HEAD)
    n = front.normals()
    if sum(dot(a, sub(p, (2, 0, 24.5))) for a, p in zip(n, front.p)) < 0:
        front.faces, front.uv = [(a, c, b) for a, b, c in front.faces], [(a, c, b) for a, b, c in front.uv]
    else:
        back.faces, back.uv = [(a, c, b) for a, b, c in back.faces], [(a, c, b) for a, b, c in back.uv]
    rims = [tube([point(i/40, v, .05) for i in range(41)], r, HEAD) for v, r in ((0, .105), (1, .06))]
    arms = []
    for u, side in ((0, -1), (1, 1)):
        hinge = point(u, .25, .05)
        arms.append(tube([hinge, (2.4, side*2.92, 25.05), (1.2, side*2.94, 25.0), (.55, side*2.86, 24.75)], .10, HEAD))
    return front, back, rims+arms


def frame_joints(data):
    names = [name for name, _ in JOINTS]
    return names, [Joint(name, names.index(parent) if parent else -1, (IDENTITY, tuple(map(float, data["bind"][name]))))
                   for name, parent in JOINTS]


def mesh_from(name, skins, parts, names):
    """Join (surface, normals, texture, shade) parts and flip to IQM winding."""
    meshes = []
    for surface, normals, texture, shade in parts:
        c = corners(surface, normals, texture, shade)
        weights = {}
        packed = []
        for w in c["weights"]:
            key = id(w)
            if key not in weights:
                weights[key] = reduce_weights({names.index(n): v for n, v in w.items()})
            packed.append(weights[key])
        meshes.append(Mesh(name, list(skins), c["positions"], c["normals"], c["uv"], packed,
                           [(a, d, b) for a, b, d in c["triangles"]], [(v, v, v, 1) for v in c["colors"]]))
    return merge(name, skins, meshes)


@lru_cache(maxsize=1)
def geometry():
    """The complete bind mesh, before animation."""
    data = rig()
    names, joints = frame_joints(data)
    shirt, trunks, scalp = jersey(data), shorts(data), hair(data)
    crown, top, under, edge, button = cap(data)
    front, back, rims = eyewear()
    body = body_surface(data)
    body_normals = body.normals()
    body.uv = [tuple(tuple(data["corners"][i][1:]) for i in triangle) for triangle in data["triangles"]]

    def hidden(p):
        """Skin well inside a garment; it could only poke through."""
        shirted = max(-.7-p[2], armhole(p), neckline(p)) < -.75
        return shirted or -9.3 < p[2] < .9 and abs(p[1]) < 9 or p[2]-cap_line(p) > .5
    visible = [i for i, f in enumerate(body.faces) if not all(hidden(body.p[v]) for v in f)]
    # QSS-M casts a model's shadow from its first mesh alone. Keep the covered
    # skin, drawn in well below the cloth, so the shadow is a whole athlete.
    shown = set(visible)
    rim = {v for i in visible for v in body.faces[i]}
    core = Surface([p if i in rim else sub(p, mul(n, CORE_INSET)) for i, (p, n) in enumerate(zip(body.p, body_normals))],
                   list(body.w), [f for i, f in enumerate(body.faces) if i not in shown])
    core.uv = [uv for i, uv in enumerate(body.uv) if i not in shown]
    core_used = core.compact()
    core_normals = [body_normals[i] for i in core_used]
    body.faces, body.uv = [body.faces[i] for i in visible], [body.uv[i] for i in visible]
    used = body.compact()
    body_normals = [body_normals[i] for i in used]

    # Occlusion between the parts: under hems, brim and visor, armpits, thighs.
    # The arms are left out because they move far from the bind pose.
    def static(surface):
        moving = {i for i, w in enumerate(surface.w) if max(w, key=w.get).partition(".")[0] not in
                  ("torso", "clavicle", "neck", "head", "pelvis", "hip", "upperleg", "shoulder_a")}
        rest = Surface(surface.p, surface.w, [f for f in surface.faces if not all(i in moving for i in f)])
        return surfels(rest)
    blockers = [b for s in (shirt, trunks, body, crown, top) for b in static(s)]

    def shade(surface, normals, strength=.85, floor=.42):
        return [max(floor, v) for v in occlusion(surface.p, normals, blockers, strength)]

    garment = lambda region: lambda c: kit.garment_uv(region, *c)
    patch = lambda name: lambda c: kit.patch_uv(name, *c)
    whole = lambda c: kit.patch_uv("cap", c[0]+.5, c[1])
    strands = lambda c: kit.patch_uv("hair", c[0]+.5, c[1])
    kit_parts = []
    for surface, region in ((shirt, kit.JERSEY), (trunks, kit.SHORTS)):
        normals = surface.normals()
        light = shade(surface, normals)
        kit_parts.append((surface, normals, garment(region), light))
        lip, lip_normals = hem(surface, normals)
        kit_parts.append((lip, lip_normals, garment(region), [.62]*len(lip.p)))
    for surface, texture, fixed in ((crown, whole, None), (top, patch("brim"), None), (under, patch("brim"), .55),
                                    (edge, patch("brim"), .8), (button, patch("cap"), None), (scalp, strands, None),
                                    (front, patch("lens"), 1), (back, patch("frame"), .5),
                                    *((r, patch("frame"), 1) for r in rims)):
        normals = surface.normals()
        kit_parts.append((surface, normals, texture, [fixed]*len(surface.p) if fixed else shade(surface, normals)))
    lip, lip_normals = hem(crown, crown.normals(), .10, .02)
    kit_parts.append((lip, lip_normals, whole, [.6]*len(lip.p)))
    # An armpit is only dark while the arm hangs, so bake most of it out.
    skin_light = [mix(v, 1, .8*min(1, 2*sum(x for k, x in w.items() if k[:8] in ("shoulder", "upperarm"))))
                  for v, w in zip(shade(body, body_normals), body.w)]
    skin = mesh_from("body", ["progs/bv_athlete"]*len(kit.SKINS),
                     [(body, body_normals, lambda c: c, skin_light),
                      (core, core_normals, lambda c: c, [.5]*len(core.p))], names)
    clothes = mesh_from("kit", ["progs/"+name for name in kit.SKINS], kit_parts, names)
    return joints, [skin, clothes]


def model():
    joints, meshes = geometry()
    frames = []
    for clip in clips():
        for frame in range(clip.count):
            pose, _ = solve(sample(clip, frame/(clip.count if clip.loop else clip.count-1)))
            frames.append(Frame(f"{clip.name}{frame:03d}", [concat(pose[j.name], j.bind) for j in joints]))
    copies = [Mesh(m.name, m.skins, list(m.positions), list(m.normals), list(m.uv), list(m.weights),
                   list(m.triangles), list(m.colors)) for m in meshes]
    return add_cull_bounds(Model(list(joints), copies, frames, player.FPS))


def textures(progs):
    progs = Path(progs)
    progs.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(player.HERE/"resources/anatomy/bv_athlete.tga", progs/"bv_athlete.tga")
    kits = [(team, number) for team in kit.KITS for number in kit.NUMBERS]
    with ProcessPoolExecutor(len(kits)) as pool:
        for (team, number), pixels in zip(kits, pool.map(kit.paint, *zip(*kits))):
            write_tga(progs/f"bv_kit_{team}{number}.tga", kit.SIZE, kit.SIZE, pixels)


def generate_athlete(game, reports=None):
    progs = Path(game)/"progs"
    textures(progs)
    report = export(model(), progs/"bv_athlete.iqm", game, CONTRACT, poses=None if reports else 24)
    save_json(progs/"bv_athlete.animations.json", player.animation_manifest())
    if reports:
        save_json(Path(reports)/"athlete.report.json", report)
    print(f"Athlete: {report['joints']} joints, {report['triangles']} triangles, {report['frames']} poses, "
          f"{report['bytes']/1e6:.1f} MB", flush=True)
    return report
