# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""Street network, blocks, and parcels.

Grid centerlines stay on the pitch from grid_metrics. Narrower road classes
sit in that same corridor, so the sidewalk grows and the blocks do not move.
Alleys and local cuts are taken out of the block, and they stop at the
surrounding carriageway instead of running through it.

Radial districts use the same parcel record: a lot polygon plus the rectangle
a building is allowed to occupy.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .contracts import LAYOUT_GRID, LAYOUT_RADIAL, CitySpec
from .errors import CityGeneratorError
from .geometry import (
    Guide,
    Poly,
    Rect,
    Sample,
    arc_steps,
    rect_poly,
    sector_points,
    subtract_many,
)
from .grid_metrics import block_spans, plan_grid, road_centers
from .random_utils import Stream

MAX_BLOCKS = 36
ROAD_Z = (0.0, 0.05)
WALK_Z = (0.0, 0.18)
MARK_Z = (0.052, 0.068)
LOT_Z = (0.0, 0.18)

_CLASS_SCALE = {"main": 1.0, "secondary": 0.75, "local": 0.55, "alley": 0.38}


@dataclass(frozen=True)
class Parcel:
    id: str
    polygon: tuple[tuple[float, float], ...]
    center: tuple[float, float]
    rotation: float
    frontage: float
    depth: float
    corner: bool
    block_id: str


@dataclass(frozen=True)
class District:
    layout: str
    extent: tuple[float, float]
    summary: tuple[str, ...]
    surfaces: tuple[Poly, ...]
    parcels: tuple[Parcel, ...]
    guides: tuple[Guide, ...]
    samples: tuple[Sample, ...]
    parking_id: str | None
    block_count: int


def layout_signature(spec: CitySpec) -> str:
    """Geometry that streets depend on. Building sliders are not included."""
    values = (
        spec.layout_type,
        round(spec.city_width, 3),
        round(spec.city_length, 3),
        round(spec.block_width, 3),
        round(spec.block_length, 3),
        round(spec.road_width, 3),
        round(spec.sidewalk_width, 3),
        int(spec.lane_count),
        round(spec.block_variation, 3),
        bool(spec.use_local),
        bool(spec.use_alleys),
        bool(spec.build_intersections),
        bool(spec.road_markings),
        bool(spec.place_parking),
    )
    return "|".join(str(value) for value in values)


def build_district(spec: CitySpec, layout_seed: int) -> District:
    if spec.layout_type == LAYOUT_GRID:
        return _build_grid(spec, Stream(layout_seed))
    if spec.layout_type == LAYOUT_RADIAL:
        return _build_radial(spec, Stream(layout_seed))
    raise CityGeneratorError("Layout must be Grid or Radial.")


def class_width(kind: str, road_width: float) -> float:
    width = road_width * _CLASS_SCALE[kind]
    if kind == "alley":
        width = min(max(2.5, width), road_width * 0.55)
    elif kind == "local":
        width = max(3.2, width)
    return min(width, road_width)


def _road_class(index: int, count_blocks: int, use_local: bool) -> str:
    last = count_blocks
    if index == 0 or index == last:
        return "main"
    if use_local and count_blocks >= 4 and index % 3 == 1:
        return "local"
    if count_blocks >= 3 and index % 2 == 0:
        return "main"
    return "secondary"


