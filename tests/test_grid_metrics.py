# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

import sys
import unittest
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from city_generator.core.errors import CityGeneratorError
from city_generator.core.grid_metrics import (
    block_spans,
    carriageway_interval,
    intersection_points,
    plan_grid,
    road_centers,
)
from city_generator.core.spec import default_city_spec


def _overlaps(left, right) -> bool:
    return left[0] < right[1] and right[0] < left[1]


class TestGridPlan(unittest.TestCase):
    def test_default_city_is_two_by_two(self):
        plan = plan_grid(default_city_spec())
        self.assertEqual((plan.count_x, plan.count_y), (2, 2))
        self.assertAlmostEqual(plan.corridor, 12.0)
        self.assertAlmostEqual(plan.extent_x, 100.0)
        self.assertAlmostEqual(plan.extent_y, 116.0)
        self.assertLessEqual(plan.extent_x, default_city_spec().city_width)
        self.assertLessEqual(plan.extent_y, default_city_spec().city_length)

    def test_block_variation_does_not_move_the_grid(self):
        base = default_city_spec()
        calm = plan_grid(replace(base, block_variation=0.0))
        wild = plan_grid(replace(base, block_variation=1.0))
        self.assertEqual(calm, wild)

    def test_exact_one_block_fit(self):
        spec = replace(default_city_spec(), city_width=56.0, city_length=64.0)
        plan = plan_grid(spec)
        self.assertEqual((plan.count_x, plan.count_y), (1, 1))
        self.assertAlmostEqual(plan.extent_x, 56.0)
        self.assertAlmostEqual(plan.extent_y, 64.0)

    def test_city_smaller_than_one_block_explains_the_axis(self):
        spec = replace(default_city_spec(), city_width=55.0)
        with self.assertRaises(CityGeneratorError) as caught:
            plan_grid(spec)
        self.assertIn("Width needs at least 56 m", str(caught.exception))
        self.assertIn("Too small for one block", str(caught.exception))

    def test_radial_is_rejected(self):
        spec = replace(default_city_spec(), layout_type="radial")
        with self.assertRaises(CityGeneratorError) as caught:
            plan_grid(spec)
        self.assertIn("plan_grid measures grid layouts only", str(caught.exception))

    def test_default_centerlines_and_blocks_do_not_overlap(self):
        plan = plan_grid(default_city_spec())
        xs = road_centers(plan.count_x, plan.pitch_x, plan.sidewalk_width, plan.road_width)
        self.assertEqual(xs, (6.0, 50.0, 94.0))
        spans = block_spans(plan.count_x, plan.pitch_x, plan.corridor, plan.block_width)
        self.assertEqual(spans, ((12.0, 44.0), (56.0, 88.0)))
        roads = [carriageway_interval(center, plan.road_width) for center in xs]
        for span in spans:
            for road in roads:
                self.assertFalse(_overlaps(span, road))
        self.assertAlmostEqual(xs[-1] + plan.road_width / 2.0 + plan.sidewalk_width, plan.extent_x)
        points = intersection_points(plan)
        self.assertEqual(len(points), 9)
        self.assertEqual(points[0], (6.0, 6.0))

    def test_invariants_hold_for_several_sizes(self):
        cases = (
            (120.0, 140.0, 32.0, 40.0, 8.0, 2.0),
            (56.0, 64.0, 32.0, 40.0, 8.0, 2.0),
            (200.0, 180.0, 20.0, 24.0, 6.0, 1.5),
            (90.0, 90.0, 30.0, 30.0, 10.0, 0.0),
        )
        for width, length, block_w, block_l, road, sidewalk in cases:
            spec = replace(
                default_city_spec(),
                city_width=width,
                city_length=length,
                block_width=block_w,
                block_length=block_l,
                road_width=road,
                sidewalk_width=sidewalk,
            )
            plan = plan_grid(spec)
            self._assert_separated(plan)

    def _assert_separated(self, plan):
        xs = road_centers(plan.count_x, plan.pitch_x, plan.sidewalk_width, plan.road_width)
        ys = road_centers(plan.count_y, plan.pitch_y, plan.sidewalk_width, plan.road_width)
        x_spans = block_spans(plan.count_x, plan.pitch_x, plan.corridor, plan.block_width)
        y_spans = block_spans(plan.count_y, plan.pitch_y, plan.corridor, plan.block_length)
        x_roads = [carriageway_interval(center, plan.road_width) for center in xs]
        y_roads = [carriageway_interval(center, plan.road_width) for center in ys]
        self.assertEqual(len(xs), plan.count_x + 1)
        self.assertEqual(len(x_spans), plan.count_x)
        for span in x_spans:
            self.assertGreaterEqual(span[0], 0.0)
            self.assertLessEqual(span[1], plan.extent_x + 1e-6)
            for road in x_roads:
                self.assertFalse(_overlaps(span, road))
        for span in y_spans:
            for road in y_roads:
                self.assertFalse(_overlaps(span, road))
        self.assertAlmostEqual(xs[0] - plan.road_width / 2.0 - plan.sidewalk_width, 0.0)
        self.assertAlmostEqual(ys[-1] + plan.road_width / 2.0 + plan.sidewalk_width, plan.extent_y)
        self.assertEqual(len(intersection_points(plan)), (plan.count_x + 1) * (plan.count_y + 1))
