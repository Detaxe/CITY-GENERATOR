# Generation pipeline

A city is built in stages. Each stage takes the `CitySpec` plus a `Stream`, and returns plain records. The next stage does not reach back into Blender properties. Mesh builders are the only stage that touch the scene, and they tag everything they create.

```
CitySpec + SeedSet
    -> GridPlan          layout stream     implemented
    -> streets           layout stream     specified, not meshed
    -> blocks + parcels  layout stream     specified, not meshed
    -> buildings         building stream   style rules loaded, meshes later
    -> props             detail stream     toggles stored, placement later
    -> scene             scene_manager     collections implemented
```

The layout stream feeds streets and parcels. The building stream feeds buildings. The detail stream feeds trees, lights, and furniture. Changing the detail seed must not move a road. A locked building keeps its `LockedSeed` when the global seed changes.

## CitySpec

`spec_from_settings` copies the scene property group. Distances are meters. The plan is on XY, Z up, with the outer corner of the district at the world origin.

`block_variation` and `building_variation` are 0 to 1. Density is the fraction of parcels that receive a building. Lane count divides the carriageway; it does not widen it. Quality is `preview` or `final`. Geometry detail is `low`, `medium`, or `high`.

Building types in this version are `residential`, `commercial`, and `office`. Density above 0 with an empty type list is a setup error. The sidebar shows it and still saves the properties.

## Grid

Only `layout_type = "grid"` is measured. Any other value raises `CityGeneratorError` with the message that Grid is the only layout in this version.

```
corridor = road_width + 2 * sidewalk_width
pitch    = block_size + corridor
extent   = n * pitch + corridor
```

`n` is the largest integer whose extent fits in the requested city size. The unused margin is left empty. A city that cannot hold one block, including the streets around it, is an error. The message names the axis and the minimum size.

For the defaults (120 x 140 m city, 32 x 40 m blocks, 8 m road, 2 m sidewalks):

- corridor 12 m, pitches 44 m and 52 m
- 2 x 2 blocks
- extent 100 x 116 m
- road centers on X: 6, 50, 94
- block spans on X: 12–44 and 56–88

Road `i` is centered at `sidewalk + road / 2 + i * pitch`. There are `n + 1` roads. Block `i` starts at `i * pitch + corridor`. Carriageways and blocks do not overlap. Intersection points are every pair of X and Y centers, row by row. `block_variation` does not move these centerlines.

Sidewalk width may be 0. The corridor is then just the carriageway.

## Streets and junctions

The road stage will mesh three families from the plan:

- carriageway strips between junctions
- sidewalk strips
- one mesh per intersection, covering the junction polygon

Roads must not be independent rectangles that overlap in the middle of a crossing. `build_intersections` selects a marked junction against a plain trimmed connection. Both still meet. `road_markings` adds lane lines inside the carriageway width.

Road class for the grid, when the mesh stage lands:

- The perimeter is a main road.
- When an axis has at least three blocks, every second internal road on that axis is also main.
- The remaining grid roads are secondary.
- Local streets and alleys are not part of the regular grid. Alleys stay out of the UI until a stage can build them.

## Blocks and parcels

A block polygon is the land span on X crossed with the land span on Y. Parcels are cut inside that polygon, inset by the style setback. `block_variation` moves the cuts. It does not move the surrounding centerlines. A building footprint must stay inside its parcel. Empty parcels, when density is below 1, stay as lots.

## Buildings

For each built parcel the building stream picks a type from the enabled list, then a floor count:

```
overlap = artist range ∩ style preferred range
floors  = overlap, or the artist range when the overlap is empty
```

The style then supplies bay width, pier width, window size, sill, recess, cornice, parapet, balcony chance, entrance size, roof, depth-to-width, podium floors, and colors. Preview quality and low geometry detail omit the smaller trim. Final quality with high detail builds frames and decorative pieces. Instancing shares one mesh for repeated windows of the same size.

Residential, commercial, and office are the three types this pipeline will build first. Industrial buildings can use the industrial style rules later; the Industrial collection is already in the tree.

## Details

`place_trees`, `place_lights`, and `place_furniture` are stored on the scene. The detail stream will scatter those props on sidewalks and share their meshes when Instancing is on. Trees and lights default on. Furniture defaults off.

## Scene write

The mesh stages call `ensure_city_hierarchy` and `mark_generated` on every object, mesh, curve, and material they create. They link objects only into the role collection for that kind of data. Clear is the inverse: it removes owned data in the current scene and leaves the rest of the file alone.

## Errors

`CityGeneratorError` is the message an operator shows. Setup errors that the artist can fix, such as a city smaller than one block, are also returned by `preview_city` so the sidebar can list them while the properties stay editable. Parser failures in a style file abort registration. They are not replaced with a default style.
