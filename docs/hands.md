# Anatomical first-person volleyball hands

The 28,601-triangle view model has continuous hands with knuckles, nail beds,
thumb webbing, palm contours and its own 512×2048 skin atlas. Three joints per
finger and opposed thumbs allow a setting cradle without mitten-shaped palms.
The forearms continue behind the camera, so their ends stay hidden.

The mesh, anatomy target, joint locations, weights and skin are trimmed CC0
MakeHuman assets. The rig source records their pinned revision and hashes in
`resources/hands/hand-rig.json`; licensing and credits are in `THIRD_PARTY.md`.
All skinning, camera framing and volleyball animations are authored here.
Helper joints in the knuckles and wrists keep their volume as they bend, and the
forearm swings from the wrist without wringing it.
The camera follows the knee bend and recovery with up to 4.5 units of
vertical travel. The console setting `bv_body_motion` scales this from
0 (off) to 1 (full). It leaves contact reach and aim unchanged.

The wrists rest low beside the body, outside the camera even at the widest
menu field of view. During a stroke, each wrist travels 74% of the authored
reach from that resting position. The hands retain their size. A 26-unit
forearm continuation keeps the mesh edges outside the picture.
Soft contact shading between the fingers is baked into vertex colours.

![Deep-dish setting cradle in QSS-M](hands.png)

## Motion

- Footwork. Running, shuffling and jumping without a stroke leave the court
  clear. Holding a pass or set keeps the hands low while the ball is distant.
  The predicted arrival triggers the lift on the last step.
- Deep dish. Both hands open high, sink together and turn up and inward.
  The wrists bend back as the elbows widen. The thumbs open under the
  ball while the index, middle and ring fingers curve around its sides.
  The ball settles between the finger pads and gives slightly above the
  thumbs. It rounds out as the wrists lift and both hands extend through
  release. A split step reaches farther forward. A back set takes the
  hands above the eyes. A traveling jump back set keeps the same pocket
  and releases behind the head as the outside foot comes down.
- Carry. The palms take turns supporting the ball as it rolls between them. The release blends from
  this same pose into the guide hand for a float or the hitting hand for topspin.
- On a float serve the guide hand opens beneath the toss; the hitting elbow draws
  back, the palm stays firm through contact, and the hand pushes forward before
  returning. This avoids a spike-style wrist snap in the float motion.
- The jump float uses the same firm hitting palm after a short hop.
- A tight roll keeps the wrist high and brushes up as the ball leaves.
  On a one-handed block the far hand drops out of the contact area.
- On a low forward dive the leading hand opens flat while the other braces.
  A defender caught moving backward can reach above the head and regain balance.
- Forearm pass. The wrists join low and the ball rebounds off both forearms
  just behind the grip. For a wide receive the platform turns toward the
  incoming ball. On a standing pass it rises above shoulder height and stays
  joined for about a third of a second before the hands part.
- Spike and jump serve. Both arms sweep behind the camera on the plant.
  The guide hand returns first, loose and half curled, while the hitting
  elbow draws back.
  The palm meets the ball as the elbow straightens, then
  the wrist folds while the arm is still high. The jump serve starts with
  a toss from the hitting hand. Both arms drop out of view during the
  braking step and swing up together as the feet close and push off.
- Scrambles. On a low seam receive the forearms keep the same contact
  point as the legs split. On a short second ball the bracing hand lifts
  from the sand to join the other wrist. On a wide third ball both arms
  follow the ball overhead before dropping out of view.
- Block. The hands rise vertically from a bent-elbow guard, then drive
  forward and closer together as the palms tilt down. The thumbs open
  away from the index fingers and the spread fingers flex into the press. A lateral press
  shifts both hands and turns the outside palm inward. Both wrists turn
  down on a square two-palm block. On an edge touch the nearer wrist
  folds first as the far arm draws back and stays higher. Both hands widen as the arms retract before landing.
