# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""Grid dimensions and centerlines.

The city sits on the XY plane with its outer corner at the origin. A street
corridor is one carriageway with a sidewalk on each side. Blocks are the land
between corridors. Road centerlines stay on this regular pitch. Block variation
moves parcel splits later; it does not bend the streets.

For n blocks along an axis:

    corridor = road_width + 2 * sidewalk_width
    pitch = block_size + corridor
    extent = n * pitch + corridor
    center of road i = sidewalk_width + road_width / 2 + i * pitch
    block i starts at i * pitch + corridor

The city width and length are maximums. Whole blocks are fitted inside them,
and the unused margin stays empty.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .contracts import LAYOUT_GRID, CitySpec
from .errors import CityGeneratorError


@dataclass(frozen=True)
class GridPlan:
    """A fitted rectangular street grid."""

    count_x: int
    count_y: int
    corridor: float
    pitch_x: float
    pitch_y: float
    extent_x: float
    extent_y: float
    block_width: float
    block_length: float
    road_width: float
    sidewalk_width: float


def street_corridor(road_width: float, sidewalk_width: float) -> float:
    return road_width + 2.0 * sidewalk_width


def plan_grid(spec: CitySpec) -> GridPlan:
    """Fit as many whole blocks as the city size allows."""
    if spec.layout_type != LAYOUT_GRID:
        raise CityGeneratorError("Grid is the only layout available in this version.")
    _require_finite_size("City width", spec.city_width)
    _require_finite_size("City length", spec.city_length)
    _require_finite_size("Block width", spec.block_width)
    _require_finite_size("Block length", spec.block_length)
    _require_finite_size("Road width", spec.road_width)
    if not math.isfinite(spec.sidewalk_width) or spec.sidewalk_width < 0.0:
        raise CityGeneratorError("Sidewalk width cannot be negative.")

    corridor = street_corridor(spec.road_width, spec.sidewalk_width)
    pitch_x = spec.block_width + corridor
    pitch_y = spec.block_length + corridor
    count_x = _block_count(spec.city_width, pitch_x, corridor)
    count_y = _block_count(spec.city_length, pitch_y, corridor)
    if count_x < 1 or count_y < 1:
        needs = []
        if count_x < 1:
            needs.append(f"Width needs at least {_meters(spec.block_width + 2.0 * corridor)} m")
        if count_y < 1:
            needs.append(f"Length needs at least {_meters(spec.block_length + 2.0 * corridor)} m")
        raise CityGeneratorError(
            "Too small for one block. " + ". ".join(needs) + ". Streets are included."
        )
    return GridPlan(
        count_x=count_x,
        count_y=count_y,
        corridor=corridor,
        pitch_x=pitch_x,
        pitch_y=pitch_y,
        extent_x=count_x * pitch_x + corridor,
        extent_y=count_y * pitch_y + corridor,
        block_width=spec.block_width,
        block_length=spec.block_length,
        road_width=spec.road_width,
        sidewalk_width=spec.sidewalk_width,
    )


def road_centers(count: int, pitch: float, sidewalk_width: float, road_width: float) -> tuple[float, ...]:
    """Centerline positions for the count+1 roads that bound the blocks."""
    first = sidewalk_width + road_width / 2.0
    return tuple(first + index * pitch for index in range(count + 1))


def block_spans(count: int, pitch: float, corridor: float, block_size: float) -> tuple[tuple[float, float], ...]:
    """Inclusive-exclusive land intervals for each block along one axis."""
    spans = []
    for index in range(count):
        start = index * pitch + corridor
        spans.append((start, start + block_size))
    return tuple(spans)


def carriageway_interval(center: float, road_width: float) -> tuple[float, float]:
    half = road_width / 2.0
    return center - half, center + half


def intersection_points(plan: GridPlan) -> tuple[tuple[float, float], ...]:
    """Junction centers, one row of X positions at a time."""
    xs = road_centers(plan.count_x, plan.pitch_x, plan.sidewalk_width, plan.road_width)
    ys = road_centers(plan.count_y, plan.pitch_y, plan.sidewalk_width, plan.road_width)
    return tuple((x, y) for y in ys for x in xs)


def _block_count(city_size: float, pitch: float, corridor: float) -> int:
    usable = city_size - corridor
    if usable < pitch:
        return 0
    return int(usable // pitch)


def _require_finite_size(label: str, value: float) -> None:
    if not math.isfinite(value) or value <= 0.0:
        raise CityGeneratorError(f"{label} must be greater than zero.")


def _meters(value: float) -> str:
    if abs(value - round(value)) < 1e-6:
        return str(int(round(value)))
    return f"{value:.1f}"
