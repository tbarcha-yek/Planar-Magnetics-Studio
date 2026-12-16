# -*- coding: utf-8 -*-
"""Disjoint board volumes for the unmodified PM_FWX_01 geometry (Global mm).

Each slab contains a single foil and portions of BOTH windings' through
barrels. The straight cuts isolate the other winding's barrels without
crossing the foil. These labels are only meaningful for copper loss, with
the supplied 0.50 mm lands, nonconductive surroundings and original stack.
"""

# (left, right, Y separation). P1 copper is below the separation in Y.
# On a P1 layer (+Y cutoff) only S1 via copper lies above the cut.
# On an S1 layer (-Y cutoffs) the cuts step around the curved P1 via row.
# Every other-winding box stays clear of the 9.525 mm foil body radius.
_P1_FOIL = ((-14., 14., 9.66),)
_S1_FOIL = ((-14., -5., -8.25), (-5., -2.78, -9.32),
            (-2.78, 2.78, -9.79), (2.78, 5., -9.32), (5., 14., -8.25))


def regions():
    """Yield (label, owner, (xmin, xmax, ymin, ymax, zmin, zmax)) in mm."""
    for layer in range(1, 12):
        # Split the 127 um dielectric gaps at their midplanes.
        bottom = (11 - layer) * .197
        zmin = max(0., round(bottom - .0635, 6))
        zmax = min(2.040, round(bottom + .070 + .0635, 6))
        strips = _S1_FOIL if layer % 2 else _P1_FOIL
        for i, (xmin, xmax, cut) in enumerate(strips):
            for owner, ymin, ymax in (("P1", -14., cut), ("S1", cut, 14.)):
                label = "L%02d_%s_%d" % (layer, owner, i)
                yield label, owner, (xmin, xmax, ymin, ymax, zmin, zmax)
