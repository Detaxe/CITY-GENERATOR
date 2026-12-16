# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""Architectural styles stored as generation rules.

A style is a set of proportions, roof choices, and colors. It is not a
material swap. The building stage reads these records. This module only loads
and checks them.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .errors import CityGeneratorError

STYLE_ORDER = ("modern", "european", "industrial", "suburban")
ROOFS = ("flat", "gable", "hip", "shed", "mansard")
SCHEMA_VERSION = 1
_PRESET_DIR = Path(__file__).resolve().parent.parent / "presets"
_CACHE: tuple[Style, ...] | None = None

_FACADE_FIELDS = (
    "bay_width",
    "pier_width",
    "window_width",
    "window_height_ratio",
    "sill_height",
    "recess",
    "cornice_height",
    "parapet_height",
    "balcony_probability",
    "balcony_depth",
    "entrance_width",
    "entrance_height",
)
_MATERIAL_KEYS = ("wall", "trim", "glass", "roof", "metal")


@dataclass(frozen=True)
class FacadeRules:
    bay_width: float
    pier_width: float
    window_width: float
    window_height_ratio: float
    sill_height: float
    recess: float
    cornice_height: float
    parapet_height: float
    balcony_probability: float
    balcony_depth: float
    entrance_width: float
    entrance_height: float


@dataclass(frozen=True)
class Style:
    id: str
    label: str
    description: str
    floor_min: int
    floor_max: int
    floor_height: float
    ground_floor_scale: float
    roof: str
    roof_variants: tuple[str, ...]
    footprint: str
    facade: FacadeRules
    depth_to_width: tuple[float, float]
    podium_floors: tuple[int, int]
    materials: dict[str, tuple[float, float, float]]
    density_bias: float
    setback: float


def load_builtin_styles(*, force: bool = False) -> tuple[Style, ...]:
    """Load the four shipped styles in UI order."""
    global _CACHE
    if _CACHE is not None and not force:
        return _CACHE
    found = sorted(path.stem for path in _PRESET_DIR.glob("*.json"))
    expected = sorted(STYLE_ORDER)
    if found != expected:
        raise CityGeneratorError(f"Style files {found} do not match the required set {expected}.")
    loaded = {style_id: style_from_mapping(_read_json(_PRESET_DIR / f"{style_id}.json")) for style_id in STYLE_ORDER}
    styles = tuple(loaded[style_id] for style_id in STYLE_ORDER)
    _CACHE = styles
    return styles


def style_by_id(style_id: str) -> Style:
    for style in load_builtin_styles():
        if style.id == style_id:
            return style
    raise CityGeneratorError(f"Unknown architectural style '{style_id}'.")


def style_items() -> tuple[tuple[str, str, str], ...]:
    """Enum items for the style property: identifier, label, description."""
    return tuple((style.id, style.label, style.description) for style in load_builtin_styles())


def resolved_floor_range(user_min: int, user_max: int, style: Style) -> tuple[int, int]:
    """Intersect the artist range with the style band.

    The artist range wins when the two ranges do not overlap.
    """
    if user_min > user_max:
        raise CityGeneratorError("Minimum floors cannot exceed maximum floors.")
    if user_min < 1 or user_max < 1:
        raise CityGeneratorError("Floor counts must be at least 1.")
    low = max(user_min, style.floor_min)
    high = min(user_max, style.floor_max)
    if low <= high:
        return low, high
    return user_min, user_max


def style_from_mapping(data: object) -> Style:
    """Build a style from decoded JSON and reject values the generator cannot use."""
    if not isinstance(data, dict):
        raise CityGeneratorError("A style file must contain an object.")
    style_id = _text(data, "id")
    if data.get("schema_version") != SCHEMA_VERSION:
        raise CityGeneratorError(f"{style_id} uses an unsupported style schema.")
    floors = _mapping(data, "floors", style_id)
    facade_data = _mapping(data, "facade", style_id)
    proportions = _mapping(data, "proportions", style_id)
    materials = _mapping(data, "materials", style_id)
    floor_min = _int(floors, "min", style_id, minimum=1)
    floor_max = _int(floors, "max", style_id, minimum=1)
    if floor_min > floor_max:
        raise CityGeneratorError(f"{style_id} floor minimum is above its maximum.")
    floor_height = _float(data, "floor_height", style_id, minimum=2.2, maximum=8.0)
    ground_floor_scale = _float(data, "ground_floor_scale", style_id, minimum=1.0, maximum=2.0)
    roof = _choice(data, "roof", style_id, ROOFS)
    variants = data.get("roof_variants", [roof])
    if not isinstance(variants, list) or not variants:
        raise CityGeneratorError(f"{style_id} roof_variants must be a non-empty list.")
    roof_variants = tuple(_choice_value(item, f"{style_id}.roof_variants", ROOFS) for item in variants)
    if roof not in roof_variants:
        raise CityGeneratorError(f"{style_id} roof must be included in roof_variants.")
    footprint = _text(data, "footprint")
    if footprint != "rectangular":
        raise CityGeneratorError(f"{style_id} footprint '{footprint}' is not supported in this version.")
    facade = _facade(facade_data, style_id, floor_height, ground_floor_scale)
    depth = _pair(proportions, "depth_to_width", style_id, kind="float")
    podium = _pair(proportions, "podium_floors", style_id, kind="int")
    return Style(
        id=style_id,
        label=_text(data, "label"),
        description=_text(data, "description"),
        floor_min=floor_min,
        floor_max=floor_max,
        floor_height=floor_height,
        ground_floor_scale=ground_floor_scale,
        roof=roof,
        roof_variants=roof_variants,
        footprint=footprint,
        facade=facade,
        depth_to_width=(float(depth[0]), float(depth[1])),
        podium_floors=(int(podium[0]), int(podium[1])),
        materials=_materials(materials, style_id),
        density_bias=_float(data, "density_bias", style_id, minimum=0.0, maximum=1.0),
        setback=_float(data, "setback", style_id, minimum=0.0, maximum=30.0),
    )


