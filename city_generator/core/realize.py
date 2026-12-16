# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""Turn a district plan into Blender objects.

Roads, sidewalks, lots, and each building are real meshes. Repeated props
share one mesh when instancing is on. Partial regeneration deletes only the
roles it rebuilds, and only objects this add-on tagged.
"""

from __future__ import annotations

import bmesh
import bpy

from .building_plan import BuildingSet, plan_buildings
from .contracts import CitySpec
from .district import LOT_Z, District, build_district, layout_signature
from .errors import CityGeneratorError
from .facade_mesh import building_draft
from .features import mesh_features
from .geometry import Draft, Poly
from .prop_mesh import prop_prototypes
from .prop_plan import plan_props
from .random_utils import SeedSet
from .scene_layout import ROLE_KEY
from .scene_manager import (
    clear_generated_city,
    clear_generated_roles,
    collection_for,
    ensure_city_hierarchy,
    is_generated,
    mark_generated,
)
from .styles import style_by_id

_LAYOUT_SEED = "cg_layout_seed"
_LAYOUT_SIG = "cg_layout_sig"
_BUILDING_ROLES = ("blocks", "residential", "commercial", "office", "industrial", "mixed_use")
_DETAIL_ROLES = ("vegetation", "street_props")

_SURFACE_MAT = {
    "main": "asphalt",
    "secondary": "asphalt",
    "local": "asphalt",
    "alley": "asphalt",
    "junction": "asphalt",
    "sidewalk": "concrete",
    "plaza": "plaza",
    "marking_white": "marking_white",
    "marking_yellow": "marking_yellow",
    "crosswalk": "marking_white",
}

_CITY_COLORS = {
    "asphalt": ((0.045, 0.046, 0.05), 0.86, 0.0, 0.0),
    "concrete": ((0.55, 0.53, 0.5), 0.72, 0.0, 0.0),
    "plaza": ((0.42, 0.4, 0.37), 0.68, 0.0, 0.0),
    "marking_white": ((0.9, 0.9, 0.86), 0.4, 0.0, 0.0),
    "marking_yellow": ((0.78, 0.58, 0.08), 0.42, 0.0, 0.0),
    "grass": ((0.18, 0.32, 0.12), 0.88, 0.0, 0.0),
    "lot": ((0.34, 0.32, 0.3), 0.8, 0.0, 0.0),
    "parking": ((0.08, 0.08, 0.085), 0.84, 0.0, 0.0),
    "bark": ((0.22, 0.13, 0.07), 0.9, 0.0, 0.0),
    "leaf": ((0.12, 0.28, 0.1), 0.78, 0.0, 0.0),
    "metal_dark": ((0.12, 0.13, 0.14), 0.38, 0.75, 0.0),
    "lamp": ((1.0, 0.82, 0.45), 0.3, 0.0, 6.0),
    "trim_wood": ((0.35, 0.22, 0.12), 0.62, 0.0, 0.0),
    "sign": ((0.7, 0.16, 0.12), 0.4, 0.0, 0.0),
    "concrete_prop": ((0.5, 0.48, 0.46), 0.7, 0.0, 0.0),
}

_SHADE = {"a": 0.84, "b": 1.0, "c": 1.12}
_TYPE_TINT = {
    "residential": (1.0, 0.95, 0.88),
    "commercial": (0.96, 0.9, 0.8),
    "office": (0.84, 0.9, 0.98),
    "industrial": (0.75, 0.78, 0.8),
    "mixed": (0.98, 0.86, 0.74),
}
_PART_ROUGH = {"wall": 0.74, "trim": 0.46, "glass": 0.06, "roof": 0.58, "metal": 0.32, "sign": 0.38}
_PART_METAL = {"wall": 0.0, "trim": 0.04, "glass": 0.12, "roof": 0.02, "metal": 0.72, "sign": 0.0}


def realize_city(scene, spec: CitySpec, scope: str = "all") -> str:
    """Build or rebuild the city. scope is all, buildings, or details."""
    if scope not in {"all", "buildings", "details"}:
        raise CityGeneratorError("Regenerate scope must be the whole city, buildings, or details.")
    features = mesh_features(spec)
    seeds = SeedSet.from_global(spec.global_seed)
    signature = layout_signature(spec)
    promoted = False
    if scope != "all" and not _can_reuse_layout(scene, signature):
        scope = "all"
        promoted = True

    if scope == "all":
        clear_generated_city(scene)
        ensure_city_hierarchy(scene)
        layout_seed = seeds.layout_seed
        scene[_LAYOUT_SEED] = str(layout_seed)
        scene[_LAYOUT_SIG] = signature
        district = build_district(spec, layout_seed)
        built = plan_buildings(spec, district, seeds.building_seed)
        _realize_infrastructure(scene, district, features)
        _realize_lots(scene, district, built)
        buildings = _realize_buildings(scene, built, features, skip=set())
        props = _realize_props(scene, spec, district, seeds.detail_seed, features)
    elif scope == "buildings":
        locked = _locked_parcels(scene)
        clear_generated_roles(scene, _BUILDING_ROLES, keep_locked=True)
        district = build_district(spec, int(scene[_LAYOUT_SEED]))
        built = plan_buildings(spec, district, seeds.building_seed)
        _realize_lots(scene, district, built)
        buildings = _realize_buildings(scene, built, features, skip=locked)
        props = _count_role(scene, _DETAIL_ROLES)
    else:
        clear_generated_roles(scene, _DETAIL_ROLES)
        district = build_district(spec, int(scene[_LAYOUT_SEED]))
        buildings = _count_role(scene, _BUILDING_ROLES[1:])
        props = _realize_props(scene, spec, district, seeds.detail_seed, features)

    lead = district.summary[0] if district.summary else "City"
    message = f"{lead}. {buildings} buildings, {props} props."
    if promoted:
        message = "Layout changed, so the whole city was rebuilt. " + message
    return message


def _can_reuse_layout(scene, signature: str) -> bool:
    if not _has_role(scene, "roads"):
        return False
    stored_sig = scene.get(_LAYOUT_SIG)
    stored_seed = scene.get(_LAYOUT_SEED)
    if not stored_sig or stored_seed in (None, ""):
        return False
    return str(stored_sig) == signature


def _has_role(scene, role: str) -> bool:
    for obj in scene.objects:
        if is_generated(obj) and obj.get(ROLE_KEY) == role:
            return True
    return False


def _count_role(scene, roles) -> int:
    wanted = set(roles)
    return sum(1 for obj in scene.objects if is_generated(obj) and obj.get(ROLE_KEY) in wanted)


def _locked_parcels(scene) -> set[str]:
    locked = set()
    for obj in scene.objects:
        if not is_generated(obj) or not obj.get("city_generator_locked"):
            continue
        parcel = obj.get("city_generator_parcel")
        if parcel:
            locked.add(str(parcel))
    return locked


def _realize_infrastructure(scene, district: District, features: dict) -> None:
    grouped: dict[str, Draft] = {}
    for poly in district.surfaces:
        if not _include_surface(poly, features):
            continue
        mat = _SURFACE_MAT.get(poly.kind)
        if mat is None:
            continue
        draft = grouped.setdefault(poly.role, Draft())
        draft.add_prism(poly.points, poly.z0, poly.z1, mat)
    materials = _city_materials()
    names = {
        "roads": "CG_Roads",
        "sidewalks": "CG_Sidewalks",
        "intersections": "CG_Intersections",
        "blocks": "CG_Plaza",
    }
    for role, draft in grouped.items():
        _link_world_mesh(scene, names.get(role, "CG_Surface"), draft, materials, role)
    if district.guides:
        _link_guides(scene, district)


def _include_surface(poly: Poly, features: dict) -> bool:
    if poly.kind == "crosswalk":
        return bool(features.get("crosswalks"))
    if poly.kind.startswith("marking"):
        return bool(features.get("markings"))
    return True


def _realize_lots(scene, district: District, built: BuildingSet) -> None:
    draft = Draft()
    for parcel in district.parcels:
        use = built.use_of(parcel.id)
        mat = {"build": "lot", "parking": "parking"}.get(use, "grass")
        draft.add_prism(parcel.polygon, LOT_Z[0], LOT_Z[1], mat)
    _link_world_mesh(scene, "CG_Lots", draft, _city_materials(), "blocks")


def _realize_buildings(scene, built: BuildingSet, features: dict, skip: set[str]) -> int:
    created = 0
    for plan in built.buildings:
        if plan.parcel_id in skip:
            continue
        draft = building_draft(plan, features)
        materials = _building_materials(plan)
        mesh = _mesh_from_draft(f"CG_{plan.role}_{plan.parcel_id}", draft, materials)
        if not mesh.polygons:
            bpy.data.meshes.remove(mesh)
            continue
        obj = bpy.data.objects.new(f"CG_{plan.kind}_{created + 1:03d}", mesh)
        mark_generated(obj, plan.role)
        obj["city_generator_parcel"] = plan.parcel_id
        obj["city_generator_kind"] = plan.kind
        obj["city_generator_style"] = plan.style_id
        obj["city_generator_locked"] = False
        obj.location = (plan.center[0], plan.center[1], LOT_Z[1])
        obj.rotation_euler = (0.0, 0.0, plan.rotation)
        collection_for(scene, plan.role).objects.link(obj)
        created += 1
    return created


def _realize_props(scene, spec: CitySpec, district: District, detail_seed: int, features: dict) -> int:
    instances = plan_props(spec, district, detail_seed, features)
    if not instances:
        return 0
    prototypes = prop_prototypes(bool(features.get("prop_detail")))
    materials = _prop_materials()
    sources: dict[str, bpy.types.Mesh] = {}
    for key, draft in prototypes.items():
        sources[key] = _mesh_from_draft(f"CG_Prop_{key}", draft, materials)
    used = {key: False for key in sources}
    created = 0
    for instance in instances:
        source = sources.get(instance.key)
        if source is None:
            continue
        if spec.use_instancing:
            mesh = source
            used[instance.key] = True
        else:
            mesh = source.copy()
            mark_generated(mesh, instance.role)
        obj = bpy.data.objects.new(f"CG_{instance.key.title()}", mesh)
        mark_generated(obj, instance.role)
        obj.location = (instance.x, instance.y, instance.z)
        obj.rotation_euler = (0.0, 0.0, instance.rotation)
        obj.scale = instance.scale
        collection_for(scene, instance.role).objects.link(obj)
        created += 1
    for key, mesh in sources.items():
        if not used[key] and mesh.users == 0:
            bpy.data.meshes.remove(mesh)
    return created


def _link_world_mesh(scene, name: str, draft: Draft, materials: dict, role: str) -> None:
    if not draft.faces:
        return
    mesh = _mesh_from_draft(name, draft, materials)
    if not mesh.polygons:
        bpy.data.meshes.remove(mesh)
        return
    obj = bpy.data.objects.new(name, mesh)
    mark_generated(obj, role)
    collection_for(scene, role).objects.link(obj)


def _link_guides(scene, district: District) -> None:
    curve = bpy.data.curves.new("CG_Centerlines", type="CURVE")
    curve.dimensions = "3D"
    mark_generated(curve, "roads")
    for guide in district.guides:
        if len(guide.points) < 2:
            continue
        spline = curve.splines.new("POLY")
        spline.points.add(len(guide.points) - 1)
        for point, (x, y) in zip(spline.points, guide.points):
            point.co = (x, y, 0.08, 1.0)
    obj = bpy.data.objects.new("CG_Centerlines", curve)
    mark_generated(obj, "roads")
    obj.hide_viewport = True
    obj.hide_render = True
    collection_for(scene, "roads").objects.link(obj)


def _mesh_from_draft(name: str, draft: Draft, materials: dict) -> bpy.types.Mesh:
    mesh = bpy.data.meshes.new(name)
    mark_generated(mesh, "mesh")
    mesh.from_pydata(list(draft.verts), [], [tuple(face) for face in draft.faces])
    mesh.validate(clean_customdata=False)
    mesh.update()
    order: list[str] = []
    index_of: dict[str, int] = {}
    for mat_name in draft.mats:
        if mat_name in index_of:
            continue
        material = materials.get(mat_name)
        if material is None:
            continue
        index_of[mat_name] = len(order)
        order.append(mat_name)
        mesh.materials.append(material)
    if len(mesh.polygons) == len(draft.mats):
        for poly, mat_name in zip(mesh.polygons, draft.mats):
            poly.material_index = index_of.get(mat_name, 0)
            poly.use_smooth = False
    else:
        for poly in mesh.polygons:
            poly.use_smooth = False
    _recalc_normals(mesh)
    return mesh


def _recalc_normals(mesh) -> None:
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def _city_materials() -> dict[str, bpy.types.Material]:
    return {name: _ensure_material(f"CG_{name}", color, rough, metal, emission) for name, (color, rough, metal, emission) in _CITY_COLORS.items() if name in _SURFACE_MAT.values() or name in {"grass", "lot", "parking"}}


def _prop_materials() -> dict[str, bpy.types.Material]:
    mapping = {
        "bark": "bark",
        "leaf": "leaf",
        "metal_dark": "metal_dark",
        "lamp": "lamp",
        "trim_wood": "trim_wood",
        "sign": "sign",
        "concrete": "concrete",
        "marking_white": "marking_white",
    }
    materials = {}
    for draft_name, color_name in mapping.items():
        color, rough, metal, emission = _CITY_COLORS[color_name]
        materials[draft_name] = _ensure_material(f"CG_{color_name}", color, rough, metal, emission)
    return materials


def _building_materials(plan) -> dict[str, bpy.types.Material]:
    style = style_by_id(plan.style_id)
    shade = _SHADE.get(plan.shade, 1.0)
    tint = _TYPE_TINT.get(plan.kind, (1.0, 1.0, 1.0))
    wall = _mix(style.materials["wall"], shade, tint)
    trim = _mix(style.materials["trim"], shade, (1.0, 1.0, 1.0))
    glass = _mix(style.materials["glass"], 0.55, (0.7, 0.78, 0.85))
    roof = _mix(style.materials["roof"], shade, (1.0, 1.0, 1.0))
    metal = _mix(style.materials["metal"], 1.0, (1.0, 1.0, 1.0))
    sign = (min(1.0, 0.15 + trim[0]), min(1.0, 0.35 + trim[1] * 0.4), min(1.0, 0.28 + trim[2] * 0.3))
    colors = {"wall": wall, "trim": trim, "glass": glass, "roof": roof, "metal": metal, "sign": sign}
    materials = {}
    prefix = f"CG_{plan.style_id}_{plan.kind}_{plan.shade}"
    for part, color in colors.items():
        materials[part] = _ensure_material(
            f"{prefix}_{part}",
            color,
            _PART_ROUGH[part],
            _PART_METAL[part],
            0.0,
        )
    return materials


def _mix(color: tuple[float, float, float], shade: float, tint: tuple[float, float, float]) -> tuple[float, float, float]:
    return tuple(max(0.0, min(1.0, channel * shade * tint_channel)) for channel, tint_channel in zip(color, tint))


def _ensure_material(name: str, color, roughness: float, metallic: float, emission: float):
    mat = bpy.data.materials.get(name)
    if mat is not None and not is_generated(mat):
        name = name + "_City"
        mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name)
        mark_generated(mat, "material")
    _configure_material(mat, color, roughness, metallic, emission)
    return mat


def _configure_material(mat, color, roughness: float, metallic: float, emission: float) -> None:
    mat.diffuse_color = (color[0], color[1], color[2], 1.0)
    if hasattr(mat, "use_nodes"):
        mat.use_nodes = True
    tree = mat.node_tree
    if tree is None:
        return
    principled = next((node for node in tree.nodes if node.type == "BSDF_PRINCIPLED"), None)
    if principled is None:
        return
    _set_input(principled, "Base Color", (color[0], color[1], color[2], 1.0))
    _set_input(principled, "Roughness", roughness)
    _set_input(principled, "Metallic", metallic)
    if "Specular IOR Level" in principled.inputs:
        principled.inputs["Specular IOR Level"].default_value = 0.45
    elif "Specular" in principled.inputs:
        principled.inputs["Specular"].default_value = 0.45
    if emission > 0.0:
        emission_color = (color[0], color[1], color[2], 1.0)
        if "Emission Color" in principled.inputs:
            principled.inputs["Emission Color"].default_value = emission_color
        elif "Emission" in principled.inputs:
            principled.inputs["Emission"].default_value = emission_color
        _set_input(principled, "Emission Strength", emission)


def _set_input(node, name: str, value) -> None:
    socket = node.inputs.get(name)
    if socket is not None:
        socket.default_value = value
