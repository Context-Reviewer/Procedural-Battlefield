import json
import unittest
from unittest.mock import patch
from xml.etree import ElementTree
from engine import Config, PRESETS, PROFILES, generate, validate
from engine.export import svg
from engine.batch import batch


class LayoutTests(unittest.TestCase):
    def test_presets_and_exits(self):
        for w, h in PRESETS.values():
            for profile in PROFILES:
                n = 1 + (h - 13) // 7
                m = generate(7, Config(w, h, n, profile=profile))
                walls = set(m["walls"])
                for x in (8, w - 9):
                    openings = [
                        y
                        for y in range(4, h - 4)
                        if (x, y) not in walls and (x, y - 1) in walls
                    ]
                    self.assertEqual(len(openings), n)
                self.assertTrue(all(validate(json.loads(json.dumps(m))).values()))

    def test_custom_even(self):
        for n in (3, 4, 5):
            c = Config(70, 48, n)
            m = generate(-1, c)
            self.assertEqual(m, generate(-1, c))
            self.assertEqual(set(map(c.rotate, m["walls"])), set(m["walls"]))
            self.assertEqual(ElementTree.fromstring(svg(m)).get("viewBox"), "0 0 70 48")

    def test_asymmetric(self):
        c = Config(symmetric=False)
        m = generate(9, c)
        self.assertNotEqual(set(map(c.rotate, m["walls"])), set(m["walls"]))
        m["config"]["symmetric"] = True
        self.assertFalse(validate(m)["symmetry_mode"])

    def test_weights(self):
        empty = generate(4, Config(cover=0, obstacles=0, terrain=0))
        self.assertFalse(
            empty["cover"] or empty["obstacles"] or any(map(any, empty["height"]))
        )
        low, high = (
            generate(4, Config(cover=k, obstacles=k, terrain=k)) for k in (20, 90)
        )
        for key in ("cover", "obstacles"):
            self.assertLess(len(low[key]), len(high[key]))
        self.assertLess(max(map(max, low["height"])), max(map(max, high["height"])))
        for profile in PROFILES:
            a, b = (
                generate(4, Config(profile=profile, environment=k)) for k in (0, 100)
            )
            self.assertNotEqual(a["height"], b["height"])

    def test_dense_layout_retains_both_object_types(self):
        c = Config(lanes=5, cover=100, obstacles=100, environment=100)
        for seed in range(15):
            m = generate(seed, c)
            self.assertGreaterEqual(len(m["cover"]), 40)
            self.assertTrue(m["obstacles"])

    def test_fort_variation_and_damage(self):
        forts = {tuple(p for p in generate(i)["walls"] if p[0] <= 8) for i in range(8)}
        self.assertGreater(len(forts), 1)
        m = generate()
        m["walls"] = [(x, y) for x, y in m["walls"] if x not in (5, 6) or y in (0, 40)]
        self.assertFalse(validate(m)["protected_exits"])

    def test_route_damage(self):
        m = generate(8, Config(lanes=5, symmetric=False))
        m["walls"].extend((30, y) for y in range(4, 9))
        m["crosslinks"] = []
        checks = validate(m)
        for key in ("reserved_routes_clear", "lane_bands", "crosslinks_clear"):
            self.assertFalse(checks[key])

    def test_schema_and_budget(self):
        m = generate()
        m["config"]["cover"] = 0
        self.assertFalse(validate(m)["density_budgets"])
        m["height"].pop()
        self.assertFalse(validate(m)["dimensions"])
        self.assertFalse(all(validate({}).values()))

    def test_invalid_parameters(self):
        for kw in (
            dict(width=40),
            dict(height=162),
            dict(lanes=2),
            dict(lanes=6),
            dict(terrain=-1),
            dict(environment=101),
            dict(cover=True),
            dict(obstacles=0.1),
            dict(profile="unknown"),
        ):
            with self.assertRaises(ValueError):
                Config(**kw)
        with self.assertRaises(ValueError):
            batch(0)

    def test_batch_metrics(self):
        result = batch(24)
        self.assertEqual(result["accepted"], 24)
        self.assertEqual(result["attempts"], 24 + result["rejected"])
        self.assertGreater(result["mean_ms"], 0)

    def test_rejection_accounting(self):
        with patch("engine.generation.validate", return_value={"lane_bands": False}):
            result = batch(1)
        self.assertEqual(result["exhausted"], 1)
        self.assertEqual(result["failed_checks"], {"lane_bands": 50})
        self.assertEqual(result["rejection_pct"], 100)
