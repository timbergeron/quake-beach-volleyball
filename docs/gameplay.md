# Playing beach volleyball

[Back to the README](../README.md) · [Build and verification](development.md)

Choose **Practice → Serving** in the arrival menu, then hold and release **LMB**
near the top of the default float toss. Press **Escape** or **F1** to return to the menu.
**H** shows all court controls.

## Game menu

The menu opens after the court loads. **Escape** or **F1** opens it again;
**Escape** and right-click go back a page, then return to the court. From the
controls sheet, **Escape** returns to the page that opened it. Mouse
buttons activate on release, so dragging off a button cancels it. Arrows move
to the next item in that direction; **Tab** / **Shift + Tab** follows reading
order. **Enter** selects, and **Q / E** changes tabs. Left/right adjusts a
focused setting or selects an adjacent match length or HUD style. Sliders also accept a
click or drag. Left turns a switch off; right turns it on.

- **Play:** one button starts beach doubles with three bots. Choose 7, 11, or 21
  points beneath it; games are win by two. After entering the court,
  **Resume** becomes the default action with the live score and current rules.
  **New match** opens its own length choice; changing that choice keeps the
  active match's rules. A completed match offers **Play again**.
- **Practice:** serving, passing, setting, attacking, or unstructured free play.
- **Settings:** **Gameplay** groups contact assistance, the landing guide, and
  contact camera motion. **Sound and view** groups volume, mouse speed, and field
  of view. Each option explains its effect; changes appear immediately. Court
  options apply to your current player, and another session keeps them. New
  players start with manual contact and the landing guide off. **Scoreboard** has
  separate switches for the court map, coaching tips, and shot details. All
  three start off. The **Minimal**, **Classic**, and **Competitive** gallery
  shows the actual scoreboard styles and applies your choice immediately.
  Your HUD choices are saved for future launches.
- **Learn:** a three-step first serve guide, with **Try a serve** taking you
  directly into serve practice. **All controls** returns to court with the
  full control overlay open.

Controller **stick / D-pad / A / B** follows the same navigate, select, and back model.
Opening the menu cancels a prepared shot or block. The court stays live with a
gentle camera drift while browsing; your original view returns on exit.
Changing sessions during doubles asks before resetting the score; quitting
also asks. Confirmations name what you are starting, show the live score, and
default to **Cancel**. The quiet **Controls** footer opens the on-court guide;
**Settings → Sound and view → Advanced video and input** opens QSS-M's video,
audio, and binding menus. **F12** always reaches the console.
The first-serve invitation disappears after starting three matches, and the
navigation hints disappear after five court visits.
To skip the arrival menu on future launches, enter `seta bv_menu_auto 0` in
that console. Use `seta bv_menu_auto 1` to restore it.

## Controls

| Input | Action |
| --- | --- |
| WASD / mouse | Move / look |
| Hold and release LMB | Prepare and contact a forearm pass or high attack |
| Hold and release RMB | Prepare and contact a set, or an airborne roll shot |
| Hold RMB + Space near the net | Face the net and jump to block an opponent's attack |
| Wheel up / down | Increase / decrease arc in 5% steps |
| Hold Q / E | Adjust remembered sidespin left / right continuously |
| Z | Cycle topspin/backspin; positive values dip, negative values lift |
| F / V | Bias placement shorter / deeper; soften / firm up a receive |
| B | Reset placement depth to neutral |
| Middle mouse | Reset sidespin and restore moderate topspin |
| Shift + mouse | Change shot direction while preparing |
| Space | Jump; release between jumps |
| Ctrl | Dive in your movement direction; recovery has a short cooldown |
| R / T | Ready a serve / feed another ball |
| G | Cycle through standing float, jump topspin and jump float |
| 1 / 2 / 3 / 4 | Leave doubles and enter serve / receive / setting / attack practice |
| 5 | Start or restart local doubles |
| C | Toggle assisted contact while holding a shot |
| J | Toggle the landing guide |
| H / Tab | Toggle help / hold for help |
| Escape / F1 | Open the game menu |
| F12 | Console |

Aim before holding a shot button. Preparation stores your direction, allowing
you to look upward and track the ball. Hold Shift while preparing to change
that direction. For a cut, use **F** to bias an attack short, then turn the
stored heading more than about 20° with **Shift + mouse** during preparation.
Turn toward your hitting side for **wrist away (thumb down)**. Turn across your
body for a **cut (thumb up)**. The directions reverse for left-handed players.
Spin controls the subsequent curve separately.

