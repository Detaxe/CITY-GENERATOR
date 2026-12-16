# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""Rectangles, wedges, and the small mesh drafts shared by every stage.

Drafts are plain numbers. Blender is not imported here.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Rect:
    x0: float
    y0: float
    x1: float
    y1: float
    kind: str
    axis: str = ""

    def width(self) -> float:
        return self.x1 - self.x0

    def depth(self) -> float:
        return self.y1 - self.y0

    def area(self) -> float:
        return max(0.0, self.width()) * max(0.0, self.depth())

    def center(self) -> tuple[float, float]:
        return (self.x0 + self.x1) * 0.5, (self.y0 + self.y1) * 0.5


@dataclass(frozen=True)
class Poly:
    """A flat footprint extruded from z0 to z1."""

    points: tuple[tuple[float, float], ...]
    kind: str
    role: str
    z0: float
    z1: float

    def area(self) -> float:
        return abs(polygon_area(self.points))


@dataclass(frozen=True)
class Guide:
    points: tuple[tuple[float, float], ...]
    kind: str


@dataclass(frozen=True)
class Sample:
    """A sidewalk point the detail stage may occupy."""

    x: float
    y: float
    angle: float
    tree: bool
    light: bool
    bench: bool
    road_class: str


def polygon_area(points: tuple[tuple[float, float], ...] | list[tuple[float, float]]) -> float:
    total = 0.0
    count = len(points)
    for index in range(count):
        x0, y0 = points[index]
        x1, y1 = points[(index + 1) % count]
        total += x0 * y1 - x1 * y0
    return total * 0.5


def point_in_polygon(x: float, y: float, points: tuple[tuple[float, float], ...], eps: float = 1e-6) -> bool:
    """Ray cast. Points on the boundary count as inside."""
    count = len(points)
    if count < 3:
        return False
    for index in range(count):
        x0, y0 = points[index]
        x1, y1 = points[(index + 1) % count]
        if _on_segment(x, y, x0, y0, x1, y1, eps):
            return True
    inside = False
    j = count - 1
    for i in range(count):
        yi, yj = points[i][1], points[j][1]
        xi, xj = points[i][0], points[j][0]
        if (yi > y) != (yj > y):
            cross = (xj - xi) * (y - yi) / (yj - yi + 0.0) + xi
            if x < cross:
                inside = not inside
        j = i
    return inside


def _on_segment(x: float, y: float, x0: float, y0: float, x1: float, y1: float, eps: float) -> bool:
    cross = (x - x0) * (y1 - y0) - (y - y0) * (x1 - x0)
    if abs(cross) > eps:
        return False
    dot = (x - x0) * (x1 - x0) + (y - y0) * (y1 - y0)
    if dot < -eps:
        return False
    length = (x1 - x0) ** 2 + (y1 - y0) ** 2
    return dot <= length + eps


def overlap_area(a: Rect, b: Rect, eps: float = 0.004) -> float:
    x0 = max(a.x0, b.x0)
    y0 = max(a.y0, b.y0)
    x1 = min(a.x1, b.x1)
    y1 = min(a.y1, b.y1)
    if x1 - x0 <= eps or y1 - y0 <= eps:
        return 0.0
    return (x1 - x0) * (y1 - y0)


def subtract_rect(rect: Rect, cutter: Rect, eps: float = 0.004) -> tuple[Rect, ...]:
    """Remove cutter from rect. Touching edges are not a cut."""
    ix0 = max(rect.x0, cutter.x0)
    iy0 = max(rect.y0, cutter.y0)
    ix1 = min(rect.x1, cutter.x1)
    iy1 = min(rect.y1, cutter.y1)
    if ix1 - ix0 <= eps or iy1 - iy0 <= eps:
        return (rect,)
    pieces: list[Rect] = []
    if rect.x0 < ix0 - eps:
        pieces.append(Rect(rect.x0, rect.y0, ix0, rect.y1, rect.kind, rect.axis))
    if ix1 < rect.x1 - eps:
        pieces.append(Rect(ix1, rect.y0, rect.x1, rect.y1, rect.kind, rect.axis))
    if rect.y0 < iy0 - eps:
        pieces.append(Rect(ix0, rect.y0, ix1, iy0, rect.kind, rect.axis))
    if iy1 < rect.y1 - eps:
        pieces.append(Rect(ix0, iy1, ix1, rect.y1, rect.kind, rect.axis))
    return tuple(piece for piece in pieces if piece.area() > 0.02)


