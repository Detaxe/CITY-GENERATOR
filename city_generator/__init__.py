# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""City Generator, a Blender extension for procedural city districts.

Importing this package does not import bpy. Blender calls register() when the
extension is enabled.
"""

from __future__ import annotations


def register() -> None:
    from .addon import register as register_addon

    register_addon()


def unregister() -> None:
    from .addon import unregister as unregister_addon

    unregister_addon()
