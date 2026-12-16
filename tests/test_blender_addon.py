# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""Run with Blender: blender --background --python tests/test_blender_addon.py"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    import bpy
except ImportError:
    bpy = None


@unittest.skipUnless(bpy is not None, "Blender only")
class TestBlenderAddon(unittest.TestCase):
    def setUp(self):
        import city_generator

        city_generator.register()
        self.scene = bpy.data.scenes.new("CGTEST_Scene")

    def tearDown(self):
        import city_generator
        from city_generator.core.scene_manager import clear_generated_city

        try:
            for scene in list(bpy.data.scenes):
                if scene.name.startswith("CGTEST_"):
                    try:
                        clear_generated_city(scene)
                    except Exception:
                        pass
                    if scene.name in bpy.data.scenes:
                        bpy.data.scenes.remove(scene)
            try:
                clear_generated_city(bpy.context.scene)
            except Exception:
                pass
            self._purge_prefixed()
        finally:
            city_generator.unregister()

    def test_registers_sidebar_panels_and_scene_settings(self):
        self.assertTrue(hasattr(bpy.types, "CITYGEN_PT_city"))
        panel = bpy.types.CITYGEN_PT_city
        self.assertEqual(panel.bl_space_type, "VIEW_3D")
        self.assertEqual(panel.bl_region_type, "UI")
        self.assertEqual(panel.bl_category, "City Generator")
        for name in (
            "CITYGEN_PT_layout",
            "CITYGEN_PT_buildings",
            "CITYGEN_PT_roads",
            "CITYGEN_PT_details",
            "CITYGEN_PT_quality",
        ):
            child = getattr(bpy.types, name)
            self.assertEqual(child.bl_parent_id, "CITYGEN_PT_city")
            self.assertEqual(child.bl_category, "City Generator")
        self.assertTrue(bpy.types.CITYGEN_PT_city.poll(bpy.context))
        operator_ids = {
            cls.bl_idname
            for cls in bpy.types.Operator.__subclasses__()
            if getattr(cls, "bl_idname", "").startswith("city_generator.")
        }
        self.assertEqual(
            operator_ids,
            {
                "city_generator.randomize_seed",
                "city_generator.clear_city",
                "city_generator.generate_city",
                "city_generator.regenerate_city",
                "city_generator.apply_preset",
                "city_generator.save_preset",
                "city_generator.load_preset",
                "city_generator.lock_buildings",
                "city_generator.unlock_buildings",
            },
        )

        from city_generator.core.preview import preview_city
        from city_generator.core.spec import spec_from_settings
        from city_generator.core.styles import load_builtin_styles

        spec = spec_from_settings(self.scene.city_generator)
        preview = preview_city(spec, tuple(style.id for style in load_builtin_styles()))
        self.assertEqual(preview.summary_lines(spec)[0], "Grid plan: 2 x 2 blocks")

        settings = self.scene.city_generator
        self.assertEqual(settings.city_width, 120.0)
        self.assertEqual(settings.city_length, 140.0)
        self.assertEqual(settings.style_id, "modern")
        self.assertEqual(settings.global_seed, 1)
        self.assertTrue(settings.use_residential)
        self.assertTrue(settings.use_commercial)
        self.assertTrue(settings.use_office)

    def test_floor_limits_stay_ordered(self):
        settings = self.scene.city_generator
        settings.max_floors = 4
        settings.min_floors = 7
        self.assertEqual(settings.max_floors, 7)
        settings.max_floors = 3
        self.assertEqual(settings.min_floors, 3)

    def test_randomize_and_clear_operators(self):
        scene = bpy.context.scene
        scene.city_generator.global_seed = 1
        result = bpy.ops.city_generator.randomize_seed()
        self.assertEqual(set(result), {"FINISHED"})
        self.assertNotEqual(scene.city_generator.global_seed, 1)
        result = bpy.ops.city_generator.clear_city()
        self.assertEqual(set(result), {"FINISHED"})

    def test_second_register_is_rejected_without_dropping_the_panel(self):
        import city_generator

        with self.assertRaises((RuntimeError, ValueError)):
            city_generator.register()
        self.assertTrue(hasattr(bpy.types, "CITYGEN_PT_city"))
        self.assertTrue(hasattr(bpy.types.Scene, "city_generator"))

    def test_unregister_removes_the_scene_property(self):
        import city_generator

        city_generator.unregister()
        self.assertFalse(hasattr(bpy.types.Scene, "city_generator"))
        self.assertFalse(hasattr(bpy.types, "CITYGEN_PT_city"))
        city_generator.register()
        self.assertTrue(hasattr(self.scene, "city_generator"))

    def test_hierarchy_is_idempotent_and_clear_keeps_artist_data(self):
        from city_generator.core.scene_layout import PREFERRED_NAMES, all_roles
        from city_generator.core.scene_manager import (
            clear_generated_city,
            ensure_city_hierarchy,
            is_generated,
            mark_generated,
        )

        decoy = bpy.data.collections.new("City_Generated")
        self.scene.collection.children.link(decoy)
        decoy_obj = bpy.data.objects.new("CGTEST_Decoy", None)
        decoy.objects.link(decoy_obj)
        artist = bpy.data.objects.new("CGTEST_Artist", bpy.data.meshes.new("CGTEST_ArtistMesh"))
        self.scene.collection.objects.link(artist)

        root = ensure_city_hierarchy(self.scene)
        again = ensure_city_hierarchy(self.scene)
        self.assertEqual(root, again)
        self.assertTrue(is_generated(root))
        self.assertNotEqual(root, decoy)
        roles = {col.get("city_generator_role") for col in self.scene.collection.children_recursive if is_generated(col)}
        roles.add(root.get("city_generator_role"))
        self.assertEqual(roles, set(all_roles()))
        roads = self._role(self.scene, "roads")
        buildings = self._role(self.scene, "buildings")
        props = self._role(self.scene, "street_props")
        self.assertEqual(len([col for col in self.scene.collection.children_recursive if col.get("city_generator_role") == "roads"]), 1)

        owned_mesh = bpy.data.meshes.new("CGTEST_OwnedMesh")
        mark_generated(owned_mesh, "building")
        owned_mat = bpy.data.materials.new("CGTEST_OwnedMat")
        mark_generated(owned_mat, "material")
        owned_mesh.materials.append(owned_mat)
        loose_mat = bpy.data.materials.new("CGTEST_UserMat")
        owned_mesh.materials.append(loose_mat)
        owned_obj = bpy.data.objects.new("CGTEST_OwnedBuilding", owned_mesh)
        mark_generated(owned_obj, "building")
        buildings.objects.link(owned_obj)

        loose_mesh = bpy.data.meshes.new("CGTEST_LooseMesh")
        loose_obj = bpy.data.objects.new("CGTEST_LooseObj", loose_mesh)
        mark_generated(loose_obj, "building")
        buildings.objects.link(loose_obj)

        curve = bpy.data.curves.new("CGTEST_OwnedCurve", type="CURVE")
        mark_generated(curve, "road")
        curve_obj = bpy.data.objects.new("CGTEST_OwnedCurveObj", curve)
        mark_generated(curve_obj, "road")
        roads.objects.link(curve_obj)

        shared = bpy.data.objects.new("CGTEST_Shared", bpy.data.meshes.new("CGTEST_SharedMesh"))
        mark_generated(shared, "prop")
        props.objects.link(shared)
        self.scene.collection.objects.link(shared)

        nested_user = bpy.data.objects.new("CGTEST_Nested", None)
        roads.objects.link(nested_user)
        user_col = bpy.data.collections.new("CGTEST_UserFolder")
        roads.children.link(user_col)

        root.name = "CGTEST_RenamedCity"
        names = {
            "owned_obj": owned_obj.name,
            "owned_mesh": owned_mesh.name,
            "owned_mat": owned_mat.name,
            "loose_mat": loose_mat.name,
            "loose_obj": loose_obj.name,
            "loose_mesh": loose_mesh.name,
            "curve_obj": curve_obj.name,
            "curve": curve.name,
            "nested": nested_user.name,
            "user_col": user_col.name,
            "shared": shared.name,
            "artist": artist.name,
            "decoy_obj": decoy_obj.name,
        }
        report = clear_generated_city(self.scene)

        self.assertGreater(report.removed_collections, 0)
        self.assertGreaterEqual(report.removed_objects, 3)
        self.assertGreaterEqual(report.preserved_objects, 1)
        self.assertGreaterEqual(report.preserved_collections, 1)
        self.assertFalse(is_generated(decoy))
        self.assertEqual(names["decoy_obj"], "CGTEST_Decoy")
        self.assertIn(names["artist"], bpy.data.objects)
        self.assertIn(names["shared"], bpy.data.objects)
        self.assertNotIn(names["owned_obj"], bpy.data.objects)
        self.assertNotIn(names["owned_mesh"], bpy.data.meshes)
        self.assertNotIn(names["owned_mat"], bpy.data.materials)
        self.assertIn(names["loose_mat"], bpy.data.materials)
        self.assertNotIn(names["loose_obj"], bpy.data.objects)
        self.assertIn(names["loose_mesh"], bpy.data.meshes)
        self.assertNotIn(names["curve_obj"], bpy.data.objects)
        self.assertNotIn(names["curve"], bpy.data.curves)
        self.assertIn(names["nested"], self.scene.collection.objects)
        self.assertIn(names["user_col"], self.scene.collection.children)
        self.assertNotIn("CGTEST_RenamedCity", bpy.data.collections)
        self.assertNotIn(PREFERRED_NAMES["roads"], [col.name for col in bpy.data.collections if is_generated(col)])
        self.assertIn(decoy.name, bpy.data.collections)

    def test_clear_does_not_remove_another_scenes_city(self):
        from city_generator.core.scene_manager import clear_generated_city, ensure_city_hierarchy, is_generated

        other = bpy.data.scenes.new("CGTEST_Other")
        other_root = ensure_city_hierarchy(other)
        local_root = ensure_city_hierarchy(self.scene)
        local_name = local_root.name
        other_name = other_root.name
        clear_generated_city(self.scene)
        self.assertNotIn(local_name, bpy.data.collections)
        self.assertTrue(is_generated(other_root))
        self.assertIn(other_name, [col.name for col in other.collection.children])

    def test_generate_repeats_and_keeps_user_objects(self):
        from city_generator.core.scene_layout import ROLE_KEY
        from city_generator.core.scene_manager import is_generated

        scene = bpy.context.scene
        mesh = bpy.data.meshes.new("CGTEST_ArtistMesh")
        cube = bpy.data.objects.new("CGTEST_ArtistCube", mesh)
        scene.collection.objects.link(cube)
        settings = scene.city_generator
        settings.global_seed = 1
        settings.quality = "preview"
        settings.geometry_detail = "low"
        self.assertEqual(set(bpy.ops.city_generator.generate_city()), {"FINISHED"})
        self.assertIn("City_Generated", scene.collection.children)
        roads = [
            obj
            for obj in scene.objects
            if is_generated(obj) and obj.get(ROLE_KEY) == "roads" and obj.type == "MESH"
        ]
        self.assertTrue(roads)
        self.assertGreater(len(roads[0].data.polygons), 6)
        first = _mesh_signature(roads[0])
        buildings = [
            obj
            for obj in scene.objects
            if is_generated(obj) and obj.get("city_generator_parcel")
        ]
        self.assertGreaterEqual(len(buildings), 4)
        self.assertGreater(len(buildings[0].data.polygons), 24)
        self.assertGreaterEqual(len(buildings[0].data.materials), 2)
        kinds = {obj.get("city_generator_kind") for obj in buildings}
        self.assertGreaterEqual(len(kinds), 2)
        trees = [obj for obj in scene.objects if is_generated(obj) and obj.get(ROLE_KEY) == "vegetation"]
        self.assertGreaterEqual(len(trees), 2)
        self.assertEqual(trees[0].data, trees[1].data)

        settings.global_seed = 99
        self.assertEqual(set(bpy.ops.city_generator.regenerate_city(scope="buildings")), {"FINISHED"})
        roads_after = [
            obj
            for obj in scene.objects
            if is_generated(obj) and obj.get(ROLE_KEY) == "roads" and obj.type == "MESH"
        ]
        self.assertEqual(_mesh_signature(roads_after[0]), first)

        settings.global_seed = 1
        self.assertEqual(set(bpy.ops.city_generator.generate_city()), {"FINISHED"})
        roads_repeat = [
            obj
            for obj in scene.objects
            if is_generated(obj) and obj.get(ROLE_KEY) == "roads" and obj.type == "MESH"
        ]
        self.assertEqual(_mesh_signature(roads_repeat[0]), first)

        preset_path = Path("/tmp/cg-preset-test.json")
        self.assertEqual(set(bpy.ops.city_generator.save_preset(filepath=str(preset_path))), {"FINISHED"})
        settings.city_width = 80.0
        self.assertEqual(set(bpy.ops.city_generator.load_preset(filepath=str(preset_path))), {"FINISHED"})
        self.assertEqual(settings.city_width, 120.0)
        preset_path.write_text('{"kind": "not-a-city"}\n', encoding="utf-8")
        with self.assertRaises(RuntimeError):
            bpy.ops.city_generator.load_preset(filepath=str(preset_path))
        self.assertEqual(settings.city_width, 120.0)
        settings.preset_id = "radial_core"
        self.assertEqual(set(bpy.ops.city_generator.apply_preset()), {"FINISHED"})
        self.assertEqual(settings.layout_type, "radial")

        self.assertEqual(set(bpy.ops.city_generator.clear_city()), {"FINISHED"})
        self.assertIn("CGTEST_ArtistCube", scene.objects)
        self.assertFalse(any(is_generated(obj) for obj in scene.objects))

    def _role(self, scene, role):
        for col in scene.collection.children_recursive:
            if col.get("city_generator_owned") and col.get("city_generator_role") == role:
                return col
        raise AssertionError(f"missing role {role}")

    def _purge_prefixed(self):
        for collection in list(bpy.data.collections):
            if collection.name.startswith("CGTEST_") and collection.users == 0:
                bpy.data.collections.remove(collection)
        for obj in list(bpy.data.objects):
            if obj.name.startswith("CGTEST_"):
                data = obj.data
                bpy.data.objects.remove(obj, do_unlink=True)
                if data is not None and data.users == 0 and data.name.startswith("CGTEST_"):
                    if isinstance(data, bpy.types.Mesh):
                        bpy.data.meshes.remove(data)
                    elif isinstance(data, bpy.types.Curve):
                        bpy.data.curves.remove(data)
        for mesh in list(bpy.data.meshes):
            if mesh.name.startswith("CGTEST_") and mesh.users == 0:
                bpy.data.meshes.remove(mesh)
        for material in list(bpy.data.materials):
            if material.name.startswith("CGTEST_") and material.users == 0:
                bpy.data.materials.remove(material)
        for curve in list(bpy.data.curves):
            if curve.name.startswith("CGTEST_") and curve.users == 0:
                bpy.data.curves.remove(curve)


def _mesh_signature(obj) -> tuple:
    return tuple((round(vertex.co.x, 4), round(vertex.co.y, 4), round(vertex.co.z, 4)) for vertex in obj.data.vertices)


if __name__ == "__main__":
    import os

    if bpy is None:
        raise SystemExit("Run this file with Blender: blender --background --python tests/test_blender_addon.py")
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(TestBlenderAddon)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    status = "ok" if result.wasSuccessful() else "fail"
    result_path = os.environ.get("CITYGEN_TEST_RESULT")
    if result_path:
        Path(result_path).write_text(status + "\n", encoding="utf-8")
    print(f"CITYGEN_RESULT {status}")
    raise SystemExit(0 if result.wasSuccessful() else 1)
