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
| `player_assets.py` | Key poses, 122 clips, timing, and the generated QC constants |
| `athlete_rig.py` | Turns a key pose into a skeleton: limbs, shoulders, elbows, wrists, fingers |
| `athlete_model.py` | Body, clothing, cap, hair and shield geometry, then export |
| `kit_texture.py` | Paints the four 1024×1024 kits |

The right-handed `bv_athlete.iqm` and left-handed `bv_athlete_left.iqm` share
frame numbers and textures. Each holds a body and a kit mesh. `self.skin` picks the kit.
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
python3 model_review.py --model bv_athlete --model bv_athlete_left
```

The first command writes the athlete and hands, their textures and clip
manifests under `dist/beachvolley/progs`, and reports under
`build/model-quality`. It needs only Python and `iqmharness`. `--output` takes a
game root. The second writes `bv_athlete.html` and `bv_athlete_left.html` under
`build/model-review/`. Both offline pages play, scrub and orbit the exact exported
files. The first choices join preparation, contact and recovery at each clip's own rate.
Individual clips follow them. Jump height and ball flight come from the game.

`--write-qc` refreshes `src/animation_frames.qc`. Run it when clip lengths or
order change. The renderer blends poses over 0.1 seconds in a straight line.
Most clips have 24 poses a second and live play sends one per blend. The server sends a pose every step during
swings, serves, approaches and sprints so the limbs follow the arc through
each key. The standing float uses 40 poses a second, the roll uses 44 and
the faster swings use 60 to 90.
Speed carries through every key and from one clip into the next, so the arm
does not pause at the layback or at contact.

## Running

![Run push-off and flight, a backpedal, and a side step pushing, gathering and reaching in QSS-M](screenshots/movement.png)

The run and jog follow joint paths averaged from CMU motion capture takes, checked
against sideline chases in the Beach Pro Tour footage. A jog covers 68 units per
stride and a run 98, so the feet turn over about 1.7 times a second at full speed.
It opens into a run above 116 units/s and settles back below 104. Both land the
same foot at the same phase, so the change keeps step.

Each foot lands under a bent knee, rolls onto the ball and pushes off behind the
hips. The ball of the foot stays fixed on the sand until then. Between steps both
feet are off the ground, the heel folds up and the knee drives through. The arms
swing against the legs with bent elbows, and `carry` keeps the hands in line with
the forearms. `RUNNING` in `player_assets.py` holds the sand adjustments: lean,
knee drive, bounce and arm pump.

The backpedal uses the same code with its own captured cycle and a 62 unit stride.
Each foot lands on the toes behind the hips, settles flat and leaves in front. The
chest stays forward and the hands stay ready in front.

The side step follows captured defensive slides, at 60 units per stride. The leading
foot lands wide and pulls while the trailing foot pushes off. Both feet then leave
the sand and gather under the hips, and the trailing foot lands first. The hips sink
into the push and rise with the gather. The feet never cross. `sand_times` gives each
foot's landing and its share of the stride; `SLIDE_LEAD` and `SLIDE_TRAIL` hold the
captured swings.

To capture the model in the engine, start the game with `bv_modelview 1`. The
other studio settings are listed at the top of `src/modelview.qc`.

## Inventory

| Clips | Movement |
| --- | --- |
| ready, run, jog, shuffle_l, shuffle_r, backpedal | Ready breathing and distance-driven steps |
| receive_read, split_step | Hands near the knees, arms opening on the toss and a split step before contact |
| carry | Both hands roll the ball between the palms as the server glances down |
| fold_c_l, fold_c_r, fold_l_l, fold_l_r, fold_r_l, fold_r_r | Center, left and right presses with a separate finish for each wrist |
| roof_c, roof_l, roof_r | Two wrists pressing down together in the committed lane |
| air_balance, balance | Free leg kicking forward on descent and the other foot taking the landing before the hand brace |
| ack, pump, slap_up, slap_down | Post-point nod, raised fist and walking low hand slap |
| shoulder_tap | Winning bots briefly pat each other on the shoulder after the slap |
| pass_load, pass_swing | Wide stance, wrists joined low with long arms, then a locked platform swinging up to the ball |
| pass, pass_l, pass_r, pass_low | Contact in front, over a left lunge, over a right split step, or from one knee; each has its own swing clip |
| set_load, set_touch, set, back_set, jump_set | Forearms fold up past the chest to a deep hand bowl above the forehead; legs and arms extend together; backward and airborne variants |
| jump_back_l, jump_back_r | Airborne back set with a backward reach and a staggered landing |
| drift_l, drift_r | Moving jump sets with a split in flight and an outside-foot landing |
| knee_pop | Drive straight off the planted leg after a controlled low reception |
| serve_land | A single supporting foot and a trailing kick into the run forward |
| block_win | A two-fist squeeze at the chest after a winning block |
| set_touch_split, set_split | The same set off a long split step |
| twist_l, twist_r | Turn a high drive across the shoulder and drop to one knee |
| chest_bump | Join at chest height, lift onto the toes and open the arms |
| double_knee | Set a low second ball from both knees and open the arms on release |
| bump_slide | Carry the running platform into a knee slide near the sideline |
| fly_l, fly_r | Reach high with one hand, kick the trailing leg and land flat |
| wide_land_l, wide_land_r | Plant the outside leg after a lateral block and square up |
| challenge, counterpress | Reach with the hitting hand or absorb and extend with both hands at the tape |
| joust | Press together over the tape, yield at one wrist and pull clear |
| spill_l, spill_r | Land on the forearm, gather the trailing leg and push up |
| bump_set | Planted forearm second ball with an overhead finish |
| seam_l, seam_r | Bend the inside knee and stretch the other leg sideways under a fast serve |
| scoot_l, scoot_r | Brace on the sand and shuffle on one knee into a low second touch |
| cover | Settle into a deep crouch and bring open hands forward as the hitter swings |
| knee_drive, knee_save | Brace after a low pass or rescue a short second ball, then push up into pursuit |
| cross_l, cross_r | Cross in front on a lateral chase, shorten to a shuffle and settle low |
| chase_bump | Retreating bump set with an arched back, suspended leg and arms spreading after release |
| approach, takeoff, attack_load | Setup, long braking step, quick close, two-arm lift, bow and arrow |
| attack_swing, spike, attack_land | Elbow-led swing, high contact, arm across to the opposite hip, long legs, landing almost together |
| scissor | Forward swing with a high free leg and an unassisted landing |
| roll, cut, cut_away, poke | Soft roll, thumb-up cut across the body, thumb-down wrist away and closed knuckles |
| solo_l, solo_r, block_step_l, block_step_r | One-handed press and trailing-leg sweep on lateral landings |
| overhead_dig | Reach high and take a recovery step backward |
| float_load, float_serve, hop_serve, jump_serve | Toss, firm float contact, approach and bow for topspin |
| block_load, block_pike, block_l, block_r, peel | Timed knee bend, raised palms, hip pike, lateral press, retreat to defense |
| slide_l, slide_r, rise_l, rise_r | Lateral dig, hip slide, one-hand brace and recovery over the outside foot |
| save_l, save_r, runout_l, runout_r | Leading hand on two, angled platform lifting overhead in stride on three |
| high_save_l, high_save_r | Reach overhead on two, keep running through contact and brake into the turn |
| dig, yield | Recoil into a seated brace on heavy drives and withdrawal on a shared seam |
| signal, kneel, assist | Signal behind the shorts and a low tap after a miss |
| dive, pancake, getup, land | Low platform, one-hand pancake, push-up recovery and bent-knee landing |

Pass, set, attack, cut, roll, serve, block, dive and movement clips are connected
to human and bot states in `src/animations.qc`. Back sets, jump sets and split
steps follow the contact and approach. A setter moving into coverage holds
the release through 300 ms, then folds the hands and turns toward the hitter.
The jump server lands on the foot opposite the hitting hand. A moving setter
lands on the side of travel, independent of handedness. The knee recovery
keeps the planted foot from the low pass. Pokes and pancakes are available for review.

`python3 -m unittest -v test_player_assets` checks standing height, planted
soles, limb lengths, kits, engine limits, agreement with the QC constants, and
the deepest folds. Clip selection and recovery run in the real QC VM as part of
`test_mod.py`.

## Forearm passing

`BV_ReadPlatform` in `src/receive.qc` predicts where the ball will meet the
forearms and picks the front, left, right or low clips. It only chooses the
motion: reach, timing and rebound are the same for all four. An athlete runs
with free arms and joins the wrists late. The swing starts about a quarter-second
before contact. The standing platform then rises above shoulder height and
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

On a square set, the feet make two small adjustments under the ball.
The setter drives through the fingertips, briefly leaves the sand and
holds the reach for about a third of a second before folding the arms down.

A low or distant ball, or a setter still running at the touch, calls for a
split step. A backward aim sends the hands up behind the head. An airborne
hand set keeps its own release through landing. In a match, a forearm second
ball uses `bump_set` from a stable stance. A setter running down a deep
pass can use `chase_bump` to lift the ball back toward the net. A bot
opens the hands in the last 0.48 seconds of an ordinary moving hand set
and takes the descending ball over the brow.

The ball sinks into the hands, compresses slightly on the underside and
rounds out as it leaves the fingertips. The game judges a single touch and
keeps the 0.28-second recovery. The assisted bot contact zone follows the open hands.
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
the right-handed attacker steps left, reaches long with the right heel and
quickly plants the left just ahead of the right. A lefty steps right, left,
right. The foot contacts fall on frames 4, 14 and 20 of the 60 Hz approach.
The head tilts up through the close. The torso loads over the hitting leg,
opens through the shoulders and shifts toward the closing leg as the hips
sink. The head angle follows the authored approach timing.
In the athlete reviews, **Setup**, **Brake** and **Close** pause on those poses.
The bots finish lateral alignment by the braking step, close behind the set
and leave up to ten units of forward travel for flight. The same hitting
shoulder determines palm collisions and the first-person contact point.

The following examples describe the right-handed motion. The left-handed
models mirror the attack, landing and serve joints. Court-relative defensive
movements and jersey numbers stay the same.
Both arms sweep back nearly level with the shoulders through the plant.
The arms swing through together and finish overhead
as the legs straighten. A player who has not jumped yet stays loaded, because only
the player decides when to jump.

In the air the left arm aims at the ball while the right elbow draws back at
shoulder height, with the chest open and both legs trailing long behind. `BV_SwingTime`
leads the swing on an armed attack. A manual attacker holding the button keeps
the bow until the last 80 ms of a reachable jump attack. The striking hand
trails the elbow before accelerating to the ball. Releasing the button still
controls whether the ball is hit. After contact the trunk folds,
the arm crosses to the left hip while both legs hang long. Neither knee kicks up.
The athlete lands on the left foot, the right a moment later, and sinks through
both knees. The first step can start after 0.2 seconds. A fast lateral
swing sends the free leg forward during descent. The support foot lands
first and the hand on that side braces against the sand. New input interrupts the landing.
A hit without a jump uses the standing overhead swing.

After passing, a bot opens toward the sideline if the set allows time,
then curves back toward the hitting shoulder. `BV_ApproachOffset` in
`src/bots.qc` shortens the run when space is tight. The final 10 units
of a full approach carry into flight. The hitter retains horizontal speed
through the strike and plants before reversing direction. An attack on two leaves from the setting spot
and drifts under the ball in the air. The 0.5-second recovery and ball flight
are unchanged.

The poses and timing follow seven attacks and a slow-motion replay in the same
Mol/Sørum and Åhman/Hellvig footage.

The hitting arm follows angles measured frame by frame from the slow-motion
replay (`ARM_SWING` in `player_assets.py`). The elbow waits behind and just
below the shoulder. It then leads while the forearm lays back almost level, and
the long arm meets the ball at eleven o'clock seen from the side, over the
shoulder instead of out in front. The swing takes 0.2 seconds and the hand is
fastest at contact. `test_player_assets.py` keeps the solved elbow and wrist
within 9° of the footage. When there is less notice, the arm runs along the
same path faster.

The guide arm pulls down as the hitting elbow leads. Its hand hangs loose off
the wrist with the fingers half curled. Within 0.08 seconds of
contact the wrist has folded over the ball while the elbow is still high. The
arm then decelerates across the body.

## Blocking and serving

A blocker sits low, raises both palms and extends vertically. At the top of
the jump the athlete hinges at the hips, keeping the legs long and the toes
ahead of the pelvis. The shoulders drive the straight arms across the tape.
From 22 units off the net, both wrists pass the net plane and the middle
fingertips reach about six units beyond it. The arms come back up before
the hands drop on the way down. The contact area advances with the palms
between 200 and 300 ms after takeoff. A grounded bot can show the block
and pull off the net on a deep set or a late jump outside its lane.

For an attack heading toward the edge of the hand box,
`BV_AnimateBlock` chooses a lateral press from the predicted crossing point.
The hands narrow during the press. One shoulder leads on a lateral reach
and the outside palm turns in. The opposite leg swings outward to balance
the reach. The fingers flex progressively and the hands
spread on withdrawal. The chosen direction
holds through the rebound. On an outside hit, the nearer wrist folds first while the other arm stays higher and draws back.
A centered ball meeting both palms at full reach folds both wrists downward.
A late touch goes straight into retraction to clear the tape. A miss stays in
the original press. The hand box and rebound normal still come from `src/block.qc`.

Both serves begin with the ball cradled 17 units forward and 20 units above
the player origin. The palm and ball rise together through the first 100 ms.
On a float serve the left hand lifts the toss and the right palm stops behind
the ball. The toss peaks at the standing palm and the ball flies forward
from that pose on the strike tick. On a jump topspin serve the hitting hand
releases the toss and sweeps back alongside the guide arm. A long braking
step and a quick close load the legs. Both arms drive up with takeoff,
then the hitting elbow draws back into the same bow used for a spike.
The ball peaks above the striking hand and descends over the hitting
shoulder. At default gravity the palm releases 0.10 seconds into the motion,
the server jumps at about 0.78 seconds and strikes at 1.14 seconds. A server who stays on the sand finishes with the standing stroke.

## References

- [Volleyball World: Mol/Sørum at Montréal](https://en.volleyballworld.com/beachvolleyball/competitions/beach-pro-tour/2026/elite16/montreal-can/news/mol-says-goodbye-to-sand-montreal-three-peat-sorum)
  is the visual reference. No photos are packaged as textures.
- [USA Volleyball: attacking approach advice](https://usavolleyball.org/resource/pro-tips-for-attacking-middle-blockers-and-beach/)
  and [shot-making](https://usavolleyball.org/resource/the-lost-art-of-shot-making-giving-hitters-additional-tools-for-terminating-the-ball/)
  inform the step-close, full approach and shared attack preparation.
