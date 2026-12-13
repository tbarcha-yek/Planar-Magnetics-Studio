"""Regression checks for the embedded A-Phi assembly's PCB and ferrite volumes."""
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import planar_magnetics_pad_layout_aedt as runtime


class TypedList(list):
    def Add(self, value):
        self.append(value)


class Footprint:
    """Exact Boolean areas for a small grid of 1 mm² cells, returned in EDB's m²."""
    def __init__(self, *cells):
        self.cells = set(cells)

    def IsNull(self):
        return False

    def Area(self):
        return len(self.cells) * 1.e-6

    @staticmethod
    def combined(items):
        return set().union(*(p.cells for p in items))

    @staticmethod
    def result(cells):
        return [Footprint(*cells)] if cells else []

    @classmethod
    def Unite(cls, polys):
        return cls.result(cls.combined(polys))

    @classmethod
    def Subtract(cls, a, b):
        return cls.result(cls.combined(a) - cls.combined(b))

    @classmethod
    def Intersect(cls, a, b):
        return cls.result(cls.combined(a) & cls.combined(b))


def layer(name, z, thickness, signal):
    return dict(name=name, z_mm=z, thickness_mm=thickness, signal=signal)


def sample():
    # x=3 is a routed aperture. The drill footprint is {0, 1} and the land is {0, 1, 2}.
    return dict(layers=[layer("L01", 2., 1., True), layer("D01", 1., 1., False),
                        layer("L02", 0., 1., True)],
                outline=list(range(8)), cutouts=[[3]],
                foils=[dict(layer="L01", contour=[1, 2])], sites=[{}],
                drill_mm=2., land_diameter_mm=3., plating_percent=100.,
                core_slabs=[dict(name="CorePole", z_mm=.5, thickness_mm=2., contours=[[3]]),
                            dict(name="CorePlate", z_mm=3., thickness_mm=1., contours=[[0, 1, 2, 3]])])


def build(spec):
    draws = {}
    def create(layout, name, net, footprint):
        draws.setdefault(name, set()).update(footprint.cells)
        return SimpleNamespace(GetPolygonData=lambda: footprint)

    def disc(edb, sites, diameter):
        cells = {3.: [0, 1, 2], 2.: [0, 1], 1.: [0]}[diameter]
        return [Footprint(*cells)]

    polygon_api = SimpleNamespace(Create=create)
    edb = SimpleNamespace(Geometry=SimpleNamespace(PolygonData=Footprint),
                          Cell=SimpleNamespace(Primitive=SimpleNamespace(Polygon=polygon_api)))
    with patch.dict(sys.modules, {"System.Collections.Generic": SimpleNamespace(List=TypedList)}), \
            patch.object(runtime, "_pp_edb_contour", lambda edb, shape: Footprint(*shape)), \
            patch.object(runtime, "_pp_drill_discs", disc):
        runtime._pp_edb_embedded_solids(edb, None, spec, None)
    return draws


