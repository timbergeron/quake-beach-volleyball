#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 timbergeron
"""Stage the interface artwork, or rebuild it from its sources.

Normal builds need only Python's standard library: they copy the prepared
files in resources/ui. The rebuilds below are optional and need shared
libraries (Homebrew: cairo harfbuzz; Debian: libcairo2 libharfbuzz0b).

python3 hud_assets.py --font   Inter glyph atlases and src/hud_metrics.qc
python3 hud_assets.py --logo   menu logo, one copy per drawn size
python3 hud_assets.py --menu   menu backdrop and HUD gallery thumbnail

Inter's license is in resources/ui/LICENSE.txt.
"""

import argparse
import ctypes as ct
import ctypes.util
import math
from pathlib import Path
import random
import shutil
import struct


HERE = Path(__file__).resolve().parent
UI = HERE / "resources/ui"
TYPEFACE = UI / "inter/Inter.ttf"

# The engine draws CSQC pictures without mipmaps, so each face is baked near
# the pixel sizes it is really drawn at: the menu's four text sizes and three
# title sizes at 480, 720, 1080, 1440 and 2160 lines land within 5% of one.
# Only the arrival title at 2160 lines is enlarged; its own atlas would need 30 MB.
TEXT_SIZES = (10, 11, 13, 15, 17, 19, 22, 25, 29, 34, 38, 45, 51, 58, 68)
FACES = (
    # name, axes, extra tracking (thousandths of an em), pixel sizes
    ("text", dict(opsz=14, wght=450), 0, TEXT_SIZES),
    ("bold", dict(opsz=14, wght=620), 0, TEXT_SIZES),
    ("title", dict(opsz=32, wght=680), -16, (26, 33, 38, 49, 58, 73, 99, 108, 148)),
)
# Strings stay ASCII. Characters the interface never needs carry real
# typographic marks, so QuakeC can write them without an encoding.
SUBSTITUTES = {"'": "\u2019", "`": "\u00b7", "~": "\u2013", "^": "\u203a", "|": "\u2192"}
LOGO_WIDTHS = (66, 97, 146, 194, 292)
THUMB_WIDTHS = (176, 352)
DISC_WIDTHS = (8, 16, 24, 40, 72)


def write_tga(path, width, height, pixels):
    """Write a top-down, run-length encoded 32-bit TGA from RGBA tuples."""
    header = bytearray(18)
    header[2] = 10
    struct.pack_into("<HH", header, 12, width, height)
    header[16:18] = bytes((32, 0x28))
    body = bytearray()
    for y in range(height):
        row = pixels[y * width:(y + 1) * width]
        x = 0
        while x < width:
            run = 1
            while x + run < width and run < 128 and row[x + run] == row[x]:
                run += 1
            if run > 1:
                span = row[x:x + 1]
                body.append(127 + run)
            else:
                while x + run < width and run < 128 and row[x + run] != row[x + run - 1]:
                    run += 1
                # Leave a pixel that begins the next run out of this packet.
                if x + run < width and run > 1 and row[x + run] == row[x + run - 1]:
                    run -= 1
                span = row[x:x + run]
                body.append(run - 1)
            for r, g, b, a in span:
                body += bytes((b, g, r, a))
            x += run
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(header + body)


def generate(destination):
    destination.mkdir(parents=True, exist_ok=True)
    # Drop artwork from earlier versions so an old build cannot ship it.
    for stale in destination.glob("bv_*.tga"):
        if stale.name.startswith(("bv_ui", "bv_menu_", "bv_logo")):
            stale.unlink()
    for source in sorted(UI.glob("bv_*.tga")):
        shutil.copyfile(source, destination / source.name)


def library(name):
    found = ctypes.util.find_library(name)
    if not found:
        for folder in ("/opt/homebrew/lib", "/usr/local/lib"):
            candidate = Path(folder) / f"lib{name}.dylib"
            if candidate.is_file():
                found = str(candidate)
                break
    if not found:
        raise RuntimeError(f"{name} is needed to rebuild the interface artwork")
    return ct.CDLL(found)


def binder(lib, prefix):
    def bind(name, restype, *argtypes):
        function = getattr(lib, prefix + name)
        function.restype, function.argtypes = restype, argtypes
        return function
    return bind


POINTER, NUMBER, INTEGER = ct.c_void_p, ct.c_double, ct.c_int


