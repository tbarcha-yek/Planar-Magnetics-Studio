"""Keep exported identifiers unambiguous and field limits visible."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import planar_magnetics_toolkit as pm
from benchmark_winding_field import load_design, TRANSFORMER
from planar_magnetics_pad_export import export_pad_port_script
from planar_magnetics_foil_validation import export_foil_kit


class ReleaseGuards(unittest.TestCase):
    def test_only_bonded_coupled_and_ideal_plated_are_flagged(self):
        for solver in ("2d", "1d", "layers", "horseshoe", "rings"):
            self.assertFalse(pm.field_model_warning(solver, 10.))
        for plane in ("ideal", "maxwell_top"):
            self.assertFalse(pm.field_model_warning("coupled", 0., plane))
            self.assertIn("mesh", pm.field_model_warning("coupled", 1., plane))
        self.assertIn("end-foil", pm.field_model_warning("plated", 0.))
        self.assertFalse(pm.field_model_warning("plated", 10., "maxwell_top"))

    def test_invalid_names_refused_before_creating_files(self):
        d = load_design(TRANSFORMER)
        a, b = d.plan.windings
        jobs = [(fn, {}) for fn in (pm.export_maxwell_script, pm.export_maxwell_eddy_script,
                pm.export_q3d_script, pm.export_kicad, pm.export_dxf, export_pad_port_script,
                pm.export_maxwell_eddy_comparison)]
        jobs.extend([(pm.export_ltspice, dict(core=d.core, mat=d.material)),
                     (export_foil_kit, dict(core=d.core, drive=a.name, frequency_hz=500e3, temp_C=100))])
        with TemporaryDirectory() as folder:
            out = Path(folder)/"test"
            for name in ('aux"1', 'aux\n1', 'aux 1', 'S+1', a.name.lower()):
                plan = replace(d.plan, windings=[a, replace(b, name=name)])
                stack = replace(d.stack, layer_windings=[
                    name if old == b.name else old for old in d.stack.layer_windings])
                for fn, kwargs in jobs:
                    with self.subTest(export=fn.__name__, name=name):
                        with self.assertRaisesRegex(ValueError, "Export winding names"):
                            fn(out, d.geometry, plan, stack, **kwargs)
                        self.assertEqual(list(Path(folder).iterdir()), [])
            for field in ("design_name", "material_grade"):
                with self.assertRaisesRegex(ValueError, "name must be printable"):
                    pm.export_maxwell_script(out, d.geometry, d.plan, d.stack, **{field: 'A\nB'})
            self.assertFalse(out.exists())
        pm.validate_export_names(replace(d.plan, windings=[a, replace(b, name="Aux_2")]))


if __name__ == "__main__":
    unittest.main()
