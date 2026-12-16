# City Generator

City Generator — расширение Blender для процедурных городских районов. Версия 1.1.0 строит улицы, кварталы, участки, составные объёмы зданий, фасады и уличную мебель из настроек сцены и сида.

City Generator is a Blender extension for procedural city districts. Version 1.1.0 builds a connected street network, parcels, compound building masses, facade geometry, and street props from the scene settings and a seed.

The same global seed, settings, and generator version rebuild the same district. Layout, buildings, and details each have their own derived stream.

## What it builds

- Grid or radial streets: main, secondary, local, and alley, with sidewalks, junctions, and lane markings.
- Blocks split into parcels, with setbacks, one parking lot, and yards where a building does not fit.
- Residential, commercial, office, industrial, and mixed-use buildings. A lot can be a bar, a stepped setback, a podium and tower, an L-shaped wing, or a row of different heights. Floors, piers, windows, entrances, balconies, cornices, and roofs are mesh.
- Modern, European, Industrial, and Suburban rules. A style changes proportions, roofs, bays, and the procedural wall, roof, and glass patterns.
- Trees, lights, benches, signs, fences, stops, and parking stalls. Props share meshes when Instancing is on.
- Everything tagged by City Generator lives under `City_Generated`. Clear and Regenerate do not delete untagged objects.

## Requirements

- Blender 4.5 or newer. Tested on 4.5.18 LTS and 5.3.1.
- No third-party Python packages.

## Install

```bash
blender --command extension build --source-dir city_generator --output-dir dist
```

In Blender: Edit → Preferences → Get Extensions → Install from Disk, and pick `dist/city_generator-1.1.0.zip`. Enable City Generator. In the 3D Viewport press N and open the City Generator tab.

Generate builds the district. Regenerate can rebuild everything, only the buildings, or only the details. Buildings keeps the streets when the layout settings and the stored layout seed still match. Clear Generated removes the tagged city and leaves the rest of the file.

Shipped setups are in the Presets panel: Downtown, European Quarter, Industrial Works, Suburban Close, and Radial Core. Load Preset copies one into the scene. Save Preset writes the current setup to JSON. Load Preset File reads a file back. A file that is not a city setup is reported and does not change the scene.

`scenes/city_generator_demo.blend` holds one generated scene per shipped preset. Each scene also has a camera, a warm key light, fill and rim suns, a ground plane, and a sky. Those are ordinary scene objects, so Clear Generated does not remove them.

## Develop

```bash
PYTHONPATH=. python3 -m unittest discover -s tests -v
blender --background --python tests/test_blender_addon.py
blender --command extension validate city_generator
blender --background --python examples/build_demo.py
```

`tests/test_blender_addon.py` is skipped when the suite runs outside Blender.

## Limits

- One generated city per scene. A second Generate replaces it.
- No organic street layout.
- At most 64 blocks, so a scene stays editable.
- The UI seed is a 31-bit integer.
- Centerlines are real curves, hidden in the viewport. Unhide `CG_Centerlines` in the Outliner to edit them.
- Geometry Nodes are not used. Props are shared object instances.
- Full Generate clears locked buildings. Regenerate Buildings keeps them.

See [docs/PRODUCT.md](docs/PRODUCT.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/GENERATION-PIPELINE.md](docs/GENERATION-PIPELINE.md), and [docs/ROADMAP.md](docs/ROADMAP.md).

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).
