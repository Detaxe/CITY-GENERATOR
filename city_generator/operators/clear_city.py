# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""Remove the generated city from the current scene."""

from __future__ import annotations

import traceback

import bpy

from ..core.scene_manager import clear_generated_city


class CITYGEN_OT_clear_city(bpy.types.Operator):
    bl_idname = "city_generator.clear_city"
    bl_label = "Clear Generated"
    bl_description = "Remove collections and objects created by City Generator. Other scene data stays"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        scene = context.scene
        return scene is not None and hasattr(scene, "city_generator")

    def execute(self, context):
        try:
            report = clear_generated_city(context.scene)
        except Exception as exc:
            traceback.print_exc()
            self.report({"ERROR"}, f"Could not clear the generated city: {exc}")
            return {"CANCELLED"}
        context.scene.city_generator.status_message = report.message()
        self.report({"INFO"}, report.message())
        return {"FINISHED"}
