# Roadmap

## 1.0 — Public district generator

Shipped in this version:

- Extension install on Blender 4.5 and 5.3, with register and unregister.
- Sidebar sections: City, Layout, Roads, Buildings, Details, Quality, Presets.
- Generate, Regenerate (all, buildings, details), Clear, Load Preset, Save Preset, and preset files.
- Grid and radial layouts. Main, secondary, local, and alley streets, sidewalks, junctions, markings.
- Parcels, yards, and one parking lot.
- Five building types and four styles, with compound masses and facade meshes.
- Procedural brick, plaster, panel, tile, asphalt, and glass materials.
- Trees, lights, benches, signs, fences, stops, and stall markings.
- Independent layout, building, and detail seeds. Locked buildings survive a building rebuild.
- Preview and Final quality. Instanced props. Tagged collections.

Not in 1.0:

- Organic streets.
- More than one generated city in a scene.
- More than 64 blocks.
- Geometry Nodes setups.
- Custom style authoring in the UI.
- Game-engine export.

## Later

- An organic layout that does not weaken the grid.
- Per-building edit after generation, beyond lock and unlock.
- A ground outside the district, if a scene needs one. The generator leaves that margin empty on purpose.
- Style files an artist can add without editing the extension.
