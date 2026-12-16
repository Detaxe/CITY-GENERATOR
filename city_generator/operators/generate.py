# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""Build and rebuild the city in the current scene."""

from __future__ import annotations

import traceback

import bpy

from ..core.errors import CityGeneratorError
from ..core.realize import realize_city
from ..core.spec import spec_from_settings


def _run(operator, context, scope: str):
    try:
        message = realize_city(context.scene, spec_from_settings(context.scene.city_generator), scope)
    except CityGeneratorError as exc:
        context.scene.city_generator.status_message = str(exc)
        operator.report({"ERROR"}, str(exc))
        return {"CANCELLED"}
    except Exception as exc:
        traceback.print_exc()
        context.scene.city_generator.status_message = str(exc)
        operator.report({"ERROR"}, f"Could not generate the city: {exc}")
        return {"CANCELLED"}
    context.scene.city_generator.status_message = message
    operator.report({"INFO"}, message)
    return {"FINISHED"}


class CITYGEN_OT_generate_city(bpy.types.Operator):
    bl_idname = "city_generator.generate_city"
    bl_label = "Generate"
    bl_description = "Build the city from the current settings, replacing the previous generated city"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        scene = context.scene
        return scene is not None and hasattr(scene, "city_generator")

    def execute(self, context):
        return _run(self, context, "all")


class CITYGEN_OT_regenerate_city(bpy.types.Operator):
    bl_idname = "city_generator.regenerate_city"
    bl_label = "Regenerate"
    bl_description = "Rebuild the whole city, only the buildings, or only the street details"
    bl_options = {"REGISTER", "UNDO"}

    scope: bpy.props.EnumProperty(
        name="Scope",
        items=(
            ("all", "All", "Rebuild streets, blocks, buildings, and details"),
            ("buildings", "Buildings", "Rebuild lots and buildings. Streets stay when the layout matches"),
            ("details", "Details", "Rebuild trees, lights, and street props"),
        ),
        default="all",
    )

    @classmethod
    def poll(cls, context):
        scene = context.scene
        return scene is not None and hasattr(scene, "city_generator")

    def execute(self, context):
        return _run(self, context, self.scope)
