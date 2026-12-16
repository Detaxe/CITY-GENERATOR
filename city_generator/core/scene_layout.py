# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""Collection map for a generated city.

Objects are recognized by the owner key, not by name. Preferred names are what
the outliner shows when that name is free. Blender may append .001 when the
artist already uses the name.
"""

from __future__ import annotations

from dataclasses import dataclass

OWNER_KEY = "city_generator_owned"
ROLE_KEY = "city_generator_role"
VERSION_KEY = "city_generator_version"

ROOT_ROLE = "root"

# Parent role -> child roles, in outliner order.
CHILDREN = {
    "root": ("infrastructure", "blocks", "buildings", "vegetation", "street_props"),
    "infrastructure": ("roads", "sidewalks", "intersections"),
    "buildings": ("residential", "commercial", "office", "industrial", "mixed_use"),
}

PREFERRED_NAMES = {
    "root": "City_Generated",
    "infrastructure": "Infrastructure",
    "roads": "Roads",
    "sidewalks": "Sidewalks",
    "intersections": "Intersections",
    "blocks": "Blocks",
    "buildings": "Buildings",
    "residential": "Residential",
    "commercial": "Commercial",
    "office": "Office",
    "industrial": "Industrial",
    "mixed_use": "Mixed_Use",
    "vegetation": "Vegetation",
    "street_props": "Street_Props",
}


def all_roles() -> tuple[str, ...]:
    """Return every role, parents before children."""
    ordered = ["root"]
    index = 0
    while index < len(ordered):
        parent = ordered[index]
        index += 1
        for child in CHILDREN.get(parent, ()):
            ordered.append(child)
    return tuple(ordered)


@dataclass(frozen=True)
class ClearReport:
    """What a clear operation removed and what artist data it moved aside."""

    removed_objects: int
    removed_collections: int
    preserved_objects: int
    preserved_collections: int

    def message(self) -> str:
        if self.removed_objects == 0 and self.removed_collections == 0:
            return "No generated city in this scene"
        text = (
            f"Removed {_count(self.removed_collections, 'collection', 'collections')}"
            f" and {_count(self.removed_objects, 'object', 'objects')}"
        )
        if self.preserved_objects or self.preserved_collections:
            text += (
                f". Kept {_count(self.preserved_objects, 'user object', 'user objects')}"
                f" and {_count(self.preserved_collections, 'user collection', 'user collections')}"
            )
        return text


def _count(amount: int, singular: str, plural: str) -> str:
    word = singular if amount == 1 else plural
    return f"{amount} {word}"
