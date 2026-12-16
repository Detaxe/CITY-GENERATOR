# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""Place trees, lights, and street furniture on sidewalk samples.

Each sample forks the detail seed, so skipping one prop does not move the
next. Counts are capped so a long street does not become a prop forest.
"""

from __future__ import annotations

from dataclasses import dataclass

from .contracts import CitySpec
from .district import LOT_Z, District, Parcel
from .random_utils import Stream

_SIDEWALK_Z = LOT_Z[1]


@dataclass(frozen=True)
class PropInstance:
    key: str
    role: str
    x: float
    y: float
    z: float
    rotation: float
    scale: tuple[float, float, float]


def plan_props(spec: CitySpec, district: District, detail_seed: int, features: dict) -> tuple[PropInstance, ...]:
    detailed = bool(features.get("prop_detail"))
    stream = Stream(detail_seed)
    instances: list[PropInstance] = []
    span = max(1, len(district.samples))
    tree_cap = min(180 if detailed else 48, max(12, span // 2))
    light_cap = min(120 if detailed else 36, max(8, span // 3))
    bench_cap = min(28 if detailed else 8, max(4, span // 12))
    sign_cap = min(16 if detailed else 4, max(3, span // 16))
    stop_cap = 4 if detailed else 1
    trees = lights = benches = signs = stops = 0
    for sample in district.samples:
        fork = stream.fork("sample", round(sample.x, 2), round(sample.y, 2))
        if spec.place_trees and sample.tree and trees < tree_cap and fork.random() < (0.78 if detailed else 0.5):
            scale = 0.82 + fork.random() * 0.46
            instances.append(_at("tree", "vegetation", sample.x, sample.y, sample.angle, (scale, scale, scale * (0.9 + fork.random() * 0.25))))
            trees += 1
        if spec.place_lights and sample.light and lights < light_cap and fork.random() < 0.85:
            instances.append(_at("light", "street_props", sample.x, sample.y, sample.angle + fork.uniform(-0.2, 0.2), (1.0, 1.0, 1.0)))
            lights += 1
        if spec.place_furniture and sample.bench and benches < bench_cap and fork.random() < 0.7:
            instances.append(_at("bench", "street_props", sample.x, sample.y, sample.angle, (1.0, 1.0, 1.0)))
            benches += 1
        if spec.place_furniture and signs < sign_cap and fork.random() < 0.22:
            instances.append(_at("sign", "street_props", sample.x, sample.y, sample.angle, (1.0, 1.0, 1.0)))
            signs += 1
        if spec.place_furniture and stops < stop_cap and sample.road_class in {"main", "secondary"} and fork.random() < 0.08:
            instances.append(_at("stop", "street_props", sample.x, sample.y, sample.angle, (1.0, 1.0, 1.0)))
            stops += 1
    if spec.place_parking and district.parking_id:
        parcel = _parcel(district, district.parking_id)
        if parcel is not None:
            instances.extend(_parking_marks(parcel, detailed))
            if spec.place_furniture:
                instances.extend(_fence(parcel))
    return tuple(instances)


def _at(key: str, role: str, x: float, y: float, rotation: float, scale: tuple[float, float, float]) -> PropInstance:
    return PropInstance(key, role, x, y, _SIDEWALK_Z, rotation, scale)


def _parcel(district: District, parcel_id: str) -> Parcel | None:
    for parcel in district.parcels:
        if parcel.id == parcel_id:
            return parcel
    return None


def _bounds(parcel: Parcel) -> tuple[float, float, float, float] | None:
    if len(parcel.polygon) != 4:
        return None
    xs = {round(point[0], 3) for point in parcel.polygon}
    ys = {round(point[1], 3) for point in parcel.polygon}
    if len(xs) != 2 or len(ys) != 2:
        return None
    return min(xs), min(ys), max(xs), max(ys)


def _parking_marks(parcel: Parcel, detailed: bool) -> list[PropInstance]:
    bounds = _bounds(parcel)
    if bounds is None:
        return []
    x0, y0, x1, y1 = bounds
    inset_x0, inset_y0, inset_x1, inset_y1 = x0 + 1.1, y0 + 1.0, x1 - 1.1, y1 - 1.0
    if inset_x1 - inset_x0 < 5.0 or inset_y1 - inset_y0 < 4.2:
        return []
    cap = 24 if detailed else 10
    marks: list[PropInstance] = []
    along_x = (inset_x1 - inset_x0) >= (inset_y1 - inset_y0)
    if along_x:
        length = inset_y1 - inset_y0
        cursor = inset_x0
        while cursor < inset_x1 and len(marks) < cap:
            marks.append(_at("stall", "street_props", cursor, (inset_y0 + inset_y1) * 0.5, 0.0, (1.0, length / 4.6, 1.0)))
            cursor += 2.7
    else:
        length = inset_x1 - inset_x0
        cursor = inset_y0
        while cursor < inset_y1 and len(marks) < cap:
            marks.append(_at("stall", "street_props", (inset_x0 + inset_x1) * 0.5, cursor, 1.5708, (1.0, length / 4.6, 1.0)))
            cursor += 2.7
    return marks


def _fence(parcel: Parcel) -> list[PropInstance]:
    bounds = _bounds(parcel)
    if bounds is None:
        return []
    x0, y0, x1, y1 = bounds
    span = x1 - x0
    if span < 4.0:
        return []
    count = min(4, max(2, int(span // 4.0)))
    marks = []
    for index in range(count):
        x = x0 + (index + 0.5) * span / count
        marks.append(_at("fence", "street_props", x, y0 + 0.4, 0.0, (1.0, 1.0, 1.0)))
    return marks
