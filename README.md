# Procedural Battlefield

A standalone Python engine and local map studio for experimenting with procedural FPS layouts. Build a grid, inspect the routes and fortified starts, then export the same layout as JSON and SVG. All geometry is placeholder geometry.

![Five-lane trench layout](assets/trench-72.svg)

[Five-lane trench data](examples/trench-72.json) · Large, seed 72, rotational symmetry

## Run locally

Use Python 3.10 or later with its standard library. No packages or build step are required. From the repository root, run

```sh
python -m studio
```

Open [127.0.0.1:8042](http://127.0.0.1:8042/). Choose a size, edit the dimensions or weights, then select **Generate map**. **New seed** generates immediately. JSON and SVG downloads correspond to the displayed map. Use `--port 8050` if needed. Stop with Ctrl+C.

## Generate from the command line

```sh
python -m engine --size small --seed 42
python -m engine --profile trench --lanes 5 --size large --seed 72
python -m engine --profile crater --lanes 4 --size medium --asymmetric --seed 19
python -m engine --width 80 --height 52 --lanes 6 --cover 75 --terrain 30 --obstacles 50 --environment 80 --out output/custom
```

Files go to `output/<profile>-<seed>.json` and `.svg`. Reusing a profile and seed replaces that pair. Use a separate `--out` directory for comparisons. Keep the engine version, seed and full configuration for reproducibility.

| Size | Cells | Maximum lanes |
|---|---|---|
| small | 45 × 31 | 3 |
| medium (default) | 61 × 41 | 5 |
| large | 93 × 61 | 7 |
| huge | 125 × 81 | 10 |

Each cell spans two meters. Width (41–241) and height (31–161) override the preset independently. Lanes range from 3 through `1 + (height - 13) // 7`. Rotational symmetry is enabled by default. Asymmetric layouts sample the halves independently and retain the same exit bands.

All weights are integers from 0 to 100. Cover (60) and obstacles (45) set separate cell budgets for small pieces and larger blocks. Actual counts depend on available space and whole pieces. Terrain (60) controls elevation amplitude and feature count. Zero flattens the grid. Environment (70) changes feature radius and emphasizes profile-specific obstacle coverage, trench depth or crater frequency.

| Obstacle field · seed 42 | Asymmetric crater · seed 19 |
|---|---|
| [![Obstacle field](assets/obstacle-42.svg)](examples/obstacle-42.json) | [![Crater field](assets/crater-19.svg)](examples/crater-19.json) |

Dark walls, slate obstacles and brown cover block movement. Blue and red dots mark starts. Green marks routes where elevation shading does not take precedence. Teal indicates depressions and tan indicates rises.

## Python API

```python
from engine import Config, generate, validate

layout = generate(19, Config(profile="crater", lanes=4, symmetric=False))
assert all(validate(layout).values())
```

## Architecture

- `engine/config.py` defines presets, lane spacing, gate intervals and budgets.
- `engine/generation/` samples forts, corridors, two crosslinks and objects using separate seeded random streams. It retries failed candidates up to 50 times in total.
- `engine/terrain/` annotates elevations. `engine/validation/` checks dimensions, bounds, connectivity, reserved lane paths, crosslinks, symmetry when requested, density caps, fort walls, exits and spawn sightlines.
- `engine/export/` renders SVG. The JSON schema uses zero-based [x, y] coordinates from the upper left. The elevation array is indexed by [y][x]. Walls include cover and obstacles. The `config`, zero-based `attempt` and `checks` fields record how the layout was accepted.
- `studio/` serves an interactive preview over loopback. Both entry points use the same generator.
- [Original v0.1.0](Procedural-Battlefield-v0.1.0/README.md) retains its own CLI, tests, offline gallery and artifacts. Run its commands from that directory.

## Test and benchmark

```sh
python -m unittest discover -s Procedural-Battlefield-v0.1.0 -v
python -m unittest discover -s tests -v
python -m engine --batch 240 --seed 42
```

Batch mode uses only count and starting seed. It cycles through all size/profile pairs every 12 requests and both modes every 24, varying lane counts and weights. It reports per-request generation and validation time including retries, excluding file export and browser rendering. A failed request produces a nonzero exit status. See [release verification](docs/verification.md).

## Scope and releases

Connectivity uses four neighbors. Heights have no movement cost. Lane checks establish paths within bands, without guaranteeing clearance for a particular player radius. Grid sightlines sample spawn points and gate cells. They cannot establish protection from every viewpoint. Structural acceptance does not measure gameplay balance, navigation in 3D or rendering speed.

Releases follow semantic versioning with annotated `vMAJOR.MINOR.PATCH` Git tags. During 0.x, minor updates may change layout schemas or seed outputs. See [changes](CHANGELOG.md), [roadmap](ROADMAP.md) and the [MIT license](LICENSE).

## Contributing

Fork the repository, create a topic branch from main and add a focused test for each behavior change. Run both test commands above and include the seed and configuration for any layout issue. Open a pull request with the results and a preview for visual changes. Keep the original release directory intact. Only contribute work you can redistribute under the project license.
