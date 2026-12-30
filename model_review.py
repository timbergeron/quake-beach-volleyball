#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 timbergeron
"""Make self-contained animated reviews of the exact exported IQM bytes."""
import argparse
from array import array
import base64
import gzip
import hashlib
import json
import re
from pathlib import Path
import struct
import zlib

from motion_contract import DOMINANT_CLIPS
from player_assets import HERE, TAKEOFF_LIFT, FIRST_STEP, LONG_STEP, CLOSE_STEP, iqm_harness

iqm_harness()
from iqmharness.format import load
from iqmharness.quality import inspect
from iqmharness.skin import CULL_JOINT, matrices

# Title, named skins, camera target and distance, and a note for each model.
MODELS = {
    "bv_athlete": ("Beach athlete", ("Home 1", "Home 2", "Away 1", "Away 2"), (0, 0, 15), 106,
                   "One skeleton and four kits. Game physics moves the entity; clips stay in place."),
    "bv_hands": ("First-person hands", ("Skin",), (14, 0, -2), 46,
                 "Body and hands share the same clip timing, including both wrist turns."),
    "bv_ball": ("Volleyball", ("Ball",), (0, 0, 0), 10, "Ten curved panels with recessed seams, a dimpled cover and coral dot print."),
    "bv_net": ("Net and posts", ("Net",), (0, 0, 45), 330, "Three impact regions flex the cloth from either side."),
    "bv_plants": ("Palms and dune grass", ("Beach",), (0, -500, 60), 1500, "Each palm sways on its own joint."),
    "bv_props": ("Beach props and surf", ("Beach",), (100, 0, 30), 900, "Umbrellas, boards, tower, surf and boats."),
}


for base in ("bv_athlete", "bv_hands"):
    title, skins, target, distance, note = MODELS[base]
    MODELS[base + "_left"] = (title + " · left-handed", skins, target, distance, note)


def texture_png(tga):
    """Losslessly repack an uncompressed true-colour TGA."""
    data = Path(tga).read_bytes()
    width, height = struct.unpack_from("<HH", data, 12)
    stride, start = data[16]//8, 18+data[0]
    if data[1] or data[2] != 2 or stride not in (3, 4) or data[17] & 0xd0:
        raise ValueError(f"expected an uncompressed true-colour TGA: {tga}")
    pixels = data[start:start+width*height*stride]
    if len(pixels) != width*height*stride:
        raise ValueError(f"truncated TGA: {tga}")
    rgba = bytearray(b"\xff")*(width*height*4)
    for target, source in ((0, 2), (1, 1), (2, 0), (3, 3)):
        if source < stride:
            rgba[target::4] = pixels[source::stride]
    order = range(height) if data[17] & 32 else range(height-1, -1, -1)
    rows = b"".join(b"\0"+rgba[y*width*4:(y+1)*width*4] for y in order)

    def chunk(kind, body):
        return struct.pack(">I", len(body))+kind+body+struct.pack(">I", zlib.crc32(kind+body))
    return (b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            +chunk(b"IDAT", zlib.compress(rows, 6))+chunk(b"IEND", b""))


def pack(model):
    """Flatten a loaded model for the page: vertices, indices, bone matrices."""
    names = [j.name for j in model.joints]
    cull = names.index(CULL_JOINT) if CULL_JOINT in names else -1
    floats, bones, indices, meshes, base = array("f"), array("B"), array("I"), [], 0
    for mesh in model.meshes:
        colors = mesh.colors or [(1, 1, 1, 1)]*len(mesh.positions)
        for p, n, uv, c, w in zip(mesh.positions, mesh.normals, mesh.uv, colors, mesh.weights):
            entries = sorted(w.items(), key=lambda e: -e[1])[:4]+[(0, 0)]*4
            floats.extend((*p, *n, *uv, *c[:3], *(x for _, x in entries[:4])))
            bones.extend(j for j, _ in entries[:4])
        kept = [t for t in mesh.triangles if not any(cull in mesh.weights[i] for i in t)]
        meshes.append(dict(name=mesh.name, start=len(indices), count=3*len(kept), skins=mesh.skins))
        indices.extend(i+base for t in kept for i in t)
        base += len(mesh.positions)
    poses = array("f")
    for frame in range(len(model.frames)):
        for rotation, translation, *_ in matrices(model, frame):
            for row, t in zip(rotation, translation):
                poses.extend((*row, t))
    layout = dict(vertices=base, joints=len(names), frames=len(model.frames), indices=len(indices), meshes=meshes)
    return layout, floats.tobytes()+indices.tobytes()+poses.tobytes()+bones.tobytes()


