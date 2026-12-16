# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""Save and load a city setup as JSON."""

from __future__ import annotations

import traceback
from pathlib import Path

import bpy

from ..core.errors import CityGeneratorError
from ..core.presets import apply_spec_to_settings, dumps, loads, preset_by_id, preset_from_spec, spec_from_preset
from ..core.spec import spec_from_settings


def _fail(operator, context, message: str):
    if hasattr(context.scene, "city_generator"):
        context.scene.city_generator.status_message = message
    operator.report({"ERROR"}, message)
    return {"CANCELLED"}


class CITYGEN_OT_apply_preset(bpy.types.Operator):
    bl_idname = "city_generator.apply_preset"
    bl_label = "Load Preset"
    bl_description = "Copy the selected shipped preset into this scene. Generate builds it"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        scene = context.scene
        return scene is not None and hasattr(scene, "city_generator")

    def execute(self, context):
        settings = context.scene.city_generator
        try:
            if settings.preset_id == "none":
                raise CityGeneratorError("No city presets are installed.")
            spec = spec_from_preset(preset_by_id(settings.preset_id))
            apply_spec_to_settings(settings, spec)
        except CityGeneratorError as exc:
            return _fail(self, context, str(exc))
        except Exception as exc:
            traceback.print_exc()
            return _fail(self, context, f"Could not load the preset: {exc}")
        settings.status_message = f"Loaded preset {settings.preset_id}. Generate builds it."
        self.report({"INFO"}, settings.status_message)
        return {"FINISHED"}


class CITYGEN_OT_save_preset(bpy.types.Operator):
    bl_idname = "city_generator.save_preset"
    bl_label = "Save Preset"
    bl_description = "Write the current city setup to a JSON file"
    bl_options = {"REGISTER"}

    filepath: bpy.props.StringProperty(subtype="FILE_PATH")
    filter_glob: bpy.props.StringProperty(default="*.json", options={"HIDDEN"})
    filename_ext = ".json"

    @classmethod
    def poll(cls, context):
        scene = context.scene
        return scene is not None and hasattr(scene, "city_generator")

    def invoke(self, context, event):
        if not self.filepath:
            self.filepath = "city_setup.json"
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        path = Path(bpy.path.abspath(self.filepath))
        if path.suffix.lower() != ".json":
            path = path.with_suffix(".json")
        try:
            spec = spec_from_settings(context.scene.city_generator)
            document = preset_from_spec(spec, path.stem.replace("_", " ").title())
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(dumps(document), encoding="utf-8")
        except CityGeneratorError as exc:
            return _fail(self, context, str(exc))
        except Exception as exc:
            traceback.print_exc()
            return _fail(self, context, f"Could not save the preset: {exc}")
        message = f"Saved preset to {path.name}"
        context.scene.city_generator.status_message = message
        self.report({"INFO"}, message)
        return {"FINISHED"}


class CITYGEN_OT_load_preset(bpy.types.Operator):
    bl_idname = "city_generator.load_preset"
    bl_label = "Load Preset File"
    bl_description = "Read a city setup JSON file into this scene. Invalid files are reported and not applied"
    bl_options = {"REGISTER", "UNDO"}

    filepath: bpy.props.StringProperty(subtype="FILE_PATH")
    filter_glob: bpy.props.StringProperty(default="*.json", options={"HIDDEN"})

    @classmethod
    def poll(cls, context):
        scene = context.scene
        return scene is not None and hasattr(scene, "city_generator")

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        path = Path(bpy.path.abspath(self.filepath))
        try:
            if not path.is_file():
                raise CityGeneratorError("Choose a preset JSON file.")
            spec = spec_from_preset(loads(path.read_text(encoding="utf-8")))
            apply_spec_to_settings(context.scene.city_generator, spec)
        except CityGeneratorError as exc:
            return _fail(self, context, str(exc))
        except Exception as exc:
            traceback.print_exc()
            return _fail(self, context, f"Could not load the preset: {exc}")
        message = f"Loaded {path.name}. Generate builds it."
        context.scene.city_generator.status_message = message
        self.report({"INFO"}, message)
        return {"FINISHED"}
