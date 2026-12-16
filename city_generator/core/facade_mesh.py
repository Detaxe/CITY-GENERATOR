# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""Parametric building meshes.

The mass, piers, windows, entrance, balconies, and roof are real boxes and
slabs. Nothing here is a texture painted on a cube. Local front is -Y.
"""

from __future__ import annotations

import math

from .building_plan import BuildingPlan
from .geometry import Draft

_WALL = "wall"
_TRIM = "trim"
_GLASS = "glass"
_ROOF = "roof"
_METAL = "metal"
_SIGN = "sign"


def building_draft(plan: BuildingPlan, features: dict) -> Draft:
    draft = Draft()
    z = 0.0
    draft.add_box(0.0, 0.0, 0.07, plan.width + 0.1, plan.depth + 0.1, 0.14, _TRIM)
    z = 0.14
    podium = plan.podium_floors if plan.podium_floors < plan.floors else 0
    if podium <= 0:
        _mass_and_facade(draft, plan, features, plan.width, plan.depth, z, 0, plan.floors, entrance=True)
        z += _height_of(plan, 0, plan.floors)
    else:
        _mass_and_facade(draft, plan, features, plan.width, plan.depth, z, 0, podium, entrance=True)
        z += _height_of(plan, 0, podium)
        inset = min(1.35, plan.width * 0.07, plan.depth * 0.07)
        upper_w = plan.width - inset * 2.0
        upper_d = plan.depth - inset * 2.0
        if upper_w < 3.6 or upper_d < 3.6:
            upper_w, upper_d = plan.width, plan.depth
        if podium < plan.floors:
            if upper_w < plan.width - 0.2:
                draft.add_box(0.0, 0.0, z + 0.06, plan.width + 0.16, plan.depth + 0.16, 0.12, _TRIM)
            _mass_and_facade(
                draft, plan, features, upper_w, upper_d, z, podium, plan.floors, entrance=False
            )
            z += _height_of(plan, podium, plan.floors)
    if features.get("cornice") and plan.cornice_height > 0.03:
        band = plan.cornice_height
        draft.add_box(0.0, 0.0, z + band * 0.5, plan.width + 0.22, plan.depth + 0.22, band, _TRIM)
        z += band
    _add_roof(draft, plan, z, features)
    return draft


def _height_of(plan: BuildingPlan, start: int, end: int) -> float:
    total = 0.0
    for floor in range(start, end):
        total += plan.ground_height if floor == 0 else plan.floor_height
    return total


def _mass_and_facade(
    draft: Draft,
    plan: BuildingPlan,
    features: dict,
    width: float,
    depth: float,
    z0: float,
    floor0: int,
    floor1: int,
    entrance: bool,
) -> None:
    height = _height_of(plan, floor0, floor1)
    draft.add_box(0.0, 0.0, z0 + height * 0.5, width, depth, height, _WALL)
    floors = []
    z = z0
    for floor in range(floor0, floor1):
        floor_height = plan.ground_height if floor == 0 else plan.floor_height
        floors.append((floor, z, floor_height))
        z += floor_height
    specs = (
        ("front", width, -depth * 0.5, -1, True),
        ("back", width, depth * 0.5, 1, False),
        ("left", depth, -width * 0.5, -1, False),
        ("right", depth, width * 0.5, 1, False),
    )
    for name, length, face, outward, is_front in specs:
        along_is_x = name in {"front", "back"}
        _dress_facade(
            draft,
            plan,
            features,
            floors,
            length,
            face,
            outward,
            along_is_x,
            is_front and entrance,
            is_front,
        )


def _dress_facade(draft, plan, features, floors, length, face, outward, along_is_x, entrance, is_front) -> None:
    openings, piers = _bays(length, plan.bay_width, plan.pier_width)
    if features.get("piers"):
        z0 = floors[0][1]
        z1 = floors[-1][1] + floors[-1][2]
        for start, end in piers:
            center = (start + end) * 0.5
            _facade_box(
                draft,
                center,
                face,
                (z0 + z1) * 0.5,
                end - start,
                plan.projection,
                z1 - z0,
                outward,
                along_is_x,
                _TRIM,
            )
    center_opening = openings[len(openings) // 2]
    for floor, z, height in floors:
        storefront = is_front and floor == 0 and plan.storefront
        door = entrance and floor == 0
        for index, (left, right) in enumerate(openings):
            opening_center = (left + right) * 0.5
            opening_width = right - left
            if door and index == len(openings) // 2:
                _entrance(draft, plan, features, opening_center, face, z, height, opening_width, outward, along_is_x)
                continue
            sill = 0.18 if storefront else plan.sill_height
            glass_h = height * 0.74 if storefront else plan.window_height
            if sill + glass_h > height - 0.18:
                glass_h = max(0.45, height - sill - 0.18)
            glass_w = min(plan.window_width, opening_width * 0.92)
            if not is_front:
                glass_w *= 0.82
            glass_z = z + sill + glass_h * 0.5
            _window(
                draft,
                plan,
                features,
                opening_center,
                face,
                glass_z,
                glass_w,
                glass_h,
                outward,
                along_is_x,
                sill_z=z + sill,
            )
            if is_front and floor in plan.balcony_floors and features.get("balconies"):
                _balcony(
                    draft,
                    plan,
                    features,
                    opening_center,
                    face,
                    z + 0.08,
                    min(opening_width * 0.92, glass_w + 0.3),
                    outward,
                    along_is_x,
                )
        if storefront:
            _facade_box(
                draft,
                0.0,
                face,
                z + height - 0.22,
                length * 0.92,
                0.1,
                0.36,
                outward,
                along_is_x,
                _SIGN,
            )
    del center_opening


def _bays(length: float, bay_width: float, pier: float) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
    pier = min(pier, max(0.08, length * 0.16))
    count = max(1, int(round(length / max(bay_width, 0.8))))
    while count > 1 and (count + 1) * pier > length * 0.62:
        count -= 1
    budget = length - (count + 1) * pier
    if budget < count * 0.4:
        count = 1
        pier = min(pier, length * 0.18)
        budget = max(0.4, length - 2.0 * pier)
    opening = budget / count
    cursor = -length * 0.5
    openings = []
    piers = []
    for _ in range(count):
        piers.append((cursor, cursor + pier))
        cursor += pier
        openings.append((cursor, cursor + opening))
        cursor += opening
    piers.append((cursor, cursor + pier))
    return openings, piers


def _window(draft, plan, features, along, face, z, width, height, outward, along_is_x, sill_z: float) -> None:
    glass_t = 0.035
    _facade_box(draft, along, face, z, width, glass_t, height, outward, along_is_x, _GLASS, gap=0.012)
    if features.get("sills"):
        _facade_box(
            draft,
            along,
            face,
            sill_z + 0.03,
            width + 0.08,
            plan.projection + 0.05,
            0.07,
            outward,
            along_is_x,
            _TRIM,
            gap=0.0,
        )
    if features.get("frames"):
        frame = 0.055
        depth = 0.05
        _facade_box(draft, along, face, z + height * 0.5 - frame * 0.5, width + frame, depth, frame, outward, along_is_x, _TRIM, gap=0.02)
        _facade_box(draft, along, face, z - height * 0.5 + frame * 0.5, width + frame, depth, frame, outward, along_is_x, _TRIM, gap=0.02)
        _facade_box(draft, along - width * 0.5, face, z, frame, depth, height, outward, along_is_x, _TRIM, gap=0.02)
        _facade_box(draft, along + width * 0.5, face, z, frame, depth, height, outward, along_is_x, _TRIM, gap=0.02)
    if features.get("mullions") and width > 0.7 and height > 0.7:
        _facade_box(draft, along, face, z, 0.035, 0.04, height * 0.92, outward, along_is_x, _METAL, gap=0.03)
        _facade_box(draft, along, face, z, width * 0.92, 0.04, 0.035, outward, along_is_x, _METAL, gap=0.03)


def _entrance(draft, plan, features, along, face, z, height, opening_width, outward, along_is_x) -> None:
    door_w = min(plan.entrance_width, opening_width * 0.9)
    door_h = min(plan.entrance_height, height - 0.15)
    _facade_box(draft, along, face, z + door_h * 0.5, door_w, 0.06, door_h, outward, along_is_x, _METAL, gap=0.02)
    if features.get("frames"):
        _facade_box(draft, along, face, z + door_h + 0.05, door_w + 0.18, 0.08, 0.1, outward, along_is_x, _TRIM, gap=0.02)
    _facade_box(draft, along, face, 0.08, door_w + 0.35, 0.55, 0.12, outward, along_is_x, _TRIM, gap=plan.projection)
    if features.get("sills"):
        _facade_box(draft, along, face, z + door_h + 0.28, door_w + 0.7, 0.85, 0.08, outward, along_is_x, _TRIM, gap=0.05)


def _balcony(draft, plan, features, along, face, z, width, outward, along_is_x) -> None:
    depth = min(1.15, max(0.55, plan.balcony_depth))
    _facade_box(draft, along, face, z + 0.06, width, depth, 0.1, outward, along_is_x, _TRIM, gap=0.02)
    if features.get("rails"):
        _facade_box(draft, along, face, z + 0.55, width, 0.04, 0.85, outward, along_is_x, _METAL, gap=depth - 0.04)
        _facade_box(draft, along - width * 0.5, face, z + 0.5, 0.04, depth, 0.8, outward, along_is_x, _METAL, gap=0.02)
        _facade_box(draft, along + width * 0.5, face, z + 0.5, 0.04, depth, 0.8, outward, along_is_x, _METAL, gap=0.02)


def _facade_box(draft, along, face, z, size_along, thickness, size_z, outward, along_is_x, mat, gap: float = 0.0) -> None:
    if thickness <= 0 or size_along <= 0 or size_z <= 0:
        return
    shift = outward * (gap + thickness * 0.5)
    if along_is_x:
        draft.add_box(along, face + shift, z, size_along, thickness, size_z, mat)
    else:
        draft.add_box(face + shift, along, z, thickness, size_along, size_z, mat)


def _add_roof(draft: Draft, plan: BuildingPlan, z: float, features: dict) -> None:
    width = plan.width
    depth = plan.depth
    if plan.roof == "gable":
        _pitched(draft, width, depth, z, depth * 0.28, ridge=True)
    elif plan.roof == "hip":
        _hip(draft, width, depth, z, min(width, depth) * 0.22)
    elif plan.roof == "shed":
        _shed(draft, width, depth, z, max(0.8, depth * 0.16))
    elif plan.roof == "mansard":
        _mansard(draft, width, depth, z)
    else:
        draft.add_box(0.0, 0.0, z + 0.08, width + 0.06, depth + 0.06, 0.16, _ROOF)
        if plan.parapet_height > 0.05:
            _parapet(draft, width, depth, z + 0.16, plan.parapet_height)
    if features.get("level") != "low" and plan.roof in {"gable", "hip"}:
        draft.add_box(width * 0.22, -depth * 0.08, z + depth * 0.18, 0.55, 0.55, 0.9, _TRIM)


def _pitched(draft: Draft, width: float, depth: float, z: float, rise: float, ridge: bool) -> None:
    del ridge
    overhang = 0.28
    hw = width * 0.5 + overhang
    hd = depth * 0.5 + overhang
    ridge_z = z + rise
    south = ((-hw, hd, z + 0.05), (hw, hd, z + 0.05), (hw, 0.0, ridge_z), (-hw, 0.0, ridge_z))
    north = ((hw, -hd, z + 0.05), (-hw, -hd, z + 0.05), (-hw, 0.0, ridge_z), (hw, 0.0, ridge_z))
    _thick_quad(draft, south, 0.12, _ROOF)
    _thick_quad(draft, north, 0.12, _ROOF)
    draft.add_face(((-width * 0.5, -depth * 0.5, z), (-width * 0.5, 0.0, ridge_z), (-width * 0.5, depth * 0.5, z)), _WALL)
    draft.add_face(((width * 0.5, depth * 0.5, z), (width * 0.5, 0.0, ridge_z), (width * 0.5, -depth * 0.5, z)), _WALL)


def _hip(draft: Draft, width: float, depth: float, z: float, rise: float) -> None:
    overhang = 0.22
    hw = width * 0.5 + overhang
    hd = depth * 0.5 + overhang
    inset = min(hw, hd) * 0.42
    ridge_z = z + rise
    y0 = -hd
    y1 = hd
    # Four slopes meeting a short ridge.
    ridge_a = (-hw + inset, 0.0, ridge_z)
    ridge_b = (hw - inset, 0.0, ridge_z)
    _thick_quad(draft, ((-hw, y0, z + 0.04), (hw, y0, z + 0.04), ridge_b, ridge_a), 0.1, _ROOF)
    _thick_quad(draft, ((hw, y1, z + 0.04), (-hw, y1, z + 0.04), ridge_a, ridge_b), 0.1, _ROOF)
    draft.add_face(((-hw, y1, z + 0.04), (-hw, y0, z + 0.04), ridge_a), _ROOF)
    draft.add_face(((hw, y0, z + 0.04), (hw, y1, z + 0.04), ridge_b), _ROOF)


def _shed(draft: Draft, width: float, depth: float, z: float, rise: float) -> None:
    overhang = 0.25
    hw = width * 0.5 + overhang
    low = -depth * 0.5 - overhang
    high = depth * 0.5 + overhang
    quad = ((-hw, low, z + 0.15), (hw, low, z + 0.15), (hw, high, z + rise), (-hw, high, z + rise))
    _thick_quad(draft, quad, 0.1, _ROOF)
    draft.add_face(
        (
            (-width * 0.5, -depth * 0.5, z),
            (-width * 0.5, depth * 0.5, z),
            (-width * 0.5, depth * 0.5, z + rise),
        ),
        _WALL,
    )
    draft.add_face(
        (
            (width * 0.5, depth * 0.5, z),
            (width * 0.5, -depth * 0.5, z),
            (width * 0.5, depth * 0.5, z + rise),
        ),
        _WALL,
    )


def _mansard(draft: Draft, width: float, depth: float, z: float) -> None:
    inset = min(width, depth) * 0.12
    top_z = z + 1.35
    hw = width * 0.5
    hd = depth * 0.5
    lower = (
        ((-hw, -hd, z), (hw, -hd, z), (hw - inset, -hd + inset, top_z), (-hw + inset, -hd + inset, top_z)),
        ((hw, -hd, z), (hw, hd, z), (hw - inset, hd - inset, top_z), (hw - inset, -hd + inset, top_z)),
        ((hw, hd, z), (-hw, hd, z), (-hw + inset, hd - inset, top_z), (hw - inset, hd - inset, top_z)),
        ((-hw, hd, z), (-hw, -hd, z), (-hw + inset, -hd + inset, top_z), (-hw + inset, hd - inset, top_z)),
    )
    for quad in lower:
        _thick_quad(draft, quad, 0.08, _ROOF)
    draft.add_box(0.0, 0.0, top_z + 0.06, width - inset * 2.0, depth - inset * 2.0, 0.12, _ROOF)


def _parapet(draft: Draft, width: float, depth: float, z: float, height: float) -> None:
    t = 0.12
    draft.add_box(0.0, -depth * 0.5, z + height * 0.5, width, t, height, _TRIM)
    draft.add_box(0.0, depth * 0.5, z + height * 0.5, width, t, height, _TRIM)
    draft.add_box(-width * 0.5, 0.0, z + height * 0.5, t, depth, height, _TRIM)
    draft.add_box(width * 0.5, 0.0, z + height * 0.5, t, depth, height, _TRIM)


def _thick_quad(draft: Draft, corners: tuple, thickness: float, mat: str) -> None:
    a, b, c, d = corners
    ab = _sub(b, a)
    ad = _sub(d, a)
    normal = _cross(ab, ad)
    length = math.sqrt(sum(channel * channel for channel in normal)) or 1.0
    normal = tuple(channel / length for channel in normal)
    if normal[2] < 0:
        normal = tuple(-channel for channel in normal)
    top = corners
    bottom = tuple(_sub(point, tuple(channel * thickness for channel in normal)) for point in corners)
    draft.add_face(top, mat)
    draft.add_face((bottom[0], bottom[3], bottom[2], bottom[1]), mat)
    for index in range(4):
        nxt = (index + 1) % 4
        draft.add_face((bottom[index], bottom[nxt], top[nxt], top[index]), mat)


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )
