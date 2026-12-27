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
| `player_assets.py` | Key poses, 60 clips, timing, and the generated QC constants |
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
page that plays, scrubs and orbits the exact exported file. The first 24
choices join preparation, contact and recovery at the authored frame rate.
Individual clips follow them. Jump height and ball flight come from the game.

`--write-qc` refreshes `src/animation_frames.qc`. Run it when clip lengths or
order change. The renderer blends poses over 0.1 seconds, so live play sends
frames at that pace from the 24 Hz library. Preparation holds the last loaded
pose, and recovery clips start at contact.

To capture the model in the engine, start the game with `bv_modelview 1`. The
other studio settings are listed at the top of `src/modelview.qc`.

## Inventory

| Clips | Movement |
| --- | --- |
| ready, run, shuffle_l, shuffle_r, backpedal | Ready breathing and distance-driven steps |
| receive_read, split_step | Hands near the knees, arms opening on the toss and a split step before contact |
| carry | Both hands cradle the ball before the toss |
| fold_c_l, fold_c_r, fold_l_l, fold_l_r, fold_r_l, fold_r_r | Center, left and right presses with a separate finish for each wrist |
| ack, pump, slap_up, slap_down | Post-point nod, raised fist and paired low hand slap |
| pass_load, pass_swing | Wide stance, wrists joined low with long arms, then a locked platform swinging up to the ball |
| pass, pass_l, pass_r, pass_low | Contact in front, over a left lunge, over a right split step, or from one knee; each has its own swing clip |
| set_load, set_touch, set, back_set, jump_set | Forearms fold up past the chest to a deep hand bowl above the forehead; legs and arms extend together; backward and airborne variants |
| set_touch_split, set_split | The same set off a long split step |
| bump_set | Forearm second ball, swung overhead with the arms opening |
| approach, takeoff, attack_load | Long right step with both arms back, left close, two-arm lift, bow and arrow |
| attack_swing, spike, attack_land | Elbow-led swing, high contact, arm across to the left hip, left-foot landing |
| roll, cut, poke | Soft roll, cut and closed knuckles |
| float_load, float_serve, jump_serve | Toss, firm float contact, approach and bow for topspin |
| block_load, block_pike, block_l, block_r, peel | Timed knee bend, raised palms, hip pike, lateral press, retreat to defense |
| slide_l, slide_r, rise_l, rise_r | Lateral dig, hip slide, one-hand brace and recovery over the outside foot |
| dive, pancake, getup, land | Low platform, one-hand pancake, push-up recovery and bent-knee landing |

Pass, set, attack, cut, roll, serve, block, dive and movement clips are connected
to human and bot states in `src/animations.qc`. Back sets, jump sets and split
steps follow the contact and approach. Pokes, peeling and pancakes are
available for review.

`python3 -m unittest -v test_player_assets` checks standing height, planted
soles, limb lengths, kits, engine limits, agreement with the QC constants, and
the deepest folds. Clip selection and recovery run in the real QC VM as part of
`test_mod.py`.

## Forearm passing

`BV_ReadPlatform` in `src/receive.qc` predicts where the ball will meet the
forearms and picks the front, left, right or low clips. It only chooses the
motion: reach, timing and rebound are the same for all four. An athlete runs
with free arms and joins the wrists late. The swing starts about a quarter-second
before contact. The platform then rises to shoulder height and
stays joined for about a third of a second. That finish outlasts the 0.24-second
gameplay recovery, but any new input ends it at once.

During the swing the rig interpolates the platform angle and rebuilds the wrist
targets on an arc. Straight lines between wrist positions used to bend the elbows
midway through a wide pass. The forearms turn palms up while the wrists close,
with the left hand wrapping the right and both thumbs pointing together.

The timing and positions follow Beach Pro Tour serve-receive footage of
Mol/Sørum and Åhman/Hellvig.

## Setting

A set uses the same arrival prediction. The hands stay low under a high ball
and rise past the chest on the last step. The setter opens the hands above
the forehead with elbows forward and knees bent.
As the hips rise, the setter looks up and flares the elbows outside the
wrists. The palms turn inward as the hands settle above the brow. The thumbs
support the underside of the ball while the index, middle and ring fingers
curve around its upper half.

![Court view of the hands around the ball at set contact](screenshots/set-contact.png)