def stroke_reviews(manifest):
    """Preview whole strokes from the same exported frames as the single clips.

    Each clip keeps its own pose rate. Skip shared contact frames, enter
    takeoff after the two-arm lift and land the block with the knees bent.
    """
    clips = {c["name"]: c for c in manifest["clips"]}
    strokes = {}
    for lane, label in (("", "front"), ("_l", "left"), ("_r", "right"), ("_low", "low")):
        strokes["Pass · "+label] = [("pass_load", 0), ("pass_swing"+lane, 1), ("pass"+lane, 1)]
    for label, touch, finish in (("front", "set_touch", "set"), ("split", "set_touch_split", "set_split"),
                                 ("jump back left", "set_touch", "jump_back_l"),
                                 ("jump back right", "set_touch", "jump_back_r"),
                                 ("back", "set_touch", "back_set"), ("jump", "set_touch", "jump_set"),
                                 ("drift left", "set_touch", "drift_l"), ("drift right", "set_touch", "drift_r")):
        strokes["Set · "+label] = [("set_load", 0), (touch, 1), (finish, 1)]
    finish = [("spike", 1), ("attack_land", 0)]
    lifted = round(TAKEOFF_LIFT*(clips["takeoff"]["count"]-1))+1
    strokes["Hit · spike"] = [("approach", 0), ("takeoff", lifted), ("attack_swing", 1)] + finish
    for shot, label in (("cut", "cut · thumb up"), ("cut_away", "wrist away · thumb down")):
        strokes["Hit · "+label] = strokes["Hit · spike"][:-2] + [(shot, 1), ("attack_land", 0)]
    strokes["Hit · soft brush"] = strokes["Hit · spike"][:-2] + [("roll", 1), ("land", 2)]
    strokes["Hit · scissor"] = strokes["Hit · spike"][:-2] + [
        ("spike", 1, 12), ("scissor", 0), ("attack_land", 0)]
    strokes["Serve · short hop"] = [("carry", 0), ("hop_serve", 0), ("float_serve", 1)]
    strokes["Block · overpass"] = [("block_load", 0), ("redirect", 0), ("land", 1)]
    strokes["Dive · through end line"] = [("dive", 0, 9), ("skid", 1), ("getup", 1)]
    strokes["Set · lateral bump"] = [("pass_load", 0), ("pass_swing", 1), ("running_bump", 1)]
    strokes["Set · retreat"] = [("set_load", 0), ("set_touch", 1), ("step_set", 1)]
    strokes["Set · chest height"] = [("pass_load", 0), ("chest_bump", 0), ("bump_set", 4)]
    strokes["Block · contest"] = [("block_load", 0), ("block_pike", 0, 5), ("joust", 0), ("land", 2)]
    strokes["Block · wait and close"] = [("block_load", 0, 4), ("shuffle_l", 0),
                                          ("block_load", 2), ("block_pike", 0), ("land", 2)]
    strokes["Set · sliding finish"] = [("run", 0), ("running_bump", 0, 2), ("bump_slide", 0)]
    strokes["Block · open and hit"] = [("block_pike", 0), ("land", 2), ("backpedal", 0),
                                        ("approach", 0), ("takeoff", 0), ("attack_swing", 0), ("spike", 0)]
    strokes["Set · both knees"] = [("pass_load", 0), ("double_knee", 0), ("ready", 0)]
    strokes["Block · challenge"] = [("block_load", 0), ("block_pike", 0, 5), ("challenge", 0)]
    strokes["Block · counterpress"] = [("block_pike", 0, 5), ("joust", 0, 1),
                                        ("counterpress", 0), ("joust", 2), ("land", 2)]
    for lane in "lr":
        strokes["Dive · raised "+lane.upper()] = [("dive", 0, 3), ("fly_"+lane, 0), ("getup", 1)]
        index = int(lane == "r")
        strokes["Hit · fall "+lane.upper()] = [("spike", 0, 11), ("air_balance", index, index+1),
            ("balance", index, index+1), ("rise_"+lane, 0, 1), ("spill_"+lane, 0), ("rise_"+lane, 1)]
        strokes["Block · wide landing "+lane.upper()] = [("block_load", 0), ("block_"+lane, 0, 13),
                                                         ("wide_land_"+lane, 0), ("ready", 0)]
    strokes["Dive · recover to cover"] = [("dive", 0), ("getup", 1, 8), ("run", 0), ("cover", 0)]
    for lane in "lr":
        strokes["Dig · high "+lane.upper()] = [("pass_load", 0), ("twist_"+lane, 0), ("land", 2)]
        strokes["Dive · miss "+lane.upper()] = [("slide_"+lane, 0, 7), ("spill_"+lane, 0), ("rise_"+lane, 1)]
        strokes["Block · second jump "+lane.upper()] = [("solo_"+lane, 0), ("land", 2), ("cross_"+lane, 0),
                                                        ("block_load", 0), ("block_pike", 0), ("land", 2)]
    strokes["Walk · change ends"] = [("jog", 0), ("duck", 0), ("duck", 0), ("jog", 0)]
    for lane in "lr":
        strokes["Receive · outside "+lane.upper()] = [("pass_load", 0), ("seam_"+lane, 0), ("rise_"+lane, 0)]
    strokes["Dive · one hand"] = [("pancake", 0), ("getup", 1)]
    strokes["Dig · retreat"] = [("overhead_dig", 0), ("backpedal", 0)]
    for side, label in (("l", "left"), ("r", "right")):
        strokes["Block · one hand "+label] = [("block_load", 0), ("solo_"+side, 1)]
        strokes["Block · moving "+label] = [("block_load", 0), ("block_"+side, 1, 13), ("block_step_"+side, 0)]
    for lane, label in (("_pike", "center"), ("_l", "left"), ("_r", "right")):
        strokes["Block · "+label] = [("block_load", 0), ("block"+lane, 1), ("land", 4)]
        roof = "roof_"+("c" if lane == "_pike" else lane[1])
        strokes[f"Block · {label} · two palms"] = [
            ("block_load", 0), ("block"+lane, 1, 8), (roof, 1), ("land", 4)]
        for hand in ("l", "r"):
            fold = "fold_"+("c" if lane == "_pike" else lane[1])+"_"+hand
            strokes[f"Block · {label} · {hand.upper()} touch"] = [
                ("block_load", 0), ("block"+lane, 1, 8), (fold, 1), ("land", 4)]
    strokes["Receive · read and split"] = [("receive_read", 0), ("split_step", 1)]
    strokes["Serve · float"] = [("carry", 0), ("float_load", 1), ("float_serve", 1)]
    strokes["Serve · jump topspin"] = [("carry", 0), ("jump_serve", 1), ("spike", 1), ("serve_land", 0), ("run", 0)]
    strokes["Dive · forward"] = [("dive", 0), ("getup", 1)]
    for side, label in (("l", "left"), ("r", "right")):
        strokes["Dive · "+label] = [("slide_"+side, 0), ("rise_"+side, 1)]
        balance = 0 if side == "l" else 1
        strokes["Hit · brace "+label] = strokes["Hit · spike"][:-2] + [
            ("spike", 1, 13), ("air_balance", balance, balance+1), ("balance", balance, balance+1), ("rise_"+side, 0)]
    strokes["Set · running bump"] = [("pass_load", 0), ("pass_swing", 1), ("chase_bump", 1)]
    low = [("pass_load", 0), ("pass_swing_low", 1)]
    strokes["Defense · split and sit"] = [("receive_read", 0), ("split_step", 0, 8),
                                         ("pass_swing_low", 0), ("dig", 0)]
    strokes["Point · tap and separate"] = [("slap_up", 0), ("shoulder_tap", 0), ("backpedal", 0)]
    strokes["Block · winning point"] = strokes["Block · center · two palms"] + [("block_win", 0)]
    strokes["Pass · knee to approach"] = low + [("pass_low", 1, 4), ("knee_pop", 0), ("approach", 1)]
    strokes["Pass · knee to stride"] = low + [("pass_low", 1, 4), ("knee_drive", 0), ("jog", 0)]
    strokes["Save · low second ball"] = low + [("knee_save", 0), ("jog", 0)]
    strokes["Block · pull off"] = [("block_load", 0, 4), ("peel", 0), ("receive_read", 0)]
    for lane in ("l", "r"):
        strokes["Receive · seam "+lane.upper()] = low[:-1] + [
            ("pass_swing_low", 1, 4), ("seam_"+lane, 0), ("knee_drive", 0)]
        strokes["Save · knee shuffle "+lane.upper()] = [
            ("scoot_"+lane, 0), ("knee_save", 0), ("jog", 0)]
        strokes["Save · third ball "+lane.upper()] = [
            ("run", 0), ("runout_"+lane, 0), ("shuffle_"+lane, 0)]
        strokes["Block · pursue "+lane.upper()] = [
            ("block_load", 0), ("block_"+lane, 1), ("cross_"+lane, 0), ("run", 0)]
        strokes["Save · overhead "+lane.upper()] = [
            ("run", 0), ("high_save_"+lane, 0), ("shuffle_"+lane, 0), ("receive_read", 0)]
        strokes["Defense · cross "+lane.upper()] = [
            ("cross_"+lane, 0), ("shuffle_"+lane, 0), ("receive_read", 0)]
    strokes["Set · cover hitter"] = [
        ("set_load", 0), ("set_touch", 1), ("set", 1, 16), ("cover", 0), ("pass_low", 0)]
    reviews = []
    for name, parts in strokes.items():
        if not all(part[0] in clips for part in parts):
            continue
        order, times = [], []
        for key, skip, *stop in parts:
            clip = clips[key]
            end = stop[0] if stop else clip["count"]
            for frame in range(skip, end):
                dt = clip["seconds"]/(clip["count"]-1)
                if key == "jump_serve":
                    # Full motion follows the game's default-gravity serve clock.
                    # Keep the original 100 ms palm release and last 200 ms swing.
                    if frame <= 9:
                        dt = .1/9
                    elif frame <= 15:
                        dt = .6/6
                    elif frame <= 25:
                        dt = .24/10
                    else:
                        dt = .2/(clip["count"]-26)
                times.append(times[-1]+dt if times else 0)
                order.append(clip["start"]+frame)
        reviews.append(dict(name=name, order=order, times=times, count=len(order), seconds=times[-1],
                            note="Full motion in place. Choose an individual clip below to isolate a phase."))
    return reviews


