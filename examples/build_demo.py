# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""Build the presentation scenes.

Run from the repository root:

    blender --background --python examples/build_demo.py

Each scene is a real generation of a shipped preset. Cameras and suns are
ordinary scene objects, so Clear Generated does not remove them.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bpy
from mathutils import Vector

import city_generator
from city_generator.core.presets import preset_by_id, spec_from_preset
from city_generator.core.realize import realize_city

SCENES = (
    ("Downtown", "downtown"),
    ("European Quarter", "european_quarter"),
    ("Industrial Works", "industrial_works"),
    ("Suburban Close", "suburban_close"),
    ("Radial Core", "radial_core"),
)


def main() -> None:
    city_generator.register()
    original = bpy.context.scene
    built = []
    for label, preset_id in SCENES:
        scene = bpy.data.scenes.new(label)
        spec = spec_from_preset(preset_by_id(preset_id))
        values = dict(spec.__dict__)
        values["quality"] = "final"
        values["geometry_detail"] = "medium"
        message = realize_city(scene, spec.__class__(**values), "all")
        _stage(scene)
        built.append((label, message))
        print(label, message)
    first = bpy.data.scenes.get(SCENES[0][0])
    window = bpy.context.window
    if window is not None and first is not None:
        window.scene = first
    if original.name == "Scene" and original != first and len(bpy.data.scenes) > 1:
        bpy.data.scenes.remove(original)
    destination = ROOT / "scenes" / "city_generator_demo.blend"
    destination.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(destination))
    print(f"DEMO_SAVED {destination}")


def _stage(scene) -> None:
    low, high = _bounds(scene)
    center = (low + high) * 0.5
    size = high - low
    sun_data = bpy.data.lights.new(f"{scene.name} Sun", "SUN")
    sun_data.energy = 4.0
    sun_data.angle = math.radians(2.2)
    sun = bpy.data.objects.new(f"{scene.name} Sun", sun_data)
    sun.rotation_euler = (math.radians(48), 0.0, math.radians(34))
    scene.collection.objects.link(sun)
    camera_data = bpy.data.cameras.new(f"{scene.name} Camera")
    camera_data.lens = 34
    camera = bpy.data.objects.new(f"{scene.name} Camera", camera_data)
    camera.location = Vector(
        (center.x + size.x * 0.7, center.y - size.y * 0.9, max(24.0, size.z * 0.55 + 14.0))
    )
    camera.rotation_euler = (Vector((center.x, center.y, size.z * 0.22)) - camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(camera)
    scene.camera = camera
    world = bpy.data.worlds.get("City Demo") or bpy.data.worlds.new("City Demo")
    scene.world = world
    tree = world.node_tree
    if tree is None and hasattr(world, "use_nodes"):
        world.use_nodes = True
        tree = world.node_tree
    background = tree.nodes.get("Background") if tree is not None else None
    if background is not None:
        background.inputs[0].default_value = (0.58, 0.68, 0.84, 1.0)
        background.inputs[1].default_value = 1.0
    for engine in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            scene.render.engine = engine
            break
        except TypeError:
            continue
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900


def _bounds(scene):
    low = Vector((1e9, 1e9, 1e9))
    high = Vector((-1e9, -1e9, -1e9))
    for obj in scene.objects:
        if not obj.get("city_generator_owned") or obj.type != "MESH":
            continue
        for corner in obj.bound_box:
            world = obj.matrix_world @ Vector(corner)
            low.x, low.y, low.z = min(low.x, world.x), min(low.y, world.y), min(low.z, world.z)
            high.x, high.y, high.z = max(high.x, world.x), max(high.y, world.y), max(high.z, world.z)
    return low, high


if __name__ == "__main__":
    main()
