# Roadmap

Each phase ends with a result that can be opened in Blender and checked. The next phase starts from that result.

## Phase 1 — Foundation (this version)

Done when all of the following are true:

- The extension installs from `blender_manifest.toml` on Blender 4.5 and on a current 5.x build.
- The 3D Viewport sidebar shows City, Layout, Buildings, Roads, Details, and Quality.
- Randomize Seed and Clear Generated run, and Clear leaves artist data in place.
- The same global seed derives the same layout, building, and detail seeds.
- The four style files load, and an illegal facade is rejected.
- The default grid plan is 2 x 2 blocks, 100 x 116 m, with centerlines that do not cross the blocks.

Not in this phase: road meshes, parcels, building meshes, preset files for the scene setup, radial or organic layouts.

## Phase 2 — City structure

- Mesh the grid: carriageways, sidewalks, and intersection meshes that meet instead of overlapping.
- Build block polygons and split them into parcels, using `block_variation` inside the block only.
- Put meshes in the Roads, Sidewalks, Intersections, and Blocks collections, tagged with the owner key.
- Tests: containment, no carriageway/block overlap, same seed, clear still preserves artist objects.
- The viewport shows a small district of streets and lots. Buildings are still absent.

## Phase 3 — Buildings

- Residential, commercial, and office masses from the style rules.
- Floors, bays, window openings, sills, cornices, entrances, balconies, and roofs.
- Footprints stay inside their parcels.
- Modern and European are the first two styles exercised in the viewport. Industrial and Suburban rules stay valid and can be selected.
- Preview and Final change how much trim is built.

## Phase 4 — One generation pass

- One Generate action runs layout, streets, parcels, buildings, and the enabled details.
- Regenerate can target buildings or details without moving the streets.
- Locked seeds survive a new global seed.
- Scene setup can be saved, loaded, and exchanged as a preset file.
- Instancing shares repeated meshes.

## Phase 5 — Release polish

- Timing on a district large enough for a game blockout.
- Install and remove checked from the Extensions preferences.
- README screenshots and a demo `.blend`.
- A release zip built with `blender --command extension build`.

## Later, without changing the stage boundaries

Radial and organic layouts, alleys, more styles, custom style files, parks and squares, parking, imported assets, and export toward Unreal and Unity. Those are new stages or new records behind the same `CitySpec` and `Stream` types. They are not part of the mesh work above until that work is in the viewport.
