# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""Which trim the current quality settings actually build.

Preview never builds the high-detail set. Final uses the selected detail.
The plan of the city stays the same; only the meshes change.
"""

from __future__ import annotations

from .contracts import CitySpec


def mesh_features(spec: CitySpec) -> dict[str, object]:
    level = spec.geometry_detail if spec.geometry_detail in {"low", "medium", "high"} else "medium"
    if spec.quality == "preview" and level == "high":
        level = "medium"
    return {
        "level": level,
        "frames": level == "high",
        "piers": level != "low",
        "sills": level != "low",
        "balconies": level != "low",
        "rails": level == "high",
        "cornice": level != "low",
        "mullions": level == "high",
        "courses": level != "low",
        "awnings": level != "low",
        "bays": level != "low",
        "clutter": level != "low",
        "quoins": level != "low",
        "lit": True,
        "markings": bool(spec.road_markings) and level != "low",
        "crosswalks": bool(spec.road_markings) and bool(spec.build_intersections) and level == "high",
        "prop_detail": level != "low",
    }
