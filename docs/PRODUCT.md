# City Generator

City Generator builds a city district inside Blender from size, street, building, and seed controls. Environment artists, level designers, game developers, archviz artists, and generalists can start from that district and keep editing it by hand.

## What the artist controls

- Grid or radial layout, city size, block size, and parcel variation. Street centerlines on a grid stay on the measured pitch. Variation only splits land inside a block.
- Main, secondary, local, and alley widths. A narrower class stays inside the same corridor, so blocks do not jump when a street changes class.
- Sidewalks, curbs (the sidewalk is the raised edge), junctions, and lane markings.
- Residential, commercial, office, industrial, and mixed-use buildings, density, floor limits, and variation.
- Modern, European, Industrial, or Suburban rules for height, bays, windows, balconies, roofs, massing, and procedural materials.
- Trees, lights, benches, signs, fences, stops, and one parking lot.
- Preview or Final quality, and Low, Medium, or High geometry detail. Preview will not build the High trim set. The plan of the city stays the same.
- One global seed. Layout, buildings, and details are derived from it and do not share a random stream.

## Scene contents

Generated objects live in `City_Generated`:

- Infrastructure: Roads, Sidewalks, Intersections
- Blocks
- Buildings: Residential, Commercial, Office, Industrial, Mixed_Use
- Vegetation
- Street_Props

Clear Generated and a partial regenerate only delete data-blocks this add-on tagged. An artist object inside the city tree is moved to the scene root and kept.

## What this is not

This is a tool for 3D environments, not architectural CAD. It does not produce construction documents, surveys, or traffic simulation. There is no organic street layout. A scene holds one generated city. Game-engine export is left to Blender.

## License

GPL-3.0-or-later, because the extension calls the Blender API.
