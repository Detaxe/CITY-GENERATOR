# City Generator

Фаза 1: расширение Blender с панелью, сидами, стилями и картой коллекций. Сетку улиц аддон уже считает. Меши дорог и зданий — следующая фаза.

City Generator is a Blender extension for procedural city districts. Version 0.1.0 is the foundation: scene settings, a reproducible seed, four architectural styles, the grid measurement, and a collection tree that can be cleared without touching the rest of the file. It does not build meshes yet, and the sidebar has no Generate button until the street stage exists.

The default setup fits a 2 by 2 block district in a 120 by 140 meter city. Streets use 100 by 116 meters. See [docs/PRODUCT.md](docs/PRODUCT.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/GENERATION-PIPELINE.md](docs/GENERATION-PIPELINE.md), and [docs/ROADMAP.md](docs/ROADMAP.md).

## Requirements

- Blender 4.5 or newer. The extension manifest sets `blender_version_min` to 4.5.0.
- No third-party Python packages.

## Install

From this repository:

```bash
blender --command extension build --source-dir city_generator --output-dir dist
```

In Blender: Edit → Preferences → Get Extensions → Install from Disk, and pick `dist/city_generator-0.1.0.zip`. Enable City Generator. Open the 3D Viewport sidebar (N) and the City Generator tab.

## Develop

Pure tests:

```bash
PYTHONPATH=. python3 -m unittest discover -s tests -v
```

Inside Blender, from the repository root:

```bash
blender --background --python tests/test_blender_addon.py
blender --command extension validate city_generator
```

`tests/test_blender_addon.py` is skipped when the suite runs outside Blender.

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).