class Shaper:
    """Unhinted advances and kerning in thousandths of an em, from HarfBuzz."""

    class Variation(ct.Structure):
        _fields_ = [("tag", ct.c_uint32), ("value", ct.c_float)]

    class Position(ct.Structure):
        _fields_ = [(name, ct.c_int32) for name in
                    ("x_advance", "y_advance", "x_offset", "y_offset", "private")]

    def __init__(self, axes):
        bind = binder(library("harfbuzz"), "hb_")
        blob = bind("blob_create_from_file", POINTER, ct.c_char_p)(str(TYPEFACE).encode())
        face = bind("face_create", POINTER, POINTER, ct.c_uint)(blob, 0)
        self.font = bind("font_create", POINTER, POINTER)(face)
        bind("font_set_scale", None, POINTER, INTEGER, INTEGER)(self.font, 1000, 1000)
        settings = (self.Variation * len(axes))(*[
            (int.from_bytes(tag.encode(), "big"), value) for tag, value in axes.items()])
        bind("font_set_variations", None, POINTER, ct.POINTER(self.Variation), ct.c_uint)(
            self.font, settings, len(axes))
        self.create = bind("buffer_create", POINTER)
        self.add = bind("buffer_add_utf8", None, POINTER, ct.c_char_p, INTEGER, ct.c_uint, INTEGER)
        self.guess = bind("buffer_guess_segment_properties", None, POINTER)
        self.shape = bind("shape", None, POINTER, POINTER, POINTER, ct.c_uint)
        self.positions = bind("buffer_get_glyph_positions", ct.POINTER(self.Position),
                              POINTER, ct.POINTER(ct.c_uint))
        self.destroy = bind("buffer_destroy", None, POINTER)

    def width(self, text):
        buffer, count = self.create(), ct.c_uint()
        data = text.encode()
        self.add(buffer, data, len(data), 0, len(data))
        self.guess(buffer)
        self.shape(self.font, buffer, None, 0)
        positions = self.positions(buffer, ct.byref(count))
        total = sum(positions[i].x_advance for i in range(count.value))
        self.destroy(buffer)
        return total


def cell_geometry(size):
    """Pen offset, baseline and cell side in texels, with a clear gutter."""
    pen = 2 + math.ceil(size * 0.09)
    baseline = 2 + math.ceil(size * 0.98)
    return pen, baseline, baseline + math.ceil(size * 0.26) + 2


