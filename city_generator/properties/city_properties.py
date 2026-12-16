# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""Scene settings for one city.

Values live on the scene, so each .blend keeps its own setup. Add-on
preferences are not a second copy of these controls.
"""

from __future__ import annotations

import bpy

from ..core.defaults import (
    BLOCK_LENGTH,
    BLOCK_VARIATION,
    BLOCK_WIDTH,
    BUILDING_VARIATION,
    CITY_LENGTH,
    CITY_WIDTH,
    DENSITY,
    FLOOR_HEIGHT,
    GEOMETRY_DETAIL,
    GLOBAL_SEED,
    LANE_COUNT,
    MAX_FLOORS,
    MIN_FLOORS,
    QUALITY,
    ROAD_WIDTH,
    SIDEWALK_WIDTH,
)
from ..core.styles import style_items

_STYLE_ITEMS = style_items()


def _update_min_floors(self, context):
    if self.min_floors > self.max_floors:
        self["max_floors"] = self.min_floors


def _update_max_floors(self, context):
    if self.max_floors < self.min_floors:
        self["min_floors"] = self.max_floors


def _preset_items(self, context):
    from ..core.presets import load_builtin_presets

    items = []
    for preset in load_builtin_presets():
        items.append((preset["id"], preset.get("name") or preset["id"], preset.get("description") or ""))
    if not items:
        items.append(("none", "None", "No city presets are installed"))
    return items


class CityGeneratorSettings(bpy.types.PropertyGroup):
    layout_type: bpy.props.EnumProperty(
        name="Layout",
        description="Street pattern. Grid is the measured orthogonal layout. Radial fits rings inside the same city box",
        items=(
            ("grid", "Grid", "Rectangular blocks separated by straight streets"),
            ("radial", "Radial", "Ring roads and spokes around a plaza"),
        ),
        default="grid",
    )
    city_width: bpy.props.FloatProperty(
        name="City Width",
        description="Maximum east-west size, in meters. Whole blocks are fitted inside it",
        default=CITY_WIDTH,
        min=1.0,
        soft_min=40.0,
        max=5000.0,
        soft_max=1000.0,
        subtype="DISTANCE",
    )
    city_length: bpy.props.FloatProperty(
        name="City Length",
        description="Maximum north-south size, in meters. Whole blocks are fitted inside it",
        default=CITY_LENGTH,
        min=1.0,
        soft_min=40.0,
        max=5000.0,
        soft_max=1000.0,
        subtype="DISTANCE",
    )
    block_width: bpy.props.FloatProperty(
        name="Block Width",
        description="East-west land between street corridors, before parcel splits",
        default=BLOCK_WIDTH,
        min=4.0,
        soft_max=120.0,
        max=500.0,
        subtype="DISTANCE",
    )
    block_length: bpy.props.FloatProperty(
        name="Block Length",
        description="North-south land between street corridors, before parcel splits",
        default=BLOCK_LENGTH,
        min=4.0,
        soft_max=120.0,
        max=500.0,
        subtype="DISTANCE",
    )
    block_variation: bpy.props.FloatProperty(
        name="Parcel Variation",
        description="How far parcel splits may move inside a block. Street centerlines stay on the grid",
        default=BLOCK_VARIATION,
        min=0.0,
        max=1.0,
        subtype="FACTOR",
    )
    road_width: bpy.props.FloatProperty(
        name="Road Width",
        description="Carriageway width. Lane count divides this width and does not add to it",
        default=ROAD_WIDTH,
        min=2.0,
        soft_max=24.0,
        max=60.0,
        subtype="DISTANCE",
    )
    sidewalk_width: bpy.props.FloatProperty(
        name="Sidewalk Width",
        description="Sidewalk on each side of the carriageway. Zero omits sidewalks",
        default=SIDEWALK_WIDTH,
        min=0.0,
        soft_max=6.0,
        max=20.0,
        subtype="DISTANCE",
    )
    lane_count: bpy.props.IntProperty(
        name="Lanes",
        description="Lanes painted inside the carriageway",
        default=LANE_COUNT,
        min=1,
        max=8,
    )
    road_markings: bpy.props.BoolProperty(
        name="Road Markings",
        description="Paint lane lines and junction markings",
        default=True,
    )
    build_intersections: bpy.props.BoolProperty(
        name="Intersection Meshes",
        description="Build a junction where streets meet, with its own mesh",
        default=True,
    )
    use_local: bpy.props.BoolProperty(
        name="Local Streets",
        description="Use a narrower local street inside the same corridor on some internal roads",
        default=True,
    )
    use_alleys: bpy.props.BoolProperty(
        name="Alleys",
        description="Cut alleys out of larger blocks. They stop at the surrounding carriageway",
        default=True,
    )
    place_parking: bpy.props.BoolProperty(
        name="Parking",
        description="Reserve one wide parcel as a parking lot",
        default=True,
    )
    use_residential: bpy.props.BoolProperty(
        name="Residential",
        description="Place residential buildings on parcels",
        default=True,
    )
    use_commercial: bpy.props.BoolProperty(
        name="Commercial",
        description="Place commercial buildings on parcels",
        default=True,
    )
    use_office: bpy.props.BoolProperty(
        name="Office",
        description="Place office buildings on parcels",
        default=True,
    )
    use_industrial: bpy.props.BoolProperty(
        name="Industrial",
        description="Place industrial buildings on parcels",
        default=True,
    )
    use_mixed: bpy.props.BoolProperty(
        name="Mixed Use",
        description="Place mixed-use buildings with a shopfront and housing above",
        default=True,
    )
    min_floors: bpy.props.IntProperty(
        name="Min Floors",
        description="Lowest floor count the artist allows",
        default=MIN_FLOORS,
        min=1,
        max=120,
        update=_update_min_floors,
    )
    max_floors: bpy.props.IntProperty(
        name="Max Floors",
        description="Highest floor count the artist allows",
        default=MAX_FLOORS,
        min=1,
        max=120,
        update=_update_max_floors,
    )
    floor_height: bpy.props.FloatProperty(
        name="Floor Height",
        description="Scales the style floor height. 3.2 m keeps the style as designed",
        default=FLOOR_HEIGHT,
        min=2.2,
        max=8.0,
        subtype="DISTANCE",
    )
    building_variation: bpy.props.FloatProperty(
        name="Variation",
        description="How far footprints, roofs, and building silhouettes may differ inside the style",
        default=BUILDING_VARIATION,
        min=0.0,
        max=1.0,
        subtype="FACTOR",
    )
    density: bpy.props.FloatProperty(
        name="Density",
        description="Fraction of parcels that receive a building",
        default=DENSITY,
        min=0.0,
        max=1.0,
        subtype="FACTOR",
    )
    style_id: bpy.props.EnumProperty(
        name="Style",
        description="Architectural rules for proportions, roofs, and facades",
        items=_STYLE_ITEMS,
        default=_STYLE_ITEMS[0][0],
    )
    quality: bpy.props.EnumProperty(
        name="Quality",
        description="How much facade and street detail to build",
        items=(
            ("preview", "Preview", "Lighter meshes for fast iteration"),
            ("final", "Final", "Full facade and street detail"),
        ),
        default=QUALITY,
    )
    geometry_detail: bpy.props.EnumProperty(
        name="Geometry Detail",
        description="How finely facades are split into frames, sills, and trim",
        items=(
            ("low", "Low", "Broad facade faces and little trim"),
            ("medium", "Medium", "Windows, sills, and cornices"),
            ("high", "High", "Finer frames and decorative pieces"),
        ),
        default=GEOMETRY_DETAIL,
    )
    use_instancing: bpy.props.BoolProperty(
        name="Instancing",
        description="Share mesh data between repeated parts such as windows and lamps",
        default=True,
    )
    place_trees: bpy.props.BoolProperty(
        name="Trees",
        description="Place street trees when the environment stage runs",
        default=True,
    )
    place_lights: bpy.props.BoolProperty(
        name="Street Lights",
        description="Place street lights when the environment stage runs",
        default=True,
    )
    place_furniture: bpy.props.BoolProperty(
        name="Street Furniture",
        description="Place benches, signs, fences, and stops",
        default=True,
    )
    global_seed: bpy.props.IntProperty(
        name="Global Seed",
        description="Master seed. Layout, buildings, and details each derive their own stream from it",
        default=GLOBAL_SEED,
        min=0,
        max=2**31 - 1,
    )
    status_message: bpy.props.StringProperty(
        name="Status",
        description="Result of the last city operation",
        default="",
        options={"SKIP_SAVE"},
    )
    preset_id: bpy.props.EnumProperty(
        name="Preset",
        description="A shipped city setup. Load Preset copies it into this scene",
        items=_preset_items,
    )
