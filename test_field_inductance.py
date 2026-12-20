"""Opt-in field exports, separate from the static window-energy checks."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import planar_magnetics_toolkit as pm
from planar_magnetics_inductance import field_choices, field_inductance
import test_ltspice_export as reader


class FieldInductanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(pm.__file__).parent
        cls.core = pm.core_from_json(pm.load_core_library(root / "planar_magnetics_cores.json")["ER23/3.6/13"])
        cls.d = pm.derive(cls.core, pm.Margins())
        cls.plan = pm.WindingPlan("transformer", [
            pm.Winding("P1", "primary", 1, 1), pm.Winding("S1", "secondary", 1, 1)])
        cls.stack = pm.Stackup(["P1", "S1"], "2 oz", .127)
        entry = pm.load_core_library(root / "planar_magnetics_cores.json")["ER23/3.6/13"]
        cls.mat = pm.mat_adapter(entry, pm.load_material_library(
            root / "planar_magnetics_materials.json")["3C95_simple"])

    def calculate(self, **kw):
        return field_inductance(self.d, self.plan, self.stack, self.core, self.mat, temp_C=100., **kw)

    def example(self):
        # Resistive mutual term large enough to distinguish Zi from the L-only reduction.
        return dict(names=("P1", "S1"), terminal_feed="ideal", f_hz=1e3,
                    R_ohm=[[.10, .02], [.02, .15]], L_field_H=[[10e-6, 5e-6], [5e-6, 9e-6]],
                    R_dc_ohm={"P1": .01, "S1": .02})

    def test_short_uses_full_impedance(self):
        data = self.example()
        with patch.object(pm, "ac_resistance_matrix", return_value=data):
            field = self.calculate(f_hz=1e3)
        p = "P1", "S1"
        z = np.array(data["R_ohm"]) + 2j*np.pi*1e3*np.array(data["L_field_H"])
        self.assertAlmostEqual(field["shorts"][p]["Z_ohm"], 1 / np.linalg.inv(z)[0, 0], places=13)
        self.assertAlmostEqual(field["leakage_pairs_H"][p]*1e6, 9.)
        self.assertGreater(abs(field["shorts"][p]["L_H"]*1e6 - 9.), .01)

    def test_reject_nonpassive_asymmetric_or_wrong_plane(self):
        for problem in (dict(L_field_H=[[1., 2.], [2., 1.]]), dict(R_ohm=[[1, 0], [1, 1]]),
                        dict(names=["S1", "P1"]), dict(terminal_feed="maxwell_top")):
            with self.subTest(problem=problem), patch.object(
                    pm, "ac_resistance_matrix", return_value={**self.example(), **problem}):
                with self.assertRaises(ValueError):
                    self.calculate(f_hz=1e3)

    def test_no_silent_model_or_reference_substitution(self):
        self.assertNotIn("coupled", field_choices(10).values())
        for wrong in (dict(solver="coupled", t_adh_um=10), dict(solver="plated"), dict(mesh="m")):
            with self.assertRaises(ValueError):
                self.calculate(f_hz=1e3, **wrong)
        with self.assertRaises(ValueError):
            self.calculate(f_hz=0)
        with self.assertRaisesRegex(ValueError, "A_L"):
            pm.ltspice_model(self.d, self.plan, self.stack, self.core, self.mat, A_L_nH=500,
                             field_solver="2d", field_f_hz=1e3)

    def test_device_network_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            result = pm.export_ltspice(directory, self.d, self.plan, self.stack, self.core,
                                       self.mat, field_solver="2d", field_f_hz=500e3, name="device")
            model = result["model"]
            self.assertEqual(model["form"], "coupling")
            self.assertIsNone(model["A_L_nH"])
            sheet = reader.read_schematic(str(Path(directory) / "device.asc"))
            self.assertFalse(sheet["problems"])
            drawn, chains = reader.LtspiceExportTests().drawn_inductance(sheet, self.plan)
            np.testing.assert_allclose(drawn, model["L_H"], rtol=2e-11, atol=0)
            self.assertGreater(np.linalg.eigvalsh(drawn)[0], 0)
            for n in chains:
                self.assertEqual(chains[n]["Llk"], 0.)
                self.assertAlmostEqual(chains[n]["R"] / model["field"]["R_dc_ohm"][n], 1., places=5)
            self.assertAlmostEqual(1 / np.linalg.inv(drawn)[0, 0] / model["bench"]["L_short_H"], 1., places=5)
            rows = [r for r in reader.lines_of(Path(directory)/"device.cir") if r]
            self.assertEqual(rows[2], ".subckt device P1_IN P1_OUT S1_IN S1_OUT")
            cards = {r.split()[0]: r.split() for r in rows[3:-1] if r[0] in "RLC"}
            parts = {part["name"]: part for part in sheet["parts"]}
            self.assertEqual(set(cards), set(parts))
            for key, card in cards.items():
                self.assertEqual(card[3], parts[key]["attr"]["Value"])
            self.assertEqual([r for r in rows if r.startswith("K")], sheet["directives"])
            for name in model["names"]:
                self.assertEqual(cards["L_"+name][1:3], [cards["R_"+name][2], name+"_OUT"])
            for filename in ("device.cir", "device.asc", "README.txt"):
                text = (Path(directory) / filename).read_text(encoding="ascii")
                self.assertIn("Device terminals", text)
                self.assertIn("500000 Hz", text)


if __name__ == "__main__":
    unittest.main()
