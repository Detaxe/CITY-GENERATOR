# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Detaxe

"""Seeded random streams that do not touch Python's global random state.

A parent stream derives a child from its own seed and a stable key. Drawing a
number advances only that stream. Forking does not. The same seed, key, and
generator version rebuild the same numbers.
"""

from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass

from .errors import CityGeneratorError
from .version import GENERATOR_VERSION

_MASK_31 = (1 << 31) - 1


def derive_seed(*parts: object) -> int:
    """Return a 64-bit seed from the parts, in order.

    Parts are joined with a unit separator, so ("ab", "c") and ("a", "bc")
    do not collide.
    """
    payload = "\x1f".join(str(part) for part in parts).encode("utf-8")
    digest = hashlib.sha256(payload).digest()
    return int.from_bytes(digest[:8], "little")


def new_global_seed() -> int:
    """Return a new UI seed in the signed 32-bit range Blender stores."""
    return random.SystemRandom().randrange(0, _MASK_31 + 1)


@dataclass(frozen=True)
class SeedSet:
    """The four seeds the city pipeline keeps apart."""

    global_seed: int
    layout_seed: int
    building_seed: int
    detail_seed: int

    @classmethod
    def from_global(cls, global_seed: int, generator_version: str = GENERATOR_VERSION) -> SeedSet:
        base = derive_seed("city_generator", generator_version, int(global_seed))
        return cls(
            global_seed=int(global_seed),
            layout_seed=derive_seed(base, "layout"),
            building_seed=derive_seed(base, "building"),
            detail_seed=derive_seed(base, "detail"),
        )


@dataclass(frozen=True)
class LockedSeed:
    """A per-object seed. Locked seeds are kept when the parent seed changes."""

    seed: int
    locked: bool = False


class Stream:
    """One random.Random instance tied to an explicit integer seed."""

    def __init__(self, seed: int) -> None:
        self.seed = int(seed)
        self._rng = random.Random(self.seed)

    def fork(self, *key: object) -> Stream:
        """Return a child stream. The parent sequence stays where it was."""
        return Stream(derive_seed(self.seed, *key))

    def random(self) -> float:
        return self._rng.random()

    def uniform(self, low: float, high: float) -> float:
        return self._rng.uniform(low, high)

    def randint(self, low: int, high: int) -> int:
        return self._rng.randint(low, high)

    def choice(self, options: list | tuple):
        if not options:
            raise CityGeneratorError("Cannot choose from an empty set of options.")
        return self._rng.choice(options)


def resolve_variation(current: LockedSeed | None, stream: Stream, *key: object) -> LockedSeed:
    """Keep a locked seed. Otherwise derive one from the stream and the key."""
    if current is not None and current.locked:
        return current
    return LockedSeed(seed=stream.fork(*key).seed, locked=False)