Release when the ball reaches your hands. With C assistance enabled, you can
keep holding: contact happens automatically only in the centre of physical hand
reach after preparation, with the same obstruction and recovery checks. This
is optional in both doubles and practice; new players start with manual contact.
Manual release retains the wider hand window and allows the best receive timing.
Assisted receives have a timing grade capped at 60%. Assistance never moves the
ball or your feet.

The reticle and timing cue turn green when the ball is within physical reach,
using the same obstruction checks as
contact. A brief contact window helps catch balls moving between server frames;
it still requires physical reach. Centred contacts give clean power and control;
reaching toward the edge of your hands produces softer, glancing shots.
Glances deflect toward the reach consistently. Receives rebound from incoming
ball velocity rather than charging a chosen outgoing speed.
Preparing early and planting your feet improves contact quality. Footing recovers
over about a quarter-second after you stop; jump attacks retain takeoff footing,
while dives provide an emergency save with reduced control.

Normal shot power fills over 0.75 seconds. Receiving is different: aim your
forearm platform toward your teammate, choose lift with the wheel, then release
as the ball reaches the hands. The clean timing band is about 35 ms either side
of closest approach, with a gradual penalty outside it. Preparing early helps
read the descending approach; Shift updates that read and your stored aim when
the ball drifts. Plant before contact. F softens the platform to absorb pace;
V makes the rebound firmer and longer. Holding longer does not increase receive
power. Overhead first contacts use the same timing and incoming-energy model.
Poor timing, a stretched reach or the wrong platform can shank or overpass.

F/V changes placement depth separately
from that power and the wheel arc. Short/deep attacks change launch angle while
preserving arm speed, allowing a hard short cut. Passes, sets, rolls, and serves
change forward travel; sets retain their selected vertical lift. B restores
neutral depth. This is a placement bias, so movement, spin, net collisions,
and contact quality still affect the actual landing.

The default HUD keeps the court open: a compact score or practice badge, a
small aiming dot, and one short cue when serving, preparing, or finishing a
point. A thin power or timing bar appears only while preparing. Ordinary
doubles rallies have no permanent instruction panel. Practice contact and
landing feedback share the bottom cue and fade after 2.4 seconds; preparing
the next shot takes priority.

Open **Settings → Scoreboard** to add information when you need it:

- **Court map** shows you in white, the ball in gold, your partner in blue,
  and opponents in red. Practice target zones appear here.
- **Coaching tips** adds preparation and positioning advice during play.
- **Shot details** adds arc, spin, placement, practice counts, and shot speed.
  Prediction range and apex appear while preparing with the landing guide on.

These options are independent and off by default. **Gameplay → Landing guide**
or **J** enables the gold landing ring without turning on the map. The ring
previews a centred contact using your preparation, footing, depth and serve
timing; reaching for the ball can change the outcome. With both map and landing
guide on, an outlined green or orange marker shows that prediction on the map.

**H** or **Tab** opens grouped controls on demand. QSS-M's `drawroundedrect` named
CSQC extension supplies native antialiased corners; older engines retain square
panels. The original bitmap font and normal Quake font provide text fallbacks.

Start with a serve: press R, move along the baseline, aim, and hold LMB to toss.
The serve gauge peaks at the intended contact time. The sweet spot is
around 0.45 seconds for a float serve at default gravity. Release around
0.35–0.55 seconds for a standing float, using the timing readout and
SERVE SWEET SPOT cue. Early/late
strikes lose power and control. Timing follows the configured gravity. Try F/V
and wheel arc for short/deep serves; extra depth can send the ball long.

Press **G** before the toss to cycle through **float**, **jump topspin** and
**jump float**. For a jump float, take a short step, hold LMB to toss, press
Space around 0.30 seconds after the toss and release around 0.53 seconds at
default gravity. Both hands lift the ball together on the jump float. The hop
is lower than a topspin jump. A bot serving this
way takes the backcourt while its partner stays forward.

FLOAT uses a hard, low-spin contact
with bounded lateral and vertical drift. Adding substantial Q/E sidespin
suppresses the float effect. TOPSPIN uses a higher toss with forward spin and
a faster downward bend. At default gravity, **jump about 0.78 seconds
after pressing LMB** and **release around 1.14 seconds** as the ball comes
down to the hitting shoulder. A standing topspin contact loses pace. The type sets forward spin for serves; Z still controls other strokes. The opponent
mixes serve types between points. Receive drill (2) uses the G selection.
The model rotates about the same world spin axis used by the flight forces.
Float movement is a deterministic wake approximation with a new phase per
serve, shared by live flight and previews. These are game-feel mechanics, not
a ball- or wind-tunnel-calibrated aerodynamic model.

