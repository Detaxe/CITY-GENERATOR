# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""Replace the scene's global seed."""

from __future__ import annotations

import traceback

import bpy

from ..core.random_utils import new_global_seed


class CITYGEN_OT_randomize_seed(bpy.types.Operator):
    bl_idname = "city_generator.randomize_seed"
    bl_label = "Randomize Seed"
    bl_description = "Set a new global seed. The same seed and settings rebuild the same city"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        scene = context.scene
        return scene is not None and hasattr(scene, "city_generator")

    def execute(self, context):
        try:
            value = new_global_seed()
            context.scene.city_generator.global_seed = value
        except Exception as exc:
            traceback.print_exc()
            self.report({"ERROR"}, f"Could not randomize the seed: {exc}")
            return {"CANCELLED"}
        self.report({"INFO"}, f"Global seed set to {value}")
        return {"FINISHED"}
