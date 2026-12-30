# Building and developing

[Back to the README](../README.md) · [Gameplay guide](gameplay.md)

Build and run these commands from the repository root.

## Build

Requires Python 3.10+, [iqmharness](https://github.com/timbergeron/iqmharness), FTEQCC, and the `qbsp`, `vis`, and `light`
tools from [ericw-tools](https://github.com/ericwa/ericw-tools). FTEQCC source is
available from the [FTE project](https://github.com/fte-team/fteqw); build its CLI
with `make -C engine/qclib qcc`. The prototype was built with ericw-tools v0.18.1.

`iqmharness` writes and checks the skeletal models. Clone it beside this
repository, or install its Python package:

```sh
git clone https://github.com/timbergeron/iqmharness.git ../iqmharness
```

Normal asset builds use the prepared source data and Python's standard library;
Blender and Pillow are not required. Pillow is only needed to repeat the optional
anatomical source extraction.

```sh
python3 build.py \
  --basedir /path/to/quake \
  --fteqcc /path/to/fteqcc \
  --qbsp /path/to/qbsp --vis /path/to/vis --light /path/to/light
```

Tools can be omitted from the arguments if they are on PATH. The build generates
the court MAP, a texture WAD, the models, sounds and skybox, and RGB texture
companions. Independent generators run side by side, up to four at a time. It then
compiles version-6 server QC, a simple CSQC HUD, and the lit BSP. Outputs go into
`dist/beachvolley` and an install ZIP. Build outputs are ignored by Git;
generation code, prepared source data and ready-to-use models are committed.

The court uses the supplied sand and water artwork, resized from 1254×1254 to
1024×1024 with Lanczos resampling. Ready-to-use uncompressed RGBA TGA files live
in `resources/textures`: `bv_sand.tga` for sand and `#bv_sea.tga` for the ocean.
The build grades these into `textures/beach`, paints the dry sand over the
artwork's grain, adds 5-centimetre blue boundary lines, and embeds matching
Quake-palette fallbacks in the BSP.
The `#` filename is Quake's external replacement for the `*bv_sea` water material;
the sea keeps its animated water surface. No additional image tools are needed
to build with the prepared textures.

### Beach

`assets.py` builds the terrain: a level court, dunes behind it, and a
shore that slopes into translucent, graded water. Water and wet sand keep the
supplied artwork, tinted for shallows and depth. The sun sits over +X
at 55°, matching the direction the engine draws model shadows. `scenery.py`
stands two swaying IQM models on that ground: palms and dune grass, then
umbrellas, loungers, banners, a referee stand, a lifeguard tower, surf, buoys and
sailboats. It also supplies their clip footprints and baked shadows. Nothing
enters the playing area; `test_scenery.py` checks that.

The sand you see is uneven, and the sand you stand on is not. `relief` in
`scenery.py` shapes a fine walk-through surface of 5,808 triangles over the solid
beach. Within the court it stays between 0.65 units below and 1 unit above the
level floor at z = 0, so ball physics, bots and planted feet are unaffected. Drifts
grow beyond the run-off, and the court lines are draped over the surface. The
engine draws a model's shadow on one level plane, so a clear sheet
(`{bv_veil`) holds that plane just above the relief. It must not touch the sand,
or the compiler removes what lies inside it; `BV_SAND_TOP` places the ball
shadow, landing marker and kicked sand there too.

`sand.py` paints the surface as real height fields lit by the court's sun. The court
is one 4096×2048 picture that never repeats, freshly levelled with a drag net. The rest of the beach shuffles two 2048×2048
trampled tiles. All three share the same edges, so any two meet without a seam. Run
`python3 sand.py` to paint them into `build` on their own.

Play then marks the court. `src/sand.qc` lays a print under each foot at the middle
of its stance, a hollow for each landing, a furrow for each dive and a dent where the
ball comes down. Marks are drawn only: nothing collides with them, and they use
neither the game's random numbers nor its timing. A third step in one spot churns the
sand instead of adding a print. `bv_sand_marks` (480) limits how many are kept; the
oldest fade out first, and 0 turns them off. When a match ends the court is raked
smooth from one end to the other, and a new match always starts on level sand.

`prints.py` paints the marks as height fields too. Their shading contains the sun, so
a foot is painted for 16 headings and its entity never turns. All of them share one
IQM with a frame for each mark. `EXPOSURE` matches the engine's model lighting to the
baked sand. After changing `relief`, run `python3 prints.py --relief` to refresh the
heights in `src/sand_relief.qc`; `test_prints.py` checks those, and compares the step
positions in `sand.qc` with the exported gaits.

Hard footwork also lifts a little sand. `resources/particles/bv.cfg` describes it in
FTE's particle script, `effects.py` paints its sprites, and `src/effects.qc` starts it
as `bv.sand` with a direction and an amount from 1 to 100. It is matched to broadcast
footage, where a driven foot drags a low sheet of sand along with it that is gone in a
third of a second. The ball, a dropped knee, a landing and an ordinary step lift nothing
you can see there, so they lift nothing here. The effect runs on the client: `r_part_density`
scales it and `r_particles 0` turns it off. An engine without
`FTE_SV_POINTPARTICLES` draws a few plain particles instead. Run `python3 effects.py` to
repaint the sprites on their own; `test_effects.py` checks that the script, the picture
and the code agree.

Sounds are synthesised in `assets.py`: contacts, sand, net, whistle, gulls and a
looping sea. No recordings are used.

### Ball

`ball_assets.py` generates `bv_ball.iqm` with 10,389 vertices, 20,547 triangles
and a 2048×1024 skin. The gold band narrows toward the blue side panels.
Rows of coral dots fade away from the seam. `ball_print.py` draws the Mikasa,
FIVB and Volleyball World markings. The ball keeps its 3.4-unit radius and
gameplay controls its spin. Run `python3 ball_assets.py` to regenerate the ball
and `python3 -m unittest test_ball_assets` to check geometry, texture joins and
print orientation on the bundled skin.

`src/contactball.qc` fits the visible ball to the stroke on each model.
Passes meet both forearms behind the joined wrists, including side and
low passes. Float serves, jump serves, spikes, rolls and cuts meet the
striking palm. The game still applies one impulse at the original contact.
The two noncolliding render models follow the incoming ball into the
pose and blend back to the live trajectory within 105 ms for spikes or
210 ms for jump serves, passes and rolls. Standing floats launch from the
palm on the contact tick and lose the remaining display offset over 100 ms. Another touch or an impact ends
the display immediately. For dives the court view follows the actual rebound. The first-person
ball meets the shorter arms and rejoins the flight within 105 ms.

On a hand set, the ball settles against the finger pads separately
in the court and first-person views. Six pressure poses let the side facing
the thumbs yield by up to 5 mm at contact, regardless of panel orientation.
The ball follows the wrists up and rejoins its simulated flight within 0.32 s.
The simulation still applies one impulse and uses the usual collision radius.
`test_motion_contract.py` checks both hands against the exported ball mesh
on front, split-step, back and jump sets.

![The volleyball on court in QSS-M](ball.png)

### Net

The net follows the standard construction in the
[FIVB 2025–2028 beach rules](https://www.fivb.com/wp-content/uploads/2025/02/FIVB-BeachVolleyball_Rules2025_2028-EN-v01.pdf):
8.5 metres long, one metre tall, 10-centimetre square mesh and 5-centimetre side
bands. The fittings follow broadcast footage of a Beach Pro Tour final. The
men's net height is 2.43 metres. Slim blue 2.55-metre posts sit one metre outside
each sideline. Opposite-face antennas extend 80 centimetres above the net with
alternating red and white stripes.

- **Tapes:** 7.5 cm of off-white vinyl, rolled over the cable, with VBTV and
  MIKASA stickers on top and Beach Pro Tour and FIVB stickers below. They read
  left to right from both courts.
- **Mesh:** open geometry in 4 mm black cord with knots and a little slack.
- **Ends:** dark lacing, a VBTV sign, and a yellow flag on the lower ropes.
- **Posts:** white rope lashings and a cleat, a red wrap, and a tall red pad
  whose seam opens around the lower ropes.

`net_print.py` holds the sticker outlines and sizes. After changing them or the
painting functions, run `python3 net_assets.py --paint` to rewrite
`resources/textures/bv_net.tga`; it replaces any hand edits to that file.

Three joints flex the cloth near an impact, then it settles. The 37 poses affect
appearance only; the shared collision model stays put. Balls rebound from the
mesh and bands. The bare post and its wrap use rounded sweeps, and the pads
add a convex outline that follows their belly and taper. `PAD_OUTLINE` in
`net_assets.py` and `BV_PadPoint` in `src/physics.qc` hold the same numbers, and
a test compares them with the visible pad. Players meet the pad through a
player-only hull in the map, which also bakes the pads' shadows, so changing the
outline needs a full build. Antenna touches end the attempt or award the other
team a point. The HUD and trajectory preview report **ANTENNA** faults. Hand reach and timing cues respect the net, padding and rods.

![The regulation-sized net and padded posts in QSS-M](net.png)

### Ready-to-use models

`resources/models` holds every IQM with its textures and clip manifests. Copy the
files into a mod's `progs/` directory. `bv_athlete.iqm` needs `bv_athlete.tga` and
the four `bv_kit_*.tga` files, and both scenery models share `bv_scenery.tga`. To
refresh the folder, build and copy the same files from `dist/beachvolley/progs`.
[Model detail and budgets](model-detail.md) lists sizes and limits.

## Texture painting kit

`texture_kit.py` exports every model texture as PNG with UV guides, material
overlays and [editing prompts](texture-authoring.md):

```sh
python3 texture_kit.py --output build/new-texture-kit
```

The kit prepares existing skins for editing; review replacements before
integrating them. Each release attaches
the kit that matches its models; the one in the
[v0.8.0 release](https://github.com/timbergeron/quake-beach-volleyball/releases/tag/v0.8.0)
covers the current skeletal models.

## Athletes and volleyball animations

The male athletes take visual inspiration from **Anders Mol and Christian
Sørum**: tall proportions, a Norway kit with a flag and `NOR`, bare feet, a sun
cap, and a mirrored shield. The body and skin adapt CC0 MakeHuman assets; the
clothing, accessories, rig and volleyball motions are authored here. There are no
sponsor logos. One 64-joint IQM serves all four players through `self.skin`.

![The home-kit athlete on court in QSS-M](player.png)

`player_assets.py` authors 122 clips and 1024 poses, mostly at 24 samples per second.
The four pass follow-throughs use nine poses each. The 0.75-second
finish and the swing into contact keep their original timing.
Idle poses and short gestures use fewer samples. Fast swings and the topspin serve
use 60 to 90 samples per second. The roll uses 44. The standing float
uses 40 with a forward arc as the arm drops. Backpedaling uses 18 poses
per stride, jogging uses 26 and shuffling uses 24. The lower sampling
rates on split sets, back sets, bump sets, recovery and some footwork
keep both rigs within 1024 poses. The first-person hands share every frame range, including both cut directions.

```sh
python3 player_assets.py --write-qc
python3 model_review.py
```

`model_review.py` writes one offline page per model into `build/model-review`.
Choose a clip or skin, orbit, scrub, or slow the motion down. Each page embeds the
exact exported bytes and shows their hash. It needs a browser with WebGL 2.
[The player notes](player.md) cover the rig and the clip inventory.

Live play selects ready movement, forward running, lateral shuffles,
backpedaling, forearm passing in front, to either side and from one knee, deep hand setting, attack approach,
two-arm backswing, takeoff, bow-and-arrow preparation, spike/roll follow-through,
standing float, jump float and jump topspin serving, short angled cut shots, block preparation
and center and lateral presses, diving, getting up and landing. The
game sends most poses at Quake's 0.1-second blending pace. The approach, arm
swings, serves and strides above 70 units/s get a new pose every server step.
Stride phase follows distance traveled.
The generated stride distances are 98 units per run cycle, 68 for a jog, 62
for a backpedal and 60 for a shuffle. Contact physics and collision still determine when a shot happens.

A direction change finishes the current 100 ms stride blend. A new ball
action can interrupt it immediately. The current gait gets a 20% bias near
diagonals to prevent rapid switching. Bots choose steps relative to the
turning body and use their aim independently. On sand, ordinary pursuit
limits horizontal velocity changes to 1,650 units/s² and shortens the steps
as the remaining distance approaches the stopping distance. Dives, getups
and airborne steering have their own movement rules.

In doubles, both receivers start deep and split near serve contact. The
free player moves toward the setting lane. A bot that can reach a high,
tight pass shows the same two-hand preparation for a jump set and a hit on
two. An open lane favors the hit. The covering bot times a split step to the predicted strike.
This pose leaves movement and pass input available. A committed blocker
can turn toward a live ball during descent and pursue it on landing.
A reachable team deflection can send a bot beyond the sideline, with a
28-unit minimum target depth to leave room for the post. On the whistle,
bots finish landing before they turn toward a teammate. Nearby bots walk through a low hand slap.
Winners can follow up with a shoulder pat. The human retains camera and movement control.

The set previews cover front, split-step, back, stationary and traveling jump sets and running bump sets
in both views. The review also includes two-palm blocks in three lanes
and mirrored hand-braced landings. The knee recovery, low second ball,
block retreat and lateral crossover previews share their frame order across
both rigs. To stay within the frame budget, receive reads, pokes, pancakes,
retreats, side rises, normal attack landings, single-wrist block finishes
and hand slaps use fewer samples over their original durations.
The full jump serve preview retimes the 44 source poses to the default
1.14-second motion. In the game, `BV_ServeTime` scales the approach with
gravity and `BV_BallStep` fits the descending toss to the airborne palm.
The standing float meets the palm at the apex. The live topspin fixture
tracks the serving bot through a one-foot landing, forward run and first
blocking assignment. The drive fixtures verify the first three home touches
in order, so a later dig after a block begins a new possession.
Closed-knuckle pokeys and pancakes remain preview motions. The clips contain no entity translation:
game physics supplies jump height and court movement.

### Stroke checks

Use a current checkout of [iqmharness](https://github.com/timbergeron/iqmharness)
with `plant_checks` and clip-relative `from_frame` transitions. The athlete and hand exporters build
[contracts](../motion_contract.py) from fitted bind bones, clip ranges and
model-specific tolerances. Export checks every selected movement frame on
the decoded IQM. The rules cover elbow extension through wide passes, wrist
and thumb separation, palm direction, finger spread, lateral presses, toss
hand, elbow lead and wrist snap. For hand sets they check the drop from the
open window to the deep dish, finger flexion and the direction and height of
the held release. Slide checks measure lateral reach, the brace hand and
opposite arm, hip height, and the transition to standing. Mesh tests check
the palms against the sand during a push-up. Both rigs check 45 joins for changes
in joint translation or rotation. Nine of
these joins branch from sample 8 of a block. Each lane can lead into a
left wrist fold, a right wrist fold or a two-palm finish.
The contracts also measure wrist height on the pass, independent reach
after a block, the split and first landing foot on a moving jump set,
the trailing foot on a jump serve and the height of both fists after a block.
The rally fixtures in `src/transitiontest.qc` exercise both server clocks
for the serve formation, first block, set target and knee recovery.

Each athlete contract checks 14 foot plants across 104 samples. It adds the
signed stride per sample to a point on each foot, including the trailing
foot across the left shuffle loop. The offset turns with the toes. Drift
from touchdown may reach 0.35 units in forward or backward travel and 0.6
in a shuffle. Crossover steps allow 0.15 units of drift. The separate gait test uses the authored heel roll without
toe-out and keeps its tighter 0.02-unit tolerance.

After `python3 player_assets.py`, rerun the generated contracts from the game
root with the package installed or the sibling checkout on `PYTHONPATH`.

```sh
for model in athlete athlete_left hands hands_left; do
  PYTHONPATH=../iqmharness python3 -m iqmharness check "dist/beachvolley/progs/bv_${model}.iqm" \
    --asset-root dist/beachvolley --contract "build/model-quality/${model}.contract.json" --strict
done
```

`test_motion_contract.py` checks the shipped models and verifies that a dropped
guard, an open grip, a shallow dish and a forward push on a back set fail.
It also fits a stationary sphere with the game ball’s radius between the
hands at contact, measuring clearance at all five fingers on each side.
Against the compressed cover it checks that both thumbs support the lower
half and the index, middle and ring fingers touch above the equator. For blocks, the contracts check the vertical lift, forward
press, thumb opening and finger spread in both views. The body checks also
measure elbow, hip and knee angles. A mesh test places all three blocks at
the closest player position, facing the net, and checks body and kit clearance
at each frame of the default jump. The tests also check world-space foot
planting and 100 ms blends, palm clearance through release, both hands at a
block rebound and withdrawal above the tape. `src/paritytest.qc` exercises
the seven movement and doubles behaviors in the gameplay fixture. For native
first-person captures, select `carry`, `receive-read`, `split-step`, `fold-left`
or `fold-right` with `hand_view.py --case` and the engine paths below.
Use `--case set-pocket --case split-pocket` to inspect the ball at the
bottom of the dish. Select `pass-impact`, `serve-impact`, `spike-impact` or
`roll-impact` to see the other contact poses. For a court view, set
`bv_modelview 4` and choose the first frame of a pass, set, float serve,
spike, roll or cut with `bv_modelframe` before loading the map.
For example, the following console commands show the front set at contact.

```text
fov 52
set bv_modelview 4
set bv_modelframe 304
set bv_modelshots 1
set bv_modelyaw 151
set bv_modelside 3.4
set bv_modelpitch -9
set bv_modeldist 46
set bv_modelheight 20
map beach
```

Run this in a test session. The model viewer takes a screenshot and quits.

## Anatomical first-person hands

The hand model has 28,601 triangles and 1024 poses across 122 clips, with opposed
thumbs, individual finger joints and a separate 512×2048 skin atlas. Stroke
extensions retract 26% toward the low resting wrists. The harness checks
fingertip clearance below the camera during footwork and early preparation.
The hand tests also project the skinned mesh to check visible forearm length.

![Deep-dish setting with spread fingers and low thumbs in QSS-M](hands.png)

| Firm-palm float contact | Live float serve with contact feedback |
| --- | --- |
| ![The float-serve contact pose in QSS-M](screenshots/float-contact.png) | ![A live float serve with anatomical hands and contact feedback](screenshots/serve-contact.png) |

| Cut · thumb up | Wrist away · thumb down |
| --- | --- |
| ![The inward cut follow-through in QSS-M](screenshots/cut-inward.png) | ![The wrist-away cut follow-through in QSS-M](screenshots/cut-away.png) |

These are native QSS-M captures of the stroke fixtures. The doubles and
serve feedback images come from live gameplay fixtures; setting, float
pose and cut images use fixed poses to show the anatomy clearly.
[Capture metadata](screenshots/review.json) records image, model, skin and
engine hashes. The wrist tests track the thumb tip relative to the wrist,
check for sudden rotation between frames through landing and verify that
the hitting palm still meets the ball.

[The hand notes](hands.md) cover rebuilding, review, motion details, source
extraction and native captures.

## Run a source build

After building, launch from the repository root:

```sh
python3 run.py --bin /path/to/quakespasm --basedir /path/to/quake --window
```

`--bin` selects QSS-M; `--basedir` selects the directory containing
`id1/pak0.pak`. The launcher keeps configs in this mod's `.runtime` and `dist`
directories, reading base PAKs through symlinks. It does not install files into
your Quake directory. It refreshes managed links if the installation or engine
changes and preserves regular runtime files.

The default is 4× anti-aliasing for fine net cords. Use `--samples 0` to disable
it, or `--samples 2` / `--samples 8` to select another level.

## CSQC menu

`src/menu.qc` owns the arrival menu, pages, keyboard focus, button hit regions,
slider capture, spatial arrow navigation, and cursor lifetime. It shares the
rounded drawing and font metrics in `src/hud.qc`. Canvas scaling and pointer coordinates use the same
transform, including small windows and large HUD scales. No engine change is
needed beyond the existing CSQC hooks; native rounded corners use the same
optional extension as the HUD.

There is no panel. Every page is one 480-unit column on a single left margin over
the live court, and `bv_menu_shade.tga` darkens the beach behind it with a cosine
falloff. White is for type, one warm yellow marks the primary action and
whatever is switched on, and coral marks an action that ends something. Keyboard
and controller focus raises a control on a soft shadow, and the primary action gives
off a warm light instead; hovering only brightens the glass. Both use nine slices of
`bv_menu_soft.tga`. Text on the margin aligns by its ink, using `BV_GlyphBearing`. `BV_CanvasBegin` gives the menu and the controls sheet a canvas 640 units
tall and at least 800 wide. It follows the window up to 4K, not the HUD scale.
`newmenu.png` is the earlier glass-card reference.

Motion uses the real clock: the menu fades in, a new page settles upward, switches
slide, and a dot rolls under the current page name. Closing the menu lifts the shade
over a fifth of a second. Hit regions never move, and
`bv_menutest` skips motion so captures are settled.

Type is Inter in three faces: text, semibold, and a tighter kerned title cut. The
engine draws CSQC pictures without mipmaps, so `hud_assets.py` bakes each face near
the pixel sizes its seven type sizes reach from 480 to 2160 lines. `BV_FontAtlas`
picks the smallest that needs no visible enlargement, and `BV_Glyphs` snaps the baseline to a physical pixel. The court
HUD uses the same faces and blue surface. Its cue card is centred and keeps one
width while a shot is held, so changing words do not move it. HUD fades follow game
time: cues ease in and out, a figure that has just gone up glows gold, and
`BV_HudResult` gives a finished match its own card. A few unused ASCII codes
carry typographic marks: `'` is an apostrophe, `` ` `` a middle dot, `~` an en dash,
`^` a chevron, and `|` an arrow.

Prepared artwork lives in `resources/ui` and normal builds only copy it. To
rebuild it, `python3 hud_assets.py --font` bakes the atlases and
`src/hud_metrics.qc`, `--logo` trims and resizes the original
`Quake Beach Volleyball Arcade Logo.png`, and `--menu` bakes the shade, the soft
light, the switch and slider discs, and the gallery's court thumbnail. These need cairo; `--font`
also needs FreeType and HarfBuzz.

`beach_menu` toggles the menu. `bv_menu_auto` controls the arrival screen.
Player options travel through `CSEv_BeachOption_ff`; session selection uses the
normal impulses. `CSEv_BeachMenu_f` cancels preparation and blocks court actions
while browsing; the court simulation keeps running. F12 remains available, and
held inputs are cleared on entry. QSS-M's own menus remain available through
**Settings → Sound and view → Advanced video and input**. Resume is the default
after entering play. The active match goal travels in `BV_STAT_GOAL`, so changing
the next match's length cannot change the resume card's rules. Completed matches
offer Play again. Confirmation
dialogs expose only Cancel and their named action, with Cancel focused first.
Option switches show the pending value immediately, then reconcile against
server stats; rapid reversals keep their intended order. Q/E changes pages,
Tab follows reading order, and arrows follow widget geometry or adjust values.
Controller D-pad/A/B events normalize to the same input paths before key-up
tracking. Left-stick axes use a dead zone and real-time directional repeats.
On opening, a cursor-warp baseline preserves keyboard focus.
`bv_matches_started` and `bv_menu_visits` archive progression for the contextual
Learn link and initial input hints. `bv_hud_style` archives the gallery choice;
the gallery and live court share `BV_HudMatchScore`. HUD extras remain independent.
Server menu entry saves the player's view and hides the hands; a small idle
drift uses that saved view and restores it on exit. Ocean ambience and water
movement remain part of the live map.

The structure takes inspiration from [menusys](https://github.com/victorbstan/menusys):
a root owns focus and pointer capture, and common widgets share input handling.
The implementation, styling, and game-specific pages are authored here.

Run the native menu fixtures after compiling both QC modules:

```sh
python3 test_menu.py --bin /path/to/quakespasm --basedir /path/to/quake
```

The fixture drives the actual CSQC input entry point and checks server-side
session changes and player options. It tests navigation, drag cancellation,
slider limits, confirmation/back behavior, cursor restoration, input capture,
and widget bounds at 1280×720, 640×480, a large HUD scale, and 1600×900. Logs,
sixteen native captures per case, and executable hashes go to `artifacts/menu`. Use `--case`
to select `desktop`, `compact`, `large-hud`, or `wide`. The fixtures also check
visible match-length choices, spatial focus, rapid toggle reversal, modal
input containment, direct first-serve practice, and the default Resume action.
They also check the clean HUD defaults, independent map/landing-guide toggles,
and restoration of the clean court after disabling optional information. They
also check new-match setup, active match rules, gallery selection and persistence,
and controller navigation, back, and resume.

`src/hud.qc` draws a compact scoreboard and one context-sensitive cue. The
charge/timing bar exists only during preparation; ordinary rallies have no
instruction card. The client cvars `bv_court_map`, `bv_coaching`, and
`bv_shot_details` default to zero and are archived when changed through
**Settings → HUD**. The server's per-player `bv_overlays` controls the separate
landing guide and starts off. The HUD and help share a minimum 360×240 canvas
so large engine HUD scales remain usable.

## Verify

Build first, then choose the asset checks or native game fixtures below.
The [screenshot manifest](screenshots/review.json) records the current README
captures separately; capturing a scene does not imply a complete rally test.

```sh
python3 -m unittest -v \
  test_anatomy_mesh test_ball_assets test_net_assets test_player_assets test_hand_assets test_motion_contract \
  test_scenery test_prints test_effects test_launcher
```

Run the full gameplay and engine fixture suite after building:

```sh
python3 test_mod.py \
  --bin /path/to/quakespasm --basedir /path/to/quake
```

The runner uses temporary game directories and leaves installed configs alone.
It runs 1,157 assertions inside the actual QC VM, captures the court and compact
help/HUD through SDL's offscreen renderer (a background window on macOS), and performs standing serves from
both baselines through the normal input, toss, release, collision, flight,
scoring, and HUD update paths. Additional live serves check the sweet timing
window and the weaker result of a late strike, plus a physical jump topspin
serve. Four live receive fixtures cover clean float/topspin passes and early/late
manual releases, with timing/cushion HUD and contact feedback captures.
It also verifies that timing, contact grades, and landing cues reach the client HUD.
The 10–15 minute Ostrava pass adds 50 and 100 Hz checks in
`src/transitiontest.qc` for early attacks on two, deep slides, outside
reception, moving sets, the jump float toss and changes of ends. The net
cases distinguish a falling overpass from a rising ball and test each
forearm against misses outside the wrists and between the arms.
`--case match-ends` checks the “Change ends” label at 13–15 and follows
the next live serve. The gameplay test compares positions one tick before
and after each switch to catch a snap back to the old formation.
The hand viewer adds `redirect`, `fold-down`, `scoop`, `skid`, `step-set`,
`lateral-bump` and `outside-brace`. Mesh checks cover the mirrored rigs
and measure contact at the fingertips, wrists and tossing hands.

The 15–20 minute pass adds 41 checks, each run at 50 and 100 Hz. The
replays cover high platform contact and near misses, chest-height bump
sets, the solo block against a jumping setter, landing and crossing for
a second block, opposing presses at the tape, a missed slide, a directional
read on two and a digger recovering into cover. The net replay advances
both jumps on the gravity curve while the VM replans and integrates the
ball. A separate test brings one player in late or outside the shared reach.
The model tests measure finger spread on the backswing in both views and
both handedness variants. They also check the forearm and palm against the
sand during a missed slide. Slower clips use fewer samples at the original
durations to keep the four exports within the 1024-pose limit.

The 20–25 minute pass adds another 41 checks at both rates. The tests
cover a grounded read against a jumping setter, an outward slide on a
running bump, a retreat into an attack on two, a fingertip deflection,
a flying dig, a fall after a drifting spike, a two-knee bump set, a
one-hand challenge against two hands and a wide block landing. The
harness requires each named check twice. It also checks the knees against
the sand and measures clearance at the free hand on both athlete rigs.

The gameplay harness reads the court and first-person contact centers
from the QC VM. It skins the corresponding IQM frames and checks both
forearms or the striking palm within 0.08 game units (2.5 mm) of the ball.
It also checks that the ball does not clip through the hand or fingers
beyond this tolerance.

The Ostrava checks in `transitiontest.qc` exercise both sides at 50 and 100 Hz.
They cover staggered block landings, single-hand contact and clearance,
backward jump sets, pancake dives, retreating digs and bot wrist direction.
`animationtest.qc` checks the forward kick and soft brush. `servetest.qc`
checks jump-float selection and hop height. The live `match-hop` case checks
the physical serve contact before the remaining flight steps, then checks
the displayed palm separately and follows the rally through scoring.

For the rising block the harness samples the swept contact at 50 and 100 Hz,
then skins the two target frames on each athlete and reproduces the 100 ms
client blend. From 200 to 300 ms the allowed air gap is 0.35 units. Overlap
is limited to 0.8 units until the net plane limits the legal touch.

`src/movementtest.qc` steps through float release, a moving set and
a retreating bump, approach routing, landing, off-ball braking and the
two-palm block. The close-step cases measure body travel between the long
step and two-foot plant, position behind the set at takeoff and alignment
of each hitting palm from either court. The runner checks posed sole vertices in world space at
50 and 100 Hz. The live rally cases also check pre-contact hand position,
horizontal travel from strike to touchdown and drift during the plant.
`src/defensetest.qc` checks that the signal lasts through serve contact.

Eight live doubles fixtures run through a scored point. They include both
receiving roles, a jump topspin serve, a seam serve and the human setting
for a bot at 50 and 100 Hz. These cases require the same `iqmharness` checkout
as the exporters. `--case match-drive` exercises a fast first-person spike
after a human receive and a bot set. `--case match-left` repeats that drive
with the left hand. `--case match-left-bot` checks a left-handed partner.
At the instant a measured spike changes the ball velocity,
the runner skins the recorded body frame and measures the ball against the
hitting hand and fingers. The summary records signed gaps in centimeters and
drive angles in degrees. The test allows 0.65 game units of surface error
and 45 degrees of turn from the drive in these rallies.

The 50 Hz `match` fixture also measures each bot's horizontal velocity
change between consecutive grounded frames. The ceiling is 36 units/s
per frame, allowing 33 for acceleration and 3 for heading quantization.
The QC tests exercise braking and reversals at both 50 and 100 Hz. They
also check the diagonal gait boundary, the setter's final step, the
attacker's plant and the transition from follow-through to running.

`src/rallytest.qc` checks first contact on a moving palm, turn speed, slide
braking and recovery, the block dip on two set timings, seam calls, two
live block rebounds and a dead ball rolling over the end line. The score and
HUD landing point stay fixed. The next serve clears the cosmetic motion.

Audio uses SDL's dummy device. Use `--skip-visual` for
dedicated-only checks. At 50 and 100 Hz a bot chases a ball behind it with
both forearms and dives forward for a low ball with one palm. Each run
records the physical ball center in the athlete's frame at impact. The
harness checks that both forearms on the chase or the dominant palm on the
pancake come within 0.08 units of the ball surface. It records signed gaps
in centimeters. The QC tests
in `src/defensetest.qc` exercise the launch, reach, miss and single rebound
in front and lateral dives, including the first-person contact. They also
check mirrored saves on two and three, early wrist separation after a drive,
seam ownership, fingertip deflection, serve preparation and the low hand tap.
At 50 and 100 Hz, `src/transitiontest.qc` checks overhead saves in stride,
the split at attack contact, block pursuit, seated dig recovery, regripping,
jump serve footwork, the defender's early break, the setter's crouch and
paired greetings. The remaining movement fixtures check the high toss at
both gravity limits, the two adjustment steps, the free leg before landing,
lateral seam receives, knee shuffles and the overhead third-ball finish.
The mesh tests in
`test_motion_contract.py` measure the gaps between the partners' hands at
the slap and between each palm and the opposite shoulder at the pat.
Use
`--case bot-dive --case bot-dive-fast --case bot-pancake --case bot-pancake-fast`
to run the four live digs alone, or select any
case listed by `--help`. Logs,
screenshots, and executable/progs hashes are written to `artifacts/`.
Seven net fixtures capture both faces, mesh, padding and close-up fittings, and
check live recoil plus antenna contact and fault feedback. Fixture settings use
a startup config so Quake's 50-argument command-line limit cannot drop the map.

Blocking fixtures run human jumps at 50 and 100 Hz, a bot's physical block with
court coverage, and a lofted roll over an expired jump. Each records the raised
hands and the outcome. Run `--case block --case block-fast --case block-bot
--case block-roll` to select these. Dedicated checks cover swept reach, serve
exclusion, block/double-contact touch rules, out deflections, lane commitment,
partner roles and attack selection against committed hands. Block reach and
restitution live in `src/block.qc`; defense roles and attack scoring live in
`src/bots.qc`. No engine or model changes are required.

Run `python3 -m unittest -v test_launcher` for three launcher regressions covering
installation switches, broken links, and preservation of regular runtime files.
The launcher refreshes its managed links when the installation or engine changes.

The asset tests read back encoded IQM bytes. They cover engine limits, folds,
winding, normals, UVs, regulation net dimensions, open mesh, stationary equipment
during recoil, planted soles, limb lengths, a clear court and a seamless breeze
loop.

A 1600×900 menu capture needs a display at least that wide on macOS, which
shrinks larger windows. Use `--case` to select the sizes that fit.

The separate launcher isolates configs. A manual installation uses the usual
engine config behavior and applies the bindings in `beach.cfg`.
