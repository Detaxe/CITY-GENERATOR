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
    span = max(size.x, size.y, 40.0)
    _sun(scene, "Sun", 4.8, (1.0, 0.62, 0.36), 0.55, (math.radians(36), 0.0, math.radians(-52)))
    _sun(scene, "Fill", 0.18, (0.45, 0.58, 0.95), 18.0, (math.radians(72), 0.0, math.radians(140)))
    _sun(scene, "Rim", 0.7, (1.0, 0.78, 0.55), 3.0, (math.radians(18), 0.0, math.radians(120)))
    _ground(scene, center, span)
    _sky(scene)
    camera_data = bpy.data.cameras.new(f"{scene.name} Camera")
    camera_data.lens = 32
    camera_data.clip_end = max(2000.0, span * 6.0)
    camera = bpy.data.objects.new(f"{scene.name} Camera", camera_data)
    camera.location = Vector(
        (
            center.x - span * 0.08,
            center.y - span * 0.46,
            max(16.0, min(72.0, size.z * 0.42 + span * 0.08)),
        )
    )
    target = Vector((center.x + span * 0.04, center.y + span * 0.02, max(4.0, size.z * 0.28)))
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(camera)
    scene.camera = camera
    for engine in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            scene.render.engine = engine
            break
        except TypeError:
            continue
    _grade(scene)
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.film_transparent = False


def _sun(scene, name, energy, color, angle_deg, rotation) -> None:
    data = bpy.data.lights.new(f"{scene.name} {name}", "SUN")
    data.energy = energy
    data.color = color
    data.angle = math.radians(angle_deg)
    if hasattr(data, "use_shadow"):
        data.use_shadow = True
    obj = bpy.data.objects.new(f"{scene.name} {name}", data)
    obj.rotation_euler = rotation
    scene.collection.objects.link(obj)


def _ground(scene, center, span) -> None:
    half = span * 1.2
    z = -0.04
    mesh = bpy.data.meshes.new(f"{scene.name} Ground")
    mesh.from_pydata(
        [
            (center.x - half, center.y - half, z),
            (center.x + half, center.y - half, z),
            (center.x + half, center.y + half, z),
            (center.x - half, center.y + half, z),
        ],
        [],
        [(0, 1, 2, 3)],
    )
    mesh.update()
    plane = bpy.data.objects.new(f"{scene.name} Ground", mesh)
    scene.collection.objects.link(plane)
    material = bpy.data.materials.get("CG_Demo_Ground") or bpy.data.materials.new("CG_Demo_Ground")
    material.diffuse_color = (0.16, 0.2, 0.12, 1.0)
    if hasattr(material, "use_nodes"):
        material.use_nodes = True
    tree = material.node_tree
    principled = None if tree is None else next((node for node in tree.nodes if node.type == "BSDF_PRINCIPLED"), None)
    if principled is not None:
        principled.inputs["Base Color"].default_value = (0.18, 0.22, 0.13, 1.0)
        principled.inputs["Roughness"].default_value = 0.92
    plane.data.materials.append(material)


def _sky(scene) -> None:
    world = bpy.data.worlds.get("City Demo") or bpy.data.worlds.new("City Demo")
    scene.world = world
    if hasattr(world, "use_nodes"):
        world.use_nodes = True
    tree = world.node_tree
    if tree is None:
        return
    tree.nodes.clear()
    output = tree.nodes.new("ShaderNodeOutputWorld")
    background = tree.nodes.new("ShaderNodeBackground")
    sky = tree.nodes.new("ShaderNodeTexSky")
    choices = {item.identifier for item in sky.bl_rna.properties["sky_type"].enum_items}
    if "NISHITA" in choices:
        sky.sky_type = "NISHITA"
    elif "MULTIPLE_SCATTERING" in choices:
        sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_elevation = math.radians(14)
    sky.sun_rotation = math.radians(40)
    if hasattr(sky, "altitude"):
        sky.altitude = 80.0
    if hasattr(sky, "sun_intensity"):
        sky.sun_intensity = 0.28
    if hasattr(sky, "sun_size"):
        sky.sun_size = math.radians(1.4)
    color = sky.outputs.get("Color")
    if color is not None:
        tree.links.new(color, background.inputs["Color"])
    background.inputs["Strength"].default_value = 0.28
    tree.links.new(background.outputs["Background"], output.inputs["Surface"])


def _grade(scene) -> None:
    view = scene.view_settings
    transforms = {item.identifier for item in view.bl_rna.properties["view_transform"].enum_items}
    if "AgX" in transforms:
        view.view_transform = "AgX"
        looks = {item.identifier for item in view.bl_rna.properties["look"].enum_items}
        for look in ("AgX - High Contrast", "AgX - Medium High Contrast", "AgX - Base Contrast"):
            if look in looks:
                view.look = look
                break
    elif "Filmic" in transforms:
        view.view_transform = "Filmic"
    view.exposure = -0.55
    eevee = getattr(scene, "eevee", None)
    if eevee is None:
        return
    if hasattr(eevee, "use_shadows"):
        eevee.use_shadows = True
    if hasattr(eevee, "taa_render_samples"):
        eevee.taa_render_samples = 48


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
