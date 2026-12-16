# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""Version pins for the extension and for generated geometry.

ADDON_VERSION is the extension package version. It must match
blender_manifest.toml. GENERATOR_VERSION is mixed into every derived seed.
Bump it when a generation algorithm changes so an old seed cannot be mistaken
for the new mesh.
"""

ADDON_VERSION = "1.0.0"
GENERATOR_VERSION = "1.0.0"
