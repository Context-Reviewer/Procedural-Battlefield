# Procedural Battlefield Engine v0.1.0

A standalone Python standard-library layout experiment. No SkillWarz files, game connection, Unity installation or external assets required. This is not a finished game map generator.

## Run (PowerShell)

Extract the ZIP, open PowerShell in its directory, then:

```powershell
python generator.py --profile trench --seed 42
python generator.py --profile crater --seed 128
python generator.py --profile obstacle --seed 321
python -m unittest -v
Start-Process .\preview.html
```

Generated JSON and SVG go to `output` by default. `--out` changes the folder. Open the SVG in a browser to inspect it. The preview gallery works offline.

## Model

61×41 grid, two meters per cell, rotational symmetry, three reserved lane corridors, two transverse crosslinks, mirrored fortified spawns, solid cover cells, optional integer elevation grid. Generation retries a failed candidate up to 50 times, then raises an error. Identical seed/profile and engine version give reproducible results in the tested runtime. JSON retains the seed, attempt, wall and cover coordinates, route cells, spawn coordinates, elevations and checks.

## Verification scope

The grid validator checks closed boundaries, symmetry, all walkable cells connected, three separate lane bands, six reachable fortress exit centers, clear reserved routes and crosslinks, cover-cell budget, and blocked straight grid sightlines between opposing spawn points and between each spawn and its own fortress exit centers. It does not establish protection from every possible firing position. Heights are visual/data annotations, not collision or navigation constraints. The map is deliberately fixed-size and symmetric, and fortress geometry is fixed. No actual asset geometry, physics, slope, lighting, navigation mesh, bot behavior, FPS or multiplayer tests are performed. Performance measurements apply only to the Python layout generation and validation in the test environment. Competitive balance remains untested.

## Files

- `generator.py`: generation, validation and export
- `test_generator.py`: regression suite (90 seed/profile cases in batch test)
- `test-results.txt`, `batch-results.json`: recorded test output
- `preview.html`: nine example layouts
- `examples/`: corresponding machine-readable layouts
