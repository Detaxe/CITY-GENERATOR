# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

import sys
import unittest
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from city_generator.core.building_plan import plan_buildings
from city_generator.core.district import build_district
from city_generator.core.errors import CityGeneratorError
from city_generator.core.facade_mesh import building_draft
from city_generator.core.features import mesh_features
from city_generator.core.geometry import Rect, overlap_area, point_in_polygon
from city_generator.core.presets import dumps, loads, preset_from_spec, spec_from_preset
from city_generator.core.prop_plan import plan_props
from city_generator.core.random_utils import SeedSet
from city_generator.core.spec import default_city_spec
from city_generator.core.styles import STYLE_ORDER


def _rects(surfaces, kinds):
    rects = []
    for poly in surfaces:
        if poly.kind not in kinds or len(poly.points) != 4:
            continue
        xs = [point[0] for point in poly.points]
        ys = [point[1] for point in poly.points]
        rects.append(Rect(min(xs), min(ys), max(xs), max(ys), poly.kind))
    return rects


class TestDistrict(unittest.TestCase):
    def test_grid_streets_meet_without_overlapping(self):
        spec = default_city_spec()
        district = build_district(spec, SeedSet.from_global(spec.global_seed).layout_seed)
        self.assertEqual(district.summary[0], "Grid plan: 2 x 2 blocks")
        self.assertIn("alley", district.summary[2])
        roads = _rects(district.surfaces, {"main", "secondary", "local", "alley", "junction"})
        sidewalks = _rects(district.surfaces, {"sidewalk"})
        self.assertTrue(roads)
        self.assertTrue(sidewalks)
        for index, rect in enumerate(roads):
            for other in roads[index + 1 :]:
                self.assertEqual(overlap_area(rect, other), 0.0)
        for index, rect in enumerate(sidewalks):
            for other in sidewalks[index + 1 :]:
                self.assertEqual(overlap_area(rect, other), 0.0)
        for sidewalk in sidewalks:
            for road in roads:
                self.assertLessEqual(overlap_area(sidewalk, road), 0.05)
        for parcel in district.parcels:
            xs = [point[0] for point in parcel.polygon]
            ys = [point[1] for point in parcel.polygon]
            footprint = Rect(min(xs), min(ys), max(xs), max(ys), "lot")
            for road in roads:
                self.assertLessEqual(overlap_area(footprint, road), 0.05)

    def test_same_layout_seed_repeats_and_building_seed_does_not_move_lots(self):
        spec = default_city_spec()
        seeds = SeedSet.from_global(4)
        first = build_district(spec, seeds.layout_seed)
        second = build_district(spec, seeds.layout_seed)
        self.assertEqual(
            tuple((parcel.id, parcel.center, parcel.polygon) for parcel in first.parcels),
            tuple((parcel.id, parcel.center, parcel.polygon) for parcel in second.parcels),
        )
        one = plan_buildings(spec, first, seeds.building_seed)
        other = plan_buildings(spec, first, SeedSet.from_global(5).building_seed)
        self.assertEqual(
            tuple(parcel.center for parcel in first.parcels),
            tuple(parcel.center for parcel in second.parcels),
        )
        self.assertNotEqual(
            tuple((plan.parcel_id, plan.kind, plan.floors, round(plan.width, 3)) for plan in one.buildings),
            tuple((plan.parcel_id, plan.kind, plan.floors, round(plan.width, 3)) for plan in other.buildings),
        )

    def test_buildings_stay_inside_parcels(self):
        spec = default_city_spec()
        seeds = SeedSet.from_global(spec.global_seed)
        district = build_district(spec, seeds.layout_seed)
        built = plan_buildings(spec, district, seeds.building_seed)
        self.assertGreaterEqual(len(built.buildings), 4)
        kinds = {plan.kind for plan in built.buildings}
        self.assertGreaterEqual(len(kinds), 3)
        by_id = {parcel.id: parcel for parcel in district.parcels}
        for plan in built.buildings:
            parcel = by_id[plan.parcel_id]
            for x, y in plan.corners:
                self.assertTrue(point_in_polygon(x, y, parcel.polygon, eps=0.08))
        self.assertEqual(built.use_of(district.parking_id), "parking")

    def test_styles_change_the_architecture(self):
        spec = default_city_spec()
        district = build_district(spec, SeedSet.from_global(spec.global_seed).layout_seed)
        seed = SeedSet.from_global(spec.global_seed).building_seed
        roofs = {}
        for style_id in STYLE_ORDER:
            styled = replace(spec, style_id=style_id)
            built = plan_buildings(styled, district, seed)
            roofs[style_id] = {plan.roof for plan in built.buildings}
            self.assertTrue(built.buildings)
            self.assertTrue(all(plan.style_id == style_id for plan in built.buildings))
        self.assertEqual(roofs["modern"], {"flat"})
        self.assertTrue(roofs["european"] <= {"hip", "gable"})
        self.assertEqual(roofs["industrial"], {"shed"})
        self.assertTrue(roofs["suburban"] <= {"gable", "hip"})
        self.assertNotEqual(roofs["modern"], roofs["industrial"])

    def test_radial_buildings_stay_in_their_wedges(self):
        spec = replace(
            default_city_spec(),
            layout_type="radial",
            city_width=240.0,
            city_length=240.0,
            block_width=36.0,
            block_length=28.0,
        )
        district = build_district(spec, SeedSet.from_global(2).layout_seed)
        self.assertIn("Radial", district.summary[0])
        self.assertGreaterEqual(district.block_count, 6)
        built = plan_buildings(spec, district, SeedSet.from_global(2).building_seed)
        self.assertGreaterEqual(len(built.buildings), 8)
        by_id = {parcel.id: parcel for parcel in district.parcels}
        for plan in built.buildings:
            parcel = by_id[plan.parcel_id]
            for x, y in plan.corners:
                self.assertTrue(point_in_polygon(x, y, parcel.polygon, eps=0.15))

    def test_final_quality_adds_facade_geometry(self):
        spec = default_city_spec()
        district = build_district(spec, SeedSet.from_global(1).layout_seed)
        plan = plan_buildings(spec, district, SeedSet.from_global(1).building_seed).buildings[0]
        low = building_draft(plan, mesh_features(replace(spec, quality="preview", geometry_detail="low")))
        high = building_draft(plan, mesh_features(replace(spec, quality="final", geometry_detail="high")))
        self.assertGreater(len(high.faces), len(low.faces) * 2)
        self.assertIn("glass", low.mats)
        self.assertIn("wall", low.mats)

    def test_props_follow_the_detail_seed(self):
        spec = default_city_spec()
        seeds = SeedSet.from_global(1)
        district = build_district(spec, seeds.layout_seed)
        features = mesh_features(spec)
        first = plan_props(spec, district, seeds.detail_seed, features)
        second = plan_props(spec, district, seeds.detail_seed, features)
        moved = plan_props(spec, district, SeedSet.from_global(8).detail_seed, features)
        self.assertEqual(first, second)
        self.assertNotEqual(first, moved)
        keys = {item.key for item in first}
        self.assertTrue({"tree", "light", "bench", "sign", "stop", "stall", "fence"} <= keys)

    def test_preset_roundtrip_rejects_a_bad_file(self):
        spec = replace(default_city_spec(), style_id="european", global_seed=12, layout_type="grid")
        document = preset_from_spec(spec, "Quarter", "A test setup")
        restored = spec_from_preset(loads(dumps(document)))
        self.assertEqual(restored, spec)
        with self.assertRaises(CityGeneratorError):
            spec_from_preset({"kind": "other", "version": 1, "settings": {}})
        broken = loads(dumps(document))
        broken["settings"]["style_id"] = "gothic"
        with self.assertRaises(CityGeneratorError):
            spec_from_preset(broken)


if __name__ == "__main__":
    unittest.main()