def _build_grid(spec: CitySpec, stream: Stream) -> District:
    plan = plan_grid(spec)
    if plan.count_x * plan.count_y > MAX_BLOCKS:
        raise CityGeneratorError(
            f"This grid is {plan.count_x * plan.count_y} blocks. "
            f"Use at most {MAX_BLOCKS}, or larger blocks, so the scene stays editable."
        )
    xs = road_centers(plan.count_x, plan.pitch_x, plan.sidewalk_width, plan.road_width)
    ys = road_centers(plan.count_y, plan.pitch_y, plan.sidewalk_width, plan.road_width)
    x_class = [_road_class(index, plan.count_x, spec.use_local) for index in range(plan.count_x + 1)]
    y_class = [_road_class(index, plan.count_y, spec.use_local) for index in range(plan.count_y + 1)]
    # A 2 by 2 grid has no local class on the frame. One internal road becomes
    # local when the toggle is on and there is only a single internal street.
    if spec.use_local and plan.count_x < 4 and plan.count_x >= 2:
        x_class[1] = "local"
    if spec.use_local and plan.count_y < 4 and plan.count_y >= 2 and plan.count_x < 4:
        y_class[plan.count_y // 2] = "secondary"
    x_width = [class_width(kind, spec.road_width) for kind in x_class]
    y_width = [class_width(kind, spec.road_width) for kind in y_class]
    x_spans = block_spans(plan.count_x, plan.pitch_x, plan.corridor, plan.block_width)
    y_spans = block_spans(plan.count_y, plan.pitch_y, plan.corridor, plan.block_length)

    roads: list[Rect] = []
    junctions: list[Rect] = []
    sidewalks: list[Rect] = []
    guides: list[Guide] = []
    junction_role = "intersections" if spec.build_intersections else "roads"

    for index, center in enumerate(xs):
        half = x_width[index] * 0.5
        guides.append(Guide(((center, ys[0]), (center, ys[-1])), x_class[index]))
        for y_index in range(len(ys) - 1):
            y0 = ys[y_index] + y_width[y_index] * 0.5
            y1 = ys[y_index + 1] - y_width[y_index + 1] * 0.5
            if y1 - y0 > 0.2:
                roads.append(Rect(center - half, y0, center + half, y1, x_class[index], "y"))
        _sidewalk_bands(
            sidewalks,
            axis="y",
            index=index,
            center=center,
            half=half,
            pitch=plan.pitch_x,
            along_pitch=plan.pitch_y,
            corridor=plan.corridor,
            along_centers=ys,
            along_widths=y_width,
            kind="sidewalk",
        )
    for index, center in enumerate(ys):
        half = y_width[index] * 0.5
        guides.append(Guide(((xs[0], center), (xs[-1], center)), y_class[index]))
        for x_index in range(len(xs) - 1):
            x0 = xs[x_index] + x_width[x_index] * 0.5
            x1 = xs[x_index + 1] - x_width[x_index + 1] * 0.5
            if x1 - x0 > 0.2:
                roads.append(Rect(x0, center - half, x1, center + half, y_class[index], "x"))
        _sidewalk_bands(
            sidewalks,
            axis="x",
            index=index,
            center=center,
            half=half,
            pitch=plan.pitch_y,
            along_pitch=plan.pitch_x,
            corridor=plan.corridor,
            along_centers=xs,
            along_widths=x_width,
            kind="sidewalk",
        )
    for y_index, y_center in enumerate(ys):
        for x_index, x_center in enumerate(xs):
            half_x = x_width[x_index] * 0.5
            half_y = y_width[y_index] * 0.5
            junctions.append(
                Rect(
                    x_center - half_x,
                    y_center - half_y,
                    x_center + half_x,
                    y_center + half_y,
                    "junction",
                    "",
                )
            )
            _corner_sidewalks(
                sidewalks,
                x_index,
                y_index,
                x_center,
                y_center,
                half_x,
                half_y,
                plan.pitch_x,
                plan.pitch_y,
                plan.corridor,
            )

    parcels: list[Parcel] = []
    alley_roads: list[Rect] = []
    alley_walks: list[Rect] = []
    for y_index, (y0, y1) in enumerate(y_spans):
        for x_index, (x0, x1) in enumerate(x_spans):
            block_id = f"b{x_index}-{y_index}"
            cuts = _block_cuts(
                stream.fork("cut", block_id),
                spec,
                x0,
                y0,
                x1,
                y1,
                xs[x_index],
                xs[x_index + 1],
                ys[y_index],
                ys[y_index + 1],
                x_width[x_index],
                x_width[x_index + 1],
                y_width[y_index],
                y_width[y_index + 1],
            )
            for rect in cuts["roads"]:
                alley_roads.append(rect)
                guides.append(Guide((rect.center(), rect.center()), rect.kind))
            # Real centerline from the rect ends, along its long axis.
            for rect in cuts["roads"]:
                if rect.axis == "x":
                    guides[-1] = Guide(((rect.x0, (rect.y0 + rect.y1) * 0.5), (rect.x1, (rect.y0 + rect.y1) * 0.5)), rect.kind)
                else:
                    guides[-1] = Guide((((rect.x0 + rect.x1) * 0.5, rect.y0), ((rect.x0 + rect.x1) * 0.5, rect.y1)), rect.kind)
            alley_walks.extend(cuts["walks"])
            parcels.extend(
                _parcels_for_block(
                    stream.fork("parcels", block_id),
                    spec,
                    block_id,
                    x0,
                    y0,
                    x1,
                    y1,
                    cuts["corridors"],
                )
            )

    sidewalks.extend(alley_walks)
    roads.extend(alley_roads)
    cutters = roads + junctions
    sidewalks = list(subtract_many(sidewalks, cutters))

    surfaces = _grid_surfaces(spec, roads, junctions, sidewalks, junction_role)
    samples = _samples_from_rects(sidewalks, junctions)
    parking = _choose_parking(parcels, stream, spec.place_parking)
    classes = sorted({rect.kind for rect in roads})
    summary = (
        f"Grid plan: {plan.count_x} x {plan.count_y} blocks",
        (
            f"Uses {_meters(plan.extent_x)} x {_meters(plan.extent_y)} m"
            f" of {_meters(spec.city_width)} x {_meters(spec.city_length)} m"
        ),
        "Streets: " + ", ".join(classes),
    )
    return District(
        layout=LAYOUT_GRID,
        extent=(plan.extent_x, plan.extent_y),
        summary=summary,
        surfaces=tuple(surfaces),
        parcels=tuple(parcels),
        guides=tuple(guides),
        samples=tuple(samples),
        parking_id=parking,
        block_count=plan.count_x * plan.count_y,
    )


def _sidewalk_bands(
    sidewalks: list[Rect],
    *,
    axis: str,
    index: int,
    center: float,
    half: float,
    pitch: float,
    along_pitch: float,
    corridor: float,
    along_centers: tuple[float, ...],
    along_widths: list[float],
    kind: str,
) -> None:
    """Sidewalks beside one road, between the crossing corridors.

    Corner pieces are added separately, so these bands stop at the block edge
    and do not cover the intersection sidewalks.
    """
    del along_widths
    near = index * pitch
    far = index * pitch + corridor
    bands = ((near, center - half), (center + half, far))
    for along_index in range(len(along_centers) - 1):
        a0 = along_index * along_pitch + corridor
        a1 = (along_index + 1) * along_pitch
        if a1 - a0 <= 0.2:
            continue
        for b0, b1 in bands:
            if b1 - b0 <= 0.08:
                continue
            if axis == "y":
                sidewalks.append(Rect(b0, a0, b1, a1, kind, "y"))
            else:
                sidewalks.append(Rect(a0, b0, a1, b1, kind, "x"))


def _corner_sidewalks(
    sidewalks: list[Rect],
    x_index: int,
    y_index: int,
    x_center: float,
    y_center: float,
    half_x: float,
    half_y: float,
    pitch_x: float,
    pitch_y: float,
    corridor: float,
) -> None:
    x_bands = (
        (x_index * pitch_x, x_center - half_x),
        (x_center + half_x, x_index * pitch_x + corridor),
    )
    y_bands = (
        (y_index * pitch_y, y_center - half_y),
        (y_center + half_y, y_index * pitch_y + corridor),
    )
    # Corners of the crossing, then the sidewalks that run beside the junction
    # itself. Together they pave the corridor intersection outside the carriageway.
    for x0, x1 in x_bands:
        for y0, y1 in y_bands:
            if x1 - x0 > 0.08 and y1 - y0 > 0.08:
                sidewalks.append(Rect(x0, y0, x1, y1, "sidewalk", ""))
    road_x0, road_x1 = x_center - half_x, x_center + half_x
    road_y0, road_y1 = y_center - half_y, y_center + half_y
    for y0, y1 in y_bands:
        if y1 - y0 > 0.08 and road_x1 - road_x0 > 0.08:
            sidewalks.append(Rect(road_x0, y0, road_x1, y1, "sidewalk", "x"))
    for x0, x1 in x_bands:
        if x1 - x0 > 0.08 and road_y1 - road_y0 > 0.08:
            sidewalks.append(Rect(x0, road_y0, x1, road_y1, "sidewalk", "y"))


def _block_cuts(
    stream: Stream,
    spec: CitySpec,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    x_west: float,
    x_east: float,
    y_south: float,
    y_north: float,
    w_west: float,
    w_east: float,
    w_south: float,
    w_north: float,
) -> dict[str, list[Rect]]:
    empty: dict[str, list[Rect]] = {"roads": [], "walks": [], "corridors": []}
    width = x1 - x0
    depth = y1 - y0
    long_side = max(width, depth)
    if long_side < 26.0:
        return empty
    roll = stream.random()
    along_x = width >= depth
    kind = ""
    road = 0.0
    walk = 0.0
    if spec.use_local and long_side >= 34.0 and roll < 0.42:
        kind = "local"
        road = class_width("local", spec.road_width)
        walk = min(1.15, max(0.4, spec.sidewalk_width * 0.55))
    elif spec.use_alleys and roll < 0.88:
        kind = "alley"
        road = class_width("alley", spec.road_width)
        walk = min(0.7, max(0.0, spec.sidewalk_width * 0.35))
    else:
        return empty
    corridor = road + 2.0 * walk
    span = long_side
    if span - corridor < 14.0:
        return empty
    margin = 6.5
    usable = span - corridor - 2.0 * margin
    if usable < 1.0:
        offset = (span - corridor) * 0.5
    else:
        offset = margin + usable * (0.32 + 0.36 * stream.random())
    if along_x:
        cut0 = x0 + offset
        cut1 = cut0 + corridor
        road0 = cut0 + walk
        road1 = road0 + road
        y_a = y_south + w_south * 0.5
        y_b = y_north - w_north * 0.5
        if y_b - y_a <= road:
            return empty
        cy0 = (y_a + y_b) * 0.5 - road * 0.5
        # A cut parallel to Y, across the shorter or longer X. along_x means
        # the long side is X, so the cut runs north-south and splits X.
        roads = [Rect(road0, y_a, road1, y_b, kind, "y")]
        walks = []
        if walk > 0.05:
            walks.append(Rect(cut0, y0, road0, y1, "sidewalk", "y"))
            walks.append(Rect(road1, y0, cut1, y1, "sidewalk", "y"))
        return {"roads": roads, "walks": walks, "corridors": [Rect(cut0, y0, cut1, y1, kind, "y")]}
    cut0 = y0 + offset
    cut1 = cut0 + corridor
    road0 = cut0 + walk
    road1 = road0 + road
    x_a = x_west + w_west * 0.5
    x_b = x_east - w_east * 0.5
    if x_b - x_a <= road:
        return empty
    roads = [Rect(x_a, road0, x_b, road1, kind, "x")]
    walks = []
    if walk > 0.05:
        walks.append(Rect(x0, cut0, x1, road0, "sidewalk", "x"))
        walks.append(Rect(x0, road1, x1, cut1, "sidewalk", "x"))
    return {"roads": roads, "walks": walks, "corridors": [Rect(x0, cut0, x1, cut1, kind, "x")]}


def _parcels_for_block(
    stream: Stream,
    spec: CitySpec,
    block_id: str,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    corridors: list[Rect],
) -> list[Parcel]:
    regions = [Rect(x0, y0, x1, y1, "lot", "")]
    for corridor in corridors:
        nxt: list[Rect] = []
        for region in regions:
            nxt.extend(_split_region(region, corridor))
        regions = nxt
    parcels: list[Parcel] = []
    piece_index = 0
    for region in regions:
        if region.area() < 28.0:
            continue
        front = _outer_front(region, x0, y0, x1, y1)
        pieces = _slice_frontage(region, front, spec.block_variation, stream.fork("slice", piece_index))
        for piece in pieces:
            if piece.area() < 24.0:
                continue
            parcel = _parcel_from_rect(f"{block_id}-p{len(parcels)}", block_id, piece, x0, y0, x1, y1)
            if parcel is not None:
                parcels.append(parcel)
        piece_index += 1
    if not parcels:
        fallback = _parcel_from_rect(f"{block_id}-p0", block_id, Rect(x0, y0, x1, y1, "lot", ""), x0, y0, x1, y1)
        if fallback is not None:
            parcels.append(fallback)
    return parcels


def _split_region(region: Rect, corridor: Rect) -> tuple[Rect, ...]:
    if corridor.axis == "y":
        pieces = []
        if region.x0 < corridor.x0 - 0.05:
            pieces.append(Rect(region.x0, region.y0, min(region.x1, corridor.x0), region.y1, "lot", ""))
        if region.x1 > corridor.x1 + 0.05:
            pieces.append(Rect(max(region.x0, corridor.x1), region.y0, region.x1, region.y1, "lot", ""))
        return tuple(piece for piece in pieces if piece.area() > 20.0)
    pieces = []
    if region.y0 < corridor.y0 - 0.05:
        pieces.append(Rect(region.x0, region.y0, region.x1, min(region.y1, corridor.y0), "lot", ""))
    if region.y1 > corridor.y1 + 0.05:
        pieces.append(Rect(region.x0, max(region.y0, corridor.y1), region.x1, region.y1, "lot", ""))
    return tuple(piece for piece in pieces if piece.area() > 20.0)


def _outer_front(region: Rect, x0: float, y0: float, x1: float, y1: float) -> str:
    options = []
    if abs(region.y0 - y0) < 0.2:
        options.append(("s", region.width()))
    if abs(region.y1 - y1) < 0.2:
        options.append(("n", region.width()))
    if abs(region.x0 - x0) < 0.2:
        options.append(("w", region.depth()))
    if abs(region.x1 - x1) < 0.2:
        options.append(("e", region.depth()))
    if not options:
        return "s" if region.width() >= region.depth() else "w"
    options.sort(key=lambda item: item[1], reverse=True)
    return options[0][0]


def _slice_frontage(region: Rect, front: str, variation: float, stream: Stream) -> tuple[Rect, ...]:
    along_x = front in {"s", "n"}
    length = region.width() if along_x else region.depth()
    min_front = 8.5
    count = max(1, int(round(length / (12.0 + 6.0 * (1.0 - variation)))))
    count = min(count, max(1, int(length // min_front)))
    weights = []
    for _ in range(count):
        weights.append(1.0 + (stream.random() * 2.0 - 1.0) * 0.48 * variation)
    total = sum(weights) or 1.0
    pieces: list[Rect] = []
    start = region.x0 if along_x else region.y0
    span = length
    consumed = 0.0
    for index, weight in enumerate(weights):
        if index == len(weights) - 1:
            size = span - consumed
        else:
            size = span * weight / total
        size = max(0.0, size)
        end = start + size
        if along_x:
            pieces.append(Rect(start, region.y0, end, region.y1, "lot", ""))
        else:
            pieces.append(Rect(region.x0, start, region.x1, end, "lot", ""))
        consumed += size
        start = end
    return tuple(piece for piece in pieces if piece.area() > 20.0)


def _parcel_from_rect(parcel_id: str, block_id: str, rect: Rect, bx0: float, by0: float, bx1: float, by1: float) -> Parcel | None:
    if rect.width() < 4.5 or rect.depth() < 4.5:
        return None
    front = _outer_front(rect, bx0, by0, bx1, by1)
    if front in {"s", "n"}:
        frontage = rect.width()
        depth = rect.depth()
        rotation = 0.0 if front == "s" else math.pi
    else:
        frontage = rect.depth()
        depth = rect.width()
        rotation = math.pi / 2.0 if front == "e" else -math.pi / 2.0
    corner = (abs(rect.x0 - bx0) < 0.2 or abs(rect.x1 - bx1) < 0.2) and (
        abs(rect.y0 - by0) < 0.2 or abs(rect.y1 - by1) < 0.2
    )
    polygon = ((rect.x0, rect.y0), (rect.x1, rect.y0), (rect.x1, rect.y1), (rect.x0, rect.y1))
    return Parcel(
        id=parcel_id,
        polygon=polygon,
        center=rect.center(),
        rotation=rotation,
        frontage=frontage,
        depth=depth,
        corner=corner,
        block_id=block_id,
    )


def _grid_surfaces(spec: CitySpec, roads: list[Rect], junctions: list[Rect], sidewalks: list[Rect], junction_role: str) -> list[Poly]:
    surfaces: list[Poly] = []
    for rect in roads:
        surfaces.append(rect_poly(rect, "roads", *ROAD_Z))
    for rect in junctions:
        surfaces.append(rect_poly(rect, junction_role, *ROAD_Z))
    for rect in sidewalks:
        surfaces.append(rect_poly(rect, "sidewalks", *WALK_Z))
    if spec.road_markings:
        for rect in roads:
            surfaces.extend(_lane_markings(rect, spec.lane_count))
        if spec.build_intersections:
            for rect in roads:
                if rect.kind in {"main", "secondary"} and max(rect.width(), rect.depth()) > 10.0:
                    surfaces.extend(_crosswalks(rect))
    return surfaces


def _lane_markings(rect: Rect, lanes: int) -> list[Poly]:
    lanes = max(1, lanes)
    if lanes < 2 or max(rect.width(), rect.depth()) < 6.0:
        return []
    marks: list[Poly] = []
    horizontal = rect.axis == "x" or rect.width() >= rect.depth()
    paint = "marking_yellow" if rect.kind == "main" else "marking_white"
    dividers = lanes - 1
    for index in range(1, dividers + 1):
        if horizontal:
            y = rect.y0 + rect.depth() * index / lanes
            marks.extend(_dashes(rect.x0 + 1.4, rect.x1 - 1.4, y, 0.12, True, paint))
        else:
            x = rect.x0 + rect.width() * index / lanes
            marks.extend(_dashes(rect.y0 + 1.4, rect.y1 - 1.4, x, 0.12, False, paint))
    return marks


def _dashes(start: float, end: float, cross: float, thickness: float, horizontal: bool, kind: str) -> list[Poly]:
    marks = []
    if end - start < 2.0:
        return marks
    cursor = start
    while cursor + 1.6 < end:
        dash_end = min(end, cursor + 2.2)
        if horizontal:
            rect = Rect(cursor, cross - thickness * 0.5, dash_end, cross + thickness * 0.5, kind, "x")
        else:
            rect = Rect(cross - thickness * 0.5, cursor, cross + thickness * 0.5, dash_end, kind, "y")
        marks.append(rect_poly(rect, "roads", *MARK_Z))
        cursor += 4.6
    return marks


def _crosswalks(rect: Rect) -> list[Poly]:
    marks = []
    band = 2.0
    stripe = 0.38
    gap = 0.36
    if rect.axis == "x" or rect.width() >= rect.depth():
        for origin in (rect.x0 + 0.35, rect.x1 - 0.35 - band):
            cursor = rect.y0 + 0.35
            while cursor + stripe < rect.y1 - 0.3:
                marks.append(
                    rect_poly(
                        Rect(origin, cursor, origin + band, cursor + stripe, "crosswalk", "x"),
                        "roads",
                        *MARK_Z,
                    )
                )
                cursor += stripe + gap
    else:
        for origin in (rect.y0 + 0.35, rect.y1 - 0.35 - band):
            cursor = rect.x0 + 0.35
            while cursor + stripe < rect.x1 - 0.3:
                marks.append(
                    rect_poly(
                        Rect(cursor, origin, cursor + stripe, origin + band, "crosswalk", "y"),
                        "roads",
                        *MARK_Z,
                    )
                )
                cursor += stripe + gap
    return marks


def _samples_from_rects(sidewalks: list[Rect], junctions: list[Rect]) -> list[Sample]:
    samples: list[Sample] = []
    for rect in sidewalks:
        horizontal = rect.width() >= rect.depth()
        length = rect.width() if horizontal else rect.depth()
        if length < 8.0 or min(rect.width(), rect.depth()) < 0.9:
            continue
        count = max(1, int(length // 8.0))
        for index in range(count):
            distance = (index + 0.5) * (length / count)
            if horizontal:
                x = rect.x0 + distance
                y = (rect.y0 + rect.y1) * 0.5
                angle = 0.0
            else:
                x = (rect.x0 + rect.x1) * 0.5
                y = rect.y0 + distance
                angle = math.pi / 2.0
            if _near_junction(x, y, junctions, 7.0):
                continue
            wide = min(rect.width(), rect.depth()) >= 1.45
            samples.append(
                Sample(
                    x=x,
                    y=y,
                    angle=angle,
                    tree=wide and index % 2 == 0,
                    light=index % 3 == 0,
                    bench=wide and index % 4 == 1,
                    road_class="secondary",
                )
            )
    return samples


def _near_junction(x: float, y: float, junctions: list[Rect], margin: float) -> bool:
    for junction in junctions:
        if junction.x0 - margin <= x <= junction.x1 + margin and junction.y0 - margin <= y <= junction.y1 + margin:
            return True
    return False


def _choose_parking(parcels: list[Parcel] | tuple[Parcel, ...], stream: Stream, enabled: bool) -> str | None:
    if not enabled or len(parcels) < 3:
        return None
    candidates = [parcel for parcel in parcels if parcel.frontage >= 11.0 and parcel.depth >= 8.0]
    if not candidates:
        candidates = list(parcels)
    best = max(candidates, key=lambda parcel: parcel.frontage * parcel.depth)
    # Keep the largest lot available, but let the seed pick among the wider ones
    # so two cities do not always park on parcel zero.
    wide = [parcel for parcel in candidates if parcel.frontage * parcel.depth >= best.frontage * best.depth * 0.72]
    return stream.fork("parking").choice(tuple(parcel.id for parcel in wide))


def _build_radial(spec: CitySpec, stream: Stream) -> District:
    metrics = _radial_metrics(spec)
    cx = spec.city_width * 0.5
    cy = spec.city_length * 0.5
    surfaces: list[Poly] = []
    guides: list[Guide] = []
    parcels: list[Parcel] = []
    samples: list[Sample] = []
    road = spec.road_width
    sw = spec.sidewalk_width
    junction_role = "intersections" if spec.build_intersections else "roads"
    radii = metrics["radii"]
    sectors = metrics["sectors"]
    depth = metrics["depth"]
    step = 2.0 * math.pi / sectors
    spoke_kinds = []
    for index in range(sectors):
        if spec.use_alleys and index == sectors - 1:
            spoke_kinds.append("alley")
        elif spec.use_local and index == 1:
            spoke_kinds.append("local")
        elif index % 2 == 0:
            spoke_kinds.append("main")
        else:
            spoke_kinds.append("secondary")
    ring_kinds = ["main" if index in {0, len(radii) - 1} else "secondary" for index in range(len(radii))]

    def _spoke_half(kind: str, radius: float) -> float:
        return class_width(kind, road) * 0.5 / max(radius, 1.0)

    for ring_index, radius in enumerate(radii):
        kind = ring_kinds[ring_index]
        half = class_width(kind, road) * 0.5
        for sector in range(sectors):
            a0 = -math.pi + sector * step
            a1 = a0 + step
            spoke_a = _spoke_half(spoke_kinds[sector], radius)
            spoke_b = _spoke_half(spoke_kinds[(sector + 1) % sectors], radius)
            left = a0 + spoke_a
            right = a1 - spoke_b
            if right - left > 0.04:
                surfaces.append(
                    Poly(
                        sector_points(cx, cy, radius - half, radius + half, left, right, arc_steps(radius, right - left)),
                        kind,
                        "roads",
                        *ROAD_Z,
                    )
                )
            junction_angle = a0
            j_half = max(spoke_a, _spoke_half(spoke_kinds[sector], radius))
            surfaces.append(
                Poly(
                    sector_points(
                        cx,
                        cy,
                        radius - half,
                        radius + half,
                        junction_angle - j_half,
                        junction_angle + j_half,
                        max(2, arc_steps(radius, j_half * 2)),
                    ),
                    "junction",
                    junction_role,
                    *ROAD_Z,
                )
            )
            if sw > 0.05:
                for r0, r1 in (
                    (max(0.4, radius - half - sw), radius - half),
                    (radius + half, radius + half + sw),
                ):
                    if r1 > r0 + 0.05 and right - left > 0.04:
                        surfaces.append(
                            Poly(
                                sector_points(cx, cy, r0, r1, left, right, arc_steps((r0 + r1) * 0.5, right - left)),
                                "sidewalk",
                                "sidewalks",
                                *WALK_Z,
                            )
                        )
        arc_count = max(12, sectors * 3)
        guides.append(
            Guide(
                tuple(
                    (
                        cx + radius * math.cos(-math.pi + 2.0 * math.pi * i / arc_count),
                        cy + radius * math.sin(-math.pi + 2.0 * math.pi * i / arc_count),
                    )
                    for i in range(arc_count + 1)
                ),
                kind,
            )
        )

    for sector, kind in enumerate(spoke_kinds):
        angle = -math.pi + sector * step
        width = class_width(kind, road)
        for ring_index in range(len(radii) - 1):
            r_start = radii[ring_index] + class_width(ring_kinds[ring_index], road) * 0.5
            r_end = radii[ring_index + 1] - class_width(ring_kinds[ring_index + 1], road) * 0.5
            if r_end - r_start < 1.0:
                continue
            half0 = width * 0.5 / max(r_start, 1.0)
            half1 = width * 0.5 / max(r_end, 1.0)
            surfaces.append(
                Poly(
                    _radial_quad(cx, cy, r_start, r_end, angle, half0, half1),
                    kind,
                    "roads",
                    *ROAD_Z,
                )
            )
            side_r0 = r_start + sw
            side_r1 = r_end - sw
            if sw > 0.08 and side_r1 - side_r0 > 0.4:
                for sign in (-1, 1):
                    surfaces.append(
                        Poly(
                            _side_quad(
                                cx,
                                cy,
                                side_r0,
                                side_r1,
                                angle,
                                sign,
                                width * 0.5 / side_r0,
                                width * 0.5 / side_r1,
                                sw / side_r0,
                                sw / side_r1,
                            ),
                            "sidewalk",
                            "sidewalks",
                            *WALK_Z,
                        )
                    )
            if spec.road_markings and r_end - r_start > 8.0:
                stripe = 0.1 / max((r_start + r_end) * 0.5, 1.0)
                surfaces.append(
                    Poly(
                        sector_points(
                            cx,
                            cy,
                            r_start + 1.2,
                            r_end - 1.2,
                            angle - stripe,
                            angle + stripe,
                            max(2, int((r_end - r_start) / 5)),
                        ),
                        "marking_white",
                        "roads",
                        *MARK_Z,
                    )
                )
        guides.append(
            Guide(
                (
                    (cx + radii[0] * math.cos(angle), cy + radii[0] * math.sin(angle)),
                    (cx + radii[-1] * math.cos(angle), cy + radii[-1] * math.sin(angle)),
                ),
                kind,
            )
        )
        for ring_index, radius in enumerate(radii):
            sample_r = radius + class_width(ring_kinds[ring_index], road) * 0.5 + max(sw, 0.4) * 0.55
            sample_a = angle + step * 0.5
            samples.append(
                Sample(
                    x=cx + sample_r * math.cos(sample_a),
                    y=cy + sample_r * math.sin(sample_a),
                    angle=sample_a + math.pi * 0.5,
                    tree=sw >= 1.2 and (ring_index + sector) % 2 == 0,
                    light=(ring_index + sector) % 2 == 1,
                    bench=sector % 2 == 0 and ring_index == 0 and sw >= 1.4,
                    road_class=ring_kinds[ring_index],
                )
            )

    # Plaza paving inside the inner sidewalk.
    inner_clear = radii[0] - class_width(ring_kinds[0], road) * 0.5 - sw
    if inner_clear > 4.0:
        steps = 28
        plaza = tuple(
            (
                cx + inner_clear * math.cos(-math.pi + 2.0 * math.pi * index / steps),
                cy + inner_clear * math.sin(-math.pi + 2.0 * math.pi * index / steps),
            )
            for index in range(steps)
        )
        surfaces.append(Poly(plaza, "plaza", "blocks", *LOT_Z))

    for ring_index in range(len(radii) - 1):
        r_in = radii[ring_index] + class_width(ring_kinds[ring_index], road) * 0.5 + sw
        r_out = radii[ring_index + 1] - class_width(ring_kinds[ring_index + 1], road) * 0.5 - sw
        if r_out - r_in < 6.0:
            continue
        r_start = radii[ring_index] + class_width(ring_kinds[ring_index], road) * 0.5
        for sector, kind in enumerate(spoke_kinds):
            a0 = -math.pi + sector * step
            a1 = a0 + step
            own = class_width(kind, road) * 0.5 / max(r_start, 1.0)
            nxt = class_width(spoke_kinds[(sector + 1) % sectors], road) * 0.5 / max(r_start, 1.0)
            walk = sw / max(r_start, 1.0)
            left = a0 + own + walk
            right = a1 - nxt - walk
            if right - left < 0.12:
                continue
            block_id = f"r{ring_index}-s{sector}"
            wedges = _radial_parcels(stream.fork("radial", block_id), spec, cx, cy, r_in, r_out, left, right)
            for wedge_index, (p0, p1) in enumerate(wedges):
                polygon = sector_points(cx, cy, r_in, r_out, p0, p1, arc_steps((r_in + r_out) * 0.5, p1 - p0))
                inscribed = _inscribed_rect(cx, cy, r_in, r_out, p0, p1)
                if inscribed is None:
                    continue
                center, rotation, frontage, depth_size = inscribed
                parcels.append(
                    Parcel(
                        id=f"{block_id}-p{wedge_index}",
                        polygon=polygon,
                        center=center,
                        rotation=rotation,
                        frontage=frontage,
                        depth=depth_size,
                        corner=wedge_index in {0, len(wedges) - 1},
                        block_id=block_id,
                    )
                )

    parking = _choose_parking(parcels, stream, spec.place_parking)
    summary = (
        f"Radial plan: {len(radii)} rings, {sectors} sectors",
        f"Block depth {_meters(depth)} m inside a {_meters(metrics['radius'] * 2)} m circle",
        "Streets: " + ", ".join(sorted(set(ring_kinds + spoke_kinds))),
    )
    return District(
        layout=LAYOUT_RADIAL,
        extent=(spec.city_width, spec.city_length),
        summary=summary,
        surfaces=tuple(surfaces),
        parcels=tuple(parcels),
        guides=tuple(guides),
        samples=tuple(samples),
        parking_id=parking,
        block_count=max(1, (len(radii) - 1) * sectors),
    )


def _radial_metrics(spec: CitySpec) -> dict[str, float | tuple | int]:
    if spec.city_width <= 0 or spec.city_length <= 0:
        raise CityGeneratorError("City width and length must be greater than zero.")
    radius = min(spec.city_width, spec.city_length) * 0.5
    road = spec.road_width
    sw = spec.sidewalk_width
    outer_edge = radius - 0.5
    max_outer = outer_edge - sw - road * 0.5
    inner = max(road * 2.1, min(spec.block_width * 0.48, max_outer * 0.42))
    span = max_outer - inner
    minimum = road + 2.0 * sw + 8.0
    if span < minimum:
        need = (inner + minimum + sw + road * 0.5 + 0.5) * 2.0
        raise CityGeneratorError(
            f"Too small for a radial district. The shorter side needs at least {_meters(need)} m."
        )
    preferred = spec.block_length + road + 2.0 * sw
    if preferred > span:
        gaps = 1
        step = span
        depth = span - road - 2.0 * sw
    else:
        gaps = max(1, int(span // preferred))
        step = preferred
        depth = spec.block_length
    radii = tuple(inner + index * step for index in range(gaps + 1))
    if radii[-1] > max_outer + 1e-4:
        radii = tuple(inner + index * (span / gaps) for index in range(gaps + 1))
        depth = (radii[1] - radii[0]) - road - 2.0 * sw
    land_mid = radii[0] + road * 0.5 + sw + max(depth, 1.0) * 0.5
    target = spec.block_width + road * 0.75
    sectors = int(round(2.0 * math.pi * land_mid / max(target, 8.0)))
    sectors = max(6, min(16, sectors))
    half = class_width("main", road) * 0.5 / max(radii[0], 1.0)
    if (2.0 * math.pi / sectors) - 2.0 * half < 0.18:
        sectors = max(6, int(2.0 * math.pi / (2.0 * half + 0.22)))
        sectors = max(6, min(16, sectors))
    if gaps * sectors > MAX_BLOCKS:
        raise CityGeneratorError(
            f"This radial plan is {gaps * sectors} blocks. Use at most {MAX_BLOCKS}, or a smaller radius."
        )
    return {"radii": radii, "sectors": sectors, "depth": depth, "radius": radius}


def _radial_parcels(stream: Stream, spec: CitySpec, cx: float, cy: float, r_in: float, r_out: float, a0: float, a1: float):
    del cx, cy
    span = a1 - a0
    arc = ((r_in + r_out) * 0.5) * span
    count = 1
    if arc > 16.0 and spec.block_variation > 0.05:
        count = 2 if arc < 34.0 else min(3, max(2, int(arc // 14.0)))
    if count == 1:
        return ((a0, a1),)
    weights = [1.0 + (stream.random() * 2.0 - 1.0) * 0.4 * spec.block_variation for _ in range(count)]
    total = sum(weights)
    pieces = []
    cursor = a0
    for index, weight in enumerate(weights):
        if index == len(weights) - 1:
            end = a1
        else:
            end = cursor + span * weight / total
        pieces.append((cursor, end))
        cursor = end
    return tuple(pieces)


def _inscribed_rect(cx: float, cy: float, r_in: float, r_out: float, a0: float, a1: float):
    angle = (a0 + a1) * 0.5
    radial = (math.cos(angle), math.sin(angle))
    tangent = (-math.sin(angle), math.cos(angle))
    mid_r = (r_in + r_out) * 0.5
    radial_depth = (r_out - r_in) * 0.78
    if radial_depth < 4.5:
        return None
    inner_edge = mid_r - radial_depth * 0.5
    frontage_limit = inner_edge * (a1 - a0) * 0.82
    arc = mid_r * (a1 - a0) * 0.82
    frontage = min(arc, frontage_limit)
    if frontage < 4.5:
        return None
    depth = min(radial_depth, max(4.5, frontage * 1.15))
    center = (cx + mid_r * radial[0], cy + mid_r * radial[1])
    rotation = math.atan2(math.cos(angle), -math.sin(angle))
    return center, rotation, frontage, depth


def _polar(cx: float, cy: float, radius: float, angle: float) -> tuple[float, float]:
    return (cx + radius * math.cos(angle), cy + radius * math.sin(angle))


def _radial_quad(cx: float, cy: float, r0: float, r1: float, angle: float, half0: float, half1: float):
    """Straight-sided spoke. The width stays constant, so each end meets its ring."""
    return (
        _polar(cx, cy, r0, angle - half0),
        _polar(cx, cy, r1, angle - half1),
        _polar(cx, cy, r1, angle + half1),
        _polar(cx, cy, r0, angle + half0),
    )


def _side_quad(cx, cy, r0, r1, angle, sign, half0, half1, walk0, walk1):
    near0 = angle + sign * half0
    near1 = angle + sign * half1
    return (
        _polar(cx, cy, r0, near0),
        _polar(cx, cy, r1, near1),
        _polar(cx, cy, r1, near1 + sign * walk1),
        _polar(cx, cy, r0, near0 + sign * walk0),
    )


def _meters(value: float) -> str:
    if abs(value - round(value)) < 1e-6:
        return str(int(round(value)))
    return f"{value:.1f}"
