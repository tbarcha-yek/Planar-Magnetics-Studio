"""Shared limits for optional Elmer 3D mesh studies."""
from dataclasses import dataclass
from math import isfinite
from numbers import Integral, Real


@dataclass(frozen=True)
class Adaptive:
    """Upper limits. The first solve on the seed counts as pass one."""

    max_passes: int = 4
    max_cells: int = 100000
    growth_pct: float = 10.

    def validate(self):
        for value, low, high, name in ((self.max_passes, 2, 20, "passes including the seed"),
                                       (self.max_cells, 1, 1000000, "cells")):
            if not isinstance(value, Integral) or isinstance(value, bool) or not low <= value <= high:
                raise ValueError(f"Use a whole number from {low:,} to {high:,} for maximum {name}.")
        if (not isinstance(self.growth_pct, Real) or isinstance(self.growth_pct, bool)
                or not isfinite(self.growth_pct) or not 0 < self.growth_pct <= 100):
            raise ValueError("Use a positive growth percentage up to 100% per refinement.")
