# Architecture

City Generator is a Blender extension. `blender_manifest.toml` is the package manifest (`schema_version` 1.0.0). Blender 4.5 is the minimum. The package id is `city_generator`, and it matches the directory name.

```
city_generator/
  blender_manifest.toml
  __init__.py          # register/unregister only; importing it does not import bpy
  addon.py             # class list and version gate
  properties/          # Scene.city_generator
  operators/           # randomize seed, clear generated data
  ui/                  # 3D Viewport sidebar, tab "City Generator"
  core/                # seeds, styles, grid math, collection map
  presets/             # modern, european, industrial, suburban
```

`core` does not import `bpy`, except `scene_manager.py`. Tests for the math and the style files run in plain Python. Tests that create collections run inside Blender.

## Who owns which data

| Module | Responsibility |
| --- | --- |
| `random_utils` | 64-bit seeds, four streams, locked per-object seeds |
| `styles` | Load and validate style JSON |
| `spec` | Copy scene properties into a `CitySpec` |
| `grid_metrics` | Fit the grid and place centerlines |
| `preview` | Sidebar sentences and setup warnings |
| `scene_layout` | Collection roles and clear-report text |
| `scene_manager` | Create and delete the tagged collection tree |
| `properties` | Limits, defaults, and floor-range updates |
| `operators` | Actions that exist today |
| `ui` | Draw the sections. No mesh work |

UI code calls core. Core does not call UI. Operators call core and report failures with `self.report({"ERROR"}, ...)`. They also print the traceback. A failure is not swallowed.

## Scene settings, not add-on preferences

The setup is a `PointerProperty` on the scene named `city_generator`. A `.blend` file keeps the setup for that scene. Two scenes can describe two districts. Add-on preferences are not a second copy of the same controls.

## Seeds

`SeedSet.from_global` hashes `("city_generator", GENERATOR_VERSION, global_seed)` and then derives `layout`, `building`, and `detail`. Parts are joined with a unit separator so neighboring strings cannot collide. Each `Stream` owns a `random.Random` instance. Forking a child uses the parent seed and a key, and it does not advance the parent. Nothing in this path calls `random.seed`.

`GENERATOR_VERSION` is mixed into the hash. Bump it when an algorithm changes, including when it stays equal to `ADDON_VERSION` or moves ahead of it. `ADDON_VERSION` must match `blender_manifest.toml`. The global seed stored in the UI is a 31-bit non-negative integer because that is what a Blender `IntProperty` holds. Derivation expands it with SHA-256.

`LockedSeed` keeps a chosen seed when the parent seed changes. The building stage will store one on each parcel. The sidebar does not show a lock until those objects exist.

## Styles

`presets/*.json` is schema 1. Each file has proportions, a roof, facade measurements, and colors. The loader rejects a file that fails those checks, including a window wider than its bay or a sill that does not fit the floor. Unknown extra material names are rejected so a typo cannot pass silently.

The floor count used for a building is the overlap of the artist range and the style's preferred range. When the ranges do not overlap, the artist range wins.

Shipped styles:

| Id | Roof | Floors the style prefers | Notes |
| --- | --- | --- | --- |
| modern | flat | 3–12 | Wide glazing, thin piers, rare balconies |
| european | hip, also gable | 3–6 | Taller cornice, frequent balconies |
| industrial | shed | 1–2 | Tall floors, high windows, no balconies |
| suburban | gable, also hip | 1–2 | Deep setback, low houses |

## Collections

Generated data-blocks carry three custom properties:

- `city_generator_owned`
- `city_generator_role`
- `city_generator_version`

Clear walks the current scene, deletes owned objects whose every user collection is also being removed, and deletes owned mesh, curve, and material data that then has no users. An artist object or collection found inside the tree is reparented to the scene root. An owned object that is also linked into an artist collection, or into another scene, is unlinked from the generated tree and kept. Collections are matched by role, so renaming `City_Generated` does not protect it and does not put an artist collection of the same name at risk.

```
City_Generated
├── Infrastructure
│   ├── Roads
│   ├── Sidewalks
│   └── Intersections
├── Blocks
├── Buildings
│   ├── Residential
│   ├── Commercial
│   ├── Office
│   └── Industrial
├── Vegetation
└── Street_Props
```

Industrial is in the tree so a later building type does not reorganize scenes. Mixed use is not in the tree yet. `ensure_city_hierarchy` creates this map. The sidebar does not offer a button that creates empty collections. The mesh stages will call `ensure_city_hierarchy` when they build.

## Geometry Nodes and curves

Centerlines are plain coordinates in `grid_metrics`. The road stage may turn them into curves, then into meshes. Repeated windows and lamps will share mesh data when Instancing is on. Geometry Nodes is not used in this version. A later scattering pass can add a node group if shared mesh data is not enough. The node group would be tagged with the same owner key so Clear can remove it.

## What the operators are

`city_generator.randomize_seed` stores a new global seed from `SystemRandom`. `city_generator.clear_city` runs `clear_generated_city`. Both support undo. There is no Generate operator. Adding a button that only reports "not implemented" would be a dead control.

## Extension boundary

The manifest declares no network, file, or clipboard permission. The extension reads its own preset JSON from the package directory and writes only Blender data-blocks in the open file.
