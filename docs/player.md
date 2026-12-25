# Beach athlete

The player is inspired by Norway's Anders Mol and Christian Sørum: a tall, lean
build, a sleeveless jersey and shorts, bare feet, a sun cap, fair hair, and a
full mirrored shield. This is an authored character, not a scan or motion
capture, and it carries no sponsor logos.

He stands about 1.96 metres tall at 32 units per metre. X points forward, Y left
and Z up. The entity origin is the game's player origin, with bare soles at -24.
Gameplay hulls are separate from the visible mesh, and no animation moves the
entity.

![The home-kit athlete on court in QSS-M](player.png)

## How it is built

| File | Role |
| --- | --- |
| `player_assets.py` | Key poses, 31 clips, timing, and the generated QC constants |
| `athlete_rig.py` | Turns a key pose into a skeleton: limbs, shoulders, elbows, wrists, fingers |
| `athlete_model.py` | Body, clothing, cap, hair and shield geometry, then export |
| `kit_texture.py` | Paints the four 1024×1024 kits |

One `bv_athlete.iqm` holds two meshes, body and kit. `self.skin` picks the kit:
0 and 1 are home 1 and 2, and 2 and 3 are away 1 and 2, so all four players on
court can be told apart. The jersey and shorts are real cloth surfaces draped
over the body, with hems, rather than paint on skin.

The rig corrects a few things that authored hand and foot positions leave open.
Elbows take the direction that strains the shoulder and wrist least, shoulders
rise with raised arms, and hands that pass from the hips to overhead swing in an
arc. Soles rest on the sand.

## Rebuild and review

```sh
python3 player_assets.py --write-qc
python3 model_review.py --model bv_athlete
```

The first command writes the athlete and hands, their textures and clip
manifests under `dist/beachvolley/progs`, and reports under
`build/model-quality`. It needs only Python and `iqmharness`. `--output` takes a
game root. The second writes `build/model-review/bv_athlete.html`, an offline
page that plays, scrubs and orbits the exact exported file.

`--write-qc` refreshes `src/animation_frames.qc`. Run it when clip lengths or
order change. The renderer blends poses over 0.1 seconds, so live play sends
frames at that pace from the 24 Hz library. Preparation holds the last loaded
pose, and recovery clips start at contact.

To capture the model in the engine, start the game with `bv_modelview 1`. The
other studio settings are listed at the top of `src/modelview.qc`.

## Inventory

| Clips | Movement |
| --- | --- |
| ready, run, shuffle_l, shuffle_r, backpedal, split_step | Ready breathing, directional footwork and a defensive split |
| pass_load, pass | Joined forearm platform, knee and hip extension, controlled recovery |
| set_load, set, back_set, jump_set | Deep hand bowl near the forehead, extension through elbows and wrists, backward and airborne variants |
| approach, takeoff, attack_load | Right-left closing steps, both arms back, drive upward, bow posture |
| spike, roll, cut, poke | High contact, trunk rotation, cross-body follow-through, soft roll, cut and closed knuckles |
| float_load, float_serve, jump_serve | Toss, firm float contact, approach and bow for topspin |
| block_load, block_pike, block_l, block_r, peel | Raised palms, hip pike, lateral press, retreat to defense |
| dive, pancake, getup, land | Low platform, one-hand pancake, push-up recovery and bent-knee landing |

Pass, set, attack, cut, roll, serve, block, dive and movement clips are connected
to human and bot states in `src/animations.qc`. Back sets, jump sets, pokes,
split steps, lateral blocks, peeling and pancakes are ready for review and future
mechanics.

`python3 -m unittest -v test_player_assets` checks standing height, planted
soles, limb lengths, kits, engine limits, agreement with the QC constants, and
the deepest folds. Clip selection and recovery run in the real QC VM as part of
`test_mod.py`.

## References

- [Volleyball World: Mol/Sørum at Montréal](https://en.volleyballworld.com/beachvolleyball/competitions/beach-pro-tour/2026/elite16/montreal-can/news/mol-says-goodbye-to-sand-montreal-three-peat-sorum)
  is the visual reference. No photos are packaged as textures.
- [USA Volleyball: attacking approach advice](https://usavolleyball.org/resource/pro-tips-for-attacking-middle-blockers-and-beach/)
  and [shot-making](https://usavolleyball.org/resource/the-lost-art-of-shot-making-giving-hitters-additional-tools-for-terminating-the-ball/)
  inform the step-close, full approach and shared attack preparation.
