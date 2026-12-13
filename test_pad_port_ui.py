"""Exercise the three solver and terminal choices at the Maxwell export entry point."""
import types
import unittest
from unittest import mock

import planar_magnetics_studio as studio
import planar_magnetics_toolkit as pm


class PadPortExportUiTests(unittest.TestCase):
    def setUp(self):
        self.plan = pm.WindingPlan("transformer", [pm.Winding("P1", "primary", 1),
                                                   pm.Winding("S1", "secondary", 1, 2)])
        self.design = types.SimpleNamespace(winding_plan=self.plan, stackup=object(),
                                            coil_state=(object(), None, object(), None),
                                            gap_mm=.15, t_adh_um=10., pcb_c_bot_mm=.25,
                                            core_material="3F36", _current_mat=lambda: {"mu_i": 1600},
                                            default_f_khz=500., default_temp_C=100.)

    def export(self, select):
        def dialog(title, fields, note):
            values = {key: default for key, _, default, _ in fields}
            self.assertEqual(values["terminals"], "Copper jumpers")
            self.assertEqual(set(note), set(studio.EDDY_TERMINALS))
            return select(values)
        self.design._param_dialog = dialog
        with mock.patch.object(studio, "export_maxwell_eddy_script") as generate, \
                mock.patch.object(studio.filedialog, "asksaveasfilename", return_value="my_model.py"), \
                mock.patch.object(studio.messagebox, "showinfo"):
            studio.CoilApp.export_eddy_file(self.design)
            generate.assert_called_once()
            return generate.call_args.kwargs

    def test_classic_is_default_and_retains_sweep_and_voltage_drive(self):
        kwargs = self.export(lambda values: values)
        self.assertEqual(kwargs.get("terminal_mode", "jumper"), "jumper")
        self.assertEqual(kwargs["drive"], "voltage")
        self.assertEqual(kwargs["sweep_start_hz"], 50e3)
        self.assertEqual(kwargs["sweep_stop_hz"], 950e3)
        self.assertNotIn("match_jumper_barrels", kwargs)

    def test_pad_ports_use_matrix_frequency_and_selected_short_pair(self):
        def reverse(values):
            self.assertEqual(values["short_pair"], "P1 → S1")
            self.assertEqual(values["pad_contacts"], "PCB annular lands")
            return dict(values, terminals="Jumper-free pad ports", short_pair="S1 → P1",
                        pad_contacts="Match jumper-model barrels", I_short="0.1", s1="unused")
        kwargs = self.export(reverse)
        self.assertEqual(kwargs["terminal_mode"], "pad_port")
        self.assertEqual(kwargs["short_pair"], ("S1", "P1"))
        self.assertIs(kwargs["match_jumper_barrels"], True)
        self.assertEqual(kwargs["I_primary_A"], .1)
        self.assertEqual((kwargs["f_hz"], kwargs["temp_C"]), (500e3, 100.))
        self.assertEqual((kwargs["gap_mm"], kwargs["t_adh_um"], kwargs["pcb_bottom_clearance_mm"]),
                         (.15, 10., .25))
        self.assertNotIn("sweep_step_hz", kwargs)

    def test_one_winding_has_no_direct_short_controls(self):
        self.design.winding_plan = pm.WindingPlan("inductor", [pm.Winding("L", "primary", 1)])
        def choose(values):
            self.assertNotIn("short_pair", values)
            self.assertNotIn("I_short", values)
            return dict(values, terminals="Jumper-free pad ports")
        kwargs = self.export(choose)
        self.assertIsNone(kwargs["short_pair"])
        self.assertIs(kwargs["match_jumper_barrels"], False)

    def test_transient_pad_ports_use_selected_short_and_copper_without_sweep(self):
        def select(values):
            return dict(values, terminals="Transient A-Phi pad ports (2024 R2+)",
                        f="500", temp="100", short_pair="S1 → P1", I_short="0.25",
                        pad_contacts="Match jumper-model barrels", s1="unused")
        kwargs = self.export(select)
        self.assertEqual(kwargs["terminal_mode"], "transient_pad_port")
        self.assertEqual(kwargs["short_pair"], ("S1", "P1"))
        self.assertEqual((kwargs["f_hz"], kwargs["temp_C"], kwargs["I_primary_A"]),
                         (500000., 100., .25))
        self.assertIs(kwargs["match_jumper_barrels"], True)
        self.assertNotIn("sweep_step_hz", kwargs)

    def test_toolkit_preserves_options_and_routes_to_pad_exporter(self):
        target = types.ModuleType("planar_magnetics_pad_export")
        target.export_pad_port_script = mock.Mock(return_value="result-path.py")
        d, stack = object(), object()
        with mock.patch.dict("sys.modules", {"planar_magnetics_pad_export": target}):
            result = pm.export_maxwell_eddy_script("out.py", d, self.plan, stack, f_hz=500e3,
                                                  temp_C=100, terminal_mode="pad_port",
                                                  freq_dep_material=False, short_pair=("S1", "P1"),
                                                  match_jumper_barrels=True)
        self.assertEqual(result, "result-path.py")
        args, kwargs = target.export_pad_port_script.call_args
        self.assertEqual(args, ("out.py", d, self.plan, stack))
        self.assertEqual((kwargs["f_hz"], kwargs["temp_C"], kwargs["short_pair"]),
                         (500e3, 100, ("S1", "P1")))
        self.assertFalse(kwargs["freq_dep_material"])
        self.assertIs(kwargs["match_jumper_barrels"], True)
        self.assertIs(kwargs["transient"], False)

    def test_toolkit_selects_transient_pad_port_emitter(self):
        with mock.patch("planar_magnetics_pad_export.export_pad_port_script") as emit:
            pm.export_maxwell_eddy_script("td.py", object(), self.plan, object(),
                                          terminal_mode="transient_pad_port", short_pair=("P1", "S1"))
        self.assertIs(emit.call_args.kwargs["transient"], True)
        self.assertEqual(emit.call_args.kwargs["short_pair"], ("P1", "S1"))


if __name__ == "__main__":
    unittest.main()
