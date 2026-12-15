"""Geometry contract, malformed scenes and spatial regressions."""

import json
import unittest
from engine import Config, PRESETS, PROFILES, generate
from engine.geometry import DEFAULT_LIBRARY, Module, Options, build, validate_geometry


class GeometryTests(unittest.TestCase):
    def setUp(self):
        self.layout = generate(17, Config(*PRESETS["small"]))

    def test_all_sizes_profiles(self):
        for size, dimensions in PRESETS.items():
            for profile in PROFILES:
                with self.subTest(size=size, profile=profile):
                    layout = generate(42, Config(*dimensions, profile=profile))
                    scene = build(layout)
                    self.assertTrue(all(scene["checks"].values()), scene["checks"])
                    self.assertEqual(scene["metrics"]["viable_exits"], [3, 3])
                    self.assertEqual(len(scene["lanes"]), 5)
                    self.assertAlmostEqual(*scene["metrics"]["travel_m"].values())
                    self.assertEqual(
                        len(scene["assets"]) + 1, scene["stats"]["objects"]
                    )
                    self.assertEqual(
                        scene["stats"]["vertices"],
                        sum(len(m["vertices"]) for m in scene["meshes"]),
                    )

    def test_repeatable_json_and_asymmetric(self):
        layout = generate(9, Config(48, 36, 4, False, "crater"))
        scene = build(layout)
        self.assertEqual(scene, build(json.loads(json.dumps(layout))))
        self.assertEqual(
            scene["checks"], validate_geometry(layout, json.loads(json.dumps(scene)))
        )
        heights = [p[1] for p in scene["meshes"][0]["vertices"]]
        self.assertNotEqual(heights, heights[::-1])

    def test_resolution_and_grade(self):
        o = Options(resolution=3, elevation=5, max_slope=9, roughness=1)
        scene = build(self.layout, o)
        mesh = scene["meshes"][0]
        self.assertEqual(len(mesh["vertices"]), (45 * 3 + 1) * (31 * 3 + 1))
        self.assertEqual(len(mesh["faces"]), 45 * 31 * 18)
        heights = [p[1] for p in mesh["vertices"]]
        self.assertEqual(heights, heights[::-1])
        self.assertGreater(max(heights), min(heights))
        self.assertLessEqual(scene["metrics"]["max_slope_deg"], 9)
        self.assertTrue(all(scene["checks"].values()))

    def test_relief_controls(self):
        for profile, key in (("trench", "trench_depth"), ("crater", "crater_depth")):
            layout = generate(1, Config(45, 31, profile=profile))
            default = build(layout, Options(roughness=0))
            shallow = build(layout, Options(roughness=0, **{key: 0}))
            self.assertLess(min(y for x, y, z in default["meshes"][0]["vertices"]), 0)
            self.assertGreaterEqual(
                min(y for x, y, z in shallow["meshes"][0]["vertices"]), 0
            )

    def test_budgets_and_clearance(self):
        scene = build(
            self.layout, Options(triangle_budget=1, object_budget=1, player_radius=1.2)
        )
        for k in ("triangle_budget", "object_budget", "movement_clearance"):
            self.assertFalse(scene["checks"][k])

    def test_modular_library_and_complexity(self):
        library = dict(DEFAULT_LIBRARY, Walls=Module("test.wall", "#354650", 4.2))
        scene = build(self.layout, Options(complexity=0), library)
        detail = build(self.layout, Options(complexity=2, structure_density=100))
        self.assertIn("test.wall", {a["asset_id"] for a in scene["assets"]})
        self.assertEqual(scene["meshes"][1]["color"], "#354650")
        self.assertLess(scene["stats"]["triangles"], detail["stats"]["triangles"])
        with self.assertRaises(ValueError):
            build(self.layout, library={})

    def test_malformed_inputs(self):
        for kwargs in (
            dict(resolution=4),
            dict(roughness=float("nan")),
            dict(elevation=float("inf")),
            dict(triangle_budget=True),
            dict(complexity=1.0),
            dict(player_radius=-1),
        ):
            with self.assertRaises(ValueError):
                Options(**kwargs)
        with self.assertRaises(ValueError):
            build({})

    def test_nonfinite_degenerate_index_and_grade(self):
        scene = build(self.layout)
        terrain = scene["meshes"][0]
        face = terrain["faces"][0]
        terrain["faces"][0] = (0, 0, 0)
        self.assertFalse(validate_geometry(self.layout, scene)["nondegenerate"])
        terrain["faces"][0] = (-1, 0, 1)
        self.assertFalse(validate_geometry(self.layout, scene)["valid_indices"])
        terrain["faces"][0] = face
        terrain["vertices"][0] = (-1, 100, -1)
        self.assertFalse(validate_geometry(self.layout, scene)["slopes"])
        terrain["vertices"][0] = (-1, float("nan"), -1)
        self.assertFalse(validate_geometry(self.layout, scene)["finite_vertices"])

    def test_closed_gate_and_blocked_route(self):
        scene = build(self.layout)
        self.layout["walls"].extend(Config(45, 31).gates())
        checks = validate_geometry(self.layout, scene)
        for k in (
            "layout_matches",
            "routes_clear",
            "multiple_exits",
            "spawn_accessible",
        ):
            self.assertFalse(checks[k])

    def test_actual_mesh_overlap(self):
        scene = build(self.layout)
        vertices = scene["meshes"][1]["vertices"]
        vertices[24:48] = vertices[:24]
        checks = validate_geometry(self.layout, scene)
        self.assertFalse(checks["no_solid_intersections"])
        self.assertFalse(checks["module_bounds"])