Passes, sets, spikes, rolls, serves, and digs have distinct original contact
sounds and a small camera pulse. Set `bv_contact_kick 0` in the console to
disable the pulse, or use a value between 0 and 1 to reduce it.

The first-person view lowers with the passing stance, approach, block load
and landing. Set `bv_body_motion 0` for a steady view through those motions
or choose a fraction of the default travel with a value from 0 to 1. Aim,
reach and the dive camera stay the same.

Drills automatically feed another ball shortly after landing. Setting feeds
drop near you; attack mode moves you near the net. You can also set to yourself
and then attack. You can hold a shot early while waiting for an automatic feed;
the feed preserves your preparation and aim. R and manual feeds clear the old
contact window. A flight that lasts longer than eight seconds expires so a ball
caught on the tape cannot stall practice. Expired flights count as misses.
No targets are drawn on the sand inside the blue boundary. Its lines are 5
centimetres wide and lie inside the 16×8-metre court; beach courts have no
center line. Practice target zones appear on the optional court map instead
of being painted on the court. Brief feedback reports target hits, in/out,
misses, and under-net faults; optional shot details show speed in metres per
second. Consecutive self contacts are allowed for practice.

![Clear sand inside the blue court boundary in QSS-M](court.png)

## Doubles rallies

Press **5** to start. The opponents serve first; move into the incoming ball,
prepare LMB toward your blue teammate and release at the hands, then get forward
for their set. The compact scoreboard shows both teams and a serving-side dot.
Optional coaching tips call out receive, set, attack, block or cover.

The server rolls the ball between both palms before the toss. The partner
bends forward to signal behind the shorts and stays low through the strike. One receiver waits low while the other opens their arms early.
Both split step near serve contact. On a bot jump serve, the server lands on
one foot and runs in for the first block while the partner stays deep.
On a float, the partner starts closer to the net. Opponents vary their serves between either receiver and the
seam. On a close call, both bots step inward, then one yields and heads for
the setting lane. A late call on a fast serve keeps both receivers low
until the free player draws back. The receiver stretches one leg out
and bends the inside knee under the ball. You keep control of your own movement.

On a balanced low reception, the passer drives up from one knee without
putting a hand down. A stretched seam save still needs a brace.
For a jump back set, prepare RMB toward your target, turn away without
holding Shift and jump. The ball comes out behind your head. Facing forward
above the net still gives a roll shot.

A running jump setter carries momentum through release and lands on the
leading foot. Bot setters give a late or recovering hitter a higher ball
farther from the net. A hitter already in position gets a quicker set.

A setter moving backward receives the ball in the overhead pocket, rises
onto the toes at release and steps out. On a lateral chase, a bot can
bump set in stride while the hitter circles behind the setter.

After a pass with time to spare, the hitter moves wide, then curves into
the approach. A setter chasing a deep pass can bump it back overhead.
To try it, aim toward your partner as you start holding LMB. Keep that
aim locked while you turn and run under the ball, then release on the
platform. A bot uses the same knee lift on a deep in-bounds chase.

Watch for a high pass close to the net. The second player can jump with
both hands up and either set a covered lane or attack an opening on two.
On a clear running approach, a bot attacking on two raises the guide arm
early. A disguised attack keeps both hands available longer.
The defense can react as soon as that player leaves the sand. Bots still
have to reach the ball and time the contact.

At attack contact, bots simulate twelve short/deep and angled spike/roll options
with the current wind, drag, spin and contact quality. They reject predicted
net and court faults, then compare when each defender could intercept the
descending ball, including a committed block's hand volume and remaining jump
window. A cut outside the hands or a roll above them can beat the block. Both defenders affect placement.
Short bot attacks turn the wrist according to the outgoing angle relative
to the approach. Left-handed bots mirror the turn. This is an approximate
reach estimate; collisions, dives and changes of direction can still save a shot.

