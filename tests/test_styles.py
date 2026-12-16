# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from city_generator.core.errors import CityGeneratorError
from city_generator.core.styles import (
    STYLE_ORDER,
    load_builtin_styles,
    resolved_floor_range,
    style_by_id,
    style_from_mapping,
    style_items,
)


class TestBuiltinStyles(unittest.TestCase):
    def test_four_styles_load_in_ui_order(self):
        styles = load_builtin_styles(force=True)
        self.assertEqual(tuple(style.id for style in styles), STYLE_ORDER)
        self.assertEqual(tuple(item[0] for item in style_items()), STYLE_ORDER)

    def test_styles_are_different_rules_not_recolors(self):
        modern = style_by_id("modern")
        european = style_by_id("european")
        industrial = style_by_id("industrial")
        suburban = style_by_id("suburban")
        self.assertEqual(modern.roof, "flat")
        self.assertEqual(european.roof, "hip")
        self.assertIn("gable", european.roof_variants)
        self.assertGreater(european.facade.balcony_probability, modern.facade.balcony_probability)
        self.assertEqual(industrial.facade.balcony_probability, 0.0)
        self.assertGreater(industrial.floor_height, european.floor_height)
        self.assertLessEqual(suburban.floor_max, 2)
        self.assertGreater(suburban.setback, modern.setback)
        self.assertNotEqual(modern.materials["wall"], european.materials["wall"])

    def test_floor_band_uses_the_overlap_or_the_artist_range(self):
        modern = style_by_id("modern")
        suburban = style_by_id("suburban")
        self.assertEqual(resolved_floor_range(2, 6, modern), (3, 6))
        self.assertEqual(resolved_floor_range(2, 6, suburban), (2, 2))
        self.assertEqual(resolved_floor_range(8, 10, suburban), (8, 10))

    def test_bad_window_is_rejected(self):
        modern = {
            "schema_version": 1,
            "id": "broken",
            "label": "Broken",
            "description": "A style used only by the test.",
            "floor_height": 3.3,
            "ground_floor_scale": 1.0,
            "floors": {"min": 2, "max": 4},
            "roof": "flat",
            "footprint": "rectangular",
            "facade": {
                "bay_width": 2.0,
                "pier_width": 0.4,
                "window_width": 1.9,
                "window_height_ratio": 0.5,
                "sill_height": 0.4,
                "recess": 0.1,
                "cornice_height": 0.1,
                "parapet_height": 0.1,
                "balcony_probability": 0.0,
                "balcony_depth": 0.0,
                "entrance_width": 1.2,
                "entrance_height": 2.2,
            },
            "proportions": {"depth_to_width": [0.5, 1.0], "podium_floors": [0, 0]},
            "materials": {
                "wall": [0.5, 0.5, 0.5],
                "trim": [0.8, 0.8, 0.8],
                "glass": [0.2, 0.2, 0.2],
                "roof": [0.3, 0.3, 0.3],
                "metal": [0.4, 0.4, 0.4],
            },
            "density_bias": 0.5,
            "setback": 0.0,
        }
        with self.assertRaises(CityGeneratorError) as caught:
            style_from_mapping(modern)
        self.assertIn("window", str(caught.exception))
