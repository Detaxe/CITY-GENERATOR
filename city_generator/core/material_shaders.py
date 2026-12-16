# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""Procedural Principled materials for city surfaces.

Colors still come from the style and the shade. The node tree only breaks
those colors into brick, plaster, panels, tile, asphalt, and glass so a
building is not a flat paint chip. Object coordinates keep the scale in
meters on both unique buildings and instanced props.
"""

from __future__ import annotations

import bpy

SHADER_VERSION = "1.2"


def facade_family(style_id: str, shade: str, part: str) -> str:
    """Which procedural pattern a building slot uses."""
    if part == "glass_lit":
        return "glass_lit"
    if part == "glass":
        return "glass"
    if part == "metal":
        return "metal"
    if part == "sign":
        return "sign"
    if part == "trim":
        return "stone"
    if part == "roof":
        if style_id == "industrial":
            return "metal_roof"
        if style_id == "modern":
            return "membrane"
        return "tile"
    if style_id == "modern":
        return "panel"
    if style_id == "industrial":
        return "corrugated" if shade == "c" else "brick"
    if style_id == "suburban":
        return {"a": "siding", "b": "plaster", "c": "brick"}.get(shade, "siding")
    return "brick" if shade == "c" else "plaster"


def city_family(name: str) -> str:
    """Pattern for a shared street or prop material."""
    return {
        "asphalt": "asphalt",
        "concrete": "paver",
        "plaza": "stone",
        "grass": "grass",
        "lot": "gravel",
        "parking": "asphalt",
        "bark": "bark",
        "leaf": "leaf",
        "metal_dark": "metal",
        "trim_wood": "wood",
        "sign": "sign",
        "concrete_prop": "stone",
    }.get(name, "flat")


def configure_material(mat, color, roughness: float, metallic: float, emission: float, family: str) -> None:
    """Rebuild the node tree when the color or the pattern changed."""
    mat.diffuse_color = (color[0], color[1], color[2], 1.0)
    signature = (
        f"{SHADER_VERSION}|{family}|{color[0]:.4f}|{color[1]:.4f}|{color[2]:.4f}"
        f"|{roughness:.3f}|{metallic:.3f}|{emission:.3f}"
    )
    if hasattr(mat, "use_nodes"):
        mat.use_nodes = True
    tree = mat.node_tree
    if tree is None:
        return
    if mat.get("cg_shader") == signature and len(tree.nodes) > 2:
        return
    tree.nodes.clear()
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    output.location = (520, 0)
    principled = tree.nodes.new("ShaderNodeBsdfPrincipled")
    principled.location = (200, 0)
    tree.links.new(principled.outputs["BSDF"], output.inputs["Surface"])
    _pattern(tree, principled, color, roughness, metallic, emission, family)
    mat["cg_shader"] = signature


def _pattern(tree, principled, color, roughness: float, metallic: float, emission: float, family: str) -> None:
    vector = _object_vector(tree, _scale_for(family))
    height = None
    bump_strength = 0.0
    bump_distance = 0.03
    color_socket = None
    rough_amount = 0.0

    if family == "brick":
        color_socket, height = _brick(tree, vector, color, width=0.22, row=0.06, scale=3.2, mortar=0.028)
        bump_strength, bump_distance = 0.7, 0.04
    elif family == "panel":
        color_socket, height = _brick(tree, vector, color, width=0.42, row=0.16, scale=2.4, mortar=0.035)
        bump_strength, bump_distance = 0.65, 0.03
        rough_amount = 0.16
    elif family == "paver":
        color_socket, height = _brick(tree, vector, color, width=0.72, row=0.72, scale=1.05, mortar=0.02)
        bump_strength, bump_distance = 0.55, 0.012
    elif family == "tile":
        color_socket, height = _brick(tree, vector, color, width=0.18, row=0.08, scale=3.4, mortar=0.02)
        bump_strength, bump_distance = 0.7, 0.03
    elif family == "plaster":
        color_socket, height = _noise_pair(tree, vector, color, scale=2.4, detail=5.0, amount=0.55)
        bump_strength, bump_distance = 0.18, 0.02
        rough_amount = 0.08
    elif family == "stone":
        color_socket, height = _noise_pair(tree, vector, color, scale=6.5, detail=8.0, amount=0.42)
        bump_strength, bump_distance = 0.28, 0.015
    elif family == "gravel":
        color_socket, height = _noise_pair(tree, vector, color, scale=14.0, detail=10.0, amount=0.7)
        bump_strength, bump_distance = 0.45, 0.02
        rough_amount = 0.15
    elif family == "asphalt":
        color_socket, height = _noise_pair(tree, vector, color, scale=9.0, detail=12.0, amount=0.65)
        bump_strength, bump_distance = 0.35, 0.012
        rough_amount = 0.12
    elif family == "grass":
        color_socket, height = _noise_pair(tree, vector, color, scale=7.0, detail=8.0, amount=0.8)
        bump_strength, bump_distance = 0.25, 0.04
    elif family == "bark":
        color_socket, height = _noise_pair(tree, vector, color, scale=8.0, detail=12.0, amount=0.6)
        bump_strength, bump_distance = 0.55, 0.02
    elif family == "wood":
        color_socket, height = _wave_pair(tree, vector, color, scale=11.0, direction="X", amount=0.45)
        bump_strength, bump_distance = 0.3, 0.008
    elif family == "siding":
        color_socket, height = _wave_pair(tree, vector, color, scale=7.5, direction="Z", amount=0.35)
        bump_strength, bump_distance = 0.4, 0.012
    elif family == "corrugated":
        color_socket, height = _wave_pair(tree, vector, color, scale=16.0, direction="Z", amount=0.25)
        bump_strength, bump_distance = 0.85, 0.02
        metallic = max(metallic, 0.55)
    elif family == "membrane":
        color_socket, height = _noise_pair(tree, vector, color, scale=3.5, detail=4.0, amount=0.35)
        bump_strength, bump_distance = 0.12, 0.01
        rough_amount = 0.1
    elif family == "metal_roof":
        color_socket, height = _wave_pair(tree, vector, color, scale=9.0, direction="X", amount=0.2)
        bump_strength, bump_distance = 0.35, 0.01
        metallic = max(metallic, 0.82)
        rough_amount = 0.18
    elif family == "metal":
        color_socket, height = _noise_pair(tree, vector, color, scale=12.0, detail=4.0, amount=0.3)
        rough_amount = 0.16
        metallic = max(metallic, 0.72)
    elif family == "leaf":
        color_socket = _leaf_color(tree, color)
        rough_amount = 0.05
    elif family == "glass":
        color_socket = _glass_color(tree, vector, color)
        roughness = 0.16
        metallic = 0.0
    elif family == "glass_lit":
        color_socket = None
        roughness = 0.22
        emission = max(emission, 2.4)
    elif family == "sign":
        color_socket, height = _noise_pair(tree, vector, color, scale=4.0, detail=2.0, amount=0.25)
        emission = max(emission, 0.45)

    if color_socket is not None:
        tree.links.new(color_socket, principled.inputs["Base Color"])
    else:
        _set(principled, "Base Color", (color[0], color[1], color[2], 1.0))
    if height is not None and bump_strength > 0.0:
        _bump(tree, principled, height, bump_strength, bump_distance)
    if rough_amount > 0.0 and vector is not None:
        _roughness(tree, principled, vector, roughness, rough_amount)
    else:
        _set(principled, "Roughness", roughness)
    _set(principled, "Metallic", metallic)
    if "Specular IOR Level" in principled.inputs:
        principled.inputs["Specular IOR Level"].default_value = 0.5 if family in {"glass", "metal", "metal_roof"} else 0.4
    elif "Specular" in principled.inputs:
        principled.inputs["Specular"].default_value = 0.5
    if family == "glass" and "Coat Weight" in principled.inputs:
        principled.inputs["Coat Weight"].default_value = 0.35
        if "Coat Roughness" in principled.inputs:
            principled.inputs["Coat Roughness"].default_value = 0.08
    if family == "leaf" and "Subsurface Weight" in principled.inputs:
        principled.inputs["Subsurface Weight"].default_value = 0.18
    if emission > 0.0:
        emit = (color[0], color[1], color[2], 1.0)
        if family == "glass_lit":
            emit = (1.0, 0.62, 0.28, 1.0)
        if "Emission Color" in principled.inputs:
            principled.inputs["Emission Color"].default_value = emit
        elif "Emission" in principled.inputs:
            principled.inputs["Emission"].default_value = emit
        _set(principled, "Emission Strength", emission)


def _scale_for(family: str) -> tuple[float, float, float]:
    if family in {"brick", "tile", "siding", "corrugated"}:
        return (1.15, 1.15, 1.15)
    if family == "panel":
        return (0.55, 0.55, 0.55)
    if family == "paver":
        return (0.85, 0.85, 0.85)
    if family in {"asphalt", "gravel", "grass"}:
        return (1.0, 1.0, 1.0)
    return (1.0, 1.0, 1.0)


def _object_vector(tree, scale: tuple[float, float, float]):
    coord = tree.nodes.new("ShaderNodeTexCoord")
    coord.location = (-760, 0)
    mapping = tree.nodes.new("ShaderNodeMapping")
    mapping.location = (-540, 0)
    tree.links.new(coord.outputs["Object"], mapping.inputs["Vector"])
    mapping.inputs["Scale"].default_value = scale
    return mapping.outputs["Vector"]


def _brick(tree, vector, color, width: float, row: float, scale: float, mortar: float):
    node = tree.nodes.new("ShaderNodeTexBrick")
    node.location = (-280, 160)
    tree.links.new(vector, node.inputs["Vector"])
    node.inputs["Color1"].default_value = (*color, 1.0)
    node.inputs["Color2"].default_value = (*_tint(color, 0.62, 0.0), 1.0)
    node.inputs["Mortar"].default_value = (*_tint(color, 0.18, 0.02), 1.0)
    node.inputs["Scale"].default_value = scale
    node.inputs["Mortar Size"].default_value = mortar
    node.inputs["Mortar Smooth"].default_value = 0.04
    node.inputs["Bias"].default_value = 0.0
    node.inputs["Brick Width"].default_value = width
    node.inputs["Row Height"].default_value = row
    return _sock(node.outputs, "Color"), _sock(node.outputs, "Factor", "Fac")


def _noise_pair(tree, vector, color, scale: float, detail: float, amount: float):
    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.location = (-280, 80)
    tree.links.new(vector, noise.inputs["Vector"])
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = detail
    noise.inputs["Roughness"].default_value = 0.55
    height = _sock(noise.outputs, "Factor", "Fac")
    mix = _mix_rgb(tree, height, amount, _tint(color, 0.72, 0.0), _tint(color, 1.06, 0.0))
    return mix, height


def _wave_pair(tree, vector, color, scale: float, direction: str, amount: float):
    wave = tree.nodes.new("ShaderNodeTexWave")
    wave.location = (-280, 40)
    wave.wave_type = "BANDS"
    if hasattr(wave, "bands_direction"):
        wave.bands_direction = direction
    tree.links.new(vector, wave.inputs["Vector"])
    wave.inputs["Scale"].default_value = scale
    wave.inputs["Distortion"].default_value = 0.35
    if "Detail" in wave.inputs:
        wave.inputs["Detail"].default_value = 2.0
    height = _sock(wave.outputs, "Factor", "Fac")
    mix = _mix_rgb(tree, height, amount, _tint(color, 0.78, 0.0), _tint(color, 1.05, 0.0))
    return mix, height


def _leaf_color(tree, color):
    info = tree.nodes.new("ShaderNodeObjectInfo")
    info.location = (-520, -180)
    deep = (color[0] * 0.55, min(1.0, color[1] * 0.75), color[2] * 0.5)
    warm = (min(1.0, color[0] + 0.12), min(1.0, color[1] + 0.08), color[2] * 0.7)
    return _mix_rgb(tree, _sock(info.outputs, "Random"), 1.0, deep, warm)


def _glass_color(tree, vector, color):
    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.location = (-280, -40)
    tree.links.new(vector, noise.inputs["Vector"])
    noise.inputs["Scale"].default_value = 1.6
    noise.inputs["Detail"].default_value = 3.0
    cool = (color[0] * 0.55, color[1] * 0.72, min(1.0, color[2] * 1.15 + 0.05))
    pale = _tint(cool, 1.35, 0.04)
    return _mix_rgb(tree, _sock(noise.outputs, "Factor", "Fac"), 0.35, cool, pale)


def _mix_rgb(tree, factor_socket, amount: float, color_a, color_b):
    mix = tree.nodes.new("ShaderNodeMixRGB")
    mix.location = (-40, 80)
    mix.blend_type = "MIX"
    factor = _sock(mix.inputs, "Fac", "Factor")
    if amount < 0.999:
        scaled = tree.nodes.new("ShaderNodeMath")
        scaled.operation = "MULTIPLY"
        tree.links.new(factor_socket, scaled.inputs[0])
        scaled.inputs[1].default_value = amount
        tree.links.new(_sock(scaled.outputs, "Value"), factor)
    else:
        tree.links.new(factor_socket, factor)
    mix.inputs["Color1"].default_value = (*color_a, 1.0)
    mix.inputs["Color2"].default_value = (*color_b, 1.0)
    return _sock(mix.outputs, "Color")


def _bump(tree, principled, height, strength: float, distance: float) -> None:
    bump = tree.nodes.new("ShaderNodeBump")
    bump.location = (-20, -220)
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = distance
    tree.links.new(height, bump.inputs["Height"])
    if "Normal" in principled.inputs:
        tree.links.new(bump.outputs["Normal"], principled.inputs["Normal"])


def _roughness(tree, principled, vector, base: float, amount: float) -> None:
    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.location = (-280, -260)
    tree.links.new(vector, noise.inputs["Vector"])
    noise.inputs["Scale"].default_value = 18.0
    noise.inputs["Detail"].default_value = 4.0
    span = tree.nodes.new("ShaderNodeMath")
    span.operation = "MULTIPLY"
    tree.links.new(_sock(noise.outputs, "Factor", "Fac"), span.inputs[0])
    span.inputs[1].default_value = amount
    added = tree.nodes.new("ShaderNodeMath")
    added.operation = "ADD"
    tree.links.new(_sock(span.outputs, "Value"), added.inputs[0])
    added.inputs[1].default_value = max(0.02, base - amount * 0.5)
    tree.links.new(_sock(added.outputs, "Value"), principled.inputs["Roughness"])


def _sock(sockets, *names):
    for name in names:
        try:
            return sockets[name]
        except KeyError:
            continue
    wanted = set(names)
    for socket in sockets:
        if socket.name in wanted:
            return socket
    raise KeyError(names)


def _tint(color, scale: float, lift: float) -> tuple[float, float, float]:
    return tuple(max(0.0, min(1.0, channel * scale + lift)) for channel in color)


def _set(node, name: str, value) -> None:
    socket = node.inputs.get(name)
    if socket is not None and not socket.is_linked:
        socket.default_value = value
