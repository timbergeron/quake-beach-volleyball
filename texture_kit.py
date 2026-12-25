#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Prepare current atlases, UV guides and prompts for external texture painting."""
import argparse
from collections import defaultdict
import hashlib
import html
import json
from pathlib import Path
import shutil
import struct
import zipfile

from hand_assets import rig as hand_rig
from kit_texture import JERSEY, PATCHES, SHORTS, SKINS
from model_review import MODELS, texture_png
from net_assets import REGIONS as NET_REGIONS
from scenery import REGIONS as SCENERY_REGIONS
from iqmharness.format import load

HERE = Path(__file__).resolve().parent
KIT_REGIONS = {"jersey": JERSEY[:4], "shorts": SHORTS[:4], **PATCHES}
STYLE = ("body{background:#15202b;color:#e8edf1;font:16px system-ui;margin:24px}a{color:#69deff}"
         "main{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:24px}"
         ".atlas{position:relative}.atlas img,.atlas object{position:absolute;inset:0;width:100%;height:100%}"
         "object{pointer-events:none}body.hide object{display:none}button{padding:10px;margin-bottom:24px}")


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def svg(width, height, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}">{body}</svg>\n')


def regions_svg(width, height, regions):
    """Outline named regions, given as fractions of the atlas."""
    shapes = []
    for label, (x0, y0, x1, y1) in regions.items():
        x0, y0, x1, y1 = x0*width, y0*height, x1*width, y1*height
        shapes.append(f'<rect x="{x0:g}" y="{y0:g}" width="{x1-x0:g}" height="{y1-y0:g}" '
                      f'fill="none" stroke="#ffad33" stroke-width="2"/>'
                      f'<text x="{x0+8:g}" y="{y0+22:g}" font-family="sans-serif" '
                      f'font-size="16" fill="#ffad33" stroke="#000" stroke-width="0.5">{html.escape(label)}</text>')
    return svg(width, height, "".join(shapes))


def uv_edges(game):
    """Collect each texture's triangle edges from the exported models."""
    edges, used_by, models = defaultdict(set), defaultdict(list), []
    for name in MODELS:
        path = game/f"progs/{name}.iqm"
        models.append(dict(file=path.name, sha256=digest(path)))
        for mesh in load(path).meshes:
            found = {tuple(sorted((mesh.uv[a], mesh.uv[b]))) for t in mesh.triangles for a, b in zip(t, t[1:]+t[:1])}
            for skin in mesh.skins:
                edges[skin] |= found
                used_by[skin].append(dict(model=path.name, mesh=mesh.name))
    return edges, used_by, models


def generate(game, output):
    game, output = Path(game).resolve(), Path(output).resolve()
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError("texture kit output must be new or empty")
    edges, used_by, models = uv_edges(game)
    output.mkdir(parents=True, exist_ok=True)
    fractions = lambda regions: {k: tuple(c/1024 for c in box) for k, box in regions.items()}
    overlays = {"bv_net": fractions(NET_REGIONS), "bv_scenery": fractions(SCENERY_REGIONS),
                "bv_hands": {"forearm": hand_rig()["forearm_uv_rect"]}}
    overlays.update((Path(skin).name, fractions(KIT_REGIONS)) for skin in SKINS)
    atlases, cards = [], []
    for skin in sorted(edges):
        name, source = Path(skin).name, game/f"{skin}.tga"
        width, height = struct.unpack_from("<HH", source.read_bytes(), 12)
        lines = " ".join(f"M{a[0]*width:.2f},{a[1]*height:.2f}L{b[0]*width:.2f},{b[1]*height:.2f}"
                         for a, b in sorted(edges[skin]))
        files = dict(png=(f"{name}.png", texture_png(source)),
                     uv=(f"{name}_uv.svg", svg(width, height, f'<path fill="none" stroke="#00eaff" stroke-opacity="0.7" '
                                               f'stroke-width="0.5" d="{lines}"/>').encode()))
        if name in overlays:
            files["regions"] = (f"{name}_regions.svg", regions_svg(width, height, overlays[name]).encode())
        atlas = dict(texture=skin, width=width, height=height, source_sha256=digest(source),
                     edge_count=len(edges[skin]), used_by=used_by[skin])
        for key, (filename, data) in files.items():
            (output/filename).write_bytes(data)
            atlas.update({key: filename, key+"_sha256": hashlib.sha256(data).hexdigest()})
        atlases.append(atlas)
        guides = "".join(f'<object data="{files[k][0]}" type="image/svg+xml"></object>' for k in ("uv", "regions") if k in files)
        cards.append(f'<article><h2>{name}: {width} × {height}</h2><div class="atlas" style="aspect-ratio:{width}/{height}">'
                     f'<img src="{name}.png" alt="{name} texture"/>{guides}</div>'
                     f'<p><a href="{name}.png">PNG</a> · <a href="{name}_uv.svg">UV guide</a></p></article>')
    guide = HERE/"docs/texture-authoring.md"
    (output/"INSTRUCTIONS.md").write_bytes(guide.read_bytes())
    (output/"index.html").write_text(
        f'<!doctype html><html lang="en"><meta charset="utf-8"><title>Texture painting kit</title><style>{STYLE}</style>'
        '<h1>Texture atlases and UV guides</h1><p>Blue lines show UV edges and orange boxes show material regions. '
        'Hide them before export. <a href="INSTRUCTIONS.md">Painting instructions and prompts</a></p>'
        '<button onclick="document.body.classList.toggle(\'hide\')">Toggle guides</button><main>'+"".join(cards)+'</main></html>')
    for relative in ("LICENSE", "THIRD_PARTY.md", "resources/hands/LICENSE.CC0.txt", "resources/anatomy/LICENSE.CC0.txt"):
        path = output/relative
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(HERE/relative, path)
    (output/"manifest.json").write_text(json.dumps(dict(schema="beachvolley.texture-kit.v2", models=models,
        atlases=atlases, instructions_sha256=digest(guide)), indent=2)+"\n")
    archive = output.parent/(output.name+".zip")
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zipped:
        for path in sorted(output.rglob("*")):
            if path.is_file():
                zipped.write(path, "texture-paint-kit/"+path.relative_to(output).as_posix())
    print(f"Painting kit archive: {archive}")
    return archive


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=HERE/"dist/beachvolley")
    parser.add_argument("--output", type=Path, default=HERE/"build/texture-paint-kit")
    args = parser.parse_args()
    generate(args.game, args.output)