def subtract_many(rects: tuple[Rect, ...] | list[Rect], cutters: tuple[Rect, ...] | list[Rect]) -> tuple[Rect, ...]:
    current = list(rects)
    for cutter in cutters:
        nxt: list[Rect] = []
        for rect in current:
            nxt.extend(subtract_rect(rect, cutter))
        current = nxt
    return tuple(rect for rect in current if rect.area() > 0.05)


def rect_poly(rect: Rect, role: str, z0: float, z1: float) -> Poly:
    return Poly(
        ((rect.x0, rect.y0), (rect.x1, rect.y0), (rect.x1, rect.y1), (rect.x0, rect.y1)),
        rect.kind,
        role,
        z0,
        z1,
    )


def sector_points(
    cx: float,
    cy: float,
    r_in: float,
    r_out: float,
    a0: float,
    a1: float,
    steps: int,
) -> tuple[tuple[float, float], ...]:
    """Annular sector, outer arc then inner arc, counterclockwise."""
    steps = max(1, steps)
    outer = []
    inner = []
    for index in range(steps + 1):
        angle = a0 + (a1 - a0) * index / steps
        outer.append((cx + r_out * math.cos(angle), cy + r_out * math.sin(angle)))
    for index in range(steps + 1):
        angle = a1 - (a1 - a0) * index / steps
        inner.append((cx + r_in * math.cos(angle), cy + r_in * math.sin(angle)))
    return tuple(outer + inner)


def arc_steps(radius: float, angle: float) -> int:
    arc = abs(angle) * max(radius, 1.0)
    return max(2, min(20, int(math.ceil(arc / 4.0))))


@dataclass
class Draft:
    """Triangle-ready geometry in either local or world space."""

    verts: list[tuple[float, float, float]] = field(default_factory=list)
    faces: list[tuple[int, ...]] = field(default_factory=list)
    mats: list[str] = field(default_factory=list)

    def add_prism(self, points: tuple[tuple[float, float], ...] | list[tuple[float, float]], z0: float, z1: float, mat: str) -> None:
        count = len(points)
        if count < 3 or z1 - z0 <= 1e-5:
            return
        if abs(polygon_area(points)) < 1e-5:
            return
        base = len(self.verts)
        for x, y in points:
            self.verts.append((x, y, z0))
        for x, y in points:
            self.verts.append((x, y, z1))
        self.faces.append(tuple(base + count + index for index in range(count)))
        self.mats.append(mat)
        self.faces.append(tuple(base + index for index in range(count - 1, -1, -1)))
        self.mats.append(mat)
        for index in range(count):
            nxt = (index + 1) % count
            self.faces.append((base + index, base + nxt, base + count + nxt, base + count + index))
            self.mats.append(mat)

    def add_box(self, cx: float, cy: float, cz: float, sx: float, sy: float, sz: float, mat: str) -> None:
        if sx <= 1e-4 or sy <= 1e-4 or sz <= 1e-4:
            return
        hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
        points = (
            (cx - hx, cy - hy),
            (cx + hx, cy - hy),
            (cx + hx, cy + hy),
            (cx - hx, cy + hy),
        )
        self.add_prism(points, cz - hz, cz + hz, mat)

    def add_face(self, corners: tuple[tuple[float, float, float], ...], mat: str) -> None:
        if len(corners) < 3:
            return
        base = len(self.verts)
        self.verts.extend(corners)
        self.faces.append(tuple(range(base, base + len(corners))))
        self.mats.append(mat)


def rotate_xy(x: float, y: float, angle: float) -> tuple[float, float]:
    cos_a = math.cos(angle)
    sin_a = math.sin(angle)
    return x * cos_a - y * sin_a, x * sin_a + y * cos_a


def footprint_corners(cx: float, cy: float, width: float, depth: float, angle: float) -> tuple[tuple[float, float], ...]:
    """Corners of a footprint whose front is local -Y, rotated by angle."""
    half_w = width * 0.5
    half_d = depth * 0.5
    local = ((-half_w, -half_d), (half_w, -half_d), (half_w, half_d), (-half_w, half_d))
    return tuple((cx + dx, cy + dy) for dx, dy in (rotate_xy(x, y, angle) for x, y in local))
