"""Three-model export from Design review with shared, user-selected settings."""
import types
import unittest
from unittest.mock import Mock, patch

import planar_magnetics_studio as studio
import planar_magnetics_toolkit as pm


class EddyComparisonUiTests(unittest.TestCase):
    def setUp(self):
        plan = pm.WindingPlan("transformer", [pm.Winding("P1", "primary", 5),
                                               pm.Winding("S1", "secondary", 2, 3)])
        self.app = types.SimpleNamespace(
            winding_plan=plan, stackup=object(), coil_state=(object(), None, object(), None),
            gap_mm=.15, t_adh_um=5., pcb_c_bot_mm=.25, _current_mat=lambda: {"mu_i": 1600},
            core_material="3F36", default_f_khz=500., default_temp_C=100.)
        self.app._param_dialog = Mock(return_value={"f": "450", "temp": "95", "I_pri": "0.5"})
        self.paths = {mode: f"out/planar_eddy_{mode}.py" for mode in ("jumper", "boundary", "rings")}
        self.choose = self.patch(studio.filedialog, "askdirectory", return_value="out")
        self.info = self.patch(studio.messagebox, "showinfo")
        self.replace = self.patch(studio.messagebox, "askyesno", return_value=False)
        self.writer = self.patch(studio, "export_maxwell_eddy_comparison", return_value=self.paths)

    def patch(self, target, name, **kwargs):
        handle = patch.object(target, name, **kwargs)
        self.addCleanup(handle.stop)
        return handle.start()

    def test_one_folder_exports_three_models_with_shared_settings(self):
        studio.CoilApp.export_eddy_comparison(self.app)
        fields = self.app._param_dialog.call_args.args[1]
        self.assertEqual({key: float(value) for key, label, value, choices in fields},
                         {"f": 500., "temp": 100., "I_pri": 1.})
        self.choose.assert_called_once()
        self.writer.assert_called_once_with(
            "out", self.app.coil_state[2], self.app.winding_plan, self.app.stackup,
            core=self.app.coil_state[0], mat={"mu_i": 1600}, material_grade="3F36",
            gap_mm=.15, t_adh_um=5., pcb_bottom_clearance_mm=.25,
            temp_C=95., f_hz=450e3, I_primary_A=.5)
        for mode in self.paths:
            self.assertIn(f"planar_eddy_{mode}.py", self.info.call_args.args[1])

    def test_cancel_folder_preserves_existing_files(self):
        self.choose.return_value = ""
        studio.CoilApp.export_eddy_comparison(self.app)
        self.writer.assert_not_called()

    def test_existing_scripts_need_confirmation(self):
        self.writer.side_effect = FileExistsError("planar_eddy_rings.py exists")
        studio.CoilApp.export_eddy_comparison(self.app)
        self.replace.assert_called_once()
        self.writer.assert_called_once()
        self.info.assert_not_called()
        self.writer.reset_mock()
        self.replace.return_value = True
        self.writer.side_effect = [FileExistsError("planar_eddy_rings.py exists"), self.paths]
        studio.CoilApp.export_eddy_comparison(self.app)
        self.assertEqual(self.writer.call_count, 2)
        self.assertTrue(self.writer.call_args.kwargs["overwrite"])
        self.info.assert_called_once()
