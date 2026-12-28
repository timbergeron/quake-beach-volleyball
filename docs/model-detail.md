# Skeletal models for QSS-M

Every detailed model is a skeletal **IQM**. The mesh is stored once, and each
pose stores only joint positions, so a long animation library costs little.
[iqmharness](https://github.com/timbergeron/iqmharness)
writes and checks the files. Its
[QSS-M limits](https://github.com/timbergeron/iqmharness/blob/main/docs/qssm-limits.md)
list what this project works within.

| Model | Triangles | Vertices | Joints | Poses | File |
| --- | ---: | ---: | ---: | ---: | ---: |
| `bv_athlete.iqm` and `bv_athlete_left.iqm`, each with four kits | 48,235 | 30,286 | 64 | 1024 | 2.5 MB |
| `bv_hands.iqm` and `bv_hands_left.iqm`, each | 28,601 | 15,372 | 59 | 1024 | 1.5 MB |
| `bv_ball.iqm` | 20,547 | 10,389 | 8 | 7 | 0.7 MB |
| `bv_net.iqm` | 56,467 | 32,988 | 5 | 37 | 2.0 MB |
| `bv_plants.iqm` | 44,589 | 62,102 | 11 | 80 | 3.3 MB |
| `bv_props.iqm` | 15,068 | 30,441 | 37 | 80 | 1.5 MB |

The five earlier MD3 files held one full copy of the mesh per pose and took
191 MB, with a separate 66 MB file for each athlete kit. All eight IQMs together
take 15.6 MB. The ball and marker shadow, which need no detail, are MDL.

## What sets the budget

- QSS-M skins up to **64 joints** on the GPU. The athlete uses all of them.
- One model holds at most **65,535 vertices**. Scenery is split in two for this.
- A vertex follows at most **four joints**, with eight-bit weights.
- The engine culls with the bind pose alone. A hidden, collapsed `cull_bounds`
  joint widens those bounds to cover every pose.
- `r_shadows` draws a model's **first mesh only**. The athlete's first mesh is
  the body, with a hidden surface inside the clothing so its shadow is whole.
- Vertex colours multiply the lighting. They carry baked contact shading: under
  the jersey hem, between fingers, inside the cap.

## Joints that bend well

Plain linear skinning pinches elbows and flattens shoulders. Helper joints that
turn halfway between their neighbours keep that volume: two per shoulder and one
each per elbow, forearm, wrist, hip, knee and ankle. Finger knuckles have them
too in the first-person hands.

## Checks

Export fails, and leaves the previous file alone, when a pose inverts or
collapses too many faces, leaves its bounds, or names a missing texture. The
committed [athlete](model-quality/athlete.report.json) and
[hand](model-quality/hands.report.json) reports cover every pose. The
[inventory](model-quality/inventory.json) records the size and hash of each
model, and the [game summary](model-quality/game-summary.json) records the
fixture results that go with those hashes.

These checks establish loading, geometry and appearance. They do not measure a
target GPU's frame rate.
