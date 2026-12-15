# Procedural Battlefield

A standalone Python engine and local map studio for experimenting with procedural FPS layouts. Generate terrain and fortified layouts, inspect routes in 2D or 3D and export editable GLB or OBJ geometry. The engine uses original placeholder modules.

**[Explore the interactive sample](https://context-reviewer.github.io/Procedural-Battlefield/) · [Download the sample GLB](https://context-reviewer.github.io/Procedural-Battlefield/examples/trench.glb) · [Release files](https://github.com/Context-Reviewer/Procedural-Battlefield/releases)**

![Local studio with an orbit view of a generated obstacle field](assets/studio.png)

The hosted sample loads a prebuilt model. For interactive generation, use Python 3.10 or later with the standard library. Download and extract the source archive or clone the repository.

```sh
git clone https://github.com/Context-Reviewer/Procedural-Battlefield.git
cd Procedural-Battlefield
python -m studio
```

## Inspect and export

Use a WebGL 2 browser. Drag to orbit, right-drag to pan and scroll to zoom. Toggle terrain, structures, spawn dots and lanes. Switch to Overhead or the original 2D plan. In Ground view drag to look and use WASD or arrow keys to follow the terrain. This camera can pass through walls.

![Ground inspection](assets/ground.png)

The local viewer uses a bundled MIT-licensed Three.js build and requires no CDN. Both the studio and the exported GLB use the same triangles. Download metadata to preserve configuration, checks, travel distances, spawn points and route coordinates. Keep OBJ and MTL together after extracting their ZIP.

```sh
python -m engine --profile trench --seed 72 --models both
python -m engine --profile crater --seed 100 --count 8 --models glb --resolution 2 --crater-depth 3 --out output/review
python -m engine --help
```

The first command recreates the hosted model. The second evaluates eight consecutive seeds. CLI model export skips failed candidates and returns a nonzero exit code if any fail. Start each review batch in a fresh output directory to avoid stale files. The studio allows diagnostic inspection and download of flagged layouts. Review its status before accepting a model.

See [geometry controls and asset libraries](docs/geometry.md), [measured performance and dependencies](docs/verification-0.3.md) and the [sample metadata](examples/trench.metadata.json).

## Layout example

![Five-lane trench layout](assets/trench-72.svg)

[Five-lane trench data](examples/trench-72.json) · Large, seed 72, rotational symmetry

## Local server

Open [127.0.0.1:8042](http://127.0.0.1:8042/). Choose a size, edit the dimensions or weights, then select **Generate map**. **New seed** generates immediately. GLB, OBJ, metadata, JSON and SVG downloads correspond to the displayed map. Use `--port 8050` if needed. Stop with Ctrl+C.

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

Batch mode uses only count and starting seed. It cycles through all size/profile pairs every 12 requests and both modes every 24, varying lane counts and weights. It reports per-request generation and validation time including retries, excluding file export and browser rendering. A failed request produces a nonzero exit status. See [v0.2.0 results](docs/verification.md). Run `python -m tools.benchmark_models` separately for [3D measurements](docs/verification-0.3.md).

## Scope and releases

Connectivity uses four neighbors. The 3D travel estimate includes elevation changes. The underlying grid checks use uniform cost. Lane checks establish paths within bands, without guaranteeing clearance for a particular player radius. Grid sightlines sample spawn points and gate cells. They cannot establish protection from every viewpoint. Structural acceptance does not measure gameplay balance, navigation in 3D or rendering speed.

Releases follow semantic versioning with annotated `vMAJOR.MINOR.PATCH` Git tags. During 0.x, minor updates may change layout schemas or seed outputs. See [changes](CHANGELOG.md), [roadmap](ROADMAP.md) and the [MIT license](LICENSE).

## Contributing

Fork the repository, create a topic branch from main and add a focused test for each behavior change. Run both test commands above and include the seed and configuration for any layout issue. Open a pull request with the results and a preview for visual changes. Keep the original release directory intact. Only contribute work you can redistribute under the project license.
