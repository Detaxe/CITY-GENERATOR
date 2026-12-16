# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""Shared meshes for trees, lights, and street furniture.

Props stand on z = 0. The city places them on the sidewalk top.
"""

from __future__ import annotations

import math

from .geometry import Draft


def prop_prototypes(detailed: bool) -> dict[str, Draft]:
    canopy_steps = 8 if detailed else 5
    return {
        "tree": _tree(canopy_steps),
        "light": _light(detailed),
        "bench": _bench(),
        "sign": _sign(),
        "stop": _stop(),
        "fence": _fence(),
        "stall": _stall(),
    }


def _tree(steps: int) -> Draft:
    draft = Draft()
    _cylinder(draft, 0.0, 0.0, 0.0, 1.7, 0.16, steps, "bark")
    _icosphere(draft, 0.0, 0.0, 2.25, 0.95, max(1, steps // 3), "leaf")
    _icosphere(draft, 0.28, 0.12, 2.85, 0.62, max(1, steps // 3), "leaf")
    _icosphere(draft, -0.22, -0.08, 2.55, 0.5, max(1, steps // 3), "leaf")
    return draft


def _light(detailed: bool) -> Draft:
    draft = Draft()
    _cylinder(draft, 0.0, 0.0, 0.0, 4.6, 0.07, 6, "metal_dark")
    draft.add_box(0.55, 0.0, 4.55, 1.15, 0.08, 0.08, "metal_dark")
    draft.add_box(1.05, 0.0, 4.38, 0.42, 0.18, 0.12, "lamp")
    if detailed:
        draft.add_box(0.0, 0.0, 0.04, 0.32, 0.32, 0.08, "metal_dark")
    return draft


def _bench() -> Draft:
    draft = Draft()
    for x in (-0.7, 0.7):
        draft.add_box(x, 0.0, 0.22, 0.06, 0.42, 0.44, "metal_dark")
    draft.add_box(0.0, 0.0, 0.46, 1.6, 0.42, 0.06, "trim_wood")
    draft.add_box(0.0, -0.18, 0.78, 1.6, 0.05, 0.42, "trim_wood")
    return draft


def _sign() -> Draft:
    draft = Draft()
    _cylinder(draft, 0.0, 0.0, 0.0, 2.6, 0.05, 6, "metal_dark")
    draft.add_box(0.0, 0.04, 2.25, 0.72, 0.04, 0.72, "sign")
    return draft


def _stop() -> Draft:
    draft = Draft()
    draft.add_box(0.0, 0.0, 0.04, 3.2, 1.5, 0.08, "concrete")
    for x in (-1.35, 1.35):
        draft.add_box(x, -0.55, 1.25, 0.08, 0.08, 2.4, "metal_dark")
    draft.add_box(0.0, -0.55, 2.45, 3.3, 1.15, 0.08, "sign")
    draft.add_box(0.0, 0.15, 0.48, 1.4, 0.38, 0.06, "trim_wood")
    return draft


def _fence() -> Draft:
    draft = Draft()
    draft.add_box(-0.95, 0.0, 0.55, 0.06, 0.06, 1.1, "metal_dark")
    draft.add_box(0.95, 0.0, 0.55, 0.06, 0.06, 1.1, "metal_dark")
    draft.add_box(0.0, 0.0, 0.95, 1.9, 0.03, 0.04, "metal_dark")
    draft.add_box(0.0, 0.0, 0.35, 1.9, 0.03, 0.04, "metal_dark")
    return draft


def _stall() -> Draft:
    draft = Draft()
    draft.add_box(0.0, 0.0, 0.02, 0.1, 4.6, 0.02, "marking_white")
    return draft


def _cylinder(draft: Draft, x: float, y: float, z0: float, height: float, radius: float, steps: int, mat: str) -> None:
    steps = max(4, steps)
    points = tuple(
        (x + radius * math.cos(2.0 * math.pi * index / steps), y + radius * math.sin(2.0 * math.pi * index / steps))
        for index in range(steps)
    )
    draft.add_prism(points, z0, z0 + height, mat)


def _icosphere(draft: Draft, x: float, y: float, z: float, radius: float, subdivisions: int, mat: str) -> None:
    """A small UV sphere. subdivisions is the ring count, kept low on purpose."""
    rings = max(2, subdivisions + 1)
    segments = max(5, rings * 2)
    verts = []
    for ring in range(rings + 1):
        phi = math.pi * ring / rings
        for segment in range(segments):
            theta = 2.0 * math.pi * segment / segments
            verts.append(
                (
                    x + radius * math.sin(phi) * math.cos(theta),
                    y + radius * math.sin(phi) * math.sin(theta),
                    z + radius * math.cos(phi),
                )
            )
    base = len(draft.verts)
    draft.verts.extend(verts)
    for ring in range(rings):
        for segment in range(segments):
            nxt = (segment + 1) % segments
            a = base + ring * segments + segment
            b = base + ring * segments + nxt
            c = base + (ring + 1) * segments + nxt
            d = base + (ring + 1) * segments + segment
            draft.faces.append((a, b, c, d))
            draft.mats.append(mat)