class EmbeddedCoreTests(unittest.TestCase):
    def test_ferrite_uses_explicit_double_readback_and_rejects_failed_verification(self):
        class DoubleBox:
            Value = None

        properties = ["Conductivity", "Permittivity", "Permeability",
                      "DielectricLossTangent", "MagneticLossTangent"]
        ids = SimpleNamespace(**{p: p for p in properties})
        clr = SimpleNamespace(StrongBox={float: DoubleBox})
        spec = dict(sigma_S_m=4.4e7, er=4., core_slabs=[{}], core_mu_r=2300.)
        scenarios = [(True, 2300., None), (False, 2300., "could not read"),
                     (True, 1., "expected 2300"), (True, float("nan"), "expected 2300")]
        for success, permeability, error in scenarios:
            with self.subTest(success=success, permeability=permeability):
                reads = []

                def create(db, name):
                    values = {}
                    def set_property(prop, value):
                        values[prop] = value
                        return True
                    def get_property(prop, box):
                        self.assertEqual(name, "PM_Pad_Ferrite")
                        self.assertIsInstance(box, DoubleBox)
                        reads.append(prop)
                        box.Value = permeability if prop == "Permeability" else values[prop]
                        return success if prop == "Permeability" else True
                    return SimpleNamespace(SetProperty=set_property, GetProperty=get_property)

                definition = SimpleNamespace(MaterialPropertyId=ids, MaterialDef=SimpleNamespace(Create=create))
                edb = SimpleNamespace(Definition=definition, Utility=SimpleNamespace(Value=float))
                with patch.dict(sys.modules, {"clr": clr}):
                    if error:
                        with self.assertRaisesRegex(RuntimeError, error):
                            runtime._pp_edb_materials(edb, None, spec)
                    else:
                        runtime._pp_edb_materials(edb, None, spec)
                        self.assertEqual(reads, properties)

    def test_real_aperture_and_copper_volumes(self):
        result = build(sample())
        self.assertEqual(result["CorePole"], {3})
        self.assertEqual(result["CorePlate"], {0, 1, 2, 3})
        self.assertEqual(set(result), {"CorePole", "CorePlate", "PM_Laminate"})
        self.assertEqual(result["PM_Laminate"], {0, 1, 2, 4, 5, 6, 7})
        # The laminate geometry is independent of the etched foil pattern.
        spec = sample()
        spec["foils"][0]["contour"] = [7]
        self.assertEqual(build(spec)["PM_Laminate"], result["PM_Laminate"])

    def test_real_resin_and_intruding_copper_intersections_both_stop(self):
        spec = sample()
        spec["cutouts"] = [[7]]
        with self.assertRaisesRegex(RuntimeError, r"CorePole overlaps PCB layer L01 by 1 mm2"):
            build(spec)
        spec = sample()
        spec["foils"][0]["contour"].append(3)
        with self.assertRaisesRegex(RuntimeError, "CorePole overlaps PCB layer L01"):
            build(spec)

    def test_bore_remains_empty_and_plating_is_occupied(self):
        spec = sample()
        spec["core_slabs"][0]["contours"] = [[0]]
        with self.assertRaisesRegex(RuntimeError, "Physical ferrite intersection"):
            build(spec)
        spec["plating_percent"] = 50.
        result = build(spec)
        self.assertEqual(result["CorePole"], {0})
        self.assertEqual(result["PM_Laminate"], {1, 2, 4, 5, 6, 7})

    def test_copper_only_in_routed_opening_is_checked_at_its_actual_height(self):
        spec = sample()
        spec["cutouts"] = [[0, 1, 2, 3]]
        pole = spec["core_slabs"][0]
        pole.update(z_mm=1., thickness_mm=1., contours=[[2]])
        self.assertEqual(build(spec)["CorePole"], {2})  # The pad only exists at the foil levels.
        pole["z_mm"] = 2.
        with self.assertRaisesRegex(RuntimeError, "CorePole overlaps PCB layer L01"):
            build(spec)
        pole.update(z_mm=1., contours=[[1]])
        spec["plating_percent"] = 50.
        with self.assertRaisesRegex(RuntimeError, "CorePole overlaps PCB layer D01"):
            build(spec)  # Plated wall in the opening still occupies the dielectric elevation.

    def test_only_native_winding_strata_use_copper_on_both_paths(self):
        spec = sample()
        strata = list(runtime._pp_stackup(spec))
        self.assertEqual([name for _, name, _, mat in strata if mat == "PM_Pad_Cu"], ["L01", "L02"])
        self.assertEqual([name for _, name, signal, mat in strata if signal and mat == "PM_Pad_Ferrite"],
                         ["CorePole", "CorePlate"])
        self.assertEqual([(name, item["z_mm"], item["thickness_mm"]) for item, name, signal, _ in strata
                          if not signal], [("PM_Laminate", 0., 3.)])
        del spec["core_slabs"]
        self.assertEqual([name for _, name, _, _ in runtime._pp_stackup(spec)], ["L01", "D01", "L02"])


if __name__ == "__main__":
    unittest.main()