The setter then drives through the fingertips, finishes tall on the toes and
holds the reach for about a third of a second before folding the arms down.

A low or distant ball, or a setter still running at the touch, calls for a
split step. A backward aim sends the hands up behind the head. An airborne
hand set keeps its own release through landing. In a match, a forearm second
ball uses `bump_set`.

The ball sinks into the hands, compresses slightly on the underside and
rounds out as it leaves the fingertips. The game judges a single touch and
keeps the same contact zone, timing, 0.28-second recovery and flight.
New input ends the finish immediately. When the player runs out of a pass
or set, the hands start to part or fold sooner. A stop during that first
step keeps the arms down. The `elbows` value
in a key pose controls how closely `natural_arms` follows the requested
elbow direction.

The poses follow the same Mol/Sørum and Åhman/Hellvig footage.

## Hitting

![Approach, draw and swing above forearm pass, float serve and spike contact in QSS-M](screenshots/strokes.png)

`BV_TakeoffTime` in `src/receive.qc` predicts the jump that meets the set at its
peak. Until 0.6 seconds before it, an attacker runs or waits with free arms. Then
the attacker takes a long right step and quickly plants the left foot.
Both arms sweep back nearly level with the shoulders through the plant.
The arms swing through together and finish overhead
as the legs straighten. A player who has not jumped yet stays loaded, because only
the player decides when to jump.

In the air the left arm aims at the ball while the right elbow draws back at
shoulder height, with the chest open and both heels tucked behind. `BV_SwingTime`
leads the swing on an armed attack. A manual attacker holding the button keeps
the bow until the last 80 ms of a reachable jump attack. The striking hand
trails the elbow before accelerating to the ball. Releasing the button still
controls whether the ball is hit. After contact the trunk folds,
the arm crosses to the left hip, and the right leg swings through. The athlete
lands on the left foot and then steps down. New input ends the landing at once,
and running off ends it after 0.2 seconds. A hit without a jump uses the standing
overhead swing.

Bots wait behind the hitting point when there is time and run in through these
steps (`BV_ApproachOffset` in `src/bots.qc`). They jump at the same moment as
before. The contact zone, 0.5-second recovery and ball flight are unchanged.

The poses and timing follow seven attacks and a slow-motion replay in the same
Mol/Sørum and Åhman/Hellvig footage.

The guide arm pulls down as the hitting elbow leads. Two frames after contact,
the wrist has folded over the ball while the elbow is still high. The arm then
decelerates across the body.

## Blocking and serving

A blocker sits low, raises both palms and extends vertically. At the top of
the jump the athlete hinges at the hips, keeping the legs long and the toes
ahead of the pelvis. The shoulders drive the straight arms across the tape.
From 22 units off the net, both wrists pass the net plane and the middle
fingertips reach about six units beyond it. The arms come back up before
the hands drop on the way down.

For an attack heading toward the edge of the hand box,
`BV_AnimateBlock` chooses a lateral press from the predicted crossing point.
Both hands shift together and the outside palm turns in. The chosen direction
holds through the rebound. On contact, the wrist nearest the hit folds first.
A late touch goes straight into retraction to clear the tape. A miss stays in
the original press. The hand box and rebound normal still come from `src/block.qc`.

Both serves begin with the ball cradled 17 units forward and 20 units above
the player origin. The palm and ball rise together through the first 100 ms.
On a float serve the left hand lifts the toss and the right palm stops behind
the ball. A jump topspin serve starts with a right-hand toss ahead of the
approach, then uses the two-arm backswing and the same high contact and wrist
snap as a spike. The serve animation follows the toss apex at the selected
gravity. A server who stays on the sand finishes with the standing stroke.

## References

- [Volleyball World: Mol/Sørum at Montréal](https://en.volleyballworld.com/beachvolleyball/competitions/beach-pro-tour/2026/elite16/montreal-can/news/mol-says-goodbye-to-sand-montreal-three-peat-sorum)
  is the visual reference. No photos are packaged as textures.
- [USA Volleyball: attacking approach advice](https://usavolleyball.org/resource/pro-tips-for-attacking-middle-blockers-and-beach/)
  and [shot-making](https://usavolleyball.org/resource/the-lost-art-of-shot-making-giving-hitters-additional-tools-for-terminating-the-ball/)
  inform the step-close, full approach and shared attack preparation.
