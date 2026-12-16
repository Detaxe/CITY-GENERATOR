# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""Turn parcels into building instructions.

Each parcel forks its own stream from the building seed, so editing one lot
does not reshuffle the others. The layout seed has already chosen the parking
lot. Empty lots stay yards. A block with room and a mid-range density still
receives at least one building.
"""

from __future__ import annotations

from dataclasses import dataclass

from .contracts import CitySpec
from .defaults import FLOOR_HEIGHT
from .district import District, Parcel
from .errors import CityGeneratorError
from .geometry import footprint_corners, point_in_polygon
from .random_utils import Stream
from .styles import Style, resolved_floor_range, style_by_id

_TYPE_ROLE = {
    "residential": "residential",
    "commercial": "commercial",
    "office": "office",
    "industrial": "industrial",
    "mixed": "mixed_use",
}


@dataclass(frozen=True)
class BuildingPlan:
    parcel_id: str
    kind: str
    role: str
    center: tuple[float, float]
    width: float
    depth: float
    rotation: float
    corners: tuple[tuple[float, float], ...]
    floors: int
    floor_height: float
    ground_height: float
    podium_floors: int
    roof: str
    bay_width: float
    pier_width: float
    window_width: float
    window_height: float
    sill_height: float
    projection: float
    cornice_height: float
    parapet_height: float
    balcony_depth: float
    balcony_floors: tuple[int, ...]
    entrance_width: float
    entrance_height: float
    storefront: bool
    curtain: bool
    shade: str
    style_id: str
    massing: str
    anchor: int

    def contains(self, x: float, y: float, margin: float = 0.05) -> bool:
        return point_in_polygon(x, y, self.corners) or _near_edge(x, y, self.corners, margin)


@dataclass(frozen=True)
class BuildingSet:
    buildings: tuple[BuildingPlan, ...]
    lot_use: tuple[tuple[str, str], ...]

    def use_of(self, parcel_id: str) -> str:
        for key, use in self.lot_use:
            if key == parcel_id:
                return use
        return "yard"


def plan_buildings(spec: CitySpec, district: District, building_seed: int, style: Style | None = None) -> BuildingSet:
    if spec.density < 0.0 or spec.density > 1.0:
        raise CityGeneratorError("Density must be from 0 to 1.")
    if spec.density > 0.0 and not spec.building_types:
        raise CityGeneratorError("Select at least one building type, or set density to 0.")
    style = style or style_by_id(spec.style_id)
    parent = Stream(building_seed)
    uses = {parcel.id: "yard" for parcel in district.parcels}
    if district.parking_id in uses:
        uses[district.parking_id] = "parking"
    buildings: list[BuildingPlan] = []
    for parcel in district.parcels:
        if uses[parcel.id] == "parking":
            continue
        plan = _plan_parcel(spec, style, parcel, parent.fork("parcel", parcel.id))
        if plan is None:
            continue
        uses[parcel.id] = "build"
        buildings.append(plan)
    if spec.density >= 0.35 and spec.building_types:
        _fill_empty_blocks(spec, style, district, parent, uses, buildings)
    return BuildingSet(tuple(buildings), tuple(sorted(uses.items())))


def _fill_empty_blocks(spec, style, district: District, parent: Stream, uses: dict, buildings: list) -> None:
    by_block: dict[str, list[Parcel]] = {}
    for parcel in district.parcels:
        by_block.setdefault(parcel.block_id, []).append(parcel)
    built_blocks = {parcel.block_id for parcel in district.parcels if uses.get(parcel.id) == "build"}
    for block_id, parcels in by_block.items():
        if block_id in built_blocks:
            continue
        candidates = [parcel for parcel in parcels if uses.get(parcel.id) == "yard"]
        if not candidates:
            continue
        chosen = max(candidates, key=lambda parcel: parcel.frontage * parcel.depth)
        plan = _plan_parcel(spec, style, chosen, parent.fork("parcel", chosen.id), force=True)
        if plan is None:
            continue
        uses[chosen.id] = "build"
        buildings.append(plan)


def _plan_parcel(spec: CitySpec, style: Style, parcel: Parcel, stream: Stream, force: bool = False) -> BuildingPlan | None:
    effective = min(1.0, spec.density * (0.45 + 0.7 * style.density_bias))
    if not force and stream.fork("use").random() > effective:
        return None
    footprint = _footprint(parcel, style, stream.fork("size"), spec.building_variation)
    if footprint is None:
        return None
    center, width, depth = footprint
    corners = footprint_corners(center[0], center[1], width, depth, parcel.rotation)
    if not all(point_in_polygon(x, y, parcel.polygon, eps=0.08) for x, y in corners):
        return None
    kind = _choose_type(parcel, spec.building_types, stream.fork("type"))
    low, high = resolved_floor_range(spec.min_floors, spec.max_floors, style)
    if kind == "industrial":
        high = max(low, min(high, max(style.floor_max, low)))
        high = min(high, max(low, 3))
    floors = stream.fork("floors").randint(low, high)
    scale = spec.floor_height / FLOOR_HEIGHT if FLOOR_HEIGHT else 1.0
    floor_height = style.floor_height * scale
    ground_height = floor_height * style.ground_floor_scale
    podium = _podium(style, floors, stream.fork("podium"))
    roof = _roof(style, kind, stream.fork("roof"), spec.building_variation)
    facade = style.facade
    pier = facade.pier_width
    window_width = facade.window_width
    if kind == "office":
        pier *= 0.72
        window_width = min(facade.bay_width - pier - 0.05, window_width * 1.08)
    if kind == "industrial":
        pier *= 1.05
    sill = facade.sill_height * scale
    window_height = facade.window_height_ratio * style.floor_height * scale
    if sill + window_height > floor_height - 0.15:
        window_height = max(0.4, floor_height - sill - 0.15)
    entrance_height = min(facade.entrance_height * scale, ground_height - 0.05)
    balconies = _balconies(kind, floors, facade.balcony_probability, facade.balcony_depth, stream.fork("balcony"))
    massing, anchor = _massing(kind, floors, width, depth, style, stream.fork("massing"), spec.building_variation)
    return BuildingPlan(
        parcel_id=parcel.id,
        kind=kind,
        role=_TYPE_ROLE[kind],
        center=center,
        width=width,
        depth=depth,
        rotation=parcel.rotation,
        corners=corners,
        floors=floors,
        floor_height=floor_height,
        ground_height=ground_height,
        podium_floors=podium,
        roof=roof,
        bay_width=facade.bay_width,
        pier_width=max(0.08, pier),
        window_width=max(0.3, window_width),
        window_height=window_height,
        sill_height=max(0.02, sill),
        projection=max(0.04, min(0.22, facade.recess if facade.recess > 0 else 0.08)),
        cornice_height=facade.cornice_height * scale,
        parapet_height=facade.parapet_height * scale,
        balcony_depth=facade.balcony_depth,
        balcony_floors=balconies,
        entrance_width=min(facade.entrance_width, max(0.9, width * 0.45)),
        entrance_height=max(1.8, entrance_height),
        storefront=kind in {"commercial", "mixed"},
        curtain=kind == "office",
        shade=stream.fork("shade").choice(("a", "b", "c")),
        style_id=style.id,
        massing=massing,
        anchor=anchor,
    )


def _footprint(parcel: Parcel, style: Style, stream: Stream, variation: float):
    side = max(0.25, style.setback * 0.45)
    front_gap = max(1.15, style.setback * 0.5)
    rear_gap = max(0.4, style.setback * 0.8)
    usable_w = parcel.frontage - side * 2.0
    usable_d = parcel.depth - front_gap - rear_gap
    if usable_w < 4.2 or usable_d < 4.2:
        return None
    low, high = style.depth_to_width
    picked = low + (high - low) * stream.random()
    mid = (low + high) * 0.5
    ratio = mid + (picked - mid) * (0.35 + 0.65 * variation)
    shrink = stream.random() * max(0.0, min(1.0, variation))
    width = usable_w * (1.0 - 0.42 * shrink)
    width = min(usable_w, max(4.2, width))
    depth = min(usable_d, max(4.2, width * ratio))
    if depth >= usable_d and ratio > 0:
        width = min(width, max(4.2, depth / ratio))
    if width < 4.2 or depth < 4.2 or width > usable_w + 1e-6 or depth > usable_d + 1e-6:
        return None
    leftover = max(0.0, usable_w - width)
    along = (stream.random() - 0.5) * leftover
    local_x = along
    local_y = -parcel.depth * 0.5 + front_gap + depth * 0.5
    from .geometry import rotate_xy

    offset = rotate_xy(local_x, local_y, parcel.rotation)
    center = (parcel.center[0] + offset[0], parcel.center[1] + offset[1])
    return center, width, depth


def _choose_type(parcel: Parcel, enabled: tuple[str, ...], stream: Stream) -> str:
    weights = []
    for kind in enabled:
        if kind == "commercial":
            weight = 1.45 if parcel.corner else 0.65
        elif kind == "office":
            weight = 1.15 if parcel.frontage >= 16.0 else 0.55
        elif kind == "industrial":
            weight = 0.9 if parcel.depth >= 14.0 else 0.35
        elif kind == "mixed":
            weight = 1.0
        else:
            weight = 0.7 if parcel.corner else 1.2
        weights.append(weight)
    pick = stream.random() * sum(weights)
    running = 0.0
    for kind, weight in zip(enabled, weights):
        running += weight
        if pick <= running:
            return kind
    return enabled[-1]


def _podium(style: Style, floors: int, stream: Stream) -> int:
    low, high = style.podium_floors
    if floors < 2 or high <= 0:
        return 0
    high = min(high, floors - 1)
    low = min(low, high)
    if high <= 0:
        return 0
    return stream.randint(low, high)


def _massing(kind: str, floors: int, width: float, depth: float, style: Style, stream: Stream, variation: float) -> tuple[str, int]:
    """Pick a silhouette. Low variation stays a single bar so a strict setup stays calm."""
    anchor = -1 if stream.random() < 0.5 else 1
    if variation < 0.12:
        return "bar", anchor
    wide = width >= 11.0 and depth >= 7.5
    tall = floors >= 5 and min(width, depth) >= 8.0
    options = ["bar", "bar"]
    if style.id == "modern":
        if tall:
            options.extend(("setback", "setback", "tower", "tower"))
        if wide and floors >= 4:
            options.append("wing")
    elif style.id == "european":
        if wide:
            options.extend(("row", "row", "wing", "wing"))
        if floors >= 4:
            options.append("setback")
    elif style.id == "suburban":
        if width >= 9.0 and depth >= 7.0:
            options.extend(("wing", "wing", "row" if width >= 12.0 else "wing"))
    elif depth >= 9.0 and width >= 8.0:
        options.extend(("wing", "wing"))
    if kind == "office" and tall:
        options.extend(("tower", "setback"))
    if kind == "industrial":
        options = [item for item in options if item in {"bar", "wing"}] or ["bar"]
    mode = stream.choice(tuple(options))
    if mode == "tower" and not tall:
        mode = "setback" if floors >= 4 else "bar"
    if mode == "row" and width < 12.0:
        mode = "wing" if wide else "bar"
    if mode == "setback" and floors < 4:
        mode = "bar"
    if mode == "wing" and (width < 8.0 or depth < 7.0):
        mode = "bar"
    return mode, anchor


def _roof(style: Style, kind: str, stream: Stream, variation: float) -> str:
    if kind == "industrial" and "shed" in style.roof_variants:
        return "shed"
    if len(style.roof_variants) == 1 or variation < 0.08:
        return style.roof
    return stream.choice(style.roof_variants)


def _balconies(kind: str, floors: int, probability: float, depth: float, stream: Stream) -> tuple[int, ...]:
    if depth <= 0.05 or floors < 2:
        return ()
    chance = probability
    if kind == "residential":
        chance = min(1.0, chance + 0.28)
    elif kind == "mixed":
        chance = min(1.0, chance + 0.12)
    elif kind == "office":
        chance *= 0.22
    elif kind == "commercial":
        chance *= 0.4
    else:
        chance = 0.0
    chosen = []
    for floor in range(1, floors):
        if stream.random() < chance:
            chosen.append(floor)
    return tuple(chosen)


def _near_edge(x: float, y: float, corners: tuple[tuple[float, float], ...], margin: float) -> bool:
    del margin
    return point_in_polygon(x, y, corners)
