#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 timbergeron
"""Run gameplay regressions in QSS-M, then capture the court/HUD offscreen."""

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from run import HERE, stage_runtime


# The 15–25 minute replays must complete on both the 50 and 100 Hz passes.
OSTRAVA_REPLAYS = (
    "stay-low-between-threats",
    "hedge-ignores-hidden-swing",
    "visible-swing-draws-block",
    "open-off-missed-block",
    "retreat-before-approach",
    "close-from-behind-dig",
    "transition-attacks-on-two",
    "long-bump-keeps-platform",
    "bump-glides-across-line",
    "knee-slide-brakes",
    "two-knee-bot-selection",
    "two-knee-forearm-contact",
    "kneeling-lift-stays-joined",
    "kneeling-lift-opens",
    "graze-only-on-upper-edge",
    "brush-carries-behind-block",
    "above-graze-clears",
    "palm-clears-graze",
    "palm-still-stuffs",
    "raise-one-hand-on-chase",
    "raised-dive-rejects-miss",
    "raised-dive-meets-palm",
    "flying-dig-heel-kick",
    "flying-dig-lands-prone",
    "flying-dig-no-second-kick",
    "defender-dives-after-deep-brush",
    "missed-brush-trails-leg",
    "missed-brush-lands-flat",
    "late-block-keeps-lane",
    "outside-leg-counterbalances",
    "wide-plant-then-square",
    "hard-side-drift-commits-fall",
    "fall-slides-onto-palm",
    "attack-fall-rolls-to-forearm",
    "attack-fall-gathers-before-rise",
    "late-hand-no-counterpress",
    "one-against-two-at-tape",
    "counterpress-wins-once",
    "challenge-shows-shared-ball",
    "elbows-give-with-ball",
    "press-extends-on-exit",
    "drive-meets-high-platform",
    "turn-starts-joined",
    "turn-releases-on-one-knee",
    "flinch-is-not-a-touch",
    "flinch-turns-toward-drive",
    "level-bump-second-touch",
    "level-bump-lifts-and-opens",
    "balanced-bot-bumps-high",
    "spill-waits-until-miss",
    "miss-takes-forearm",
    "miss-gathers-leg",
    "miss-finishes-on-palm",
    "save-still-braces-on-palm",
    "no-unopposed-joust",
    "late-press-does-not-contest",
    "no-contest-under-tape",
    "separated-hands-miss",
    "opposed-palms-at-tape",
    "one-joust-exit",
    "joust-contact-on-camera",
    "no-joust-double-bounce",
    "joust-wrists-yield-in-order",
    "joust-pulls-clear",
    "jump-set-draws-one-hand",
    "cover-reads-jumping-setter",
    "read-ignores-private-choice",
    "read-follows-lateral-plant",
    "no-early-read-on-ground",
    "first-block-holds-its-lane",
    "no-second-jump-after-touch",
    "replant-absorbs-first-landing",
    "cross-before-second-plant",
    "late-close-stays-down",
    "jump-again-in-new-lane",
    "no-crowding-grounded-setter",
    "dig-to-inside-cover",
    "scramble-keeps-recovery",
    "cover-through-contact-on-two",
    "release-quick-cover",
    "both-sides-go-to-tape",
    "live-drop-meets-both-presses",
)


def stage_asset(source, destination):
    # Immutable assets may be large. Each test still has independent configs.
    if Path(source).suffix in (".dat", ".md3", ".iqm", ".mdl", ".wav", ".bsp", ".lit", ".png", ".tga", ".json"):
        os.link(source, destination)
        return destination
    return shutil.copy2(source, destination)


# A killed fixture counts as a crash, after which macOS asks whether to reopen
# windows and blocks every later run. This argument skips that prompt.
UNATTENDED = ["-ApplePersistenceIgnoreState", "YES"] if sys.platform == "darwin" else []


def render_environment():
    """Keep rendered fixtures out of the way on each platform."""
    env = {**os.environ, "SDL_AUDIO_DRIVER": "dummy"}
    if sys.platform == "darwin":
        # macOS has no offscreen OpenGL driver. Use a normal window, without
        # taking keyboard focus from whatever else is running.
        env.update(SDL_MAC_BACKGROUND_APP="1", SDL_WINDOW_ACTIVATE_WHEN_SHOWN="0")
    else:
        env.update(SDL_VIDEO_DRIVER="offscreen", LIBGL_ALWAYS_SOFTWARE="1", LP_NUM_THREADS="2")
    return env


