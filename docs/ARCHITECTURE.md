# Architecture

The add-on is a Blender extension (`blender_manifest.toml`, schema 1.0.0) for Blender 4.5 and newer. Importing the package does not import `bpy`. `register()` loads Blender types.

## Modules

- `core/contracts.py`, `core/spec.py` — the artist setup as plain data.
- `core/random_utils.py` — SHA-256 seeds and `random.Random` streams. Nothing reads Python's global random state.
- `core/grid_metrics.py` — the grid contract: corridor, pitch, centerlines, block spans.
- `core/district.py` — roads, sidewalks, junctions, parcels, and sidewalk samples for grid and radial. No Blender types.
- `core/building_plan.py` — one building instruction per parcel, forked from the building seed.
- `core/facade_mesh.py`, `core/prop_mesh.py`, `core/prop_plan.py` — mesh drafts and prop instances. Massing is a bar, setback, tower, wing, or row, still inside the parcel rectangle.
- `core/material_shaders.py` — procedural Principled graphs. This module imports `bpy`.
- `core/features.py` — which trim Preview and Final actually build.
- `core/presets.py` — city setup JSON. Style JSON stays in `presets/` and is not a city setup. City setups live in `city_presets/`.
- `core/styles.py` — the four architectural rule files.
- `core/scene_layout.py`, `core/scene_manager.py` — collection tree, owner tags, full clear, and role clear.
- `core/realize.py` — the only mesh writer. It uploads drafts with the Mesh API, shares prop meshes when Instancing is on, and links objects into the tagged collections.
- `properties`, `ui`, `operators` — the sidebar and the operators behind every button.

Geometry Nodes are not used. A curve holds the hidden centerlines. Buildings are unique meshes because their proportions differ. Trees, lights, and furniture share one mesh per kind.

## Seeds

`SeedSet.from_global` hashes `("city_generator", GENERATOR_VERSION, global_seed)` and then derives layout, building, and detail seeds. `GENERATOR_VERSION` is `1.1.0`. Bump it when the generator changes so an old seed is not mistaken for the new mesh. 1.1 changes building silhouettes and materials, so the same global seed does not rebuild a 1.0 city.

The layout seed used for the current streets is stored on the scene as text (`cg_layout_seed`) because it does not fit a Blender integer property. `cg_layout_sig` is the street settings. Regenerate Buildings or Details reuses that seed when the signature still matches. A layout change rebuilds the whole city. Full Generate stores the current layout seed and clears locks.

## Identity

Generated IDs carry `city_generator_owned`, `city_generator_role`, and `city_generator_version`. Names are only labels. Clear never deletes an untagged object. A generated object that is also linked into an artist collection is unlinked from the city and kept.

Buildings store `city_generator_parcel` and `city_generator_locked`. Lock Selected sets the flag. Regenerate Buildings skips those parcels. Generate replaces them.
