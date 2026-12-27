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
from motion_contract import stroke_contract
from iqmharness.skin import add_cull_bounds, merge, reduce_weights

HEAD = {"head": 1}
CORE_INSET = .8
CONTRACT = dict(frames=player.FRAME_COUNT, skins=len(kit.SKINS), triangle_budget=60000, max_folded=.02)


def neckline(p):
    """Positive above the jersey's neck scoop, which is deeper in front."""
    drop = 15.8 if p[0] > .4 else 17.4
    return p[2]-(drop+(19.2-drop)*min(1, abs(p[1])/3.15)**2.1)


def armhole(p):
    # Athletic singlet strap with generous front/back deltoid clearance so
    # overhead spikes and blocks never clip skin through the armhole hem.
    strap = 6.08 - .35*smooth((p[2]-13.0)/3.0) - .55*smooth((p[2]-15.6)/2.0)
    return abs(p[1]) - strap


def cap_line(p):
    # Slight athletic rise toward the front forehead, curving down over the back.
    return 25.25 + .14*(p[0]+1.8)


def hairline(p):
    over_ears = max(24.75-p[2], p[0]-(1.68+.85*(p[2]-24.75)))
    nape = max(p[0]-.35, 22.15-p[2]+.14*abs(p[1]))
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
    cloth.drape(lambda p: .34+.24*smooth((7-p[2])/8), passes=14, minimum=.24)
    # Tailored athletic hem with gentle fabric drape folds and subtle collar/armhole binding.
    normals = cloth.normals()
    for i, (p, n) in enumerate(zip(cloth.p, normals)):
        flare = .18*smooth((3.2-p[2])/4.5)
        out = unit((p[0]-.4, p[1], 0))
        angle = math.atan2(p[1], p[0]-.8)
        # Soft vertical drape pleats near the waist/hem, damped over the chest.
        ripple = .05*smooth((8-p[2])/7)*(math.sin(angle*7+.35*p[2])+.45*math.sin(angle*11-.22*p[2]))
        # Subtle ribbed binding ridge along neck and armhole edges.
        neck_trim = .055*math.exp(-(neckline(p)/.34)**2)
        arm_trim = .07*math.exp(-(armhole(p)/.42)**2)
        cloth.p[i] = add(add(p, mul(out, flare)), mul(n, ripple+neck_trim+arm_trim))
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
    for boundary in (lambda p: p[2]-1.4, lambda p: -10.0-p[2], lambda p: abs(p[1])-9):
        cloth.clip(boundary)
    cloth.keep_largest()
    # Tailored athletic volley shorts: snug elastic waistband tapering to clean
    # straight-cut leg openings rather than a stiff flared bell.
    cloth.drape(lambda p: .19+.22*smooth((-1.8-p[2])/6.8), passes=12, minimum=.15)
    normals = cloth.normals()
    for i, (p, n) in enumerate(zip(cloth.p, normals)):
        t = smooth((-3.2-p[2])/6.5)
        out = (p[0]-.9, p[1]-math.copysign(3.9, p[1]), 0)
        # Distinct elastic waistband roll at top, gentle drape pleats below.
        waistband = .075*math.exp(-((p[2]-.65)/.45)**2)
        angle = math.atan2(p[1]-math.copysign(3.9, p[1]), p[0]-.9)
        pleat = .045*smooth((-1.0-p[2])/5.0)*math.sin(angle*6+.28*p[2])
        cloth.p[i] = add(add(p, mul(unit(out), .18*t)), mul(n, waistband+pleat))
    return cloth.smooth_weights(3).map(lambda p: (kit.wrap(p), p[2]), kit.perimeter())


def head_map(p):
    angle = math.atan2(p[1], p[0]-1.7)
    return angle/math.tau, max(0, min(1, (28.9-p[2])/3.6))


def cap(data):
    crown = body_surface(data)
    crown.clip(lambda p: cap_line(p)-p[2])
    crown.keep_largest()
    # A structured 6-panel athletic crown stands cleanly off the scalp.
    crown.drape(lambda p: .34+.20*smooth((p[2]-26.0)/2.2), passes=24, minimum=.30)
    crown_normals = crown.normals()
    for i, (p, n) in enumerate(zip(crown.p, crown_normals)):
        # Subtle 6-panel athletic crown puff and crisp sweatband rim lip.
        angle = math.atan2(p[1], p[0]-1.7)
        panel = .032*abs(math.sin(angle*3))*smooth((p[2]-25.4)/1.6)*smooth((28.6-p[2])/1.2)
        band = .035*math.exp(-((p[2]-cap_line(p)-.15)/.22)**2)
        crown.p[i] = add(p, mul(n, panel+band))
    crown.w = [HEAD]*len(crown.p)
    rim = [crown.p[i] for i in crown.boundary()]

    def radius(angle):
        """The crown's own edge, so the brim meets it all the way round."""
        near = sorted(rim, key=lambda p: abs(math.atan2(p[1], p[0]-1.7)-angle))[:3]
        return sum(math.hypot(p[0]-1.7, p[1]) for p in near)/3

    def brim(lower):
        def place(u, v):
            angle = (u-.5)*2.45
            inner = radius(angle)-.12
            reach = 3.45*max(0, math.cos((u-.5)*math.pi))**.52
            x, y = 1.7+math.cos(angle)*inner, math.sin(angle)*inner
            x, y = x+reach*v*(.88+.12*math.cos(angle)), y*(1+.08*v)
            z = cap_line((x if v == 0 else 1.7+math.cos(angle)*inner, 0, 0))+.08
            # Authentic pre-curved athletic baseball/beach visor arc.
            z -= .068*y*y*v+.16*v+.22*v*v
            return x, y, z-(.12*(1-.45*v) if lower else 0)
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
    summit = max(crown.p, key=lambda p: p[2])
    ball = sheet(10, 5, lambda u, v: add((summit[0], 0, summit[2]-.04),
                 (.23*math.cos(math.tau*u)*math.sin(v*math.pi/2), .23*math.sin(math.tau*u)*math.sin(v*math.pi/2),
                  .14*math.cos(v*math.pi/2))), HEAD)
    if sum(n[2] for n in ball.normals()) < 0:
        ball.faces = [(a, c, b) for a, b, c in ball.faces]
    crown.map(head_map, 1)
    return crown, top, under, edge, ball


