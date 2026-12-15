import unittest
import copy
from generator import generate, validate, PROFILES, W, H

class LayoutTests(unittest.TestCase):
    def test_batch(self):
        for profile in PROFILES:
            for seed in range(30):
                with self.subTest(profile=profile,seed=seed):
                    self.assertTrue(all(validate(generate(seed,profile)).values()))
    def test_reproducible(self):
        for p in PROFILES:
            self.assertEqual(generate(42,p),generate(42,p))
    def test_seed_changes_layout(self):
        for p in PROFILES:
            self.assertNotEqual(generate(1,p)['walls'],generate(2,p)['walls'])
    def test_blocked_lane(self):
        m=generate(42,'obstacle'); m['walls'] += [(30,y) for y in range(5,14)]
        self.assertFalse(validate(m)['three_separate_lane_bands'])
    def test_boundary_break(self):
        m=generate(42,'obstacle'); m['walls'].remove((0,0))
        self.assertFalse(validate(m)['boundary_closed'])
        self.assertFalse(validate(m)['rotational_symmetry'])
    def test_removed_spawn_baffle(self):
        m=generate(42,'obstacle'); m['walls']=[p for p in m['walls'] if not(p[0]==5 and 14<=p[1]<=26)]
        self.assertFalse(validate(m)['spawn_exit_center_sightlines_blocked'])
    def test_disconnected_walkable(self):
        m=generate(42,'obstacle'); m['walls'] += [(2,20),(4,20),(3,19),(3,21)]
        self.assertFalse(validate(m)['all_walkable_connected'])
    def test_profile_elevation(self):
        self.assertEqual(min(map(min,generate(42,'obstacle')['height'])),0)
        self.assertEqual(min(map(min,generate(42,'trench')['height'])),-2)
        self.assertLess(min(map(min,generate(42,'crater')['height'])),0)
    def test_unsupported_profile(self):
        with self.assertRaises(ValueError): generate(42,'urban')
if __name__=='__main__': unittest.main()
