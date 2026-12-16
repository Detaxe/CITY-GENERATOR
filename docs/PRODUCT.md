# City Generator

City Generator is a Blender extension for building city districts from a small set of controls. An environment artist sets the size, the street dimensions, the building mix, and a seed. The same seed and the same settings rebuild the same district.

The audience is environment artists, level designers, game developers, archviz artists, and generalists who need a district in a scene without modeling every building by hand.

## What the artist controls

- A grid of blocks and streets, fitted inside a maximum city size.
- Carriageway width, sidewalks, and lane count.
- Which of residential, commercial, and office buildings may appear, and how dense the parcels are.
- Floor limits and an architectural style. A style changes proportions, roofs, windows, balconies, and colors. It is a rule set, not a material preset.
- Separate seeds for the layout, the buildings, and the street details, all derived from one global seed.
- Preview or final detail, saved with the scene.

## What this version is

Version 0.1.0 is the foundation. The sidebar, the seeds, the style rules, the grid measurements, and the collection map are in place and tested. The extension does not yet build road or building meshes. There is no Generate button until that mesh stage exists.

The default setup is a 2 by 2 block district: 120 by 140 meters of city, 32 by 40 meter blocks, an 8 meter carriageway, and 2 meter sidewalks. The streets that fit use 100 by 116 meters. The rest of the requested size stays empty so the grid is not stretched.

## What it will not become

This is a tool for 3D environments, not an architectural CAD system. It will not produce construction documents, accurate surveys, or traffic simulation. Radial and organic street patterns, alleys, custom style files, and game-engine export are later work. They have a place in the data model so the grid stage does not have to be rewritten to add them.

## License

City Generator is free software under GPL-3.0-or-later, the same terms Blender extensions use when they call the Blender API.
