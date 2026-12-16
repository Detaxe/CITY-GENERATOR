# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""Keep selected buildings when only the buildings are regenerated."""

from __future__ import annotations

import bpy

from ..core.scene_manager import is_generated


def _selected_buildings(context):
    found = []
    for obj in context.selected_objects:
        if is_generated(obj) and obj.get("city_generator_parcel"):
            found.append(obj)
    return found


class CITYGEN_OT_lock_buildings(bpy.types.Operator):
    bl_idname = "city_generator.lock_buildings"
    bl_label = "Lock Selected"
    bl_description = "Keep the selected generated buildings when Regenerate Buildings runs. Generate still replaces them"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.scene is not None and hasattr(context.scene, "city_generator")

    def execute(self, context):
        buildings = _selected_buildings(context)
        if not buildings:
            self.report({"WARNING"}, "Select generated buildings to lock")
            return {"CANCELLED"}
        for obj in buildings:
            obj["city_generator_locked"] = True
        message = f"Locked {len(buildings)} buildings"
        context.scene.city_generator.status_message = message
        self.report({"INFO"}, message)
        return {"FINISHED"}


class CITYGEN_OT_unlock_buildings(bpy.types.Operator):
    bl_idname = "city_generator.unlock_buildings"
    bl_label = "Unlock Selected"
    bl_description = "Let Regenerate Buildings replace the selected buildings again"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.scene is not None and hasattr(context.scene, "city_generator")

    def execute(self, context):
        buildings = _selected_buildings(context)
        if not buildings:
            self.report({"WARNING"}, "Select generated buildings to unlock")
            return {"CANCELLED"}
        for obj in buildings:
            obj["city_generator_locked"] = False
        message = f"Unlocked {len(buildings)} buildings"
        context.scene.city_generator.status_message = message
        self.report({"INFO"}, message)
        return {"FINISHED"}