- Both shots start with the same palm contact. The forearm turns and the
  wrist follows, bringing the thumb up as the arm sweeps across the body
  for a cut or down as it reaches outside for wrist away. The hand relaxes
  into the landing. A short spike (`F`, depth below −0.2) whose
  stored heading turns more than about 20° during preparation (`Shift` + mouse)
  selects a cut at contact. Turning to the hitting side selects wrist-away.
  Spin controls alone do not select a cut.

- On a falling overpass the fingertips close around the ball. Both wrists
  turn down together as the ball returns to its outgoing path over 100 ms.
- On a jump float both palms scoop the ball to release. The hitting hand
  then separates into the swing while the guide hand drops.

Ready, platform passes, attack approach, bow preparation, rolls, blocks, digs
and recovery have matching camera-space poses. Existing game physics owns
contacts and placement. Both rigs share all 1024 frame indices.
Live play sends a pose every server step during swings, serves and sprints, and
at Quake's 0.1-second blending pace otherwise.

## Build and review

```sh
python3 hand_assets.py --output build/hand-candidate
python3 model_review.py --model bv_hands --game build/hand-candidate
python3 -m unittest -v test_hand_assets
```

Open `build/model-review/bv_hands.html` to play or scrub the exported hands.
The first 93 choices show entire movements, followed by single clips. Drag
to orbit the model or choose **Player view** to return to the playing angle. Its SHA-256 is shown in the page. The normal `build.py` run
also generates the hands with their texture and clip manifest. Export checks all
1024 poses before it replaces an existing file.

Run the full first-person QSS-M capture suite with the following command.

```sh
python3 hand_view.py --bin /path/to/quakespasm --basedir /path/to/quake
```

This captures carry, the receive read, split step, both wrist folds, ready, running, the low pass and set gathers, the lift, setting
window, dish, four releases, recovery, float preparation and contact,
both cuts, the passing platforms, attack phases, jump toss, left and right
sliding digs, a one-hand brace, block guard and
three presses in `artifacts/hands-qssm`. It also covers the overpass redirect
and wrist turn, the two-hand toss, the end-line slide, both moving set
finishes and the outside brace. The bracing hand drops below the camera
as it reaches the sand. The high dig, chest bump, net contest and missed
slide have eight more captures. Use `twist-left`, `twist-right`,
`chest-bump`, `joust`, `joust-give`, `open-load`, `spill-left` and
`spill-right` with `--case`. The fingers spread as the arms swing back.
For low sets and the flying save, use `double-knee`, `bump-slide`,
`fly-left` and `fly-right`. The net sequences use `challenge`, `compress`,
`push` and `wide-land` to show the two sides of a joust and the recovery
from a lateral block.
The hands can drop below the camera during the load and the fall.
Capture metadata records exact frames
and engine/model/skin hashes. The optional `bv_handview` fixture is disabled
during normal play. `test_mod.py --case gameplay` exercises cut selection and
serve timing in the actual QC VM.

## Source extraction

Normal builds need only Python and `iqmharness`. To redo
the source extraction, install Pillow in a separate tooling environment, fetch
the inputs listed by `prepare_hand_source.py`, and run that script. It crops the
hand skin without rescaling, adds a forearm strip sampled from nearby skin,
slices the forearm into a clean attachment ring, and welds millimetre-scale
nail bevels that would leave sliver triangles. Skin weights and UVs remain reproducible from
the pinned input files. Hand extraction keeps the full upstream files in the
tooling directory; athletes use a separately prepared body.

At the pinned MakeHuman revision, the source paths are
`makehuman/data/3dobjs/base.obj`, `makehuman/data/rigs/default.mhskel`,
`makehuman/data/rigs/default_weights.mhw`, and
`makehuman/data/targets/macrodetails/caucasian-male-young.target` (save as
`male.target`). The CC0 system asset pack supplies
`skins/young_caucasian_male/young_lightskinned_male_diffuse.png` (save as
`skin.png`). Save the asset license as `LICENSE.ASSETS.md` beside these files.