A bot can turn and run beyond the sideline to rescue a playable team
deflection. The route stays on its own side and leaves room for the post.
When chasing a wide ball with LMB, reach with the leading hand on touch
two. A high ball within reach brings the hand overhead. If the ball drops
too soon, the player reaches low. Bots run through an overhead save before
braking and turning back. On three, join the forearms, angle the platform
infield and run through the overhead finish. A setter can shuffle on one
knee to lift a short second ball while staying low. For a higher second
ball, get balanced with the ball just in front of your chest and release
LMB to bump set. The arms lift as the heels rise. Against a high drive
to either shoulder the platform turns across the body onto one knee.
A near miss can still trigger that recoil without changing the ball's path.
A hard spike brings out a low dig with an early release of the
wrists. The hardest drives push the receiver back into a seated hand brace.
Receivers can make an emergency dive when ordinary movement would arrive late
and a low dig is physically reachable. A dive commits to its original direction,
lowers control and costs recovery time even when it misses. Dive while
moving sideways to slide onto one hip and brace with the leading hand.
A missed reach brings the forearm down first, then the trailing leg
tucks under the body for the push back up. If the partner is already up
to attack on two, a recovering bot moves behind the hitter toward the
inside of the court. The usual cooldown still applies.
A deep save can carry the player past the end line after the forearms
meet the ball. The legs kick up as the player slides. On a wide serve
receive the arms stay joined through contact, then the outside hand
braces against the sand.
On a forward dive for a ball dropping below the platform, the hitting hand
reaches flat and the other arm braces. A defender preparing a pass while
backing up can lift both hands for a high ball. The recovery step also
plays when the ball sails just out of reach.
A recovering teammate also affects which player takes the next incoming ball. Repeated contacts require
the ball to leave the original hand volume as well as the recovery timer to expire.

Aim receives toward your teammate and use F to cushion incoming pace. Ordinary
passes and sets use short depth (F); use B to restore neutral depth for the attack. Wheel arc changes
the height. The direction is yours to choose, including on assisted contacts.
Jump + LMB attacks high balls; jump + RMB gives a slower looping roll shot.
Shot-specific follow-through briefly limits movement and prevents instant
recontacts. A small ball shadow helps read height even with J overlays off.

On a low second ball close to your body, a forearm set brings both knees
down to the sand. A running bump toward the sideline can carry you into a
slide past the line. The platform stays together through the lift.

### Closing the approach

| Hitting hand | Setup | Long braking step | Quick close |
| --- | --- | --- | --- |
| Right (default) | Left | Right | Left |
| Left | Right | Left | Right |

Get behind the set on the long step. Close with the other foot slightly ahead,
then jump off both feet. Keep the ball just in front of your hitting shoulder.
You control movement and jump timing. Holding the attack button keeps you loaded
until you jump.

Open the console with **F12**. Use `bv_left_handed 1` to hit and serve left-handed
or `bv_left_handed 0` for right-handed. Start a new feed or serve to switch.
In doubles, `bv_left_bot 1` selects your partner as a lefty. Use 2 or 3 for
the first or second opponent, or 0 for all right-handed bots. Changes take effect
on the next serve.

After a ball lands, its first sand contact decides the point. A bounce or roll
across a line leaves the call unchanged.

### Blocking and coverage

A blocker can wait low between two threats while a jumping setter shows
both hands. After a missed block, a long dig gives the blocker time to
back away from the tape and come forward to hit the second ball.

A jumping setter can draw a one-hand reach before releasing the ball.
The back defender reads the jumper's position and sideways movement.
If the set travels to another lane, a bot that missed the first block
can land, cross over and plant for a second jump.

When a pass or set drops straight onto the tape, face the net, hold
**RMB** and jump with **Space**. Both players must reach the same ball
above the tape for a joust. Height, upward speed and incoming drift
decide which press gives way first. The ball rebounds once and the team
receiving it has three touches. On a tight second ball the attacker reaches
with the hitting hand. If the two-handed block wins, the elbows bend
briefly before the hands press the ball back.

A ball that just catches the fingertips can carry behind the blocker.
Dive after a deep deflection while it is still high enough to reach
with one hand. The trailing leg kicks up before the defender lands flat.

On a soft shot outside the block, the nearer hand can reach alone. The
other hand drops and leaves that space open. A fast lateral close ends with
the trailing leg swinging out before the second foot lands. A hard forward
attack can bring one leg up during the swing and finish upright.
A fast sideways drift through a spike can take the hitter down onto
a palm and forearm. A late lateral block can end in a wide outside
plant before the blocker squares up.

The blocker times the dip and arm lift to the set. If a defender closes the
hitting lane, the bot setter moves low behind and inside the hitter to cover
a short rebound. A successful dig starts the attacking team's new count.

When the opponents prepare an attack, take the net or cover behind your partner.
Face the net within roughly a metre, **hold RMB**, and **jump with Space** as the
attack arrives. The raised hands physically rebound incoming pace; holding
longer adds no power. Your jump has a short contact window, so an early jump
opens the court to a delayed roll. Releasing RMB lowers the hands. RMB keeps
its set/roll action during your team's possession and when receiving a serve.

