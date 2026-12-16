# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""Sidebar for the city setup.

Every control writes a scene property or runs an operator that builds,
clears, or stores a real city. There is no layout mode without a generator.
"""

from __future__ import annotations

import bpy

from ..core.errors import CityGeneratorError
from ..core.preview import corridor_line, floor_band_line, preview_city, wrap_text
from ..core.spec import spec_from_settings
from ..core.styles import load_builtin_styles, style_by_id
from ..core.version import ADDON_VERSION


class _CityPanel:
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "City Generator"

    @classmethod
    def poll(cls, context):
        scene = getattr(context, "scene", None)
        return scene is not None and hasattr(scene, "city_generator")


class CITYGEN_PT_city(_CityPanel, bpy.types.Panel):
    bl_label = "City"
    bl_idname = "CITYGEN_PT_city"

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        settings = context.scene.city_generator
        layout.prop(settings, "global_seed")

        row = layout.row(align=True)
        row.use_property_split = False
        row.operator("city_generator.generate_city", icon="PLAY")
        row.operator("city_generator.clear_city", icon="TRASH")
        regen = layout.row(align=True)
        regen.use_property_split = False
        regen.operator("city_generator.regenerate_city", text="Regenerate").scope = "all"
        regen.operator("city_generator.regenerate_city", text="Buildings").scope = "buildings"
        regen.operator("city_generator.regenerate_city", text="Details").scope = "details"
        seed_row = layout.row(align=True)
        seed_row.use_property_split = False
        seed_row.operator("city_generator.randomize_seed", icon="FILE_REFRESH")
        if settings.status_message:
            note = layout.column(align=True)
            note.use_property_split = False
            for index, line in enumerate(wrap_text(settings.status_message, 42)):
                note.label(text=line, icon="INFO" if index == 0 else "NONE")

        spec = spec_from_settings(settings)
        known = tuple(style.id for style in load_builtin_styles())
        preview = preview_city(spec, known)
        summary = layout.column(align=True)
        summary.enabled = True
        for index, line in enumerate(preview.summary_lines(spec)):
            summary.label(text=line, icon="MESH_GRID" if index == 0 else "NONE")
        if preview.issues:
            box = layout.box()
            box.alert = True
            for issue in preview.issues:
                for index, line in enumerate(wrap_text(issue)):
                    box.label(text=line, icon="ERROR" if index == 0 else "NONE")
        layout.label(text=f"City Generator {ADDON_VERSION}")


class CITYGEN_PT_layout(_CityPanel, bpy.types.Panel):
    bl_label = "Layout"
    bl_idname = "CITYGEN_PT_layout"
    bl_parent_id = "CITYGEN_PT_city"

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        settings = context.scene.city_generator
        col = layout.column(align=True)
        col.prop(settings, "layout_type")
        col.separator()
        col.prop(settings, "city_width")
        col.prop(settings, "city_length")
        col.separator()
        col.prop(settings, "block_width")
        col.prop(settings, "block_length")
        col.prop(settings, "block_variation")


class CITYGEN_PT_buildings(_CityPanel, bpy.types.Panel):
    bl_label = "Buildings"
    bl_idname = "CITYGEN_PT_buildings"
    bl_parent_id = "CITYGEN_PT_city"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        settings = context.scene.city_generator
        col = layout.column(align=True)
        col.prop(settings, "use_residential")
        col.prop(settings, "use_commercial")
        col.prop(settings, "use_office")
        col.prop(settings, "use_industrial")
        col.prop(settings, "use_mixed")
        col.separator()
        col.prop(settings, "min_floors")
        col.prop(settings, "max_floors")
        col.prop(settings, "floor_height")
        col.prop(settings, "density")
        col.prop(settings, "building_variation")
        col.separator()
        col.prop(settings, "style_id")
        try:
            style = style_by_id(settings.style_id)
        except CityGeneratorError as exc:
            layout.label(text=str(exc), icon="ERROR")
            return
        spec = spec_from_settings(settings)
        note = layout.column(align=True)
        note.use_property_split = False
        for line in wrap_text(style.description):
            note.label(text=line)
        note.label(text=floor_band_line(spec, style))
        note.label(text=f"Roof: {style.roof.capitalize()}")
        locks = layout.row(align=True)
        locks.use_property_split = False
        locks.operator("city_generator.lock_buildings", icon="LOCKED")
        locks.operator("city_generator.unlock_buildings", icon="UNLOCKED")


class CITYGEN_PT_roads(_CityPanel, bpy.types.Panel):
    bl_label = "Roads"
    bl_idname = "CITYGEN_PT_roads"
    bl_parent_id = "CITYGEN_PT_city"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        settings = context.scene.city_generator
        col = layout.column(align=True)
        col.prop(settings, "road_width")
        col.prop(settings, "sidewalk_width")
        col.prop(settings, "lane_count")
        col.prop(settings, "road_markings")
        col.prop(settings, "build_intersections")
        col.prop(settings, "use_local")
        col.prop(settings, "use_alleys")
        col.prop(settings, "place_parking")
        spec = spec_from_settings(settings)
        for line in wrap_text(corridor_line(spec)):
            layout.label(text=line)


class CITYGEN_PT_details(_CityPanel, bpy.types.Panel):
    bl_label = "Details"
    bl_idname = "CITYGEN_PT_details"
    bl_parent_id = "CITYGEN_PT_city"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        settings = context.scene.city_generator
        col = layout.column(align=True)
        col.prop(settings, "place_trees")
        col.prop(settings, "place_lights")
        col.prop(settings, "place_furniture")


class CITYGEN_PT_quality(_CityPanel, bpy.types.Panel):
    bl_label = "Quality"
    bl_idname = "CITYGEN_PT_quality"
    bl_parent_id = "CITYGEN_PT_city"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        settings = context.scene.city_generator
        col = layout.column(align=True)
        col.prop(settings, "quality")
        col.prop(settings, "geometry_detail")
        col.prop(settings, "use_instancing")
        layout.label(text="Generate or Regenerate applies this")


class CITYGEN_PT_presets(_CityPanel, bpy.types.Panel):
    bl_label = "Presets"
    bl_idname = "CITYGEN_PT_presets"
    bl_parent_id = "CITYGEN_PT_city"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        settings = context.scene.city_generator
        layout.prop(settings, "preset_id")
        row = layout.row(align=True)
        row.use_property_split = False
        row.operator("city_generator.apply_preset", icon="IMPORT")
        row.operator("city_generator.save_preset", icon="EXPORT")
        layout.operator("city_generator.load_preset", icon="FILEBROWSER")