def hair(data):
    scalp = body_surface(data)
    scalp.clip(hairline)
    scalp.clip(lambda p: p[2]-cap_line(p)-.45)
    scalp.clip(lambda p: abs(p[1])-2.68 if p[2] < 24.9 else -1)
    scalp.keep_largest()
    # Fuller tousled athletic beach hair peeking below the cap at temples & nape.
    scalp.drape(lambda p: .06+.24*smooth((p[2]-22.2)/2.0)*smooth((2.6-p[0])/1.4), passes=5, minimum=.04)
    normals = scalp.normals()
    for i, (p, n) in enumerate(zip(scalp.p, normals)):
        angle = math.atan2(p[1], p[0]-1.7)
        # Organic tousled hair locks so the hair reads as 3D volume, not painted scalp.
        locks = (.055*math.sin(angle*13+p[2]*.9)+.035*math.sin(angle*21-p[2]*1.3))*smooth((p[2]-22.3)/1.4)
        tuft = .08*smooth((p[2]-23.4)/1.2)*smooth((1.8-p[0])/2.0)
        scalp.p[i] = add(p, mul(n, max(-.03, locks+tuft)))
    scalp.w = [HEAD]*len(scalp.p)
    return scalp.map(head_map, 1)


def eyewear():
    """A sleek wraparound sport shield with sculpted browbar and ear-hugging temples."""
    def height(u):
        end = abs(2*u-1)
        nose = math.exp(-((u-.5)/.078)**2)
        top = 25.38-.08*end**2-.42*max(0, end-.78)/.22
        bottom = 23.74+.82*nose+.56*end**3+.38*max(0, end-.78)/.22
        return top, bottom

    def point(u, v, inset=0.0):
        angle = (u-.5)*2.48
        top, bottom = height(u)
        z = mix(top, bottom, v)
        bulge = .12*math.sin(v*math.pi)-.20*v
        return (2.10+(3.82+bulge-inset)*math.cos(angle), (2.94+bulge-inset)*math.sin(angle), z)
    front = sheet(48, 8, point, HEAD)
    back = sheet(48, 8, lambda u, v: point(u, v, .09), HEAD)
    n = front.normals()
    if sum(dot(a, sub(p, (2, 0, 24.5))) for a, p in zip(n, front.p)) < 0:
        front.faces, front.uv = [(a, c, b) for a, b, c in front.faces], [(a, c, b) for a, b, c in front.uv]
    else:
        back.faces, back.uv = [(a, c, b) for a, b, c in back.faces], [(a, c, b) for a, b, c in back.uv]
    # Sport half-frame browbar + sleek minimal lower lip + contoured ear-hook temples.
    rims = [tube([point(i/40, 0.0, .04) for i in range(41)], .095, HEAD),
            tube([point(i/40, 1.0, .04) for i in range(41)], .048, HEAD)]
    arms = []
    for u, side in ((0, -1), (1, 1)):
        hinge = point(u, .24, .04)
        arms.append(tube([hinge, (2.65, side*2.88, 25.08), (1.75, side*2.90, 25.06),
                          (.85, side*2.84, 24.92), (.38, side*2.72, 24.58)], .082, HEAD))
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
        shirted = max(-.7-p[2], armhole(p), neckline(p)) < -.45
        return shirted or -9.0 < p[2] < .9 and abs(p[1]) < 9 or p[2]-cap_line(p) > .5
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
                  ("torso", "spine", "chest", "clavicle", "neck", "head", "pelvis", "hip", "upperleg", "shoulder_a")}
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
    pending = []
    for team, number in kits:
        prepared = player.HERE/f"resources/textures/bv_kit_{team}{number}.tga"
        if prepared.is_file():
            shutil.copyfile(prepared, progs/prepared.name)
        else:
            pending.append((team, number))
    if pending:
        with ProcessPoolExecutor(len(pending)) as pool:
            for (team, number), pixels in zip(pending, pool.map(kit.paint, *zip(*pending))):
                write_tga(progs/f"bv_kit_{team}{number}.tga", kit.SIZE, kit.SIZE, pixels)


def generate_athlete(game, reports=None):
    progs = Path(game)/"progs"
    textures(progs)
    manifest = player.animation_manifest()
    contract = dict(CONTRACT, **stroke_contract(manifest["clips"], rig()["bones"], view=False))
    report = export(model(), progs/"bv_athlete.iqm", game, contract, poses=None if reports else 24)
    save_json(progs/"bv_athlete.animations.json", manifest)
    if reports:
        save_json(Path(reports)/"athlete.contract.json", contract)
        save_json(Path(reports)/"athlete.report.json", report)
    print(f"Athlete: {report['joints']} joints, {report['triangles']} triangles, {report['frames']} poses, "
          f"{report['bytes']/1e6:.1f} MB", flush=True)
    return report