def check_rebounds(log, game, *, live_dive=False):
    """Check the VM's fitted centers against the actual arms and striking palms."""
    import ball_assets
    import player_assets
    player_assets.iqm_harness()
    from iqmharness.format import load
    from iqmharness.skin import deform, matrices

    centers = {}
    for line in log.splitlines():
        if line.startswith("BEACH REBOUND "):
            _, _, frame, view, *xyz = line.split()
            centers[int(frame), int(view)] = tuple(map(float, xyz))
    clips = {c.name: c.start for c in player_assets.CLIPS}
    clips["dive"] += 8
    clips["pancake"] += 2
    clips["overhead_dig"] += 2
    clips["hop_serve"] += next(c.count-1 for c in player_assets.CLIPS if c.name == "hop_serve")
    for slide in ("slide_l", "slide_r"):
        clips[slide] += 6
    platforms = ("pass", "pass_l", "pass_r", "pass_low", "bump_set", "chase_bump", "knee_save", "dig",
                 "runout_l", "runout_r", "seam_l", "seam_r", "dive", "slide_l", "slide_r",
                 "twist_l", "twist_r", "chest_bump", "joust", "double_knee")
    if live_dive:
        # The observed frame and physical ball at velocity reversal, before
        # another substep moves it. Never substitute the fitted display center.
        samples = [line.split()[2:] for line in log.splitlines() if line.startswith("BEACH DIVE ")]
        shot = "pancake" if str(live_dive).startswith("bot-pancake") else "dive"
        if len(samples) != 1 or int(samples[0][0]) != clips[shot]:
            raise RuntimeError(f"missing or wrong dive contact frame: {samples}")
        centers[clips[shot], 0] = tuple(map(float, samples[0][1:]))
    for view, name in enumerate(("athlete", "hands")):
        model = load(game / f"progs/bv_{name}.iqm")
        shots = platforms + ("challenge", "fly_l", "fly_r", "pancake", "overhead_dig", "hop_serve", "save_l", "save_r", "high_save_l", "high_save_r", "float_serve", "spike", "cut", "cut_away", "roll")
        if live_dive:
            shots = (shot,)
        for shot in shots:
            frame = clips[shot]
            if (frame, view) not in centers:
                raise RuntimeError(f"missing {name} {shot} contact sample")
            center = centers[frame, view]
            pose = matrices(model, frame)
            gaps = {".L": math.inf, ".R": math.inf} if shot in platforms else {"palm": math.inf}
            palm = "hand.L" if shot in ("save_l", "high_save_l", "fly_l") else "hand.R"
            clearance = math.inf
            for mesh in model.meshes:
                for p, weights in zip(deform(mesh, pose)[0], mesh.weights):
                    joint = model.joints[max(weights, key=weights.get)].name
                    if not joint.startswith(("forearm", "lowerarm", "hand", "finger", "wrist")):
                        continue
                    gap = math.dist(p, center) - ball_assets.RADIUS
                    clearance = min(clearance, gap)
                    if shot == "joust" and joint.startswith(("hand", "finger")):
                        gaps[joint[-2:]] = min(gaps[joint[-2:]], gap)
                    elif shot == "challenge" and joint.endswith(".R") and joint.startswith(("hand", "finger")):
                        gaps["palm"] = min(gaps["palm"], gap)
                    elif shot in platforms and joint.startswith(("forearm", "lowerarm")):
                        gaps[joint[-2:]] = min(gaps[joint[-2:]], gap)
                    elif shot not in platforms and joint == palm:
                        gaps["palm"] = min(gaps["palm"], gap)
            if clearance < -.08 or max(gaps.values()) > .08:
                raise RuntimeError(f"{name} {shot} contact gaps {gaps}, clearance {clearance:.3f}")
            if live_dive:
                return {side: round(gap * 100 / 32, 3) for side, gap in gaps.items()}


def check_press(log, game):
    """Check the swept ball against the visible rising hand on both kits."""
    import ball_assets
    import player_assets
    player_assets.iqm_harness()
    from iqmharness.format import load
    from iqmharness.skin import deform, matrices

    samples = [tuple(map(float, line.split()[2:])) for line in log.splitlines()
               if line.startswith("BEACH PRESS ")]
    if [round(t * 100) for t, _ in samples] != [*range(20, 31, 2), *range(20, 31)]:
        raise RuntimeError("missing block rise samples at 50 or 100 Hz")
    start = next(c.start for c in player_assets.CLIPS if c.name == "block_pike")
    for suffix in ("", "_left"):
        model = load(game / f"progs/bv_athlete{suffix}.iqm")
        # The VM asserts targets 4 and 7 at 100 and 200 ms. The client
        # blends between those targets over the following tenth of a second.
        pairs = []
        for mesh in model.meshes:
            poses = [deform(mesh, matrices(model, start+i))[0] for i in (4, 7)]
            for a, b, weights in zip(*poses, mesh.weights):
                bone = model.joints[max(weights, key=weights.get)].name
                if bone.endswith(".L") and bone.startswith(("hand", "finger")):
                    pairs.append((a, b))
        for age, x in samples:
            gap = min(math.dist(player_assets.mix(a, b, (age-.2)*10), (x, 5, 50))
                      for a, b in pairs) - ball_assets.RADIUS
            # A ball cannot be touched on the opponent's side. Once the
            # hands penetrate the tape, the legal touch can be inside the hand.
            if gap > .35 or (x < 21.99 and gap < -.8):
                raise RuntimeError(f"block{suffix} at {age:.2f}s: hand gap {gap:.2f}")


