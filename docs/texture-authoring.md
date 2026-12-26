# Painting better textures

Build the game, then export a kit and open its `index.html`:

```sh
python3 texture_kit.py --output build/new-texture-kit
```

Use a new or empty output directory. The command exports the current textures and
UVs; it does not change the game or create new artwork.

The PNGs are lossless copies. The SVGs show each model's exact UV edges, with the
origin at the top left. Do not include the blue UV lines or orange labels in a
finished texture.

Work in this order: first-person hands, athlete skin, kits, ball, net, scenery. Keep layered working files and export a flattened PNG for each asset.
These materials use a color texture and vertex lighting;
normal, roughness and metallic maps will not be consumed by these materials.
Use neutral diffuse color with restrained painted surface detail.

| Output PNG | Current dimensions | Purpose |
| --- | --- | --- |
| `bv_hands.png` | 512 × 2048 | Both first-person hands and forearms |
| `bv_athlete.png` | 2048 × 2048 | Plain athlete skin, shared by every kit |
| `bv_kit_home1.png`, `bv_kit_home2.png` | 1024 × 1024 | Home jersey, shorts, cap, hair, shield |
| `bv_kit_away1.png`, `bv_kit_away2.png` | 1024 × 1024 | Away kit, identical UV layout |
| `bv_ball.png` | 2048 × 1024 | Volleyball skin |
| `bv_net.png` | 1024 × 1024 | Net bands, cords, padding, metal and antennas |
| `bv_scenery.png` | 1024 × 1024 | Banners, wood, weave, leaves, bark and plain colour |

For a first pass, keep these dimensions. You can paint at twice the resolution
and reduce to the listed sizes for delivery. If you deliver a larger version,
scale the entire atlas uniformly and preserve its aspect ratio and all
normalized UV locations. A larger image alone does not add new detail.

1. Import an original PNG into your editor as the locked base layer. Import its
   `_uv.svg` at the same canvas size as a separate guide layer. For hands, kit
   and net, also import the `_regions.svg` if helpful.
2. Use selection masks to edit one existing region at a time. Supply the
   original atlas, rather than a rendered character, as the image-editing input.
   Use the shared prompt below, followed by the asset-specific prompt.
3. Compare the generated image to the original at 50% opacity. Landmark edges,
   finger/nail positions, clothing boundaries, panel seams and symbols must
   remain registered. Copy improved material detail back into the original
   layout if the generator moves any features.
4. Blend across UV seams and retain the existing filled gutters. Extend material
   colors at least 8–16 pixels beyond an island where space permits, staying
   within its material region. For enlarged images, scale this padding too.
5. Hide every guide layer. Export an 8-bit RGB or RGBA PNG in sRGB. Keep alpha
   fully opaque, matching the current atlases. Keep the exact filenames above.
   Keep text/flag artwork on separate layers so it stays legible.

Use this instruction at the start of every image-editing prompt:

> Edit the supplied flat game texture atlas in place. Preserve its exact canvas
> dimensions, orientation, UV layout, island positions, proportions, boundaries
> and registration. Improve only the materials and surface detail in the selected
> region. Produce a flat diffuse color texture with neutral even illumination.
> Preserve the alpha channel and existing edge padding. No camera perspective,
> cast shadows, directional lighting, new UV layout, rendered character, drawn
> wireframe, labels or background scene.

Then add the appropriate material instruction:

**First-person hands — `bv_hands.png`**

> Refine the existing skin of an adult male professional beach volleyball player.
> Match the existing fair, lightly sun-tanned skin tone. Add fine natural pores,
> subtle pigmentation variation, faint freckles, restrained veins and sparse fine
> forearm hair. Retain the exact palm creases, finger joints and nail placements.
> Make knuckles slightly warmer and fingertips and palms softly pinker. Nails
> are short, natural, translucent-looking, with subtle nail beds and cuticles.
> Keep pores fine and contrast gentle; the skin should look healthy and matte.
> Blend wrist color continuously into the forearm region.

The separate forearm strip is **x=4..508, y=1820..2044** in the 512 × 2048
image. Its top connects to the wrist and its bottom extends toward the elbow
behind the camera. Match the wrist along the top edge; blend smoothly down the
strip. The strip wraps around the arm horizontally, so its left/right edges
need matching color and texture. Keep the existing four-pixel outer gutters.
Some hand UVs reuse skin areas; asymmetric large marks can repeat or mirror.

**Athlete skin — `bv_athlete.png`**

> Refine this exact anatomical skin atlas for an adult male beach volleyball
> athlete. Keep face, ears, lips, hands and feet registered. Match the hand
> texture's fair, lightly sun-tanned skin. Add subtle pores, natural facial color
> variation, faint stubble, gentle lip detail and restrained muscle definition
> through color variation.

The jersey, shorts and cap are separate meshes, so paint plain skin beneath them.

**Kits — `bv_kit_home1.png`, then the other three**

> Refine this sportswear atlas in place. Add fine performance-fabric weave and
> understated stitching along the existing seams and hems. Preserve the Norway
> flag, NOR lettering and number exactly. Keep the mirrored shield's
> cyan-to-deep-blue coating and its soft highlight.

The jersey fills the top half and wraps once around the torso; the shorts sit
below it, and the cap, hair, shield, frame, trim and brim have patches along the
bottom. Use the orange region guide. `kit_texture.py` paints all four kits from
one design, so change shared artwork there when you can.

**Ball — `bv_ball.png`**

> Refine the supplied spherical volleyball texture map in place. Preserve every
> curved white, yellow and blue panel, the coral dot gradients, the valve,
> seams and all printed markings.
> Add fine embossed synthetic-leather grain, small consistent dimples, subtle
> manufacturing variation and lightly recessed seams. Keep panel colors clean
> and vivid, with warm off-white instead of blown-out pure white. Use neutral
> illumination and restrained microcontrast. Match the left and right image
> edges seamlessly; retain the existing smooth polar areas.

This is a spherical latitude/longitude map, not a square tiling material. The
left/right edges join; the top/bottom rows meet the poles. Preserve the existing
panel construction and avoid adding large new details around those poles.

**Net — `bv_net.png`**

> Refine this exact material atlas for professional beach volleyball equipment.
> Blue bands use fine woven canvas; cords use dark braided synthetic fiber;
> padded posts use blue vinyl with yellow bands and BEACH lettering; metal fittings use satin
> stainless steel with subtle machining variation; antennas retain clean red
> and warm-white fiberglass sections. Preserve all region boundaries and
> dominant colors. Keep detail small and contrast restrained for distant views.

Pixel rectangles use an exclusive right/bottom edge:

| Material | x0, y0, x1, y1 |
| --- | --- |
| Canvas | 0, 0, 512, 512 |
| Cord | 512, 0, 1024, 256 |
| Metal | 512, 256, 1024, 512 |
| Post padding | 0, 512, 512, 1024 |
| Red antenna | 512, 512, 1024, 768 |
| White antenna | 512, 768, 1024, 1024 |

Most net parts sample small patches near these rectangles' centers. The UV
overlay shows the actual sampled areas; large artwork elsewhere may not appear.
The open mesh is modeled cord geometry: paint its cord material, not a picture
of a complete net over the atlas.

Return the finished PNGs together, keeping filenames and a consistent skin
palette. Keep the layered working files for later changes. Integration will
update the source textures, generated copies and quality hashes, then review the
setting, float contact, both cuts and moving bodies in the browser and QSS-M.
The existing generators recreate some atlases, so directly replacing files in
`dist/` is only a temporary preview and will be overwritten by a later build.