def _facade(data: dict, style_id: str, floor_height: float, ground_floor_scale: float) -> FacadeRules:
    values = {field: _float(data, field, style_id, minimum=0.0) for field in _FACADE_FIELDS}
    bay = values["bay_width"]
    pier = values["pier_width"]
    if bay <= pier or pier <= 0.0:
        raise CityGeneratorError(f"{style_id} bay must be wider than its pier, and the pier must be positive.")
    opening = bay - pier
    if values["window_width"] <= 0.0 or values["window_width"] > opening + 1e-6:
        raise CityGeneratorError(f"{style_id} window is wider than the opening between piers.")
    ratio = values["window_height_ratio"]
    if ratio <= 0.0 or ratio > 0.95:
        raise CityGeneratorError(f"{style_id} window height ratio must be between 0 and 0.95.")
    glass = ratio * floor_height
    if values["sill_height"] + glass > floor_height + 1e-6:
        raise CityGeneratorError(f"{style_id} sill and window do not fit in one floor.")
    if values["balcony_probability"] > 1.0:
        raise CityGeneratorError(f"{style_id} balcony probability must be from 0 to 1.")
    if values["balcony_probability"] > 0.0 and values["balcony_depth"] <= 0.0:
        raise CityGeneratorError(f"{style_id} balconies need a depth greater than zero.")
    ground_height = floor_height * ground_floor_scale
    if values["entrance_width"] <= 0.0 or values["entrance_height"] <= 0.0:
        raise CityGeneratorError(f"{style_id} entrance size must be greater than zero.")
    if values["entrance_height"] > ground_height + 1e-6:
        raise CityGeneratorError(f"{style_id} entrance is taller than the ground floor.")
    return FacadeRules(**values)


def _materials(data: dict, style_id: str) -> dict[str, tuple[float, float, float]]:
    if set(data) != set(_MATERIAL_KEYS):
        raise CityGeneratorError(f"{style_id} materials must be exactly {', '.join(_MATERIAL_KEYS)}.")
    colors = {}
    for key in _MATERIAL_KEYS:
        raw = data[key]
        if not isinstance(raw, list) or len(raw) != 3:
            raise CityGeneratorError(f"{style_id} material '{key}' must be an RGB list.")
        channels = []
        for channel in raw:
            if isinstance(channel, bool) or not isinstance(channel, (int, float)):
                raise CityGeneratorError(f"{style_id} material '{key}' must use numbers from 0 to 1.")
            if channel < 0.0 or channel > 1.0:
                raise CityGeneratorError(f"{style_id} material '{key}' must use numbers from 0 to 1.")
            channels.append(float(channel))
        colors[key] = (channels[0], channels[1], channels[2])
    return colors


def _read_json(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise CityGeneratorError(f"Could not parse {path.name}: {exc}") from exc


def _mapping(data: dict, key: str, style_id: str) -> dict:
    value = data.get(key)
    if not isinstance(value, dict):
        raise CityGeneratorError(f"{style_id}.{key} must be an object.")
    return value


def _text(data: dict, key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise CityGeneratorError(f"Style field '{key}' must be a non-empty string.")
    return value


def _float(data: dict, key: str, style_id: str, *, minimum: float, maximum: float | None = None) -> float:
    value = data.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise CityGeneratorError(f"{style_id}.{key} must be a number.")
    number = float(value)
    if number < minimum or (maximum is not None and number > maximum):
        limit = f"{minimum}" if maximum is None else f"{minimum} to {maximum}"
        raise CityGeneratorError(f"{style_id}.{key} must be from {limit}.")
    return number


def _int(data: dict, key: str, style_id: str, *, minimum: int) -> int:
    value = data.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise CityGeneratorError(f"{style_id}.{key} must be an integer.")
    if value < minimum:
        raise CityGeneratorError(f"{style_id}.{key} must be at least {minimum}.")
    return value


def _choice(data: dict, key: str, style_id: str, allowed: tuple[str, ...]) -> str:
    return _choice_value(data.get(key), f"{style_id}.{key}", allowed)


def _choice_value(value: object, label: str, allowed: tuple[str, ...]) -> str:
    if value not in allowed:
        raise CityGeneratorError(f"{label} must be one of {', '.join(allowed)}.")
    return str(value)


def _pair(data: dict, key: str, style_id: str, *, kind: str) -> tuple[float, float] | tuple[int, int]:
    value = data.get(key)
    if not isinstance(value, list) or len(value) != 2:
        raise CityGeneratorError(f"{style_id}.{key} must be a minimum and a maximum.")
    if kind == "int":
        if any(isinstance(item, bool) or not isinstance(item, int) for item in value):
            raise CityGeneratorError(f"{style_id}.{key} must be two integers.")
        low, high = int(value[0]), int(value[1])
    else:
        if any(isinstance(item, bool) or not isinstance(item, (int, float)) for item in value):
            raise CityGeneratorError(f"{style_id}.{key} must be two numbers.")
        low, high = float(value[0]), float(value[1])
    if low > high or low < 0:
        raise CityGeneratorError(f"{style_id}.{key} minimum must be from 0 up to its maximum.")
    return low, high