def bake_atlas(axes, size):
    """Return a 16x6 grid of white glyphs whose alpha is their coverage."""
    cairo, freetype = library("cairo"), library("freetype")
    bind, ft = binder(cairo, "cairo_"), binder(freetype, "FT_")
    engine, face = POINTER(), POINTER()
    ft("Init_FreeType", INTEGER, ct.POINTER(POINTER))(ct.byref(engine))
    if ft("New_Face", INTEGER, POINTER, ct.c_char_p, ct.c_long, ct.POINTER(POINTER))(
            engine, str(TYPEFACE).encode(), 0, ct.byref(face)):
        raise RuntimeError(f"cannot read {TYPEFACE}")
    pen, baseline, cell = cell_geometry(size)
    width, height = cell * 16, cell * 6
    surface = bind("image_surface_create", POINTER, INTEGER, INTEGER, INTEGER)(2, width, height)
    context = bind("create", POINTER, POINTER)(surface)
    options = bind("font_options_create", POINTER)()
    bind("font_options_set_antialias", None, POINTER, INTEGER)(options, 2)
    bind("font_options_set_hint_style", None, POINTER, INTEGER)(options, 1)
    bind("font_options_set_hint_metrics", None, POINTER, INTEGER)(options, 1)
    bind("font_options_set_variations", None, POINTER, ct.c_char_p)(
        options, ",".join(f"{tag}={value}" for tag, value in axes.items()).encode())
    bind("set_font_options", None, POINTER, POINTER)(context, options)
    # 2 is FT_LOAD_NO_HINTING: outlines keep their drawn proportions.
    bind("set_font_face", None, POINTER, POINTER)(
        context, bind("ft_font_face_create_for_ft_face", POINTER, POINTER, INTEGER)(face, 2))
    bind("set_font_size", None, POINTER, NUMBER)(context, size)
    bind("set_source_rgba", None, POINTER, *([NUMBER] * 4))(context, 1, 1, 1, 1)
    move = bind("move_to", None, POINTER, NUMBER, NUMBER)
    show = bind("show_text", None, POINTER, ct.c_char_p)
    for code in range(33, 127):
        character = SUBSTITUTES.get(chr(code), chr(code))
        move(context, code % 16 * cell + pen, (code // 16 - 2) * cell + baseline)
        show(context, character.encode())
    if bind("status", INTEGER, POINTER)(context):
        raise RuntimeError("cairo could not draw the typeface")
    bind("surface_flush", None, POINTER)(surface)
    data = bind("image_surface_get_data", ct.POINTER(ct.c_ubyte), POINTER)(surface)
    stride = bind("image_surface_get_stride", INTEGER, POINTER)(surface)
    alpha = [bytes(data[y * stride:y * stride + width]) for y in range(height)]
    for y in range(height):
        for x in range(width):
            if alpha[y][x] and (x % cell in (0, cell - 1) or y % cell in (0, cell - 1)):
                raise RuntimeError(f"a {size} px glyph touches its cell edge at {x},{y}")
    return width, height, [(255, 255, 255, value) for row in alpha for value in row]


def packed(values):
    """Two printable characters per number; avoids both QC escape characters."""
    if not all(0 <= value < 2500 for value in values):
        raise ValueError("glyph metric out of range")
    return "".join(chr(42 + value // 50) + chr(42 + value % 50) for value in values)


def generate_font():
    """Bake every atlas and the one QuakeC file that measures and selects them."""
    for stale in UI.glob("bv_ui*.tga"):
        stale.unlink()
    characters = [SUBSTITUTES.get(chr(code), chr(code)) for code in range(32, 127)]
    letters = [c for c in range(65, 123) if chr(c).isalpha()]
    lines = ["// Generated by hud_assets.py --font; Inter, see resources/ui/LICENSE.txt.",
             "const float BV_FACE_TEXT = 0;", "const float BV_FACE_BOLD = 1;",
             "const float BV_FACE_TITLE = 2;",
             "// Geometry of the atlas chosen by BV_FontAtlas, in texels.",
             "float bv_font_size, bv_font_pen, bv_font_baseline, bv_font_cell;", ""]
    advances, bearings, kerning, atlases = [], [], [], []
    for index, (name, axes, tracking, sizes) in enumerate(FACES):
        shaper = Shaper(axes)
        single = [shaper.width(character) for character in characters]
        advances.append(packed([value + tracking for value in single]))
        pairs = {}
        if name == "title":
            for first in letters:
                for second in letters + [ord(".")]:
                    pair = chr(first) + chr(second)
                    kern = shaper.width(pair) - single[first - 32] - single[second - 32]
                    if abs(kern) >= 12:
                        pairs.setdefault((first, round(kern / 10) * 10), []).append(chr(second))
            for (first, kern), seconds in sorted(pairs.items()):
                kerning.append((first, kern, "".join(seconds)))
        for size in sizes:
            width, height, pixels = bake_atlas(axes, size)
            write_tga(UI / f"bv_ui_{name}{size}.tga", width, height, pixels)
        # Left ink edge from the largest atlas, so type can align by its shape.
        pen, _, cell = cell_geometry(size)
        edges = []
        for code in range(32, 127):
            left, top = code % 16 * cell, (code // 16 - 2) * cell
            ink = [x for x in range(cell) if any(
                pixels[(top + y) * width + left + x][3] > 127 for y in range(cell))]
            edges.append(round(1000 * (ink[0] - pen) / size) if ink else 0)
        bearings.append(packed([edge + 200 for edge in edges]))
        atlases.append((index, name, sizes))
    lines += ["// Advance in ems for one printable character.",
              "float(float face, float character) BV_GlyphAdvance =", "{",
              "    local string widths;", "    local float i;",
              "    if (character < 32 || character > 126) character = 63;",
              "    i = (character - 32) * 2;", f'    widths = "{advances[0]}";',
              f'    if (face == BV_FACE_BOLD) widths = "{advances[1]}";',
              f'    if (face == BV_FACE_TITLE) widths = "{advances[2]}";',
              "    return ((str2chr(widths, i) - 42) * 50 + str2chr(widths, i + 1) - 42) / 1000;", "};", "",
              "// Space before the ink of one printable character, in ems.",
              "float(float face, float character) BV_GlyphBearing =", "{",
              "    local string edges;", "    local float i;",
              "    if (character < 32 || character > 126) return 0;",
              "    i = (character - 32) * 2;", f'    edges = "{bearings[0]}";',
              f'    if (face == BV_FACE_BOLD) edges = "{bearings[1]}";',
              f'    if (face == BV_FACE_TITLE) edges = "{bearings[2]}";',
              "    return ((str2chr(edges, i) - 42) * 50 + str2chr(edges, i + 1) - 242) / 1000;", "};", "",
              "float(string set, float character) BV_GlyphIn =", "{", "    local float i;",
              "    for (i = strlen(set) - 1; i >= 0; i = i - 1)",
              "        if (str2chr(set, i) == character) return TRUE;", "    return FALSE;", "};", "",
              "// Pair kerning matters at title sizes only.",
              "float(float first, float second) BV_GlyphKern =", "{"]
    for first in sorted({entry[0] for entry in kerning}):
        lines += [f"    if (first == {first})", "    {"]
        lines += [f'        if (BV_GlyphIn("{seconds}", second)) return {kern / 1000:g};'
                  for code, kern, seconds in kerning if code == first]
        lines += ["        return 0;", "    }"]
    lines += ["    return 0;", "};", "",
              "// The smallest atlas that needs no visible enlargement.",
              "string(float face, float pixels) BV_FontAtlas =", "{"]
    for index, name, sizes in atlases:
        lines += [f"    if (face == {index})", "    {"]
        for position, size in enumerate(sizes):
            pen, baseline, cell = cell_geometry(size)
            guard = f"if (pixels <= {size * 1.045:g}) " if position < len(sizes) - 1 else ""
            lines.append(f"        {guard}{{ bv_font_size = {size}; bv_font_pen = {pen}; "
                         f'bv_font_baseline = {baseline}; bv_font_cell = {cell}; return "gfx/bv_ui_{name}{size}.tga"; }}')
        lines.append("    }")
    lines += ['    return "";', "};", ""]
    (HERE / "src/hud_metrics.qc").write_text("\n".join(lines))


def read_png(path):
    bind = binder(library("cairo"), "cairo_")
    surface = bind("image_surface_create_from_png", POINTER, ct.c_char_p)(str(path).encode())
    if bind("surface_status", INTEGER, POINTER)(surface):
        raise RuntimeError(f"cannot read {path}")
    width = bind("image_surface_get_width", INTEGER, POINTER)(surface)
    height = bind("image_surface_get_height", INTEGER, POINTER)(surface)
    data = bind("image_surface_get_data", ct.POINTER(ct.c_ubyte), POINTER)(surface)
    stride = bind("image_surface_get_stride", INTEGER, POINTER)(surface)
    opaque = bind("image_surface_get_format", INTEGER, POINTER)(surface) == 1
    # Cairo's native format is premultiplied BGRA, ready for averaging.
    rows = []
    for y in range(height):
        raw = bytes(data[y * stride:y * stride + width * 4])
        rows.append([(raw[i + 2], raw[i + 1], raw[i], 255 if opaque else raw[i + 3])
                     for i in range(0, len(raw), 4)])
    return width, height, rows


def spans(source, target, start=0):
    """Source pixels and weights that cover each target pixel exactly."""
    step = source / target
    result = []
    for i in range(target):
        low, high = start + i * step, start + (i + 1) * step
        result.append([(p, min(high, p + 1) - max(low, p))
                       for p in range(int(low), math.ceil(high - 1e-9))])
    return result


def shrink(rows, box, width, height):
    """Area-average a crop, returning premultiplied floating-point pixels."""
    left, top, across, down = box
    columns = spans(across, width, left)
    narrow = []
    for row in rows[int(top):math.ceil(top + down)]:
        line = []
        for span in columns:
            total = sum(weight for _, weight in span)
            line.append(tuple(sum(row[p][c] * weight for p, weight in span) / total for c in range(4)))
        narrow.append(line)
    result = []
    for span in spans(down, height, top - int(top)):
        span = [(p, weight) for p, weight in span if p < len(narrow)]
        total = sum(weight for _, weight in span)
        result += [tuple(sum(narrow[p][x][c] * weight for p, weight in span) / total for c in range(4))
                   for x in range(width)]
    return result


def straight(pixel):
    r, g, b, a = pixel
    if a < 0.5:
        return 0, 0, 0, 0
    return tuple(min(255, round(value * 255 / a)) for value in (r, g, b)) + (round(a),)


def generate_logo():
    """Prepare the supplied artwork at each size it is drawn."""
    for stale in UI.glob("bv_logo*.tga"):
        stale.unlink()
    width, height, rows = read_png(HERE / "Quake Beach Volleyball Arcade Logo.png")
    # Trim the transparent border so the mark aligns to the menu margin.
    used = [x for x in range(width) if any(row[x][3] > 24 for row in rows)]
    lines = [y for y in range(height) if any(pixel[3] > 24 for pixel in rows[y])]
    box = (used[0], lines[0], used[-1] - used[0] + 1, lines[-1] - lines[0] + 1)
    for size in LOGO_WIDTHS:
        tall = round(size * box[3] / box[2])
        # One clear texel all round: the engine wraps pictures at their edges.
        art = [straight(pixel) for pixel in shrink(rows, box, size - 2, tall - 2)]
        clear = (0, 0, 0, 0)
        framed = [clear] * size
        for y in range(tall - 2):
            framed += [clear] + art[y * (size - 2):(y + 1) * (size - 2)] + [clear]
        write_tga(UI / f"bv_logo{size}.tga", size, tall, framed + [clear] * size)


def generate_menu():
    """Bake the backdrop falloff and the court thumbnail for the HUD gallery."""
    noise = random.Random(7)
    width, height, pixels = 512, 128, []
    for y in range(height):
        for x in range(width):
            t = (x + 0.5) / width
            # A cosine falloff has no visible edge; dither hides the 8-bit steps.
            shade = 0.5 + 0.5 * math.cos(math.pi * min(1, max(0, (t - 0.18) / 0.82)))
            pixels.append((255, 255, 255, min(255, max(0, int(shade * 255 + noise.random())))))
    write_tga(UI / "bv_menu_shade.tga", width, height, pixels)
    # Small circles: a rounded box loses its soft edge where it meets its bounds.
    for size in DISC_WIDTHS:
        middle, radius = size / 2 + 1, size / 2
        write_tga(UI / f"bv_menu_disc{size}.tga", size + 2, size + 2, [
            (255, 255, 255, round(255 * min(1, max(0, radius + 0.5 - math.hypot(x + 0.5 - middle, y + 0.5 - middle)))))
            for y in range(size + 2) for x in range(size + 2)])
    # One soft spot, sliced into the shadow or light beneath any control.
    size, pixels = 64, []
    for y in range(size):
        for x in range(size):
            away = min(1, math.hypot(x + 0.5 - size / 2, y + 0.5 - size / 2) / (size / 2 - 1))
            level = 255 * (0.5 + 0.5 * math.cos(math.pi * away)) ** 1.3
            pixels.append((255, 255, 255, min(255, int(level + noise.random() * (level > 0.5)))))
    write_tga(UI / "bv_menu_soft.tga", size, size, pixels)
    width, height, rows = read_png(HERE / "docs/court.png")
    for size in THUMB_WIDTHS:
        tall = round(size * 72 / 152)
        across = width * 0.62
        box = (width * 0.19, height * 0.2, across, across * tall / size)
        radius = 10 * size / 152
        result = []
        for i, pixel in enumerate(shrink(rows, box, size, tall)):
            x, y = i % size + 0.5, i // size + 0.5
            dx = max(radius - x, x - (size - radius), 0)
            dy = max(radius - y, y - (tall - radius), 0)
            edge = min(1, max(0, radius + 0.5 - math.hypot(dx, dy)))
            result.append(tuple(min(255, round(value)) for value in pixel[:3]) + (round(255 * edge),))
        write_tga(UI / f"bv_menu_court{size}.tga", size, tall, result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--font", action="store_true")
    parser.add_argument("--logo", action="store_true")
    parser.add_argument("--menu", action="store_true")
    args = parser.parse_args()
    if args.font:
        generate_font()
    if args.logo:
        generate_logo()
    if args.menu:
        generate_menu()
    if not args.font and not args.logo and not args.menu:
        generate(HERE / "dist/beachvolley/gfx")
