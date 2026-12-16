# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""City setup presets.

Style JSON stays in presets/ and is not a city setup. These files live in
city_presets/ so the style loader never sees them. A preset is data: the same
fields as CitySpec, checked before anything is written onto the scene.
"""

from __future__ import annotations

import json
from pathlib import Path

from .contracts import BUILDING_TYPES, LAYOUTS, QUALITIES, GEOMETRY_DETAILS, CitySpec
from .errors import CityGeneratorError
from .styles import STYLE_ORDER

KIND = "city_generator_setup"
PRESET_VERSION = 1
_DIR = Path(__file__).resolve().parent.parent / "city_presets"

_FIELDS = (
    "layout_type",
    "city_width",
    "city_length",
    "block_width",
    "block_length",
    "road_width",
    "sidewalk_width",
    "lane_count",
    "block_variation",
    "density",
    "building_types",
    "min_floors",
    "max_floors",
    "floor_height",
    "building_variation",
    "style_id",
    "quality",
    "geometry_detail",
    "use_instancing",
    "place_trees",
    "place_lights",
    "place_furniture",
    "road_markings",
    "build_intersections",
    "global_seed",
    "use_local",
    "use_alleys",
    "place_parking",
)


def load_builtin_presets() -> tuple[dict, ...]:
    """Return shipped setups in filename order."""
    if not _DIR.is_dir():
        return ()
    presets = []
    for path in sorted(_DIR.glob("*.json")):
        data = loads(path.read_text(encoding="utf-8"))
        data["id"] = path.stem
        presets.append(data)
    return tuple(presets)


def preset_by_id(preset_id: str) -> dict:
    for preset in load_builtin_presets():
        if preset["id"] == preset_id:
            return preset
    raise CityGeneratorError(f"Unknown city preset '{preset_id}'.")


def preset_from_spec(spec: CitySpec, name: str, description: str = "") -> dict:
    settings = {field: _json_value(getattr(spec, field)) for field in _FIELDS}
    return {
        "kind": KIND,
        "version": PRESET_VERSION,
        "name": name.strip() or "City Setup",
        "description": description.strip(),
        "settings": settings,
    }


def spec_from_preset(data: dict) -> CitySpec:
    """Check a preset document and return the city it describes."""
    if not isinstance(data, dict):
        raise CityGeneratorError("A city preset must be a JSON object.")
    if data.get("kind") != KIND:
        raise CityGeneratorError("This file is not a City Generator setup preset.")
    if data.get("version") != PRESET_VERSION:
        raise CityGeneratorError(f"Unsupported preset version '{data.get('version')}'.")
    settings = data.get("settings")
    if not isinstance(settings, dict):
        raise CityGeneratorError("The preset is missing its settings object.")
    missing = [field for field in _FIELDS if field not in settings]
    if missing:
        raise CityGeneratorError("The preset is missing: " + ", ".join(missing) + ".")
    layout = settings["layout_type"]
    if layout not in LAYOUTS:
        raise CityGeneratorError("Layout must be Grid or Radial.")
    style_id = settings["style_id"]
    if style_id not in STYLE_ORDER:
        raise CityGeneratorError(f"Unknown architectural style '{style_id}'.")
    types = settings["building_types"]
    if not isinstance(types, list) or any(kind not in BUILDING_TYPES for kind in types):
        raise CityGeneratorError("Building types must be chosen from the five supported types.")
    quality = settings["quality"]
    detail = settings["geometry_detail"]
    if quality not in QUALITIES:
        raise CityGeneratorError("Quality must be Preview or Final.")
    if detail not in GEOMETRY_DETAILS:
        raise CityGeneratorError("Geometry detail must be Low, Medium, or High.")
    seed = _integer(settings["global_seed"], "Global seed")
    if seed < 0 or seed > 2**31 - 1:
        raise CityGeneratorError("Global seed must be from 0 to 2147483647.")
    spec = CitySpec(
        layout_type=layout,
        city_width=_number(settings["city_width"], "City width", 1.0, 5000.0),
        city_length=_number(settings["city_length"], "City length", 1.0, 5000.0),
        block_width=_number(settings["block_width"], "Block width", 4.0, 500.0),
        block_length=_number(settings["block_length"], "Block length", 4.0, 500.0),
        road_width=_number(settings["road_width"], "Road width", 2.0, 60.0),
        sidewalk_width=_number(settings["sidewalk_width"], "Sidewalk width", 0.0, 20.0),
        lane_count=_integer(settings["lane_count"], "Lane count", 1, 8),
        block_variation=_number(settings["block_variation"], "Parcel variation", 0.0, 1.0),
        density=_number(settings["density"], "Density", 0.0, 1.0),
        building_types=tuple(types),
        min_floors=_integer(settings["min_floors"], "Min floors", 1, 120),
        max_floors=_integer(settings["max_floors"], "Max floors", 1, 120),
        floor_height=_number(settings["floor_height"], "Floor height", 2.2, 8.0),
        building_variation=_number(settings["building_variation"], "Building variation", 0.0, 1.0),
        style_id=style_id,
        quality=quality,
        geometry_detail=detail,
        use_instancing=_bool(settings["use_instancing"], "Instancing"),
        place_trees=_bool(settings["place_trees"], "Trees"),
        place_lights=_bool(settings["place_lights"], "Street lights"),
        place_furniture=_bool(settings["place_furniture"], "Street furniture"),
        road_markings=_bool(settings["road_markings"], "Road markings"),
        build_intersections=_bool(settings["build_intersections"], "Intersections"),
        global_seed=seed,
        use_local=_bool(settings["use_local"], "Local streets"),
        use_alleys=_bool(settings["use_alleys"], "Alleys"),
        place_parking=_bool(settings["place_parking"], "Parking"),
    )
    if spec.min_floors > spec.max_floors:
        raise CityGeneratorError("Minimum floors cannot exceed maximum floors.")
    return spec


def dumps(data: dict) -> str:
    return json.dumps(data, indent=2) + "\n"


def loads(text: str) -> dict:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise CityGeneratorError(f"Could not read the preset JSON: {exc.msg}.") from exc
    if not isinstance(data, dict):
        raise CityGeneratorError("A city preset must be a JSON object.")
    return data


def apply_spec_to_settings(settings: object, spec: CitySpec) -> None:
    """Copy a checked spec onto the scene property group."""
    enabled = set(spec.building_types)
    settings.layout_type = spec.layout_type
    settings.city_width = spec.city_width
    settings.city_length = spec.city_length
    settings.block_width = spec.block_width
    settings.block_length = spec.block_length
    settings.road_width = spec.road_width
    settings.sidewalk_width = spec.sidewalk_width
    settings.lane_count = spec.lane_count
    settings.block_variation = spec.block_variation
    settings.density = spec.density
    settings.use_residential = "residential" in enabled
    settings.use_commercial = "commercial" in enabled
    settings.use_office = "office" in enabled
    settings.use_industrial = "industrial" in enabled
    settings.use_mixed = "mixed" in enabled
    settings.min_floors = spec.min_floors
    settings.max_floors = spec.max_floors
    settings.floor_height = spec.floor_height
    settings.building_variation = spec.building_variation
    settings.style_id = spec.style_id
    settings.quality = spec.quality
    settings.geometry_detail = spec.geometry_detail
    settings.use_instancing = spec.use_instancing
    settings.place_trees = spec.place_trees
    settings.place_lights = spec.place_lights
    settings.place_furniture = spec.place_furniture
    settings.road_markings = spec.road_markings
    settings.build_intersections = spec.build_intersections
    settings.global_seed = spec.global_seed
    settings.use_local = spec.use_local
    settings.use_alleys = spec.use_alleys
    settings.place_parking = spec.place_parking


def _json_value(value):
    if isinstance(value, tuple):
        return list(value)
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return value
    return value


def _number(value, label: str, low: float, high: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise CityGeneratorError(f"{label} must be a number.")
    number = float(value)
    if number < low or number > high:
        raise CityGeneratorError(f"{label} must be from {low:g} to {high:g}.")
    return number


def _integer(value, label: str, low: int | None = None, high: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise CityGeneratorError(f"{label} must be a whole number.")
    if low is not None and value < low:
        raise CityGeneratorError(f"{label} must be at least {low}.")
    if high is not None and value > high:
        raise CityGeneratorError(f"{label} must be at most {high}.")
    return value


def _bool(value, label: str) -> bool:
    if not isinstance(value, bool):
        raise CityGeneratorError(f"{label} must be true or false.")
    return value
