# Geometry and environmental asset libraries

The public generator ships original procedural placeholder geometry. No game client, editor, bundled game model or texture is needed.

```python
from engine import Config, generate
from engine.geometry import DEFAULT_LIBRARY, Module, Options, build, validate_geometry

layout = generate(72, Config(93, 61, lanes=5, profile="trench"))
library = dict(DEFAULT_LIBRARY)
library["Walls"] = Module("sample.stone", "#858277", height=3.6)
scene = build(layout, Options(resolution=2, max_slope=30), library)
print(scene["stats"], scene["metrics"])
assert all(validate_geometry(layout, scene).values())
```

## Scene contract

One unit is one meter in a right-handed, Y-up world. Layout cell (x, row) maps to (2x, surface height, 2row). Cell (0, 0) is centered at the origin in XZ. The ground extends one meter beyond the outer cell centers. Each entry of `meshes` has a name, hex sRGB base color, XYZ vertices and zero-based triangle faces with counterclockwise front winding. The first mesh is Terrain. It shares vertices across adjacent triangles. Solid modules are batched by role, with four independent vertices per face for hard edges.

`spawns` contains XYZ points by team. `lanes` contains primary centerlines ordered by row, followed by the connecting paths. These markers sample triangle heights. They are metadata for overlays. Importers must create any native gameplay entities or collision required by their target.

`assets` records each module's integer placement id, library asset_id, mesh role, first_vertex, bounds, source and license. The 24 vertices starting at first_vertex belong to that placement. Bounds are [minimum X, minimum Y, minimum Z, maximum X, maximum Y, maximum Z]. Modules are axis aligned. Their centers and sizes follow from the midpoint and difference of the bounds. Store a copy of any custom library alongside its seed, layout config, geometry options and engine version for regeneration.

## Controls

| Option | Default | Range and effect |
|---|---:|---|
| resolution | 1 | 1–3 subdivisions per cell edge. Terrain triangles equal 2 × width × height × resolution². |
| roughness | 0.12 | 0–1 m of seeded variation before elevation scaling |
| elevation | 1 | 0–5 multiplier on all relief. Zero or a zero layout terrain weight flattens the surface. |
| max_slope | 35 | 1–70 degrees, constrained on every terrain triangle |
| trench_depth / trench_width | 1.6 / 4 | 0–6 m reference depth and 2–10 m floor width along reserved centerlines |
| crater_depth / crater_diameter | 2.4 / 18 | 0–10 m reference depth and 4–60 m opening diameter around local minima of the layout height field |
| cover_height | 1.3 | 0.3–5 m for the default barricade |
| structure_density | 50 | 0–100% chance of a full-height obstacle and of additional wall or obstacle detailing. Layout obstacle weight controls occupied area. |
| complexity | 1 | 0–2 cap tiers on detailed modules |
| triangle_budget / object_budget | 250000 / 10000 | 1–2000000 triangles and 1–100000 objects, including the ground |
| player_radius | 0.4 | 0.1–1.5 m circular footprint for movement checks |

Hills follow positive layout annotations. Trenches and craters use the magnitude of the source annotations to scale depths. Sloping banks and raised rims blend into the surrounding surface. Bilinear reconstruction, overlapping features and grade limits can change final depths and widths. The grade limiter bounds each orthogonal height difference by the grid spacing times tan(max_slope) / √2. This conservative bound protects both triangles of a grid square.

## Library interface

Pass a mapping of the four role names below to immutable `Module(identifier, color, height, inset=0, source="Procedural Battlefield", license="MIT")` records. Use distinct identifiers, a six-digit hex color, a positive height up to 20 m and horizontal inset from zero to less than 0.5 m per side. For external sources, explicitly supply the actual source and rights information. A library supplies parameterized box modules in this release. Additional mesh types would need corresponding collision and placement adapters.

| Required role | Default identifier | Placement and purpose |
|---|---|---|
| Walls | fort.wall | Continuous perimeter and fortified spawn shell, 3.2 m |
| Barricades | field.barricade | Cover cells. Module height multiplies cover_height. |
| Structures | industrial.block | Obstacle plots, 3.8 m or 55% of that height for lower modules |
| Trim | module.cap | Stacked 0.32 m caps within existing footprints |

All default modules use a single solid material, no textures and 12 triangles per placement. Wall, barricade and structure footprints are treated as solid in the grid. Their visual obstruction depends on the view height. Caps add no new footprint. Adjacent occupied cells can merge into runs of up to four cells per axis. Foundations extend 0.1 m below the local minimum to seal sloped ground.

### Catalog interchange specification

Maintain one record per distinct asset and variant. Use a stable namespaced identifier as the key. For each property, record a value, a provenance label (`observed`, `calculated`, `inferred` or `unknown`) and an evidence reference. Use null and unknown for missing evidence. Dimensions must identify their unit and coordinate basis. A minimal property may look like `{"value":12,"provenance":"calculated","evidence":"six quads, two triangles each"}`.

| Property group | Fields |
|---|---|
| Identity | identifier, display name, category, subcategory, revision |
| Transform | dimensions in meters, local bounding box, pivot, up axis, forward axis, orientation and scale |
| Cost | vertex and triangle counts, material slots, texture maps and sizes |
| Behavior | collision shape, movement obstruction, visibility obstruction, traversability and clearance |
| Placement | surface requirements, slope limit, overlap rules, supported profiles and intended function |
| Rights | source, creator, license, redistribution status and evidence |

A catalog describes candidates for library adapters. Unknown rights or collision behavior require review before distribution or gameplay use. Keep restricted source material and catalogs outside the public project.

## Validation and curation

The builder rejects invalid layouts. Geometry, movement and budget checks return booleans under `checks`. Inspect failures before accepting a candidate. Budgets flag excess cost after generation and do not truncate geometry. `stats.bytes` estimates raw buffers with three float32 position values, three float32 normal values per vertex and three uint32 indices per triangle. Python objects, textures, browser allocations and graphics driver overhead are excluded.

- Mesh checks cover finite vertices, triangle indices, degeneracy, terrain winding, regular grid topology and grade. Solid tests recompute axis-aligned bounds from mesh vertices, compare occupancy to the layout and reject positive-volume overlaps. Shared faces and the intentional terrain contact of foundations are allowed.
- Movement uses four-neighbor grid paths and conservative cell-square obstacles. It checks reserved routes, connected space, reachable spawn points and at least two accessible gate bands per team. It does not simulate jumping, overhangs, continuous character physics or native navigation.
- Travel compares shortest elevation-adjusted grid distances from each team's nearest spawn to midfield in the central lane or central pair of lanes. A ratio above 1.6 is flagged. With at least 16 cover cells, either map half having under 10% of the total is flagged. These thresholds only screen for gross differences.

Use human inspection and playtesting to assess sightlines, fairness and gameplay. A successful geometry check cannot establish those properties.
