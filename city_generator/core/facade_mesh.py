# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""Parametric building meshes.

A building is one or more real volumes: a bar, a stepped setback, a podium
and tower, an L-shaped wing, or a row of different heights. Piers, windows,
entrances, balconies, cornices, and roofs are boxes and slabs. Nothing here
is a texture painted on a cube. Local front is -Y. Every volume stays inside
the planned footprint; roofs may overhang by a few decimetres.
"""

from __future__ import annotations

import math

from .building_plan import BuildingPlan
from .geometry import Draft

_WALL = "wall"
_WALL_ALT = "wall_alt"
_TRIM = "trim"
_GLASS = "glass"
_GLASS_LIT = "glass_lit"
_ROOF = "roof"
_METAL = "metal"
_SIGN = "sign"


def building_draft(plan: BuildingPlan, features: dict) -> Draft:
    draft = Draft()
    volumes = _volumes(plan)
    crown_floor = max(volume[5] for volume in volumes)
    if plan.massing == "row":
        for volume in volumes:
            ox, oy, width, depth = volume[0], volume[1], volume[2], volume[3]
            draft.add_box(ox, oy, 0.07, width + 0.06, depth + 0.06, 0.14, _TRIM)
    else:
        draft.add_box(0.0, 0.0, 0.07, plan.width + 0.08, plan.depth + 0.08, 0.14, _TRIM)
    for index, (ox, oy, width, depth, floor0, floor1, entrance, role) in enumerate(volumes):
        wall = _WALL_ALT if role == "row" and index % 2 else _WALL
        z = 0.14 + _height_of(plan, 0, floor0)
        _mass_and_facade(
            draft, plan, features, ox, oy, width, depth, z, floor0, floor1, entrance, wall
        )
        z += _height_of(plan, floor0, floor1)
        if features.get("cornice") and plan.cornice_height > 0.03:
            band = plan.cornice_height
            draft.add_box(ox, oy, z + band * 0.5, width + 0.16, depth + 0.16, band, _TRIM)
            z += band
        kind = _roof_kind(plan, floor1, role, crown_floor)
        local = Draft()
        _add_roof(local, plan, z, features, width, depth, kind, crown=floor1 == crown_floor and role != "annex")
        if kind == "flat" and floor1 < crown_floor and features.get("clutter"):
            _rails(local, width, depth, z + 0.16)
        _append(draft, local, ox, oy, 0.0)
    return draft


def _volumes(plan: BuildingPlan) -> list[tuple]:
    mode = plan.massing if plan.massing in {"bar", "setback", "tower", "wing", "row"} else "bar"
    if mode == "setback":
        volumes = _setback(plan)
    elif mode == "tower":
        volumes = _tower(plan)
    elif mode == "wing":
        volumes = _wing(plan)
    elif mode == "row":
        volumes = _row(plan)
    else:
        volumes = _bar(plan)
    clean = []
    for ox, oy, width, depth, floor0, floor1, entrance, role in volumes:
        if floor1 <= floor0:
            continue
        width = min(width, plan.width)
        depth = min(depth, plan.depth)
        if width < 3.2 or depth < 3.2:
            continue
        clean.append(
            (
                _clamp_center(ox, width, plan.width),
                _clamp_center(oy, depth, plan.depth),
                width,
                depth,
                floor0,
                floor1,
                entrance,
                role,
            )
        )
    if not clean:
        return [(0.0, 0.0, plan.width, plan.depth, 0, plan.floors, True, "main")]
    return clean


def _clamp_center(center: float, size: float, limit: float) -> float:
    budget = max(0.0, (limit - size) * 0.5)
    return max(-budget, min(budget, center))


def _bar(plan: BuildingPlan) -> list[tuple]:
    podium = plan.podium_floors if 0 < plan.podium_floors < plan.floors else 0
    if podium <= 0:
        return [(0.0, 0.0, plan.width, plan.depth, 0, plan.floors, True, "main")]
    inset = min(1.35, plan.width * 0.07, plan.depth * 0.07)
    upper_w = plan.width - inset * 2.0
    upper_d = plan.depth - inset * 2.0
    if upper_w < 3.6 or upper_d < 3.6:
        return [(0.0, 0.0, plan.width, plan.depth, 0, plan.floors, True, "main")]
    return [
        (0.0, 0.0, plan.width, plan.depth, 0, podium, True, "podium"),
        (0.0, 0.0, upper_w, upper_d, podium, plan.floors, False, "crown"),
    ]


def _setback(plan: BuildingPlan) -> list[tuple]:
    floors = plan.floors
    if floors < 4:
        return _bar(plan)
    cut1 = max(1, floors // 3)
    cut2 = max(cut1 + 1, (floors * 2) // 3)
    if cut2 >= floors:
        cut2 = floors - 1
        cut1 = max(1, min(cut1, cut2 - 1))
    if not 0 < cut1 < cut2 < floors:
        return _bar(plan)
    side = _side(plan)
    inset1 = min(1.8, plan.width * 0.09, plan.depth * 0.09)
    inset2 = min(3.2, plan.width * 0.18, plan.depth * 0.18)
    width1 = plan.width - inset1 * 2.0
    depth1 = plan.depth - inset1 * 2.0
    width2 = plan.width - inset2 * 2.0
    depth2 = plan.depth - inset2 * 2.0
    if min(width1, depth1, width2, depth2) < 3.6:
        return _bar(plan)
    return [
        (0.0, 0.0, plan.width, plan.depth, 0, cut1, True, "step"),
        (side * 0.12, -0.08, width1, depth1, cut1, cut2, False, "step"),
        (side * inset2 * 0.28, -inset2 * 0.18, width2, depth2, cut2, floors, False, "crown"),
    ]


def _tower(plan: BuildingPlan) -> list[tuple]:
    floors = plan.floors
    if floors < 5 or min(plan.width, plan.depth) < 8.0:
        return _setback(plan) if floors >= 4 else _bar(plan)
    side = _side(plan)
    podium = plan.podium_floors if 0 < plan.podium_floors < floors - 2 else 1
    podium = max(1, min(podium, 2, floors - 3))
    tower_w = max(4.4, min(plan.width * 0.56, plan.width - 3.6))
    tower_d = max(4.4, min(plan.depth * 0.64, plan.depth - 3.2))
    volumes = [
        (0.0, 0.0, plan.width, plan.depth, 0, podium, True, "podium"),
        (
            side * (plan.width - tower_w) * 0.5 * 0.92,
            -(plan.depth - tower_d) * 0.5 * 0.82,
            tower_w,
            tower_d,
            podium,
            floors,
            False,
            "crown",
        ),
    ]
    annex_w = min(plan.width * 0.38, max(0.0, plan.width - tower_w - 0.35))
    annex_d = min(plan.depth * 0.42, plan.depth * 0.48)
    if annex_w >= 3.6 and annex_d >= 3.6:
        annex_top = max(podium + 1, min(floors - 1, podium + max(1, (floors - podium) // 3)))
        volumes.append(
            (
                -side * (plan.width - annex_w) * 0.5 * 0.94,
                (plan.depth - annex_d) * 0.5 * 0.88,
                annex_w,
                annex_d,
                podium,
                annex_top,
                False,
                "annex",
            )
        )
    return volumes


def _wing(plan: BuildingPlan) -> list[tuple]:
    if plan.width < 8.0 or plan.depth < 7.0:
        return _bar(plan)
    side = _side(plan)
    main_d = max(4.2, plan.depth * 0.62)
    wing_w = max(3.8, min(plan.width * 0.46, plan.width - 3.0))
    wing_d = max(4.0, plan.depth * 0.7)
    wing_top = plan.floors if plan.floors <= 2 else max(1, plan.floors - 1)
    return [
        (0.0, -plan.depth * 0.5 + main_d * 0.5, plan.width, main_d, 0, plan.floors, True, "main"),
        (
            side * (plan.width - wing_w) * 0.5 * 0.9,
            plan.depth * 0.5 - wing_d * 0.5,
            wing_w,
            wing_d,
            0,
            wing_top,
            False,
            "wing",
        ),
    ]


def _row(plan: BuildingPlan) -> list[tuple]:
    if plan.width < 12.0:
        return _wing(plan) if plan.width >= 8.0 and plan.depth >= 7.0 else _bar(plan)
    count = 3 if plan.width >= 17.5 else 2
    gap = 0.34
    segment = (plan.width - gap * (count - 1)) / count
    if segment < 4.2:
        return _bar(plan)
    heights = _row_heights(plan.floors, count, _side(plan))
    volumes = []
    cursor = -plan.width * 0.5 + segment * 0.5
    for index, height in enumerate(heights):
        depth = plan.depth * (0.9 if index % 2 == 0 else 1.0)
        shift = (plan.depth - depth) * 0.5
        oy = shift * (0.4 if index % 2 else -0.2)
        volumes.append((cursor, oy, segment, depth, 0, height, True, "row"))
        cursor += segment + gap
    return volumes


def _row_heights(floors: int, count: int, side: int) -> list[int]:
    heights = []
    for index in range(count):
        drop = (index + (0 if side > 0 else 1)) % 3
        if drop == 0 or floors < 3:
            heights.append(floors)
        elif drop == 1:
            heights.append(max(1, floors - 1))
        else:
            heights.append(max(1, floors - (2 if floors >= 4 else 1)))
    heights[0] = floors
    return heights


def _side(plan: BuildingPlan) -> int:
    return 1 if plan.anchor >= 0 else -1


def _roof_kind(plan: BuildingPlan, floor1: int, role: str, crown_floor: int) -> str:
    if role == "wing":
        if plan.style_id in {"suburban", "industrial"}:
            return "shed"
        if plan.style_id == "european":
            return "gable"
    if floor1 < crown_floor and plan.roof != "flat":
        return "flat"
    return plan.roof


def _height_of(plan: BuildingPlan, start: int, end: int) -> float:
    total = 0.0
    for floor in range(start, end):
        total += plan.ground_height if floor == 0 else plan.floor_height
    return total


def _mass_and_facade(
    draft: Draft,
    plan: BuildingPlan,
    features: dict,
    ox: float,
    oy: float,
    width: float,
    depth: float,
    z0: float,
    floor0: int,
    floor1: int,
    entrance: bool,
    wall: str,
) -> None:
    height = _height_of(plan, floor0, floor1)
    draft.add_box(ox, oy, z0 + height * 0.5, width, depth, height, wall)
    floors = []
    z = z0
    for floor in range(floor0, floor1):
        floor_height = plan.ground_height if floor == 0 else plan.floor_height
        floors.append((floor, z, floor_height))
        z += floor_height
    specs = (
        ("front", width, oy - depth * 0.5, -1, True, ox),
        ("back", width, oy + depth * 0.5, 1, False, ox),
        ("left", depth, ox - width * 0.5, -1, False, oy),
        ("right", depth, ox + width * 0.5, 1, False, oy),
    )
    for name, length, face, outward, is_front, along_origin in specs:
        _dress_facade(
            draft,
            plan,
            features,
            floors,
            length,
            face,
            outward,
            name in {"front", "back"},
            is_front and entrance,
            is_front,
            along_origin,
        )


def _dress_facade(
    draft,
    plan,
    features,
    floors,
    length,
    face,
    outward,
    along_is_x,
    entrance,
    is_front,
    along_origin,
) -> None:
    openings, piers = _bays(length, plan.bay_width, plan.pier_width)
    if features.get("piers"):
        z0 = floors[0][1]
        z1 = floors[-1][1] + floors[-1][2]
        for start, end in piers:
            center = along_origin + (start + end) * 0.5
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
    if features.get("quoins") and plan.style_id in {"european", "suburban"} and is_front:
        z0 = floors[0][1]
        z1 = floors[-1][1] + floors[-1][2]
        for end in (-1, 1):
            _facade_box(
                draft,
                along_origin + end * (length * 0.5 - 0.1),
                face,
                (z0 + z1) * 0.5,
                0.2,
                plan.projection + 0.04,
                z1 - z0,
                outward,
                along_is_x,
                _TRIM,
            )
    if features.get("courses"):
        z_base = floors[0][1]
        _facade_box(
            draft,
            along_origin,
            face,
            z_base + 0.2,
            length * 0.99,
            plan.projection + 0.05,
            0.4,
            outward,
            along_is_x,
            _TRIM,
            gap=0.0,
        )
    for floor, z, height in floors:
        if features.get("courses") and floor != floors[0][0]:
            band = _METAL if plan.curtain else _TRIM
            _facade_box(
                draft,
                along_origin,
                face,
                z,
                length * 0.98,
                0.045 if plan.curtain else plan.projection + 0.03,
                min(0.26, height * 0.16),
                outward,
                along_is_x,
                band,
                gap=0.0,
            )
        storefront = is_front and floor == 0 and plan.storefront
        door = entrance and floor == 0
        for index, (left, right) in enumerate(openings):
            opening_center = along_origin + (left + right) * 0.5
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
            bay = (
                features.get("bays")
                and is_front
                and floor > 0
                and plan.kind in {"residential", "mixed"}
                and plan.style_id in {"european", "suburban"}
                and (index + floor) % 2 == 0
            )
            lit = features.get("lit") and not storefront and (floor * 3 + index * 5 + (plan.anchor > 0)) % 5 == 0
            _window(
                draft,
                plan,
                features,
                opening_center,
                face,
                z + sill + glass_h * 0.5,
                glass_w,
                glass_h,
                outward,
                along_is_x,
                sill_z=z + sill,
                material=_GLASS_LIT if lit else _GLASS,
                extra_gap=0.24 if bay else 0.0,
            )
            if is_front and floor in plan.balcony_floors and features.get("balconies") and not bay:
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
        if storefront and features.get("awnings"):
            _facade_box(
                draft,
                along_origin,
                face,
                z + height * 0.58,
                length * 0.78,
                0.72,
                0.06,
                outward,
                along_is_x,
                _METAL,
                gap=0.04,
            )
        if storefront:
            _facade_box(
                draft,
                along_origin,
                face,
                z + height - 0.22,
                length * 0.86,
                0.08,
                0.32,
                outward,
                along_is_x,
                _SIGN,
            )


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


def _window(
    draft,
    plan,
    features,
    along,
    face,
    z,
    width,
    height,
    outward,
    along_is_x,
    sill_z: float,
    material: str,
    extra_gap: float,
) -> None:
    _facade_box(draft, along, face, z, width, 0.035, height, outward, along_is_x, material, gap=0.012 + extra_gap)
    if features.get("sills"):
        _facade_box(
            draft,
            along,
            face,
            sill_z + 0.03,
            width + 0.08,
            plan.projection + 0.05 + extra_gap,
            0.07,
            outward,
            along_is_x,
            _TRIM,
            gap=extra_gap,
        )
    if features.get("frames"):
        frame = 0.055
        depth = 0.05
        gap = 0.02 + extra_gap
        _facade_box(draft, along, face, z + height * 0.5 - frame * 0.5, width + frame, depth, frame, outward, along_is_x, _TRIM, gap=gap)
        _facade_box(draft, along, face, z - height * 0.5 + frame * 0.5, width + frame, depth, frame, outward, along_is_x, _TRIM, gap=gap)
        _facade_box(draft, along - width * 0.5, face, z, frame, depth, height, outward, along_is_x, _TRIM, gap=gap)
        _facade_box(draft, along + width * 0.5, face, z, frame, depth, height, outward, along_is_x, _TRIM, gap=gap)
    if features.get("mullions") and width > 0.7 and height > 0.7:
        gap = 0.03 + extra_gap
        _facade_box(draft, along, face, z, 0.035, 0.04, height * 0.92, outward, along_is_x, _METAL, gap=gap)
        _facade_box(draft, along, face, z, width * 0.92, 0.04, 0.035, outward, along_is_x, _METAL, gap=gap)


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


def _add_roof(draft: Draft, plan: BuildingPlan, z: float, features: dict, width: float, depth: float, kind: str, crown: bool) -> None:
    if kind == "gable":
        _pitched(draft, width, depth, z, max(1.1, depth * 0.28))
    elif kind == "hip":
        _hip(draft, width, depth, z, max(1.0, min(width, depth) * 0.22))
    elif kind == "shed":
        _shed(draft, width, depth, z, max(0.8, depth * 0.16))
    elif kind == "mansard":
        _mansard(draft, width, depth, z)
    else:
        draft.add_box(0.0, 0.0, z + 0.08, width + 0.06, depth + 0.06, 0.16, _ROOF)
        if plan.parapet_height > 0.05 and crown:
            _parapet(draft, width, depth, z + 0.16, plan.parapet_height)
        if crown and features.get("clutter") and min(width, depth) > 6.0:
            _penthouse(draft, plan, width, depth, z + 0.16)
        return
    if not features.get("clutter") or not crown:
        return
    if kind in {"gable", "hip"}:
        side = _side(plan)
        rise = max(1.1, depth * 0.28) if kind == "gable" else max(1.0, min(width, depth) * 0.22)
        draft.add_box(side * width * 0.22, -depth * 0.08, z + rise * 0.62, 0.55, 0.55, max(0.9, rise * 0.35), _TRIM)
        if width > 7.0:
            draft.add_box(-side * width * 0.18, depth * 0.12, z + rise * 0.48, 0.42, 0.42, rise * 0.28, _TRIM)
        if plan.kind in {"residential", "mixed"} and plan.style_id in {"european", "suburban"}:
            _dormer(draft, side * width * 0.16, -depth * 0.18, z + rise * 0.28)
            if width > 9.0:
                _dormer(draft, -side * width * 0.2, -depth * 0.18, z + rise * 0.28)
        if kind == "gable":
            draft.add_box(-width * 0.5 - 0.02, 0.0, z + rise * 0.42, 0.05, min(0.7, depth * 0.12), min(0.85, rise * 0.35), _GLASS)
            draft.add_box(width * 0.5 + 0.02, 0.0, z + rise * 0.42, 0.05, min(0.7, depth * 0.12), min(0.85, rise * 0.35), _GLASS)


def _penthouse(draft: Draft, plan: BuildingPlan, width: float, depth: float, z: float) -> None:
    side = _side(plan)
    house_w = min(max(2.4, width * 0.28), width * 0.48)
    house_d = min(max(2.0, depth * 0.26), depth * 0.42)
    px = side * (width * 0.5 - house_w * 0.5) * 0.5
    py = (depth * 0.5 - house_d * 0.5) * 0.25
    draft.add_box(px, py, z + 0.9, house_w, house_d, 1.8, _WALL)
    draft.add_box(px, py - house_d * 0.5, z + 1.15, house_w * 0.42, 0.06, 0.85, _GLASS)
    draft.add_box(-side * width * 0.18, -depth * 0.08, z + 0.4, 1.55, 1.15, 0.8, _METAL)
    draft.add_box(-side * width * 0.18 + 1.15, depth * 0.16, z + 0.22, 0.72, 0.72, 0.44, _METAL)


def _dormer(draft: Draft, x: float, y: float, z: float) -> None:
    draft.add_box(x, y, z + 0.42, 0.9, 0.72, 0.84, _WALL)
    draft.add_box(x, y - 0.34, z + 0.46, 0.5, 0.05, 0.52, _GLASS)
    draft.add_box(x, y + 0.02, z + 0.9, 1.05, 0.9, 0.12, _ROOF)


def _rails(draft: Draft, width: float, depth: float, z: float) -> None:
    thickness = 0.04
    height = 0.85
    inset = 0.12
    draft.add_box(0.0, -depth * 0.5 + inset, z + height * 0.5, width - 0.2, thickness, height, _METAL)
    draft.add_box(0.0, depth * 0.5 - inset, z + height * 0.5, width - 0.2, thickness, height, _METAL)
    draft.add_box(-width * 0.5 + inset, 0.0, z + height * 0.5, thickness, depth - 0.2, height, _METAL)
    draft.add_box(width * 0.5 - inset, 0.0, z + height * 0.5, thickness, depth - 0.2, height, _METAL)


def _pitched(draft: Draft, width: float, depth: float, z: float, rise: float) -> None:
    overhang = 0.28
    half_w = width * 0.5 + overhang
    half_d = depth * 0.5 + overhang
    ridge_z = z + rise
    south = ((-half_w, half_d, z + 0.05), (half_w, half_d, z + 0.05), (half_w, 0.0, ridge_z), (-half_w, 0.0, ridge_z))
    north = ((half_w, -half_d, z + 0.05), (-half_w, -half_d, z + 0.05), (-half_w, 0.0, ridge_z), (half_w, 0.0, ridge_z))
    _thick_quad(draft, south, 0.12, _ROOF)
    _thick_quad(draft, north, 0.12, _ROOF)
    draft.add_face(((-width * 0.5, -depth * 0.5, z), (-width * 0.5, 0.0, ridge_z), (-width * 0.5, depth * 0.5, z)), _WALL)
    draft.add_face(((width * 0.5, depth * 0.5, z), (width * 0.5, 0.0, ridge_z), (width * 0.5, -depth * 0.5, z)), _WALL)


def _hip(draft: Draft, width: float, depth: float, z: float, rise: float) -> None:
    overhang = 0.22
    half_w = width * 0.5 + overhang
    half_d = depth * 0.5 + overhang
    inset = min(half_w, half_d) * 0.42
    ridge_z = z + rise
    y0 = -half_d
    y1 = half_d
    ridge_a = (-half_w + inset, 0.0, ridge_z)
    ridge_b = (half_w - inset, 0.0, ridge_z)
    _thick_quad(draft, ((-half_w, y0, z + 0.04), (half_w, y0, z + 0.04), ridge_b, ridge_a), 0.1, _ROOF)
    _thick_quad(draft, ((half_w, y1, z + 0.04), (-half_w, y1, z + 0.04), ridge_a, ridge_b), 0.1, _ROOF)
    draft.add_face(((-half_w, y1, z + 0.04), (-half_w, y0, z + 0.04), ridge_a), _ROOF)
    draft.add_face(((half_w, y0, z + 0.04), (half_w, y1, z + 0.04), ridge_b), _ROOF)


def _shed(draft: Draft, width: float, depth: float, z: float, rise: float) -> None:
    overhang = 0.25
    half_w = width * 0.5 + overhang
    low = -depth * 0.5 - overhang
    high = depth * 0.5 + overhang
    quad = ((-half_w, low, z + 0.15), (half_w, low, z + 0.15), (half_w, high, z + rise), (-half_w, high, z + rise))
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
    half_w = width * 0.5
    half_d = depth * 0.5
    lower = (
        ((-half_w, -half_d, z), (half_w, -half_d, z), (half_w - inset, -half_d + inset, top_z), (-half_w + inset, -half_d + inset, top_z)),
        ((half_w, -half_d, z), (half_w, half_d, z), (half_w - inset, half_d - inset, top_z), (half_w - inset, -half_d + inset, top_z)),
        ((half_w, half_d, z), (-half_w, half_d, z), (-half_w + inset, half_d - inset, top_z), (half_w - inset, half_d - inset, top_z)),
        ((-half_w, half_d, z), (-half_w, -half_d, z), (-half_w + inset, -half_d + inset, top_z), (-half_w + inset, half_d - inset, top_z)),
    )
    for quad in lower:
        _thick_quad(draft, quad, 0.08, _ROOF)
    draft.add_box(0.0, 0.0, top_z + 0.06, width - inset * 2.0, depth - inset * 2.0, 0.12, _ROOF)


def _parapet(draft: Draft, width: float, depth: float, z: float, height: float) -> None:
    thickness = 0.12
    draft.add_box(0.0, -depth * 0.5, z + height * 0.5, width, thickness, height, _TRIM)
    draft.add_box(0.0, depth * 0.5, z + height * 0.5, width, thickness, height, _TRIM)
    draft.add_box(-width * 0.5, 0.0, z + height * 0.5, thickness, depth, height, _TRIM)
    draft.add_box(width * 0.5, 0.0, z + height * 0.5, thickness, depth, height, _TRIM)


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


def _append(target: Draft, source: Draft, dx: float, dy: float, dz: float) -> None:
    if not source.faces:
        return
    base = len(target.verts)
    for x, y, z in source.verts:
        target.verts.append((x + dx, y + dy, z + dz))
    for face in source.faces:
        target.faces.append(tuple(index + base for index in face))
    target.mats.extend(source.mats)


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )
