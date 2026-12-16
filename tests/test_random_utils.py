# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from city_generator.core.errors import CityGeneratorError
from city_generator.core.random_utils import (
    LockedSeed,
    SeedSet,
    Stream,
    derive_seed,
    new_global_seed,
    resolve_variation,
)


class TestDeriveSeed(unittest.TestCase):
    def test_pinned_streams_for_seed_one(self):
        seeds = SeedSet.from_global(1, "0.1.0")
        self.assertEqual(seeds.global_seed, 1)
        self.assertEqual(derive_seed("city_generator", "0.1.0", 1), 13531186788863345732)
        self.assertEqual(seeds.layout_seed, 16936419339632023135)
        self.assertEqual(seeds.building_seed, 12978186229363500005)
        self.assertEqual(seeds.detail_seed, 3839195359429761707)

    def test_part_boundaries_do_not_collide(self):
        self.assertNotEqual(derive_seed("ab", "c"), derive_seed("a", "bc"))

    def test_version_changes_every_stream(self):
        current = SeedSet.from_global(1, "0.1.0")
        newer = SeedSet.from_global(1, "0.1.1")
        self.assertNotEqual(current.layout_seed, newer.layout_seed)
        self.assertNotEqual(current.building_seed, newer.building_seed)
        self.assertNotEqual(current.detail_seed, newer.detail_seed)

    def test_same_inputs_repeat(self):
        self.assertEqual(SeedSet.from_global(7), SeedSet.from_global(7))


class TestStream(unittest.TestCase):
    def test_fork_does_not_advance_parent(self):
        parent = Stream(1)
        first = parent.random()
        child = parent.fork("building", 4)
        second = parent.random()

        replay = Stream(1)
        self.assertEqual(first, replay.random())
        self.assertEqual(second, replay.random())
        self.assertEqual(child.seed, Stream(1).fork("building", 4).seed)
        self.assertNotEqual(child.seed, parent.seed)

    def test_fork_keys_differ(self):
        parent = Stream(3)
        self.assertNotEqual(parent.fork("a").seed, parent.fork("b").seed)

    def test_does_not_touch_global_random_state(self):
        random.seed(1234)
        expected = [random.random() for _ in range(3)]
        random.seed(1234)
        stream = Stream(5)
        stream.random()
        stream.fork("x").choice(("a", "b", "c"))
        stream.randint(0, 10)
        self.assertEqual([random.random() for _ in range(3)], expected)

    def test_choice_rejects_an_empty_set(self):
        with self.assertRaises(CityGeneratorError):
            Stream(1).choice(())

    def test_new_global_seed_fits_the_ui_range(self):
        values = {new_global_seed() for _ in range(20)}
        self.assertGreater(len(values), 1)
        for value in values:
            self.assertGreaterEqual(value, 0)
            self.assertLessEqual(value, 2**31 - 1)


class TestLockedSeed(unittest.TestCase):
    def test_locked_seed_survives_a_new_parent(self):
        locked = LockedSeed(seed=42, locked=True)
        resolved = resolve_variation(locked, Stream(9), "parcel", 3)
        self.assertEqual(resolved, locked)

    def test_unlocked_seed_follows_the_key(self):
        parent = Stream(3)
        resolved = resolve_variation(LockedSeed(1, locked=False), parent, "parcel", 3)
        self.assertEqual(resolved.seed, parent.fork("parcel", 3).seed)
        self.assertFalse(resolved.locked)

    def test_missing_seed_is_derived(self):
        parent = Stream(3)
        resolved = resolve_variation(None, parent, "parcel", 3)
        self.assertEqual(resolved.seed, parent.fork("parcel", 3).seed)
