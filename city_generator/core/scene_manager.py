# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""Create and remove the city collection tree.

Only data-blocks tagged with OWNER_KEY are deleted. Artist objects and
collections that were placed inside the generated tree are moved to the scene
root and kept. A generated object that is also linked outside the tree is
unlinked from the tree and kept.
"""

from __future__ import annotations

import bpy

from .errors import CityGeneratorError
from .scene_layout import (
    CHILDREN,
    OWNER_KEY,
    PREFERRED_NAMES,
    ROLE_KEY,
    ROOT_ROLE,
    VERSION_KEY,
    ClearReport,
)
from .version import GENERATOR_VERSION


def mark_generated(id_block, role: str) -> None:
    """Tag a Blender ID as data this add-on may delete later."""
    id_block[OWNER_KEY] = True
    id_block[ROLE_KEY] = role
    id_block[VERSION_KEY] = GENERATOR_VERSION


def is_generated(id_block) -> bool:
    return bool(id_block.get(OWNER_KEY))


def ensure_city_hierarchy(scene) -> bpy.types.Collection:
    """Create the city collections, or reuse the ones already in the scene."""
    root = _find_role(scene, ROOT_ROLE)
    if root is None:
        root = _new_collection(ROOT_ROLE)
        scene.collection.children.link(root)
    _ensure_children(scene, root)
    return root


def collection_for(scene, role: str):
    """Return the generated collection for a role, creating the tree if needed."""
    ensure_city_hierarchy(scene)
    col = _find_role(scene, role)
    if col is None:
        raise CityGeneratorError(f"The city is missing the {role} collection.")
    return col


def clear_generated_roles(scene, roles, *, keep_locked: bool = False) -> int:
    """Delete generated objects in these roles. Collections stay.

    A generated object that is also linked into an artist collection is
    unlinked from the city and kept. Locked buildings stay when keep_locked
    is set. This does not remove the stored layout seed.
    """
    wanted = set(roles)
    removed = 0
    for obj in list(scene.objects):
        if not _alive(obj) or not is_generated(obj):
            continue
        if obj.get(ROLE_KEY) not in wanted:
            continue
        if keep_locked and bool(obj.get("city_generator_locked")):
            continue
        outside = [col for col in obj.users_collection if not is_generated(col)]
        if outside:
            for col in list(obj.users_collection):
                if is_generated(col) and obj.name in col.objects:
                    col.objects.unlink(obj)
            continue
        _delete_generated_object(obj)
        removed += 1
    return removed


def clear_generated_city(scene) -> ClearReport:
    """Remove generated collections in this scene and keep everything else."""
    _drop_layout_keys(scene)
    scene_cols = _scene_collections(scene)
    removal = {col for col in scene_cols if is_generated(col)}
    if not removal:
        return ClearReport(0, 0, 0, 0)

    preserved_collections = _release_user_collections(scene, scene_cols, removal)
    removed_objects, preserved_objects = _release_objects(scene, scene_cols, removal)
    removed_collections = _remove_collections(scene_cols, removal)
    return ClearReport(
        removed_objects=removed_objects,
        removed_collections=removed_collections,
        preserved_objects=preserved_objects,
        preserved_collections=preserved_collections,
    )


def _ensure_children(scene, parent) -> None:
    role = parent.get(ROLE_KEY)
    for child_role in CHILDREN.get(role, ()):
        existing = _find_role(scene, child_role)
        if existing is None:
            existing = _new_collection(child_role)
            parent.children.link(existing)
        _ensure_children(scene, existing)


def _drop_layout_keys(scene) -> None:
    for key in ("cg_layout_seed", "cg_layout_sig"):
        try:
            if key in scene:
                del scene[key]
        except (KeyError, TypeError):
            continue


def _find_role(scene, role: str):
    for col in _scene_collections(scene):
        if is_generated(col) and col.get(ROLE_KEY) == role:
            return col
    return None


def _new_collection(role: str) -> bpy.types.Collection:
    name = PREFERRED_NAMES.get(role)
    if name is None:
        raise CityGeneratorError(f"Unknown collection role '{role}'.")
    col = bpy.data.collections.new(name)
    mark_generated(col, role)
    return col


def _scene_collections(scene) -> set:
    cols = {scene.collection}
    cols.update(scene.collection.children_recursive)
    return cols


def _release_user_collections(scene, scene_cols: set, removal: set) -> int:
    preserved = 0
    seen = set()
    for parent in list(removal):
        for child in list(parent.children):
            if child in removal or child in seen:
                continue
            seen.add(child)
            parents = [col for col in scene_cols if child.name in col.children]
            surviving = [col for col in parents if col not in removal]
            if not surviving and child.name not in scene.collection.children:
                scene.collection.children.link(child)
            for owner in parents:
                if owner in removal and child.name in owner.children:
                    owner.children.unlink(child)
            preserved += 1
    return preserved


def _release_objects(scene, scene_cols: set, removal: set) -> tuple[int, int]:
    removed = 0
    preserved = 0
    seen = set()
    for col in removal:
        for obj in list(col.objects):
            if obj in seen:
                continue
            seen.add(obj)
            outside = [owner for owner in obj.users_collection if owner not in removal]
            in_this_scene = [owner for owner in outside if owner in scene_cols]
            if is_generated(obj) and not outside:
                _delete_generated_object(obj)
                removed += 1
                continue
            if not is_generated(obj) and not in_this_scene:
                _link_object(scene.collection, obj)
            for owner in list(obj.users_collection):
                if owner in removal and obj.name in owner.objects:
                    owner.objects.unlink(obj)
            if not is_generated(obj):
                preserved += 1
    return removed, preserved


def _delete_generated_object(obj) -> None:
    data = obj.data
    materials = []
    if data is not None and hasattr(data, "materials"):
        materials = [slot for slot in data.materials if slot is not None]
    bpy.data.objects.remove(obj, do_unlink=True)
    _remove_orphan_owned_data(data)
    for material in materials:
        _remove_orphan_owned_data(material)


def _remove_orphan_owned_data(data) -> None:
    if data is None or data.users != 0 or not is_generated(data):
        return
    if isinstance(data, bpy.types.Mesh):
        bpy.data.meshes.remove(data)
    elif isinstance(data, bpy.types.Curve):
        bpy.data.curves.remove(data)
    elif isinstance(data, bpy.types.Material):
        bpy.data.materials.remove(data)


def _remove_collections(scene_cols: set, removal: set) -> int:
    depths = _depths(removal)
    removed = 0
    for col in sorted(removal, key=lambda item: depths[item], reverse=True):
        if not _alive(col):
            continue
        for parent in list(scene_cols):
            if not _alive(parent):
                continue
            try:
                if col.name in parent.children:
                    parent.children.unlink(col)
            except ReferenceError:
                continue
        if _alive(col) and col.users == 0:
            bpy.data.collections.remove(col)
            removed += 1
    return removed


def _alive(id_block) -> bool:
    try:
        id_block.name
    except ReferenceError:
        return False
    return True


def _depths(removal: set) -> dict:
    depths = {col: 0 for col in removal}
    for _ in range(len(removal) + 1):
        changed = False
        for col in removal:
            for child in col.children:
                if child in removal and depths[child] < depths[col] + 1:
                    depths[child] = depths[col] + 1
                    changed = True
        if not changed:
            return depths
    raise CityGeneratorError("Generated collections contain a cycle and cannot be removed safely.")


def _link_object(col, obj) -> None:
    if obj.name not in col.objects:
        col.objects.link(obj)
