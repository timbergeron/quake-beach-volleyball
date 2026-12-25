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
Stroke extensions retract 26% toward the relaxed wrists to keep the visible
arms compact. The relaxed pose and hand anatomy keep their original size;
the hidden forearm continuation is 26 units long so its cut stays offscreen.
Soft contact shading between the fingers is baked into vertex colours.

![Deep-dish setting cradle in QSS-M](hands.png)

## Motion

- Deep dish. Both hands open high, sink together and turn up and inward.
  The thumbs stay apart under the ball as the fingers cup its sides, then
  straighten through release. A split step reaches farther forward. A back
  set takes the hands above the eyes. The ball stays free throughout.
- Float serve: the guide hand opens beneath the toss; the hitting elbow draws
  back, the palm stays firm through contact, and the hand pushes forward before
  returning. This avoids a spike-style wrist snap in the float motion.
- Forearm pass: the wrists join low, then the locked platform swings up to the
  ball, turned toward it for a wide receive. It rises after contact and stays
  joined for about a third of a second before the hands part.
- Spike and jump serve. The hitting hand opens as the elbow leads, then
  the wrist folds while the arm is still high. The jump serve starts with
  the hitting hand tossing the ball ahead of the backswing.
- Block. The palms rise from a bent-elbow guard, fingers fan open and both
  hands press forward. A lateral press shifts both hands and turns the
  outside palm inward. The hands retract before landing.
- Cut shots: the forearm and wrist turn across the ball, with separate inward
  and wrist-away follow-throughs. A short spike (`F`, depth below −0.2) whose
  stored heading turns more than about 20° during preparation (`Shift` + mouse)
  selects a cut at contact. Turning to the hitting side selects wrist-away.
  Spin controls alone do not select a cut.

Ready, platform passes, attack approach, bow preparation, rolls, blocks, digs
and recovery have matching camera-space poses. Existing game physics owns
contacts and placement. The model contains 579 poses sampled at 24 Hz: the
first 566 retain the body frame ranges; 13 additional poses supply wrist-away.
Live play sends frames at Quake's 0.1-second blending pace.

## Build and review

```sh
python3 hand_assets.py --output build/hand-candidate
python3 model_review.py --model bv_hands --game build/hand-candidate
python3 -m unittest -v test_hand_assets
```

Open `build/model-review/bv_hands.html` to play or scrub the exported hands.
The first fourteen choices show entire movements, followed by single clips. Drag
to orbit the model or choose **Player view** to return to the playing angle. Its SHA-256 is shown in the page. The normal `build.py` run
also generates the hands with their texture and clip manifest. Export checks all
579 poses before it replaces an existing file.

Actual first-person QSS-M captures:

```sh
python3 hand_view.py --bin /path/to/quakespasm --basedir /path/to/quake
```

This captures ready, the setting window, dish and four releases, float preparation/contact,
both cuts, the passing platforms, attack phases, jump toss, block guard and
three presses in `artifacts/hands-qssm`. Capture metadata records exact frames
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
