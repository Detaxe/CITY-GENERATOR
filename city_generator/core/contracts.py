# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""Data passed between generation stages.

These records are plain values. They do not reference Blender IDs, so a stage
can be tested without a scene. Mesh builders in later phases consume them.
"""

from __future__ import annotations

from dataclasses import dataclass

BUILDING_TYPES = ("residential", "commercial", "office", "industrial", "mixed")
LAYOUT_GRID = "grid"
LAYOUT_RADIAL = "radial"
LAYOUTS = (LAYOUT_GRID, LAYOUT_RADIAL)
ROAD_CLASSES = ("main", "secondary", "local", "alley")
QUALITIES = ("preview", "final")
GEOMETRY_DETAILS = ("low", "medium", "high")


@dataclass(frozen=True)
class CitySpec:
    """The artist-facing setup, already copied off the Blender properties."""

    layout_type: str
    city_width: float
    city_length: float
    block_width: float
    block_length: float
    road_width: float
    sidewalk_width: float
    lane_count: int
    block_variation: float
    density: float
    building_types: tuple[str, ...]
    min_floors: int
    max_floors: int
    floor_height: float
    building_variation: float
    style_id: str
    quality: str
    geometry_detail: str
    use_instancing: bool
    place_trees: bool
    place_lights: bool
    place_furniture: bool
    road_markings: bool
    build_intersections: bool
    global_seed: int
    use_local: bool = True
    use_alleys: bool = True
    place_parking: bool = True
