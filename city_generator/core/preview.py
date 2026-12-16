# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""Text the sidebar shows before any mesh exists."""

from __future__ import annotations

from dataclasses import dataclass

from .contracts import GEOMETRY_DETAILS, LAYOUT_GRID, LAYOUT_RADIAL, QUALITIES, CitySpec
from .errors import CityGeneratorError
from .district import MAX_BLOCKS
from .grid_metrics import plan_grid
from .styles import Style, resolved_floor_range


@dataclass(frozen=True)
class CityPreview:
    count_x: int
    count_y: int
    extent_x: float
    extent_y: float
    issues: tuple[str, ...]
    lines: tuple[str, ...] = ()

    def summary_lines(self, spec: CitySpec) -> tuple[str, ...]:
        if self.lines:
            return self.lines
        if self.count_x < 1 or self.count_y < 1:
            return ()
        return (
            f"Grid plan: {self.count_x} x {self.count_y} blocks",
            (
                f"Uses {format_meters(self.extent_x)} x {format_meters(self.extent_y)} m"
                f" of {format_meters(spec.city_width)} x {format_meters(spec.city_length)} m"
            ),
        )


def preview_city(spec: CitySpec, known_style_ids: tuple[str, ...]) -> CityPreview:
    """Collect every setup problem and the fitted block count when the grid fits."""
    issues: list[str] = []
    count_x = 0
    count_y = 0
    extent_x = 0.0
    extent_y = 0.0
    lines: tuple[str, ...] = ()
    if spec.layout_type == LAYOUT_RADIAL:
        try:
            from .district import build_district
            from .random_utils import SeedSet

            district = build_district(spec, SeedSet.from_global(int(spec.global_seed)).layout_seed)
        except CityGeneratorError as exc:
            issues.append(str(exc))
        else:
            count_x = max(1, district.block_count)
            count_y = 1
            extent_x, extent_y = district.extent
            lines = district.summary
    elif spec.layout_type != LAYOUT_GRID:
        issues.append("Layout must be Grid or Radial.")
    else:
        try:
            plan = plan_grid(spec)
        except CityGeneratorError as exc:
            issues.append(str(exc))
        else:
            count_x = plan.count_x
            count_y = plan.count_y
            extent_x = plan.extent_x
            extent_y = plan.extent_y
            if count_x * count_y > MAX_BLOCKS:
                issues.append(
                    f"This grid is {count_x * count_y} blocks. Use at most {MAX_BLOCKS}, or larger blocks."
                )
    if spec.density < 0.0 or spec.density > 1.0:
        issues.append("Density must be from 0 to 1.")
    elif spec.density > 0.0 and not spec.building_types:
        issues.append("Select at least one building type, or set density to 0.")
    if spec.style_id not in known_style_ids:
        issues.append(f"Unknown architectural style '{spec.style_id}'.")
    if spec.min_floors > spec.max_floors:
        issues.append("Minimum floors cannot exceed maximum floors.")
    if spec.min_floors < 1 or spec.max_floors < 1:
        issues.append("Floor counts must be at least 1.")
    if spec.quality not in QUALITIES:
        issues.append("Quality must be Preview or Final.")
    if spec.geometry_detail not in GEOMETRY_DETAILS:
        issues.append("Geometry detail must be Low, Medium, or High.")
    if spec.lane_count < 1:
        issues.append("Lane count must be at least 1.")
    if not 0.0 <= spec.block_variation <= 1.0 or not 0.0 <= spec.building_variation <= 1.0:
        issues.append("Variation must be from 0 to 1.")
    return CityPreview(
        count_x=count_x,
        count_y=count_y,
        extent_x=extent_x,
        extent_y=extent_y,
        issues=tuple(issues),
        lines=lines,
    )


def corridor_line(spec: CitySpec) -> str:
    corridor = spec.road_width + 2.0 * spec.sidewalk_width
    return (
        f"Corridor {format_meters(corridor)} m. "
        f"Road {format_meters(spec.road_width)} m, "
        f"sidewalks {format_meters(spec.sidewalk_width)} m each."
    )


def wrap_text(text: str, width: int = 32) -> tuple[str, ...]:
    """Break a sentence on spaces so a narrow sidebar can show every word."""
    words = text.split()
    if not words:
        return ()
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        trial = f"{current} {word}"
        if len(trial) > width and current:
            lines.append(current)
            current = word
        else:
            current = trial
    lines.append(current)
    return tuple(lines)


def floor_band_line(spec: CitySpec, style: Style) -> str:
    """Describe the floor range the building stage will actually use."""
    overlap_low = max(spec.min_floors, style.floor_min)
    overlap_high = min(spec.max_floors, style.floor_max)
    if spec.min_floors > spec.max_floors or overlap_low > overlap_high:
        return (
            f"{style.label} prefers {style.floor_min}-{style.floor_max} floors,"
            " so your range is kept"
        )
    low, high = resolved_floor_range(spec.min_floors, spec.max_floors, style)
    if low == high:
        band = f"{low} floors"
    else:
        band = f"{low}-{high} floors"
    return f"{style.label}: {band}"


def format_meters(value: float) -> str:
    if abs(value - round(value)) < 1e-6:
        return str(int(round(value)))
    return f"{value:.1f}"
