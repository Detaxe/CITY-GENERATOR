# Generation pipeline

Generate and Regenerate call `realize_city`. The scope is `all`, `buildings`, or `details`.

1. Read `CitySpec` from the scene. Reject a bad layout, an empty building selection with density above zero, or a city that cannot hold one block.
2. Derive seeds. For a partial rebuild, reuse the stored layout seed when the street signature matches and roads already exist. Otherwise rebuild everything and say so.
3. `build_district` plans surfaces, parcels, guides, and sidewalk samples.
4. `plan_buildings` chooses a type, footprint, floor count, roof, and balconies per parcel. The footprint has to sit inside the parcel polygon. A block with room still gets one building when density is at least 0.35.
5. `plan_props` places capped instances from the detail seed.
6. `realize` creates meshes, materials, and objects, then links them by role.

Quality changes meshes, not the plan. Low detail drops piers, sills, cornices, and markings. High detail adds frames, mullions, balcony rails, and crosswalks. Preview forces High down to Medium.

Grid roads are rectangles that meet at the carriageway edge. Junctions fill the crossing. Sidewalk bands stop at the block edge, and separate pieces pave the corners and the flanks beside each junction. Alleys are cut out of the block and stop at the surrounding carriageway.

Radial roads are ring segments plus straight-sided spokes of constant width, so a spoke meets the ring junction instead of flaring past it. Parcels are wedges. The building uses the rectangle that fits inside the wedge.

Materials are shared by style, building type, and shade. Prop materials are shared by the whole city. Principled BSDF colors are set defensively so Blender 4.5 and 5.x both receive Base Color, Roughness, and Metallic.

Full clear deletes the stored layout seed. Role clear does not.