The front bot takes the block and the other player covers the open diagonal.
The covering bot split-steps as the hitter strikes and can break into a pass
immediately. A fast sideways approach by an airborne hitter can draw the
defender toward the expected shot before contact. The attacking setter
crouches beside the hitter to cover a short block rebound.
A blocker chasing a live ball starts turning on the way down
and steps into pursuit on landing.
A covering bot reversing a lateral sprint can slide and brace with one hand.
This costs no touch and leaves the next dive available.
If you prepare a block, your blue partner covers behind you. Bots read the
visible set and commit their lane when they jump; they cannot track a late cut
across the court in midair. Watch the hands before choosing a spike, short cut,
or lofted roll. Court coverage returns to ordinary receiving after the ball
crosses, so the defender can move in for a short dig.

A beach block counts as **touch one**, leaving two touches. The blocker may
play the next ball after it separates from the hands; subsequent contacts use
the ordinary double-contact rule. Serves cannot be blocked, and a block sent
out is charged to the blocking team. These rules follow
[FIVB beach rules 14.4–14.5](https://www.fivb.com/wp-content/uploads/2025/02/FIVB-BeachVolleyball_Rules2025_2028-EN-v01.pdf).
A clean two-palm press near the jump peak can put the ball straight
down. An edge hit folds the contacted wrist first.
A drive can also catch the wrist or lower forearm while the arm is raised.
On a steep overpass dropping on your side, the hands come together high
and both wrists turn the ball down.
Each palm and its fingertips can deflect the ball. A high brush can
pop up and out, and a ball above the thumbs can split the hands.
The collision volume stays on the defender's side. Collective blocks are
outside the current rules simulation.

The default match is first to seven, win by two. The winner serves next after
a two-second pause. Bots finish landing before turning toward a teammate.
After a winning block, the blocker draws both fists toward the chest.
Nearby bots walk through a low hand slap after a win or a loss. Winners
can follow it with a brief shoulder pat. After a missed dig, a bot can
step over to a teammate still on one knee for a low tap. You keep control
of your movement and view during these reactions.

Every seven combined points, unless the match has ended, the teams
automatically change ends after the pause. For six seconds the game
guides you under the net and turns your view toward the opposite end.
The score and next server stay with the same teams.
You serve home points and the opposing backcourt bot serves away points. Press 5 to restart or 1–4 to return to practice. R/T practice resets are
inactive during doubles. `bv_match_points` sets the next match's target (3–21),
and `bv_bot_speed` sets the bots' top running speed (80–220 units/second, default 155).
Bots accelerate into a chase and shorten their steps to plant. A setter
covering a hitter waits for the landing before returning to defense, unless
a deflection brings the ball back into play first.
This mode is for one local human player; it does not provide network 2v2 slots.

The court starts every match freshly raked and wears as you play: feet leave prints,
dives plough furrows and the ball leaves a dent where it lands. After the last point
it is raked smooth again. Marks are only for show and never change a bounce or a step.
Set `bv_sand_marks 0` in the console to keep the sand clean.
Hard pushes, sprints, jumps and dives also drag up a little loose sand;
`r_part_density` scales it.

## Physics and tuning

The court uses 32 units per metre: 16×8 metres, a 2.43-metre net, and a
21.25-centimetre ball. Ball integration runs at 120 Hz with retained fractional
time. Ground and net collisions are swept; the net uses a thin panel expanded
by the ball radius, including vertical and overlapping contacts. A ball cannot
fit through the 10-centimetre mesh openings. Posts and antennas use swept
sphere-versus-capsule collision with rounded tips.
Hand contacts are checked before the first obstacle, and under-net faults are
limited to crossings within the net's width before the ball lands. Prediction
and live play share the same integrator and net response.

The console exposes `bv_gravity`, `bv_drag`, `bv_magnus`, `bv_spin_decay`,
`bv_wind_x`, and `bv_wind_y`. Wind values use units/second; 32 is 1 m/s.
Gravity defaults to 313.92 units/second². Player gravity follows the ball's
gravity, while `server.cfg` sets sand movement speed, acceleration, and friction.
Human and bot jumps lift the feet 65 cm, with takeoff speed scaled to gravity.
At the apex the eyes stay below the tape and overhead hands reach about 3.06 m.
On a jump topspin serve the ball peaks before the jump. Allow about
0.36 seconds from takeoff to contact at default gravity.
Moving forward as you toss carries the topspin serve ahead. A bot steps
into the jump behind the baseline and continues forward in flight.
Shot velocity recipes are in `src/player.qc`, `src/serve.qc` and `src/receive.qc`; aerodynamic forces are in
`src/physics.qc`. The preview includes floor, net, post and antenna interactions
using the same equipment response as live play; other surroundings are traced
during live play.
