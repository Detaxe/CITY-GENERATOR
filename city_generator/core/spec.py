# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""Copy a city setup out of the Blender property group."""

from __future__ import annotations

from .contracts import BUILDING_TYPES, CitySpec
from .defaults import (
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
    LAYOUT_TYPE,
    MAX_FLOORS,
    MIN_FLOORS,
    QUALITY,
    ROAD_WIDTH,
    SIDEWALK_WIDTH,
    STYLE_ID,
)


def default_city_spec() -> CitySpec:
    return CitySpec(
        layout_type=LAYOUT_TYPE,
        city_width=CITY_WIDTH,
        city_length=CITY_LENGTH,
        block_width=BLOCK_WIDTH,
        block_length=BLOCK_LENGTH,
        road_width=ROAD_WIDTH,
        sidewalk_width=SIDEWALK_WIDTH,
        lane_count=LANE_COUNT,
        block_variation=BLOCK_VARIATION,
        density=DENSITY,
        building_types=BUILDING_TYPES,
        min_floors=MIN_FLOORS,
        max_floors=MAX_FLOORS,
        floor_height=FLOOR_HEIGHT,
        building_variation=BUILDING_VARIATION,
        style_id=STYLE_ID,
        quality=QUALITY,
        geometry_detail=GEOMETRY_DETAIL,
        use_instancing=True,
        place_trees=True,
        place_lights=True,
        place_furniture=True,
        road_markings=True,
        build_intersections=True,
        global_seed=GLOBAL_SEED,
    )


def spec_from_settings(settings: object) -> CitySpec:
    """Read the scene property group, or any object with the same attributes."""
    building_types = tuple(
        name
        for name, enabled in (
            ("residential", _flag(settings, "use_residential", True)),
            ("commercial", _flag(settings, "use_commercial", True)),
            ("office", _flag(settings, "use_office", True)),
            ("industrial", _flag(settings, "use_industrial", False)),
            ("mixed", _flag(settings, "use_mixed", False)),
        )
        if enabled
    )
    return CitySpec(
        layout_type=settings.layout_type,
        city_width=float(settings.city_width),
        city_length=float(settings.city_length),
        block_width=float(settings.block_width),
        block_length=float(settings.block_length),
        road_width=float(settings.road_width),
        sidewalk_width=float(settings.sidewalk_width),
        lane_count=int(settings.lane_count),
        block_variation=float(settings.block_variation),
        density=float(settings.density),
        building_types=building_types,
        min_floors=int(settings.min_floors),
        max_floors=int(settings.max_floors),
        floor_height=float(settings.floor_height),
        building_variation=float(settings.building_variation),
        style_id=settings.style_id,
        quality=settings.quality,
        geometry_detail=settings.geometry_detail,
        use_instancing=bool(settings.use_instancing),
        place_trees=bool(settings.place_trees),
        place_lights=bool(settings.place_lights),
        place_furniture=bool(settings.place_furniture),
        road_markings=bool(settings.road_markings),
        build_intersections=bool(settings.build_intersections),
        global_seed=int(settings.global_seed),
        use_local=_flag(settings, "use_local", True),
        use_alleys=_flag(settings, "use_alleys", True),
        place_parking=_flag(settings, "place_parking", True),
    )


def _flag(settings: object, name: str, default: bool) -> bool:
    if not hasattr(settings, name):
        return default
    return bool(getattr(settings, name))
