# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

import sys
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from city_generator.core.preview import corridor_line, floor_band_line, preview_city, wrap_text
from city_generator.core.scene_layout import CHILDREN, PREFERRED_NAMES, ClearReport, all_roles
from city_generator.core.spec import default_city_spec, spec_from_settings
from city_generator.core.styles import STYLE_ORDER, style_by_id
from city_generator.core.version import ADDON_VERSION


class TestPreview(unittest.TestCase):
    def setUp(self):
        self.styles = STYLE_ORDER

    def test_default_summary(self):
        spec = default_city_spec()
        preview = preview_city(spec, self.styles)
        self.assertEqual(
            preview.summary_lines(spec),
            (
                "Grid plan: 2 x 2 blocks",
                "Uses 100 x 116 m of 120 x 140 m",
            ),
        )
        self.assertEqual(preview.issues, ())
        self.assertEqual(
            corridor_line(spec),
            "Corridor 12 m. Road 8 m, sidewalks 2 m each.",
        )
        self.assertTrue(all(len(line) <= 32 for line in wrap_text(corridor_line(spec))))
        self.assertEqual(floor_band_line(spec, style_by_id("modern")), "Modern: 3-6 floors")

    def test_small_city_is_an_issue_and_hides_the_summary(self):
        spec = replace(default_city_spec(), city_width=20.0)
        preview = preview_city(spec, self.styles)
        self.assertEqual(preview.summary_lines(spec), ())
        self.assertTrue(any("Too small for one block" in issue for issue in preview.issues))
        for issue in preview.issues:
            lines = wrap_text(issue)
            self.assertTrue(lines)
            self.assertTrue(all(len(line) <= 32 for line in lines))
            self.assertEqual(" ".join(lines), " ".join(issue.split()))

    def test_density_without_a_building_type_is_an_issue(self):
        spec = replace(default_city_spec(), building_types=(), density=0.5)
        preview = preview_city(spec, self.styles)
        self.assertTrue(any("building type" in issue for issue in preview.issues))
        empty = replace(spec, density=0.0)
        self.assertFalse(any("building type" in issue for issue in preview_city(empty, self.styles).issues))

    def test_settings_adapter_reads_the_same_fields(self):
        settings = SimpleNamespace(
            layout_type="grid",
            city_width=120.0,
            city_length=140.0,
            block_width=32.0,
            block_length=40.0,
            road_width=8.0,
            sidewalk_width=2.0,
            lane_count=2,
            block_variation=0.15,
            density=0.75,
            use_residential=True,
            use_commercial=False,
            use_office=True,
            min_floors=2,
            max_floors=6,
            floor_height=3.2,
            building_variation=0.5,
            style_id="european",
            quality="final",
            geometry_detail="high",
            use_instancing=False,
            place_trees=False,
            place_lights=True,
            place_furniture=True,
            road_markings=False,
            build_intersections=True,
            global_seed=9,
        )
        spec = spec_from_settings(settings)
        self.assertEqual(spec.building_types, ("residential", "office"))
        self.assertEqual(spec.style_id, "european")
        self.assertEqual(spec.quality, "final")
        self.assertFalse(spec.use_instancing)


class TestSceneContract(unittest.TestCase):
    def test_collection_map_matches_the_documented_tree(self):
        self.assertEqual(PREFERRED_NAMES["root"], "City_Generated")
        self.assertEqual(
            CHILDREN["root"],
            ("infrastructure", "blocks", "buildings", "vegetation", "street_props"),
        )
        self.assertEqual(CHILDREN["infrastructure"], ("roads", "sidewalks", "intersections"))
        self.assertEqual(
            CHILDREN["buildings"],
            ("residential", "commercial", "office", "industrial", "mixed_use"),
        )
        self.assertEqual(len(all_roles()), len(PREFERRED_NAMES))
        self.assertEqual(set(all_roles()), set(PREFERRED_NAMES))

    def test_clear_message_pluralizes(self):
        self.assertEqual(ClearReport(0, 0, 0, 0).message(), "No generated city in this scene")
        self.assertEqual(
            ClearReport(1, 1, 0, 0).message(),
            "Removed 1 collection and 1 object",
        )
        self.assertEqual(
            ClearReport(2, 3, 1, 1).message(),
            "Removed 3 collections and 2 objects. Kept 1 user object and 1 user collection",
        )


class TestPackageMetadata(unittest.TestCase):
    def test_manifest_matches_the_addon_version(self):
        import tomllib

        manifest = tomllib.loads((ROOT / "city_generator" / "blender_manifest.toml").read_text(encoding="utf-8"))
        self.assertEqual(manifest["version"], ADDON_VERSION)
        self.assertEqual(manifest["id"], "city_generator")
        self.assertEqual(manifest["schema_version"], "1.0.0")
        self.assertEqual(manifest["type"], "add-on")
        self.assertEqual(manifest["blender_version_min"], "4.5.0")
        self.assertEqual(manifest["license"], ["SPDX:GPL-3.0-or-later"])
        self.assertNotRegex(manifest["tagline"], r"[.!?]$")
        self.assertIn("3D View", manifest["tags"])

    def test_importing_the_package_does_not_import_bpy(self):
        if "bpy" in sys.modules:
            self.skipTest("bpy is already loaded")
        import city_generator

        self.assertTrue(callable(city_generator.register))
        self.assertNotIn("bpy", sys.modules)
