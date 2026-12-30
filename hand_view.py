#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Capture exact first-person hand poses in QSS-M's actual renderer."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
import zlib

from player_assets import HERE, CLIPS, release_pose
from run import stage_runtime
from test_mod import UNATTENDED, render_environment


def png_from_tga(path):
    data = path.read_bytes()
    width, height = struct.unpack_from("<HH", data, 12)
    depth, descriptor = data[16:18]
    if data[2] != 2 or depth not in (24, 32):
        raise ValueError("expected a true-color engine screenshot")
    stride = depth//8
    rgba = bytearray()
    for row in range(height):
        rgba.append(0)
        source_row = row if descriptor & 32 else height-1-row
        for x in range(width):
            offset = 18+data[0]+(source_row*width+x)*stride
            b, g, r = data[offset:offset+3]
            rgba.extend((r, g, b, data[offset+3] if stride == 4 else 255))
    def chunk(kind, body):
        return struct.pack(">I", len(body))+kind+body+struct.pack(">I", zlib.crc32(kind+body) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            +chunk(b"IDAT", zlib.compress(rgba, 9))+chunk(b"IEND", b""))


def capture(binary, basedir, game, output, selected=None, timeout=120):
    output.mkdir(parents=True, exist_ok=True)
    clips = {c.name: c for c in CLIPS}
    at = lambda name, phase: clips[name].start+int(phase*(clips[name].count-1))
    keys = [("ready", clips["ready"].start),
            ("deep-dish", clips["set_touch"].start+clips["set_touch"].count-1),
            ("set-release", clips["set"].start+3),
            ("float-toss", at("float_load", .5)),
            ("float-contact", at("float_serve", .2)),
            ("cut-inward", at("cut", .25)),
            ("cut-away", at("cut_away", .25)),
            ("pass-joined", clips["pass_load"].start+clips["pass_load"].count-1),
            ("pass-contact", clips["pass"].start),
            ("pass-left", clips["pass_l"].start+3),
            ("pass-right", clips["pass_r"].start+3),
            ("attack-lift", clips["approach"].start+clips["approach"].count-1),
            ("attack-bow", clips["attack_load"].start),
            ("attack-swing", at("attack_swing", .9)),
            ("attack-contact", clips["spike"].start),
            ("attack-follow", at("spike", .34)),
            ("attack-snap", at("spike", .17)),
            ("block-guard", clips["block_load"].start+clips["block_load"].count-1),
            ("block-press", clips["block_pike"].start+7),
            ("block-left", clips["block_l"].start+7),
            ("block-right", clips["block_r"].start+7),
            ("jump-toss", clips["jump_serve"].start+release_pose(clips["jump_serve"])),
            ("set-window", clips["set_touch"].start),
            ("set-back", clips["back_set"].start+3),
            ("set-split", clips["set_split"].start+3),
            ("set-jump", clips["jump_set"].start+3),
            ("run", clips["run"].start+int(.27*clips["run"].count)),
            ("set-wait", clips["set_load"].start+4),
            ("set-lift", clips["set_load"].start+7),
            ("set-recover", clips["set"].start+16),
            ("pass-wait", clips["pass_load"].start+3),
            ("carry", clips["carry"].start),
            ("receive-read", clips["receive_read"].start),
            ("split-step", clips["split_step"].start+4),
            ("fold-left", clips["fold_c_l"].start+2),
            ("fold-right", clips["fold_c_r"].start+2),
            ("slide-left", clips["slide_l"].start+6),
            ("slide-right", clips["slide_r"].start+6),
            ("slide-brace", clips["slide_l"].start+12),
            ("set-pocket", clips["set"].start),
            ("split-pocket", clips["set_split"].start),
            ("pass-impact", clips["pass"].start),
            ("serve-impact", clips["float_serve"].start),
            ("spike-impact", clips["spike"].start),
            ("roll-impact", clips["roll"].start),
            ("jump-back", clips["jump_back_l"].start+2),
            ("solo-left", clips["solo_l"].start+3),
            ("solo-right", clips["solo_r"].start+3),
            ("brush", clips["roll"].start+2),
            ("pancake", clips["pancake"].start+2),
            ("overhead", clips["overhead_dig"].start+2),
            ("hop", at("hop_serve", 1)),
            ("redirect", clips["redirect"].start+2), ("fold-down", clips["redirect"].start+3),
            ("scoop", clips["hop_serve"].start), ("skid", clips["skid"].start+1),
            ("step-set", clips["step_set"].start+2), ("lateral-bump", clips["running_bump"].start+1),
            ("outside-brace", clips["rise_l"].start),
            ("chest-bump", clips["chest_bump"].start), ("twist-left", clips["twist_l"].start),
            ("twist-right", clips["twist_r"].start), ("joust", clips["joust"].start),
            ("spill-left", clips["spill_l"].start), ("spill-right", clips["spill_r"].start),
            ("open-load", clips["approach"].start+14), ("joust-give", clips["joust"].start+1),
            ("double-knee", clips["double_knee"].start), ("challenge", clips["challenge"].start),
            ("fly-left", clips["fly_l"].start), ("fly-right", clips["fly_r"].start),
            ("compress", clips["counterpress"].start), ("push", clips["counterpress"].start+1),
            ("bump-slide", clips["bump_slide"].start), ("wide-land", clips["wide_land_l"].start)]
    review = dict(engine_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),
        ball_sha256=hashlib.sha256((game/"progs/bv_ball.iqm").read_bytes()).hexdigest(),
        model_sha256=hashlib.sha256((game/"progs/bv_hands.iqm").read_bytes()).hexdigest(),
        skin_sha256=hashlib.sha256((game/"progs/bv_hands.tga").read_bytes()).hexdigest(), captures=[])
    metadata = output/"review.json"
    if selected and metadata.is_file():
        previous = json.loads(metadata.read_text())
        if all(previous.get(k) == review[k] for k in ("engine_sha256", "model_sha256", "skin_sha256", "ball_sha256")):
            review["captures"] = previous["captures"]
    with tempfile.TemporaryDirectory(prefix="beach-hand-view-", dir=HERE/"build") as directory:
        for index, (name, frame) in enumerate(keys, 1):
            if selected and name not in selected:
                continue
            runtime = Path(directory)/name
            runtime.mkdir()
            target = runtime/"beachvolley"
            shutil.copytree(game, target)
            stage_runtime(binary, basedir, runtime, target)
            (target/"fixture.cfg").write_text(f"set developer 1\nset bv_selftest 0\nset bv_handview {index}\n"
                "set host_timescale 0\nset host_framerate 0.05\nset host_maxfps 100\n"
                "set bv_help 0\nset con_notifytime 0\nset con_notifylines 0\nset scr_fade 0\n"
                "set scr_conspeed 100000\nmap beach\n")
            command = [str(binary), *UNATTENDED, "-window", "-width", "1280", "-height", "720", "-nojoy", "-nomouse",
                "-fsaa", "4", "-basedir", str(runtime), "-game", "beachvolley", "-nohome", "-nolan", "-noudp",
                "-nosound", "+exec", "fixture.cfg"]
            result = subprocess.run(command, cwd=runtime, env=render_environment(), stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, text=True, errors="replace", timeout=timeout)
            (output/f"{name}.log").write_text(result.stdout)
            found = re.search(r"BEACH HAND VIEW frame=(\d+)", result.stdout)
            screenshots = sorted((target/"screenshots").glob("*.tga"))
            if result.returncode or not found or int(found[1]) != frame or not screenshots or "BEACH HAND VIEW DONE" not in result.stdout:
                raise RuntimeError(f"{name}: capture failed; see {output/name}.log")
            png = output/f"{name}.png"
            png.write_bytes(png_from_tga(screenshots[0]))
            review["captures"] = [c for c in review["captures"] if c["name"] != name]
            review["captures"].append(dict(name=name, frame=frame, image=png.name,
                sha256=hashlib.sha256(png.read_bytes()).hexdigest()))
            metadata.write_text(json.dumps(review, indent=2)+"\n")
            print(f"{name}: PASS (first-person frame {frame})", flush=True)
            shutil.rmtree(runtime)
    return review


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bin", type=Path, required=True)
    parser.add_argument("--basedir", type=Path, required=True)
    parser.add_argument("--game", type=Path, default=HERE/"dist/beachvolley")
    parser.add_argument("--output", type=Path, default=HERE/"artifacts/hands-qssm")
    parser.add_argument("--timeout", type=int, default=120,
                        help="Wall-clock seconds per capture; simulation timing stays fixed")
    parser.add_argument("--case", action="append", choices=("ready", "deep-dish", "set-release",
        "float-toss", "float-contact", "cut-inward", "cut-away", "pass-joined", "pass-contact",
        "pass-left", "pass-right", "attack-lift", "attack-bow", "attack-swing",
        "attack-contact", "attack-follow", "attack-snap", "block-guard", "block-press",
        "block-left", "block-right", "jump-toss", "set-window", "set-back", "set-split", "set-jump",
        "run", "set-wait", "set-lift", "set-recover", "pass-wait",
        "carry", "receive-read", "split-step", "fold-left", "fold-right",
        "slide-left", "slide-right", "slide-brace", "set-pocket", "split-pocket",
        "pass-impact", "serve-impact", "spike-impact", "roll-impact", "jump-back", "solo-left",
        "solo-right", "brush", "pancake", "overhead", "hop", "redirect", "fold-down", "scoop",
        "skid", "step-set", "lateral-bump", "outside-brace", "chest-bump", "twist-left", "twist-right",
        "joust", "spill-left", "spill-right", "open-load", "joust-give", "double-knee",
        "challenge", "fly-left", "fly-right", "compress", "push", "bump-slide", "wide-land"), help="capture selected views; repeat to select several")
    args = parser.parse_args()
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    capture(args.bin.resolve(), args.basedir.resolve(), args.game.resolve(), args.output.resolve(), args.case, args.timeout)