def check_plant(log, game):
    """Check world-space sole travel on both sides of the landing blend."""
    import player_assets
    player_assets.iqm_harness()
    from iqmharness.format import load
    from iqmharness.skin import deform, matrices

    model = load(game / "progs/bv_athlete.iqm")
    mesh = model.meshes[0]
    joints = [model.joints[max(w, key=w.get)].name for w in mesh.weights]
    feet = [[i for i, name in enumerate(joints) if name.startswith(("foot", "toe"))
             and name.endswith(side)] for side in (".L", ".R")]
    poses = {}
    previous = {}
    samples = {}
    for line in log.splitlines():
        if not line.startswith("BEACH PLANT "):
            continue
        step, frame, x, y, z, yaw = map(float, line.split()[2:])
        hz, frame = round(1 / step), int(frame)
        if frame not in poses:
            points = deform(mesh, matrices(model, frame))[0]
            poses[frame] = [[points[i] for i in foot] for foot in feet]
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        for side, foot in enumerate(poses[frame]):
            key = hz, side
            world = [(x+c*u-s*v, y+s*u+c*v, z+w) for u, v, w in foot]
            if key in previous:
                slip = sorted(math.dist(p[:2], q[:2]) * 100/32 for p, q in zip(previous[key], world)
                              if max(abs(p[2]), abs(q[2])) < 1)
                if slip:
                    samples.setdefault(key, []).append(slip[len(slip)//2])
            previous[key] = world
    for hz in (50, 100):
        for side in (0, 1):
            slip = samples.get((hz, side), [])
            if len(slip) < hz * .06 or max(slip) > 2:
                raise RuntimeError(f"landing sole {side} at {hz} Hz, travel in cm: {slip}")


def check_strikes(log, game):
    """Measure the ball surface against the posed hitting hand at velocity reversal."""
    import ball_assets
    import player_assets
    player_assets.iqm_harness()
    from iqmharness.format import load
    from iqmharness.skin import deform, matrices

    models = {}
    samples = []
    for line in log.splitlines():
        if not line.startswith("BEACH STRIKE "):
            continue
        frame, x, y, z, yaw, left = map(float, line.split()[2:])
        side = ".L" if left else ".R"
        if side not in models:
            models[side] = load(game / ("progs/bv_athlete_left.iqm" if left else "progs/bv_athlete.iqm"))
        model = models[side]
        transforms = matrices(model, int(frame))
        distance = math.inf
        for mesh in model.meshes:
            for point, weights in zip(deform(mesh, transforms)[0], mesh.weights):
                bone = model.joints[max(weights, key=weights.get)].name
                if bone.endswith(side) and bone.startswith(("hand", "finger")):
                    distance = min(distance, math.dist(point, (x, y, z)))
        gap = distance - ball_assets.RADIUS
        if abs(gap) > .65 or abs(yaw) > 45:
            raise RuntimeError(f"strike frame {frame}: hand gap {gap:.2f} units, drive angle {yaw:.1f}°")
        samples.append(dict(frame=int(frame), hand=side[1], gap_cm=round(100*gap/32, 2), drive_degrees=round(yaw, 2)))
    if not samples:
        raise RuntimeError("missing measured spike")
    return samples


def run_case(binary, basedir, game, workspace, visual, play=False, profile="default", artifacts=None, timeout=120):
    name = "play" if play else "visual" if visual else "gameplay"
    if profile != "default":
        name = profile
    width, height = (640, 480) if profile == "compact" else (960, 540)
    runtime = workspace / name
    runtime.mkdir()
    shutil.copytree(game, runtime / "beachvolley", copy_function=stage_asset)
    match = profile in ("match", "match-set", "match-topspin", "match-hop", "match-ends", "match-fast", "match-seam", "match-drive", "match-left", "match-left-bot")
    bot = profile in ("bot-dive", "bot-dive-fast", "bot-pancake", "bot-pancake-fast")
    block = profile in ("block", "block-roll", "block-bot", "block-fast")
    receive = profile in ("receive-float", "receive-topspin", "receive-early", "receive-late")
    netview = {"net-hero": 1, "net-opposite": 2, "net-close": 3, "net-post": 4,
               "net-hit": 5, "net-antenna": 6, "net-hardware": 7}.get(profile, 0)
    if not visual and not play and not match and not bot and not receive and not block:
        (runtime / "beachvolley/autoexec.cfg").write_text("exec server.cfg\n")
    stage_runtime(binary, basedir, runtime, runtime / "beachvolley")
    # Quake keeps only 50 command-line arguments. Put fixture settings in a
    # script so renderer options cannot silently discard the final +map.
    settings = {
        "developer": 1,
        "bv_selftest": int(not (visual or play or match or bot or receive or block)),
        "bv_visualtest": 2 if profile == "compact" else int(visual),
        "bv_playtest": {"opposite": 2, "sweet": 3, "late": 4, "jump-serve": 5}.get(profile, 1) if play else 0,
        "bv_matchtest": {"match-topspin": 3, "match-hop": 6, "match-ends": 7, "match-set": 2, "match-fast": 2, "match-seam": 4, "match-drive": 5,
                         "match-left": 5, "match-left-bot": 2}.get(profile, int(match)),
        "bv_left_handed": int(profile == "match-left"),
        "bv_left_bot": int(profile == "match-left-bot"),
        "bv_bottest": 2 if profile.startswith("bot-pancake") else int(bot),
        "bv_blocktest": {"block": 1, "block-roll": 2, "block-bot": 3, "block-fast": 1}.get(profile, 0),
        "bv_receivetest": {"receive-float": 1, "receive-topspin": 2,
                           "receive-early": 3, "receive-late": 4}.get(profile, 0),
        "bv_netview": netview,
        "bv_handview": 0,
    }
    command = [str(binary), *UNATTENDED, "-basedir", str(runtime), "-game", "beachvolley",
               "-nohome", "-nolan", "-noudp", "-nosound", "+exec", "fixture.cfg"]
    if visual or play or match or bot or receive or block:
        command[1:1] = ["-window", "-width", str(width), "-height", str(height), "-nojoy", "-nomouse",
                        "-fsaa", "4"]
        command.remove("-nosound")
        # Shader warmup and screenshot readback must not lengthen the scripted
        # button hold. Variable server rates are checked separately in QC.
        settings.update(host_timescale=0,
                        host_framerate=0.02 if visual or (match and profile != "match-fast") or
                        profile in ("bot-dive", "bot-pancake", "block", "block-roll", "block-bot") else 0.01,
                        host_maxfps=100)
        if block:
            settings.update(scr_conspeed=100000, con_notifytime=0, con_notifylines=0,
                            scr_fade=0, bv_menu_auto=0)
        if profile == "compact":
            settings.update(scr_sbarscale=2, bv_help=1)
    else:
        command.insert(1, "-dedicated")
    (runtime / "beachvolley/fixture.cfg").write_text(
        "".join(f"set {key} {value}\n" for key, value in settings.items()) + "map beach\n")
    env = render_environment()
    artifacts = Path(artifacts) if artifacts is not None else HERE / "artifacts"
    artifacts.mkdir(exist_ok=True)
    try:
        result = subprocess.run(command, cwd=runtime, env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, errors="replace",
                                # Software rendering of the detailed net can
                                # take longer while the fixed-rate simulation
                                # still follows the same input/contact timings.
                            timeout=timeout if visual or play or match or bot or receive or block else 40)
    except subprocess.TimeoutExpired as failure:
        output = failure.stdout or b""
        if isinstance(output, bytes):
            output = output.decode(errors="replace")
        (artifacts / f"{name}.log").write_text(output)
        raise RuntimeError(f"{name}: engine timed out\n{output[-6000:]}") from failure
    (artifacts / f"{name}.log").write_text(result.stdout)
    errors = []
    if result.returncode:
        errors.append(f"engine exit {result.returncode}")
    if "SpawnServer: beach" not in result.stdout:
        errors.append("beach map did not start")
    for forbidden in ("BEACH FAIL", "BEACH PLAY FAIL", "BEACH MATCH FAIL", "BEACH BOT FAIL", "BEACH BLOCK FAIL", "BEACH RECEIVE FAIL", "BEACH NET FAIL", "Playing demo", "Host_Error", "Sys_Error", "Program error",
                      "unimplemented builtin", "Shader compilation failed", "Could not load",
                      "not looped", "bad loop", "not precached", "Couldn't load sound/beach", "couldn't load bitmap font"):
        if forbidden in result.stdout:
            errors.append(forbidden)
    if block:
        for marker in ("BEACH BLOCK PASS physical-jump-and-pose", "BEACH BLOCK PASS coordinated-court-coverage",
                       "BEACH BLOCK PASS live-contact-or-roll-opening", "BEACH BLOCK DONE"):
            if marker not in result.stdout:
                errors.append(f"missing {marker}")
        images = sorted((runtime / "beachvolley/screenshots").glob("*.tga"))
        if len(images) != 2:
            errors.append("missing live block/coverage captures")
        else:
            screenshot = f"{name}.tga"
            shutil.copyfile(images[0], artifacts / screenshot)
            shutil.copyfile(images[-1], artifacts / f"{name}-contact.tga")
    elif receive:
        for marker in ("BEACH RECEIVE PASS platform-impact", "BEACH RECEIVE PASS manual-physical-contact", "BEACH RECEIVE PASS timing-and-control",
                       "BEACH RECEIVE HUD timing-and-cushion", "BEACH RECEIVE DONE"):
            if marker not in result.stdout:
                errors.append(f"missing {marker}")
        images = sorted((runtime / "beachvolley/screenshots").glob("*.tga"))
        if len(images) != 2:
            errors.append("missing live receive/feedback captures")
        else:
            screenshot = f"{name}.tga"
            shutil.copyfile(images[0], artifacts / screenshot)
            shutil.copyfile(images[-1], artifacts / f"{name}-contact.tga")
    elif bot:
        dive = check_rebounds(result.stdout, game, live_dive=profile)
        for marker in ("BEACH BOT PASS physical-dive-and-pose", "BEACH BOT PASS live-emergency-dig",
                       "BEACH BOT PASS grounded-getup", "BEACH BOT PASS dig-recovery", "BEACH BOT DONE"):
            if marker not in result.stdout:
                errors.append(f"missing {marker}")
        images = sorted((runtime / "beachvolley/screenshots").glob("*.tga"))
        if len(images) != 2:
            errors.append("missing live dive/dig captures")
        else:
            screenshot = f"{name}.tga"
            shutil.copyfile(images[0], artifacts / screenshot)
            shutil.copyfile(images[-1], artifacts / f"{name}-contact.tga")
    elif profile == "match-ends":
        strikes = []
        for marker in ("PASS duck-under-dead-net", "HUD change-ends", "PASS serve-after-change-of-ends", "DONE"):
            if "BEACH MATCH "+marker not in result.stdout:
                errors.append("missing court change "+marker)
        images = sorted((runtime / "beachvolley/screenshots").glob("*.tga"))
        if len(images) != 2:
            errors.append("missing change of ends captures")
        else:
            screenshot = f"{name}.tga"
            shutil.copyfile(images[0], artifacts / screenshot)
            shutil.copyfile(images[1], artifacts / f"{name}-serve.tga")
    elif match:
        try:
            strikes = check_strikes(result.stdout, game)
            if profile in ("match-left", "match-left-bot") and not any(s["hand"] == "L" for s in strikes):
                errors.append("missing measured left-handed spike")
        except (RuntimeError, ValueError) as exc:
            errors.append(str(exc))
        if profile in ("match-set", "match-fast", "match-seam", "match-left-bot") and "BEACH MATCH PASS set-nests-and-releases" not in result.stdout:
            errors.append("missing first-person set pocket or release")
        if profile == "match-seam" and "BEACH MATCH PASS shared-read-single-platform" not in result.stdout:
            errors.append("missing seam read and separation")
        if profile in ("match", "match-topspin"):
            if "BEACH MATCH PASS hands-up-before-set" not in result.stdout:
                errors.append("setter missed pre-contact gather")
            travel = re.findall(r"BEACH LAND travel ([0-9.]+)", result.stdout)
            if not travel or not 5 <= float(travel[0]) <= 110:
                errors.append(f"unexpected spike-to-landing travel in cm: {travel}")
        if profile == "match" and "BEACH MATCH PASS smooth-ground-recovery" not in result.stdout:
            errors.append("missing ground acceleration and braking check")
        sequence = "live-first-person-drive" if profile in ("match-drive", "match-left") else "live-receive-set-attack-return"
        for marker in (f"BEACH MATCH PASS {sequence}", "BEACH MATCH PASS bounded-rally-turns",
                       "BEACH MATCH PASS spike-palm-impact", "BEACH MATCH PASS point-scored-once", "BEACH MATCH HUD score-and-guidance",
                       "BEACH MATCH HUD point-reason",
                       "BEACH MATCH DONE"):
            if marker not in result.stdout:
                errors.append(f"missing {marker}")
        if profile == "match-hop":
            gap = re.search(r"BEACH HOP gap=([0-9.]+)", result.stdout)
            if not gap or float(gap[1]) >= 2 or "BEACH MATCH PASS airborne-float-at-palm" not in result.stdout:
                errors.append("jump float missed the physical or displayed palm")
        if profile == "match-topspin" and "BEACH MATCH PASS opponent-jump-topspin" not in result.stdout:
            errors.append("missing physical opponent jump serve")
        if profile == "match-topspin" and "BEACH MATCH PASS forward-plant-and-flight" not in result.stdout:
            errors.append("missing jump serve approach")
        if profile == "match-topspin" and "BEACH MATCH PASS server-lands-and-takes-net" not in result.stdout:
            errors.append("missing jump server landing and transition to block")
        if profile == "match-topspin" and "BEACH MATCH PASS timed-dip-and-setter-cover" not in result.stdout:
            errors.append("missing timed dip or setter cover")
        images = sorted((runtime / "beachvolley/screenshots").glob("*.tga"))
        if len(images) != 2:
            errors.append("missing live doubles/point captures")
        else:
            screenshot = f"{name}.tga"
            shutil.copyfile(images[0], artifacts / screenshot)
            shutil.copyfile(images[-1], artifacts / f"{name}-point.tga")
    elif play:
        landing_marker = "late-serve-misses" if profile == "late" else "serve-landed-in"
        for marker in ("BEACH PLAY PASS serving-palm-impact", "BEACH PLAY PASS serve-contact", f"BEACH PLAY PASS {landing_marker}",
                       "BEACH PLAY PASS serve-quality", "BEACH PLAY HUD timing",
                       "BEACH PLAY HUD quality",
                       "BEACH PLAY HUD serve", "BEACH PLAY HUD reach", "BEACH PLAY HUD preview",
                       "BEACH PLAY DONE"):
            if marker not in result.stdout:
                errors.append(f"missing {marker}")
        if profile == "jump-serve":
            for marker in ("BEACH PLAY PASS live-jump-topspin", "BEACH PLAY PASS realistic-jump-height"):
                if marker not in result.stdout:
                    errors.append(f"missing {marker}")
        images = sorted((runtime / "beachvolley/screenshots").glob("*.tga"))
        if len(images) != 2:
            errors.append("missing preparation/contact feedback captures")
        else:
            screenshot = f"{profile}-serve.tga" if profile in ("sweet", "late", "opposite", "jump-serve") else "serve-preparation.tga"
            shutil.copyfile(images[0], artifacts / screenshot)
            shutil.copyfile(images[-1], artifacts / f"{name}-contact.tga")
    elif visual:
        if "BEACH HUD READY" not in result.stdout:
            errors.append("HUD did not render")
        if profile == "net-hit" and "BEACH NET PASS live-mesh-impact-and-recoil" not in result.stdout:
            errors.append("missing live net impact/recoil")
        if profile == "net-antenna":
            for marker in ("BEACH NET PASS live-antenna-fault", "BEACH NET HUD antenna-feedback"):
                if marker not in result.stdout:
                    errors.append(f"missing {marker}")
        images = sorted((runtime / "beachvolley/screenshots").glob("*.tga"))
        if not images:
            errors.append("no screenshot")
        else:
            dimensions = struct.unpack_from("<HH", images[-1].read_bytes(), 12)
            if dimensions != (width, height):
                errors.append(f"unexpected screenshot size: {dimensions}")
            screenshot = f"{profile}.tga" if netview else "compact-hud.tga" if profile == "compact" else "court.tga"
            shutil.copyfile(images[-1], artifacts / screenshot)
            if profile == "compact":
                if len(images) != 2:
                    errors.append("missing compact help/HUD captures")
                else:
                    shutil.copyfile(images[0], artifacts / "compact-help.tga")
    else:
        check_rebounds(result.stdout, game)
        check_press(result.stdout, game)
        check_plant(result.stdout, game)
        completed = re.search(r"BEACH DONE pass=(\d+) fail=(\d+)", result.stdout)
        if not completed or int(completed[2]) or int(completed[1]) < 1157:
            errors.append("missing or failed gameplay completion marker")
        lines = result.stdout.splitlines()
        for marker in OSTRAVA_REPLAYS:
            if lines.count(f"BEACH PASS {marker}") != 2:
                errors.append(f"expected two gameplay passes for {marker}")
        for marker in ("wrist-away-shares-body-and-hand-turn", "wrist-away-keeps-thumb-down-after-turn",
                       "left-cut-turns-thumb-up", "left-wrist-away-turns-thumb-down",
                       "animation-short-angled-contact-selects-cut", "animation-cut-persists-after-looking-away",
                       "shuffle-uses-exported-stride", "toss-smooth-through-release-preserves-apex",
                       "small-diagonal-drift-keeps-shuffle", "gait-change-completes-current-blend",
                       "gait-change-on-next-beat", "sand-accelerates-and-brakes", "reversal-keeps-momentum",
                       "moving-finish-parts-before-stride", "braking-does-not-replay-finish",
                       "setter-steps-until-gather", "plant-never-backs-away", "cover-clears-landing-lane",
                       "shifted-pair-folds-nearest-wrist", "both-receivers-split-before-contact",
                       "open-lane-attacks-on-two", "covered-lane-jump-sets-to-partner",
                       "emergency-dive-can-save-own-shank-outside-line", "winners-turn-and-meet-palms",
                       "moving-palm-sweeps-first-entry", "turn-limited-through-landing",
                       "missed-slide-braces-before-running", "block-dip-follows-set-clock",
                       "seam-call-stays-single-and-separated", "covered-rebound-is-legal-first-touch",
                       "roll-stops-without-rescore", "set-seats-between-thumb-pads",
                       "set-rejoins-flight-continuously", "set-display-preserves-live-shot",
                       "runner-reaches-shank-in-stride", "one-arm-second-touch-to-mate",
                       "outside-foot-brakes-before-turn", "angled-third-touch-high-infield",
                       "drive-sinks-into-low-dig", "dig-parts-early", "soft-ball-keeps-pass-lift",
                       "dive-misses-outside-forearms", "dive-sweep-uses-extended-pose",
                       "dive-rebounds-once-in-both-views", "late-seam-check-has-one-owner", "seam-loser-withdraws",
                       "high-center-gap-beats-fingers", "high-brush-turns-up-and-out",
                       "brush-folds-contacted-hand-without-power", "shifted-press-opens-opposite-edge",
                       "partner-signals-behind-back", "turn-grip-keeps-ball-seated",
                       "signal-through-toss-preserves-panels", "serve-releases-signal", "low-partner-tap-synchronized",
                       "helper-steps-to-palm-distance", "mirror-fingertip-deflection",
                       "serve-interrupts-low-tap", "forearm-pass-keeps-free-ball", "rebound-fits-both-views",
                       "rebound-leaves-without-hold", "rebound-restores-one-ball",
                       "float-toss-arrives-over-palm", "float-hits-both-palms-at-launch",
                       "float-flies-forward-from-palm", "moving-gather-before-dish", "moving-dish-no-sideways-snap",
                       "left-kit-matches-view", "manual-edge-does-not-extend-forward",
                       "setup-long-quick-close", "plants-behind-hitting-shoulder", "close-lines-up-striking-palm",
                       "passer-opens-outside-setter", "outside-route-closes-for-plant", "short-pass-skips-outside-route",
                       "hold-plant-through-weight-transfer", "first-step-releases-plant", "spike-carries-approach-speed",
                       "post-hit-air-drift", "free-leg-before-brace", "brace-on-leading-hand",
                       "retreating-platform-returns-high", "knee-lift-before-turn", "bump-set-stays-in-hitting-lane",
                       "both-palms-cover-center", "roof-presses-down-once", "single-palm-returns-to-cover",
                       "cover-brakes-on-outside-hip", "brake-never-arms-dive", "brake-yields-to-next-read",
                       "signal-held-through-strike", "gravity-keeps-float-toss-in-reach",
                       "roof-retracts-before-landing", "roof-shifts-with-press", "both-wrists-follow-lane",
                       "hands-rise-before-press", "rising-block-behind-tape", "press-reaches-tape-progressively",
                       "deep-set-pulls-blocker", "pull-does-not-restart", "tight-set-restores-block",
                       "late-jump-outside-lane-pulls-blocker", "cross-left-on-pursuit", "cross-right-on-pursuit",
                       "keep-cross-through-small-slowdown", "shuffle-out-of-cross", "cross-brakes-into-read",
                       "low-second-ball-reaches-platform", "save-braces-before-pursuit", "save-returns-to-play",
                       "low-pass-holds-brace", "leg-drives-before-stride", "low-pass-resumes-stride",
                       "setter-holds-into-cover", "setter-folds-into-cover", "setter-leaves-release",
                       "approach-eye-rate-limited", "eyes-lower-with-close", "eyes-follow-block-load",
                       "eyes-follow-pass", "eyes-absorb-landing", "steady-camera-preserves-aim",
                       "overhead-save-meets-high-shank", "overhead-save-runs-through-touch",
                       "overhead-save-brakes-and-turns", "cover-reads-hitter", "split-on-attack",
                       "split-plants-at-strike", "split-yields-to-pass", "block-opens-before-landing",
                       "block-lands-into-chase", "heavy-dig-carries-back", "heavy-dig-sits",
                       "heavy-dig-braces", "heavy-dig-releases", "manageable-drive-skips-seat",
                       "partners-walk-through-tap", "winners-touch-shoulders", "consolation-without-celebration",
                       "server-rolls-to-other-palm", "toss-brake-close-and-drive",
                       "topspin-descends-into-striking-palm", "third-touch-overhead-in-stride",
                       "one-crest-above-hitting-hand", "gravity-keeps-jump-serve-in-reach",
                       "seam-reaches-on-inside-knee", "seam-lifts-before-recovery",
                       "setter-adjusts-both-feet", "knee-shuffle-into-gather", "kick-starts-above-sand",
                       "no-early-break-on-ground", "read-approach-before-swing",
                       "cover-starts-open", "cover-loads-beside-hitter", "cover-sinks-at-strike",
                       "cover-interruptible-on-rebound",
                       "running-bump-opens-before-stride", "running-bump-returns-to-footwork",
                       "joined-high-pass-before-release", "distinct-receiver-stances",
                       "jump-server-partner-stays-deep", "server-runs-through-middle",
                       "serve-lands-on-guide-foot", "serve-keeps-inward-momentum",
                       "serve-landing-releases-stride", "server-keeps-first-block",
                       "return-clears-serve-role", "float-keeps-front-partner",
                       "balanced-low-contact", "controlled-pass-skips-brace", "knee-pop-into-approach",
                       "late-hitter-gets-higher-deeper-set", "running-set-starts-in-dish",
                       "running-set-carries-through-release", "running-set-lands-staggered",
                       "block-winner-clenches-before-tap", "block-win-releases-pair",
                       "drive-kicks-without-hand-brace", "soft-brush-stays-high",
                       "one-hand-reaches-before-contact", "extended-hand-blocks-roll",
                       "withdrawn-hand-cannot-block", "trail-leg-sweeps-on-descent",
                       "lateral-block-lands-staggered", "bot-cut-thumb-up", "bot-away-thumb-down",
                       "deep-angle-keeps-drive", "straight-drive-keeps-neutral-wrist",
                       "airborne-back-set-keeps-dish", "back-set-catches-drift",
                       "hop-short-toss", "hop-lifts-before-strike", "hop-firm-hand-at-contact",
                       "hop-server-defends-deep", "retreat-reads-overhead", "retreat-reaches-high",
                       "overhead-physical-contact", "overhead-miss-no-touch",
                       "retreat-recovers-after-reach", "one-arm-dive-at-sand",
                       "pancake-palm-meets-ball", "heels-lift-on-slide", "jump-float-selectable",
                       "jump-float-short-human-hop", "jump-float-waits-for-human-input",
                       "jump-float-cycles-to-standing",
                       "distal-forearm-sweep", "gap-between-wrists-stays-open",
                       "outside-wrist-misses", "lowered-wrist-cannot-block",
                       "read-falling-overpass", "no-overpass-steal",
                       "no-rising-overpass", "meet-overpass-at-fingertips",
                       "overpass-camera-contact", "overpass-wrists-turn-down",
                       "wide-receive-joined-through-touch",
                       "outside-hand-braces", "outside-leg-gathers",
                       "retreat-keeps-dish", "retreat-steps-through",
                       "deep-dig-starts-on-platform", "slide-carries-beyond-end",
                       "corner-save-recovers", "moving-on-two-shows-swing",
                       "lateral-bump-in-stride", "hitter-loops-behind-runner",
                       "bump-continues-through-release", "end-change-is-dead",
                       "separate-crossing-lanes", "walk-into-serve-marks", "walk-back-into-serve-marks",
                       "same-server-opposite-baseline",
                       "reversed-receiver-and-eligibility", "score-stays-with-shirts",
                       "second-switch-restores-formation", "no-switch-after-winning-point",
                       "hop-two-hand-release",
                       "manual-reverse-bump-keeps-aim"):
            if f"BEACH PASS {marker}" not in result.stdout:
                errors.append(f"missing gameplay regression {marker}")
    if errors:
        raise RuntimeError(f"{name}: {', '.join(errors)}\n{result.stdout[-6000:]}")
    return {"name": name, **({"strikes": strikes} if match else {}),
            **({"dive_gaps_cm": dive} if bot else {}), "passes": re.findall(r"BEACH (?:(?:PLAY|MATCH|BOT|BLOCK|RECEIVE|NET) )?PASS (.+)", result.stdout),
            "screenshot": screenshot if visual or play or match or bot or receive or block else None,
            "contact_screenshot": f"{name}-contact.tga" if play or bot or receive or block else None,
            "custom_font": "BEACH HUD FONT custom" in result.stdout if visual or play or match or bot or receive or block else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bin", type=Path, required=True)
    parser.add_argument("--basedir", type=Path, required=True)
    parser.add_argument("--artifacts", type=Path, default=HERE / "artifacts",
                        help="directory for logs, captures and the provenance summary")
    parser.add_argument("--timeout", type=int, default=120,
                        help="Wall-clock seconds per rendered case; simulation timing stays fixed")
    parser.add_argument("--jobs", type=int, default=1,
                        help="cases to run at once; simulation timing stays fixed")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--skip-visual", action="store_true")
    selection.add_argument("--case", action="append", choices=("gameplay", "visual", "play", "opposite",
        "sweet", "late", "compact", "match", "match-set", "bot-dive", "bot-dive-fast", "bot-pancake", "bot-pancake-fast", "jump-serve",
        "receive-float", "receive-topspin", "receive-early", "receive-late", "match-topspin", "match-hop", "match-ends", "match-fast", "match-seam", "match-drive", "match-left", "match-left-bot",
        "block", "block-roll", "block-bot", "block-fast",
        "net-hero", "net-opposite", "net-close", "net-post", "net-hit", "net-antenna", "net-hardware"),
        help="run a selected case; repeat to select several")
    args = parser.parse_args()
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    if args.jobs <= 0:
        parser.error("--jobs must be positive")
    binary = args.bin.expanduser().resolve()
    basedir = args.basedir.expanduser().resolve()
    game = HERE / "dist/beachvolley"
    if not (game / "maps/beach.bsp").is_file():
        parser.error("build the mod first")
    # Runtime copies can exceed a small system tmpfs when the whole suite runs.
    scratch = HERE / "build"
    scratch.mkdir(exist_ok=True)
    summary = {"engine_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
               "progs_sha256": hashlib.sha256((game / "progs.dat").read_bytes()).hexdigest(),
               "csprogs_sha256": hashlib.sha256((game / "csprogs.dat").read_bytes()).hexdigest(),
               "map_sha256": hashlib.sha256((game / "maps/beach.bsp").read_bytes()).hexdigest(),
               "models_sha256": {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                                 for path in sorted((game / "progs").glob("bv_*.iqm"))},
               "complete": False, "results": []}
    artifacts = args.artifacts.expanduser().resolve()
    artifacts.mkdir(exist_ok=True)
    def save_summary():
        (artifacts / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")

    with tempfile.TemporaryDirectory(prefix="beachvolley-test-", dir=scratch) as temporary:
        workspace = Path(temporary)
        cases = (("gameplay", False, False, "default"), ("visual", True, False, "default"),
                 ("play", False, True, "default"), ("opposite", False, True, "opposite"),
                 ("sweet", False, True, "sweet"), ("late", False, True, "late"),
                 ("compact", True, False, "compact"), ("match", False, False, "match"),
                 ("match-set", False, False, "match-set"), ("bot-dive", False, False, "bot-dive"),
                 ("bot-dive-fast", False, False, "bot-dive-fast"),
                 ("bot-pancake", False, False, "bot-pancake"),
                 ("bot-pancake-fast", False, False, "bot-pancake-fast"),
                 ("jump-serve", False, True, "jump-serve"),
                 ("receive-float", False, False, "receive-float"),
                 ("receive-topspin", False, False, "receive-topspin"),
                 ("receive-early", False, False, "receive-early"),
                 ("receive-late", False, False, "receive-late"),
                 ("match-topspin", False, False, "match-topspin"),
                 ("match-hop", False, False, "match-hop"),
                 ("match-ends", False, False, "match-ends"),
                 ("match-fast", False, False, "match-fast"),
                 ("match-seam", False, False, "match-seam"),
                 ("match-drive", False, False, "match-drive"),
                 ("match-left", False, False, "match-left"),
                 ("match-left-bot", False, False, "match-left-bot"),
                 ("block", False, False, "block"), ("block-roll", False, False, "block-roll"),
                 ("block-bot", False, False, "block-bot"), ("block-fast", False, False, "block-fast"),
                 ("net-hero", True, False, "net-hero"), ("net-opposite", True, False, "net-opposite"),
                 ("net-close", True, False, "net-close"), ("net-post", True, False, "net-post"),
                 ("net-hit", True, False, "net-hit"), ("net-antenna", True, False, "net-antenna"),
                 ("net-hardware", True, False, "net-hardware"))
        selected = args.case or (["gameplay"] if args.skip_visual else [case[0] for case in cases])
        summary["selected_cases"] = selected
        save_summary()
        def execute(case):
            name, visual, play, profile = case
            result = run_case(binary, basedir, game, workspace, visual, play, profile, artifacts, args.timeout)
            shutil.rmtree(workspace / result["name"])
            return result

        failures = []
        with ThreadPoolExecutor(args.jobs) as pool:
            pending = [(case[0], pool.submit(execute, case)) for case in cases if case[0] in selected]
            for name, future in pending:
                try:
                    result = future.result()
                except RuntimeError as failure:
                    # Report every failing case, rather than hiding later ones.
                    failures.append(str(failure))
                    print(f"{name}: FAIL", flush=True)
                    continue
                summary["results"].append(result)
                save_summary()
                print(f"{result['name']}: PASS ({len(result['passes'])} gameplay assertions)", flush=True)
        if failures:
            raise SystemExit("\n\n".join(failures))
    summary["complete"] = True
    save_summary()


if __name__ == "__main__":
    main()
