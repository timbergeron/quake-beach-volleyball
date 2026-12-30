# Quake beach volleyball

<p align="center">
  <img src="Quake%20Beach%20Volleyball%20Arcade%20Logo.png" alt="Quake Beach Volleyball arcade logo" width="480">
</p>

**Aim. Prepare. Meet the ball.**

First-person beach volleyball for [QSS-M](https://github.com/timbergeron/QSS-M).
Learn a stroke in practice, then play doubles with a blue teammate against two
red opponents. Move your feet, shape the shot, and release when the ball reaches
your hands.

**[Download v0.8.0](https://github.com/timbergeron/quake-beach-volleyball/releases/tag/v0.8.0)** ·
[Build the latest](#build-the-latest) · [How to play](docs/gameplay.md)

![First-person doubles: a blue teammate receiving the ball and a clear view of the court](docs/screenshots/doubles.png)

*Native QSS-M capture: skeletal athletes and hands, movement built from motion
capture, a full beach, and the compact HUD.*

## Start playing

1. Install [QSS-M](https://github.com/timbergeron/QSS-M) 1.7.0 or later and have your Quake
   `id1/pak0.pak` available.
2. Download `beachvolley.zip` from the
   [v0.8.0 release](https://github.com/timbergeron/quake-beach-volleyball/releases/tag/v0.8.0)
   and unpack it into your Quake directory.
3. Launch from that directory:

   ```sh
   quakespasm -game beachvolley -fsaa 4 +exec beach.cfg +map beach
   ```

**Your first serve:** press **R**, aim across the net, hold **LMB** to toss,
and release near the top. Watch the contact feedback and try again. **H** shows
the full controls on court.

The download includes compiled game code and mod assets. Quake game data is
required separately. [Release contents and notes →](docs/releases/v0.8.0.md)

The game menu opens when you arrive:

- **Learn → Try a serve** takes you from a three-step guide straight to practice.
- **Play** starts beach doubles: you and three bots, first to **7, 11, or 21**,
  win by two. Return to a live match and **Resume** becomes the primary action,
  with its current score and rules. **New match** has its own length choice.
- **Practice** offers serving, passing, setting, attacking, and free play.
- **Settings** has clear switches, draggable sliders, and a visual gallery of
  **Minimal**, **Classic**, and **Competitive** HUDs. Advanced video and input
  options live under **Sound and view**.

Use the mouse, **Tab / arrows** and **Enter**, or a controller's **stick / D-pad / A**;
**Q / E** switches tabs. **B** goes back on a controller.
**Escape** or **F1** brings the menu back. The court stays live while browsing.
Changing sessions asks before clearing a doubles score, with **Cancel** selected
first. [Menu and navigation →](docs/gameplay.md#game-menu)

## One good rally

**Get there.** Move into the ball's path and settle your feet.
**Prepare.** Aim toward your teammate, then hold a shot button.
**Meet it.** Release as the ball reaches your hands. Follow the set toward the
net and jump to attack.

| Input | What you need first |
| --- | --- |
| **WASD** / mouse | Move / look |
| Hold → release **LMB** | Prepare → pass or spike |
| Hold → release **RMB** | Prepare → set or airborne roll |
| Hold **RMB** + **Space** near the net | Jump to block an opponent's attack |
| **Space** / **Ctrl** | Jump / dive |
| **Shift + mouse** | Adjust your aim while preparing |
| Wheel / **F**, **V** | Change arc / shorter or deeper placement; cushion a receive |
| **1–4** / **5** | Serve, receive, set, attack drills / local doubles |
| **Escape** / **F1** | Game menu: play, practice, settings, and learning |
| **H** / hold **Tab** | Toggle / show help |

You choose the direction before preparing, so you can look up and track the
ball. **C** toggles assisted contact within physical hand reach. **J** toggles
the optional landing guide. [Full controls, serve timing, and shot shaping →](docs/gameplay.md#controls)

Doubles is one local player plus three bots: receive, set, attack, cover. Games
default to seven points, win by two; the menu also offers 11 or 21.
The winning team serves next. Three-touch limits
and double-contact faults are in place. A block counts as the first touch;
the blocker can play the next ball. Full beach rules, service rotation,
side changes, and network doubles are still in development.
[How doubles works →](docs/gameplay.md#doubles-rallies)

**Read the block.** Face the net, hold **RMB**, and jump as the attack arrives.
Your partner covers behind you. On attack, watch the defender commit: hit around
the hands or send a roll over an early jump.
[Blocking and coverage →](docs/gameplay.md#blocking-and-coverage)

## See the game

**An easy place to begin.** One button, quiet navigation, and the live beach
filling the screen behind it. Resume keeps your live score one action away;
practice and a three-step serve guide each have their own space. The menu works
with a mouse, keyboard, or controller, including smaller windows and large HUD scales.

![The menu over the live beach, with one Start match button and Play, Practice, Learn, and Settings navigation](docs/screenshots/menu.png)

| Resume your match | Choose your HUD |
| --- | --- |
| ![The Resume button with the live score and a quiet New match action](docs/screenshots/menu-resume.png) | ![The Minimal, Classic, and Competitive scoreboard gallery above the HUD switches](docs/screenshots/menu-settings.png) |

**More court. Less HUD.** A compact score, a small aiming dot, and a brief cue
when you need it. The power or timing bar appears only while preparing a shot.
The court map, coaching tips, and shot statistics start off; enable each in
**Settings → Scoreboard**. The landing guide is a separate option under **Gameplay**.

![Serve practice with open sand, blue court lines, and a compact serve cue](docs/court.png)

| Read the receive | Time the jump serve |
| --- | --- |
| ![Tracking the serve before the forearms rise](docs/screenshots/receive.png) | ![The front arm reaching up as a jump topspin serve is timed for release](docs/screenshots/jump-serve.png) |

| Time your block | Read their coverage |
| --- | --- |
| ![Preparing a live first-person jump block as the ball approaches the tape](docs/screenshots/block.png) | ![An opponent commits to a physical block while their partner covers the court](docs/screenshots/block-coverage.png) |

**Athletes that move.** Runs, side steps and backpedals follow captured human
motion, and every planted foot holds the sand. A run lifts clear of the beach
between strides. A side step pushes wide, gathers in the air, and lands ready to
go again.

![Top row: pushing off in a run, the flight between strides, and a backpedal. Bottom row: a side step pushing wide, gathering in the air, and reaching out](docs/screenshots/movement.png)

**Attack footwork.** Right-handers step left, reach long with the right, then
close quickly with the left. Left-handers reverse the sequence. Plant behind
the set and jump with the ball just ahead of your hitting shoulder. Use
`bv_left_handed 1` in the console before the next serve to play left-handed.

![Top row: the approach, the bow, and the swing. Bottom row: forearm pass, float serve, and spike contact](docs/screenshots/strokes.png)

**Help when you need it.** Controls are grouped by movement and shot shaping.
The sheet scales with the window, so it stays readable on a smaller viewport.

| Grouped controls | Compact controls · 640 × 480 |
| --- | --- |
| ![The controls sheet with movement and shot controls in two columns](docs/screenshots/help.png) | ![The controls sheet fitting a 640 by 480 viewport](docs/screenshots/compact-help.png) |

<details>
<summary><strong>Look closer: hands, strokes, and equipment</strong></summary>

Your arms stay below the camera as you run. On the last step, both hands rise
to meet the ball. On a deep-dish set, the wrists sink toward the forehead.
The ball settles between the fingers and gives slightly above the thumbs,
then springs back into shape as both hands extend.

![First-person deep-dish setting with spread fingers and low thumbs](docs/hands.png)

| Float contact · fixed pose | Float serve · live contact |
| --- | --- |
| ![The first-person firm-palm float contact pose](docs/screenshots/float-contact.png) | ![A live float serve with the latest contact feedback panel](docs/screenshots/serve-contact.png) |

| Cut · thumb up | Wrist away · thumb down |
| --- | --- |
| ![The inward cut follow-through](docs/screenshots/cut-inward.png) | ![The wrist-away cut follow-through](docs/screenshots/cut-away.png) |

The athletes wear numbered, Norway-inspired blue and red kits, caps, and mirrored
shields. The ball has curved panels and seams; the net has open cord geometry,
sponsor tapes, roped posts, and red pads.

| Athlete | Volleyball |
| --- | --- |
| ![The home-kit athlete on court](docs/player.png) | ![The white, yellow, and blue volleyball](docs/ball.png) |

| Court and net | Padding and hardware |
| --- | --- |
| ![The net, antennas, and clear court seen from the sideline](docs/net.png) | ![A close view of the net sign, post ropes, and red padding](docs/screenshots/net-detail.png) |

The body and first-person hands each have **122 clips / 1024 poses**.
[Athlete notes](docs/player.md) · [Hand notes](docs/hands.md) ·
[Model detail and budgets](docs/model-detail.md)

</details>

All screenshots above were captured in QSS-M with 4× anti-aliasing. The two
movement sheets place unretouched captures side by side. Live scenes,
fixed poses, and build hashes are recorded in the
[gameplay capture manifest](docs/screenshots/review.json) and
[menu capture manifest](docs/screenshots/menu-review.json).

## Build the latest

Use a current [QSS-M](https://github.com/timbergeron/QSS-M) build for native
rounded HUD panels. Older engines use square panels.

You need Python 3.10+, [iqmharness](https://github.com/timbergeron/iqmharness),
[FTEQCC](https://github.com/fte-team/fteqw), and
[ericw-tools](https://github.com/ericwa/ericw-tools). Clone iqmharness beside this
repository or install its Python package, then run from the repository root:

```sh
python3 build.py --basedir /path/to/quake \
  --fteqcc /path/to/fteqcc \
  --qbsp /path/to/qbsp --vis /path/to/vis --light /path/to/light

python3 run.py --bin /path/to/quakespasm --basedir /path/to/quake --window
```

The build writes `dist/beachvolley` and an install ZIP. The launcher keeps its
runtime and configs in the mod checkout and reads your Quake PAKs through links.
[Setup, asset generation, and verification →](docs/development.md)

## Go deeper

| For players | For makers |
| --- | --- |
| [Game menu](docs/gameplay.md#game-menu) · [Controls and shot timing](docs/gameplay.md#controls) | [Build and test](docs/development.md) |
| [Doubles rallies](docs/gameplay.md#doubles-rallies) | [Athlete animation](docs/player.md) · [First-person hands](docs/hands.md) |
| [Physics and tuning](docs/gameplay.md#physics-and-tuning) | [Texture painting kit](docs/texture-authoring.md) · [Model budgets](docs/model-detail.md) |

Preparation and positioning take inspiration from *Virtua Tennis*. Contact,
flight, and volleyball motions are authored here; the footwork is measured from the
[CMU motion capture database](https://mocap.cs.cmu.edu). Physics and assistance values
are tuned for play rather than calibrated as a sports simulation.
[Design and upstream credits →](THIRD_PARTY.md)

## License

Copyright © 2026 timbergeron. Original source and generated assets use
[GPL-2.0-or-later](LICENSE). Prepared MakeHuman body/hand source and skin are
[CC0](resources/anatomy/LICENSE.CC0.txt). See [third-party credits](THIRD_PARTY.md).
Quake game data is required separately and is not included.
