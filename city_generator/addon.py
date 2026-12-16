# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""Register and unregister the City Generator extension."""

from __future__ import annotations

import bpy

from .core.styles import load_builtin_styles
from .operators.clear_city import CITYGEN_OT_clear_city
from .operators.generate import CITYGEN_OT_generate_city, CITYGEN_OT_regenerate_city
from .operators.lock import CITYGEN_OT_lock_buildings, CITYGEN_OT_unlock_buildings
from .operators.presets import CITYGEN_OT_apply_preset, CITYGEN_OT_load_preset, CITYGEN_OT_save_preset
from .operators.seed import CITYGEN_OT_randomize_seed
from .properties.city_properties import CityGeneratorSettings
from .ui.panels import (
    CITYGEN_PT_buildings,
    CITYGEN_PT_city,
    CITYGEN_PT_details,
    CITYGEN_PT_layout,
    CITYGEN_PT_presets,
    CITYGEN_PT_quality,
    CITYGEN_PT_roads,
)

_CLASSES = (
    CityGeneratorSettings,
    CITYGEN_OT_randomize_seed,
    CITYGEN_OT_clear_city,
    CITYGEN_OT_generate_city,
    CITYGEN_OT_regenerate_city,
    CITYGEN_OT_apply_preset,
    CITYGEN_OT_save_preset,
    CITYGEN_OT_load_preset,
    CITYGEN_OT_lock_buildings,
    CITYGEN_OT_unlock_buildings,
    CITYGEN_PT_city,
    CITYGEN_PT_layout,
    CITYGEN_PT_roads,
    CITYGEN_PT_buildings,
    CITYGEN_PT_details,
    CITYGEN_PT_quality,
    CITYGEN_PT_presets,
)

_MIN_VERSION = (4, 5, 0)


def register() -> None:
    if bpy.app.version < _MIN_VERSION:
        running = bpy.app.version_string
        raise RuntimeError(f"City Generator requires Blender 4.5 or newer (running {running}).")
    load_builtin_styles()
    registered = []
    created_pointer = False
    try:
        for cls in _CLASSES:
            bpy.utils.register_class(cls)
            registered.append(cls)
        bpy.types.Scene.city_generator = bpy.props.PointerProperty(type=CityGeneratorSettings)
        created_pointer = True
    except Exception:
        if created_pointer and hasattr(bpy.types.Scene, "city_generator"):
            del bpy.types.Scene.city_generator
        _unregister_classes(registered)
        raise


def unregister() -> None:
    try:
        del bpy.types.Scene.city_generator
    except (AttributeError, RuntimeError):
        pass
    _unregister_classes(_CLASSES)


def _unregister_classes(classes) -> None:
    for cls in reversed(list(classes)):
        try:
            bpy.utils.unregister_class(cls)
        except RuntimeError:
            pass