def generate_review(game, output, name):
    game, output = Path(game), Path(output)
    path = game/f"progs/{name}.iqm"
    # Read and validate exported bytes, never preview an unexported source rig.
    report = inspect(path, game, dict(max_folded=.02, triangle_budget=100000))
    if not report["passed"] or report["issues"]:
        raise ValueError(f"cannot review an invalid export: {report['issues'][:3]}")
    title, skins, target, distance, note = MODELS[name]
    layout, data = pack(load(path))
    base = name.removesuffix("_left")
    clips = game/f"progs/{base}.animations.json"
    if clips.is_file():
        manifest = json.loads(clips.read_text())
        if any(c["start"]+c["count"] > report["frames"] for c in manifest["clips"]):
            raise ValueError("the clip manifest does not match the exported frames")
    else:
        fps = {"bv_net": 12.5}.get(name, 10)
        loop = name in ("bv_plants", "bv_props")
        manifest = dict(fps=fps, clips=[dict(name="all", start=0, count=report["frames"], loop=loop, note="",
                                             seconds=max(.1, (report["frames"]-(not loop))/fps))])
    if base in ("bv_athlete", "bv_hands"):
        if name != base:
            for clip in manifest["clips"]:
                if clip["name"] in DOMINANT_CLIPS:
                    swap = {"Left": "Right", "Right": "Left", "left": "right", "right": "left"}
                    clip["note"] = re.sub(r"\b(?:[Ll]eft|[Rr]ight)\b", lambda m: swap[m[0]], clip["note"])
        strokes = stroke_reviews(manifest)
        strokes.sort(key=lambda s: s["name"] != "Hit · spike")
        approach = next(c for c in manifest["clips"] if c["name"] == "approach")
        strokes[0]["note"] = approach["note"]
        if base == "bv_athlete":
            steps = "LRL" if base == name else "RLR"
            manifest["steps"] = [
                dict(label=f"{label} {foot}", frame=round(phase * (approach["count"] - 1)))
                for label, foot, phase in zip(("Setup", "Brake", "Close"), steps,
                                               (FIRST_STEP, LONG_STEP, CLOSE_STEP))]
        manifest["strokes"] = strokes
        manifest["firstPerson"] = base == "bv_hands"
    if name == "bv_ball":
        # The ball's print faces the in-game studio camera on the -X side.
        manifest["reverseFront"] = True
    manifest.update(layout, title=title, skins=skins, target=target, distance=distance, about=note,
                    triangles=report["triangles"], sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    textures = {material: base64.b64encode(texture_png(game/f"{material}.tga")).decode()
                for mesh in layout["meshes"] for material in mesh["skins"]}
    page = (HERE/"resources/model-review.html").read_text()
    page = page.replace("__TITLE__", title).replace("__MANIFEST__", json.dumps(manifest))
    page = page.replace("__TEXTURES__", json.dumps(textures))
    page = page.replace("__MODEL__", base64.b64encode(gzip.compress(data, mtime=0)).decode())
    output.mkdir(parents=True, exist_ok=True)
    (output/f"{name}.html").write_text(page)
    print(f"Animated review: {(output/f'{name}.html').resolve()}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=HERE/"dist/beachvolley")
    parser.add_argument("--output", type=Path, default=HERE/"build/model-review")
    parser.add_argument("--model", action="append", choices=MODELS, help="review one model; repeat for several")
    args = parser.parse_args()
    for selected in args.model or MODELS:
        generate_review(args.game, args.output, selected)
