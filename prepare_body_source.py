#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Extract the anatomical athlete from the pinned CC0 MakeHuman inputs."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import struct

from anatomy_mesh import weld_small_edges, refine_quads
from player_assets import add, sub


def prepare(source, output):
    from PIL import Image
    vertices, uv, faces, group = [], [], [], ""
    for line in (source/"base.obj").read_text().splitlines():
        if line.startswith("v "):
            vertices.append(tuple(map(float, line.split()[1:])))
        elif line.startswith("vt "):
            uv.append(tuple(map(float, line.split()[1:])))
        elif line.startswith("g "):
            group = line[2:]
        elif line.startswith("f ") and group == "body":
            faces.append([tuple(int(i)-1 for i in item.split("/")[:2]) for item in line.split()[1:]])
    for line in (source/"male.target").read_text().splitlines():
        if line and not line.startswith("#"):
            index, *delta = line.split()
            vertices[int(index)] = add(vertices[int(index)], tuple(map(float, delta)))
    skeleton = json.loads((source/"default.mhskel").read_text())
    weights = defaultdict(dict)
    for name, entries in json.loads((source/"default_weights.mhw").read_text())["weights"].items():
        for index, weight in entries:
            weights[index][name] = weight
    def joint(name):
        ids = skeleton["joints"][name]
        return tuple(sum(vertices[i][a] for i in ids)/len(ids) for a in range(3))
    origin = joint(skeleton["bones"]["root"]["tail"])
    def canonical(point):
        x, y, z = sub(point, origin)
        return [round(z*3.5, 6), round(x*3.5, 6), round(y*3.5, 6)]
    ids = sorted({i for face in faces for i, t in face})
    remap = {old: new for new, old in enumerate(ids)}
    data = dict(schema="beachvolley.body-rig.v1", license="CC0-1.0",
        revision="a8bc2d54ff0ac92e78ff71431b1023eda42bf482",
        source_sha256={name: hashlib.sha256((source/name).read_bytes()).hexdigest()
            for name in ("base.obj", "male.target", "default.mhskel", "default_weights.mhw", "skin.png")},
        axes="X forward, Y left, Z up; pelvis origin; tall-athlete game scale",
        vertices=[canonical(vertices[i]) for i in ids], weights=[weights[i] for i in ids],
        bones={name: dict(head=canonical(joint(b["head"])), tail=canonical(joint(b["tail"])), parent=b["parent"])
               for name, b in skeleton["bones"].items()},
        faces=[[[remap[i], uv[t][0], 1-uv[t][1]] for i, t in face] for face in faces])
    weld_small_edges(data, distance=.10)
    # Spend extra samples on the face, shoulders and calf silhouettes. Fine nail
    # details stay at their welded resolution instead of being subdivided.
    refine_quads(data, lambda p: p[2] > 19 or 10 < p[2] < 19 and abs(p[1]) < 8 or -24 < p[2] < -20, min_edge=.22)
    image = Image.open(source/"skin.png").convert("RGBA")
    # Keep diffuse highlights from clipping in QSS-M's bright alias lighting.
    image = Image.merge("RGBA", tuple(c.point(lambda x: round(x*.88)) for c in image.split()[:3])+(image.getchannel("A"),))
    width, height = image.size
    output.mkdir(parents=True, exist_ok=True)
    header = struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, width, height, 32, 0x28)
    (output/"bv_athlete.tga").write_bytes(header+image.tobytes("raw", "BGRA"))
    (output/"body-rig.json").write_text(json.dumps(data, separators=(",", ":"))+"\n")
    (output/"LICENSE.CC0.txt").write_text((source/"LICENSE.ASSETS.md").read_text())
    print(f"Prepared athlete: {len(data['vertices'])} vertices, {len(data['faces'])} polygons.")
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("build/hand-source"))
    parser.add_argument("--output", type=Path, default=Path("resources/anatomy"))
    args = parser.parse_args()
    prepare(args.source, args.output)
