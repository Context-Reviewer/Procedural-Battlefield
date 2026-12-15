# v0.3.0 verification

## Correctness and reproducibility

Windows CPython 3.10.11, 3.11.9, 3.12.0 and 3.13.14 each passed 35 tests. Nine original tests and eleven v0.2.0 tests run alongside ten geometry and five model/API tests. [Linux CI](https://github.com/Context-Reviewer/Procedural-Battlefield/actions/runs/49619038293) passed all four minor versions.

The medium trench, seed 72, default options produced identical GLB bytes on all four Windows interpreters. Its SHA-256 was `bd3e503e57422033353397708c9f7f61001e1a136949987fd0bb87f5da7b4ede`. Preserve both layout and model metadata for replay.

A separate run built 120 meshes from accepted layouts with seeds 42–161. It used the size/profile/mode cycle from engine.batch, drawing lane counts and then the four layout weights from Random(1337). All 120 passed geometry checks. This measures acceptance after layout generation. It excludes any rejected 2D attempts. Tests cover budget violations, obstructions, nonfinite data, bad triangles and overlapping solids.

## Performance and interoperability

Run `python -m tools.benchmark_models` for the twelve seed-42 fixtures. See [observed values per model](models.json). Timings are single observations on Windows CPython 3.13.14. Build includes geometric and spatial checks on an existing layout. Encoders exclude disk writes, layout generation, metadata and loading.

| Across 12 models | Minimum | Maximum |
|---|---:|---:|
| Vertices | 4,352 | 25,596 |
| Triangles | 4,230 | 27,882 |
| Logical objects | 121 | 637 |
| Materials | 5 | 5 |
| Estimated raw geometry bytes | 155,208 | 948,888 |
| Build (ms) | 10.49 | 78.04 |
| GLB encode (ms) | 3.98 | 25.14 |
| OBJ encode (ms) | 6.56 | 44.99 |
| GLB bytes | 134,056 | 785,868 |
| OBJ plus MTL bytes | 315,722 | 2,195,267 |

Khronos glTF Validator 2.0.0-dev.3.10 returned zero warnings and zero errors for all twelve GLBs and the seed-72 sample. Trimesh 5.2.5 independently loaded all thirteen GLB/OBJ pairs with processing disabled. Tests compared triangle counts, material group counts, positive face areas, winding consistency and matching bounds.

## Browser checks

Chromium 145 with ANGLE SwiftShader displayed the exported binary, the 2D layout and the camera modes. Smoke tests exercised regeneration, terrain resolution, visibility, ground movement, mobile layout and all five downloads. The [Pages viewer](https://context-reviewer.github.io/Procedural-Battlefield/) loaded seed 72 with 7,354 triangles.

On the medium obstacle map, seed 42, a 1,073 × 588 canvas handled 60 alternating zoom updates over 1.0005 seconds after warmup. Median frame interval was 16.7 ms. This measures short animation-frame scheduling on a software renderer. A graphics context loss occurred during an early test. Shadow resolution was reduced and redraw on restoration added. The retest passed. Sustained performance on lower-end devices remains unverified.

## Dependencies and limits

The Python engine, tests and local HTTP service use the standard library. The viewer includes Three.js 0.180.0, OrbitControls and GLTFLoader under MIT. [Bundle notice and rebuild instructions](../studio/three-vendor.js) include the license. esbuild 0.25.9 (MIT) is needed only to refresh the bundle. Optional external checks used Khronos glTF Validator (Apache-2.0), Trimesh (MIT), NumPy (BSD-3-Clause) and Playwright (Apache-2.0) with Chromium. These tools are excluded from the distribution.

The geometry validator assumes height fields and axis-aligned solids. Collision components, native gameplay markers, navigation meshes and gameplay rules must be authored separately in the destination tool. Approval requires human review and playtesting.
